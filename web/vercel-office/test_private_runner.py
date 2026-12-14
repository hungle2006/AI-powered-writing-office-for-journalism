import hashlib
import io
import json
import unittest
import zipfile
from unittest.mock import patch
import private_runner as r
from search_gateway import dispatch,dispatch_runner,Problem
ENV={"OFFICE_RUNNER_ENABLED":"1","OFFICE_RUNNER_OWNED_COMPUTE_CONFIRMED":"1","OFFICE_RUNNER_PRIVATE_REPO":"owner/private","OFFICE_RUNNER_GITHUB_TOKEN":"x"*40,"OFFICE_RUNNER_TICKET_KEY":"a"*64,"OFFICE_RUNNER_REF_SHA":"b"*40,"OFFICE_SEARCH_OWNERS":"11111111-1111-1111-1111-111111111111"}
OWNER=ENV["OFFICE_SEARCH_OWNERS"]
def start_preflight(repo,path):
    if not path:return {"private":True,"visibility":"private","full_name":repo}
    if path.startswith("/git/ref/"):return {"object":{"type":"commit","sha":"b"*40}}
    if path.endswith("office-research.yml"):return {"path":".github/workflows/office-research.yml","state":"active","id":9}
    if path.endswith("runs?per_page=10"):return {"workflow_runs":[]}
    raise AssertionError(path)

class RunnerTest(unittest.TestCase):
    def test_public_repo_fails_before_dispatch(self):
        calls=[]
        def t(repo,token,path,*args,**kw):
            calls.append(path);return {"private":False,"visibility":"public","full_name":repo}
        with self.assertRaises(r.RunnerProblem):r.dispatch("search_runner_start",{"action":"search_runner_start","expected_owner":OWNER,"consent":True,"query":"test","destination":"owner/private"},OWNER,ENV,t)
        self.assertEqual(calls,[""])
    def test_disabled_and_unauthorized(self):
        self.assertEqual(r.dispatch("search_runner_status",{"action":"search_runner_status"},OWNER,{},lambda *a:self.fail("network")),{"enabled":False})
        with self.assertRaises(Problem):dispatch_runner("search_runner_status",{"action":"search_runner_status"},"other",ENV)
    def test_status_reports_checkpoint_configuration_without_reading_it(self):
        action="search_runner_status"
        def transport(repo,token,path):
            return start_preflight(repo,path)
        def journal(*a,**kw):
            self.fail("Status must not read a checkpoint")
        for flag,bridge,expected in (("0",journal,False),("1",None,False),("1",journal,True)):
            with self.subTest(flag=flag,bridge=bool(bridge)):
                status=r.dispatch(action,{"action":action},OWNER,{**ENV,r.JOURNAL_FLAG:flag},
                                  transport,journal=bridge)
                self.assertIs(status["checkpoint_configured"],expected)

    def test_start_poll_and_tamper(self):
        q="public topic";calls=[]
        def t(repo,token,path,*args,**kw):
            calls.append(path)
            if path=="":return {"private":True,"visibility":"private","full_name":repo}
            if path.startswith("/git/ref/"):return {"object":{"type":"commit","sha":"b"*40}}
            if path.endswith("office-research.yml"):return {"path":".github/workflows/office-research.yml","state":"active","id":9}
            if path.endswith("runs?per_page=10"):return {"workflow_runs":[]}
            if path.endswith("dispatches"):return {"workflow_run_id":42}
            if path=="/actions/runs/42":return {"id":42,"head_sha":"b"*40,"workflow_id":9,"event":"workflow_dispatch","run_attempt":1,"status":"completed","conclusion":"success"}
            if path.endswith("artifacts?per_page=10"):return {"artifacts":[{"name":"office-result","expired":False,"id":8,"size_in_bytes":500}]}
            if path.endswith("/zip"):return "https://example.invalid/"
            self.fail(path)
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:z.writestr("result.json",json.dumps({"schema":"office.private-runner-discovery.v1","query_sha256":hashlib.sha256(q.encode()).hexdigest(),"results":[{"title":"Test","url":"https://example.org/"}]}))
        common={"expected_owner":OWNER,"consent":True}
        start=r.dispatch("search_runner_start",{"action":"search_runner_start",**common,"query":q,"destination":"owner/private"},OWNER,ENV,t,clock=lambda:1,claim=lambda:True)
        self.assertEqual((start["run_id"], start["expires_at"]),(42,1801))
        d={"action":"search_runner_result",**common,"ticket":start["ticket"]}
        res=r.dispatch("search_runner_result",d,OWNER,ENV,t,lambda _:b.getvalue(),clock=lambda:2)
        self.assertEqual(res["results"][0]["verification"],"discovery_only_not_evidence")
        with self.assertRaises(r.RunnerProblem):r.dispatch("search_runner_result",{**d,"ticket":start["ticket"]+"x"},OWNER,ENV,t,clock=lambda:2)
        self.assertEqual(sum(x.endswith("dispatches") for x in calls),1)

    def test_busy_claim_and_unknown_post_do_not_resubmit(self):
        d={"action":"search_runner_start","expected_owner":OWNER,"consent":True,
           "query":"public topic","destination":"owner/private"}
        held=False
        sent=[]
        def claim():
            nonlocal held
            acquired=not held
            held=True
            return acquired
        def transport(repo,token,path,*args):
            if path.endswith("/dispatches"):
                self.assertTrue(held)
                sent.append(path)
                raise r.RunnerProblem(503,"Unknown dispatch")
            return start_preflight(repo,path)
        for guard,expected in [(None,503),(claim,503),(claim,409)]:
            with self.assertRaises(r.RunnerProblem) as err:
                r.dispatch(d["action"],d,OWNER,ENV,transport,claim=guard)
            self.assertEqual(err.exception.status,expected)
        self.assertEqual(len(sent),1)

    def test_gateway_claim_receipt_is_owner_bound_and_fail_closed(self):
        d={"action":"search_runner_start","expected_owner":OWNER,"consent":True,
           "query":"public topic","destination":"owner/private"}
        real_dispatch=r.dispatch
        for receipt,expected in (({"claimed":False},409),({"claimed":1},502),
                                 ({"claimed":True,"extra":"field"},502),(None,502)):
            def bridge(action,**kw):
                self.assertEqual(action,"research_runner_claim")
                self.assertEqual(kw,{"token_hash":"session-hash","expected_owner":OWNER})
                return receipt
            def adapter(action,data,owner,env,claim,journal):
                return real_dispatch(action,data,owner,env,
                                  lambda repo,token,path:start_preflight(repo,path),claim=claim)
            with patch("private_runner.dispatch",side_effect=adapter):
                with self.assertRaises(Problem) as err:
                    dispatch(d,"session-hash",bridge,lambda *_:OWNER,ENV)
                self.assertEqual(err.exception.status,expected)

    def test_durable_start_and_cross_session_recovery(self):
        env={**ENV,r.JOURNAL_FLAG:"1"}
        query="public topic"
        query_hash=r.text_sha256(query)
        common={"expected_owner":OWNER,"consent":True}
        request={"action":"search_runner_start",**common,"query":query,"destination":"owner/private"}
        recover={"action":"search_runner_recover",**common}
        operations=[]
        state={}
        def transport(repo,token,path,*args):
            if path.endswith("dispatches"):
                self.assertEqual(operations[-1],"research_runner_checkpoint_claim")
                self.assertEqual(args,("POST",{"ref":r.TAG,"inputs":{"query":query}}))
                operations.append("upstream POST")
                return {"workflow_run_id":42}
            return start_preflight(repo,path)
        def bridge(action,**data):
            operations.append(action)
            self.assertEqual(data.pop("expected_owner"),OWNER)
            session=data.pop("token_hash")
            self.assertNotIn("query",data)
            if action=="research_runner_checkpoint_recover":
                self.assertEqual(session,"second-session")
                self.assertEqual(data,{"destination_sha256":r.text_sha256("owner/private"),"workflow_sha":"b"*40})
                return {"checkpoint":state["checkpoint"]}
            self.assertEqual(session,"first-session")
            if action=="research_runner_checkpoint_claim":
                self.assertEqual(data.pop("attempt_id"),"1"*64)
                self.assertEqual(data,{"destination_sha256":r.text_sha256("owner/private"),
                                       "workflow_sha":"b"*40,"query_sha256":query_hash})
                return {"claimed":True}
            self.assertEqual(action,"research_runner_checkpoint_finish")
            self.assertEqual(data,{"attempt_id":"1"*64,"upstream_run_id":42})
            state["checkpoint"]={"dispatch_state":"run_known","upstream_run_id":42,
                                  "expires_at":1750,"query_sha256":query_hash}
            return {"recorded":True,"expires_at":1750}
        real=r.dispatch
        def adapter(action,data,owner,env,claim,journal):
            upstream=transport if action=="search_runner_start" else lambda *a:self.fail("Recovery called GitHub")
            return real(action,data,owner,env,upstream,clock=lambda:100,claim=claim,journal=journal)
        with patch("private_runner.dispatch",side_effect=adapter),patch("private_runner.secrets.token_hex",return_value="1"*64):
            started=dispatch(request,"first-session",bridge,lambda *_:OWNER,env)
            self.assertEqual(started["status"],"queued")
            restored=dispatch(recover,"second-session",bridge,lambda *_:OWNER,env)
            self.assertEqual(restored,{**started,"status":"run_known"})
            self.assertEqual(restored["expires_at"],1750)
            self.assertEqual(r.unseal(restored["ticket"],bytes.fromhex("a"*64),OWNER,
                                      "owner/private","b"*40,100)["query_sha256"],query_hash)
            self.assertEqual(operations,["research_runner_checkpoint_claim","upstream POST",
                                        "research_runner_checkpoint_finish","research_runner_checkpoint_recover"])
            with self.assertRaises(Problem) as err:
                dispatch({**recover,"expected_owner":"foreign"},"second-session",bridge,lambda *_:OWNER,env)
            self.assertEqual(err.exception.status,409)
            self.assertEqual(len(operations),4)

    def test_durable_failures_never_fall_back_or_resend(self):
        env={**ENV,r.JOURNAL_FLAG:"1"}
        d={"action":"search_runner_start","expected_owner":OWNER,"consent":True,
           "query":"public topic","destination":"owner/private"}
        for claim_reply,post,finish,expected,post_calls in (
            ({"claimed":False},42,None,409,0),({"claimed":1},42,None,502,0),
            ({"claimed":True},None,None,503,1),({"claimed":True},42,{"recorded":False},503,1),
            ({"claimed":True},42,r.RunnerProblem(502,"unexpected"),503,1),
            ({"claimed":True},42,{"recorded":True,"expires_at":99},503,1),
        ):
            calls=[]
            def t(repo,token,path,*args):
                if not path.endswith("dispatches"):return start_preflight(repo,path)
                calls.append("post")
                if post is None:raise r.RunnerProblem(503,"Unknown dispatch")
                return {"workflow_run_id":post}
            def journal(verb,**fields):
                calls.append(verb)
                if verb=="claim":return claim_reply
                if isinstance(finish,Exception):raise finish
                return finish
            with self.subTest(expected=expected,finish=finish),self.assertRaises(r.RunnerProblem) as err:
                r.dispatch(d["action"],d,OWNER,env,t,clock=lambda:100,
                           claim=lambda:self.fail("legacy fallback"),journal=journal)
            self.assertEqual(err.exception.status,expected)
            self.assertEqual(calls.count("post"),post_calls)
            self.assertEqual(calls.count("finish"),int(post_calls>0 and post is not None))

    def test_recover_never_labels_unknown_or_expired_as_a_live_run(self):
        d={"action":"search_runner_recover","expected_owner":OWNER,"consent":True}
        env={**ENV,r.JOURNAL_FLAG:"1"}
        unknown={"dispatch_state":"unknown","upstream_run_id":None,"expires_at":101,"query_sha256":None}
        for row,expected in ((None,{"status":"no_active_checkpoint"}),(unknown,{"status":"unknown","expires_at":101})):
            actual=r.dispatch(d["action"],d,OWNER,env,lambda *a:self.fail("external"),
                              clock=lambda:100,journal=lambda *a,**kw:{"checkpoint":row})
            self.assertEqual(actual,expected)
        for row in ({**unknown,"upstream_run_id":42},{**unknown,"expires_at":100},{**unknown,"query_sha256":"f"*64}):
            with self.assertRaises(r.RunnerProblem) as err:
                r.dispatch(d["action"],d,OWNER,env,lambda *a:self.fail("external"),
                           clock=lambda:100,journal=lambda *a,**kw:{"checkpoint":row})
            self.assertEqual(err.exception.status,502)

    def test_job_status_preserves_uncertainty_and_terminal_states(self):
        d={"action":"search_runner_result","expected_owner":OWNER,"consent":True,
           "ticket":r.seal({"owner":OWNER,"repo":"owner/private","sha":"b"*40,"run":42,
                           "query_sha256":"c"*64,"expires":10},bytes.fromhex("a"*64))}
        for state, conclusion, expected in (
            ("queued", None, "queued"), ("pending", None, "preparing"),
            ("in_progress", None, "running"), ({"unexpected": True}, None, "unknown"),
            ("completed", "cancelled", "cancelled"), ("completed", "timed_out", "expired"),
            ("completed", "failure", "failed"), ("completed", None, "unknown"),
        ):
            with self.subTest(expected=expected):
                def transport(repo, _token, path):
                    if not path:return {"private":True,"visibility":"private","full_name":repo}
                    if path.startswith("/git/ref/"):return {"object":{"type":"commit","sha":"b"*40}}
                    if path.endswith("office-research.yml"):return {"path":".github/workflows/office-research.yml","state":"active","id":9}
                    if path=="/actions/runs/42":return {"id":42,"head_sha":"b"*40,"workflow_id":9,"event":"workflow_dispatch","run_attempt":1,"status":state,"conclusion":conclusion}
                    self.fail("Unexpected upstream call")
                self.assertEqual(r.dispatch("search_runner_result",d,OWNER,ENV,transport,clock=lambda:9),
                                 {"status":expected,"run_id":42})

    def test_expired_approval_is_not_a_terminal_job_state(self):
        bound={"owner":OWNER,"repo":"owner/private","sha":"b"*40,"run":42,
               "query_sha256":"c"*64,"expires":10}
        key=bytes.fromhex("a"*64)
        for action in ("search_runner_result","search_runner_cancel"):
            for changes,code in (({},410),({"owner":"other"},403),({"sha":"d"*40},403),({"repo":"owner/other"},403)):
                with self.subTest(action=action,changes=changes),self.assertRaises(r.RunnerProblem) as err:
                    ticket=r.seal({**bound,**changes},key)
                    d={"action":action,"expected_owner":OWNER,"consent":True,"ticket":ticket}
                    r.dispatch(action,d,OWNER,ENV,lambda *a:self.fail("Invalid or expired approval must not call GitHub"),clock=lambda:10)
                self.assertEqual(err.exception.status,code)
                if code==410:self.assertIn("chưa xác định trạng thái job",str(err.exception))

    def test_noninteger_runner_identity_cannot_authorize_status_or_cancel(self):
        key=bytes.fromhex("a"*64)
        ticket=r.seal({"owner":OWNER,"repo":"owner/private","sha":"b"*40,"run":42,
                       "query_sha256":"c"*64,"expires":10},key)
        for action in ("search_runner_result","search_runner_cancel"):
            data={"action":action,"expected_owner":OWNER,"consent":True,"ticket":ticket}
            for change in ({"id":42.0},{"workflow_id":9.0},{"run_attempt":True}):
                def transport(repo,token,path,*args,**kwargs):
                    self.assertFalse(args or kwargs)
                    if path=="/actions/runs/42":
                        return {"id":42,"head_sha":"b"*40,"workflow_id":9,"run_attempt":1,
                                "event":"workflow_dispatch","status":"in_progress",**change}
                    return start_preflight(repo,path)
                with self.subTest(action=action,change=change),self.assertRaises(r.RunnerProblem) as err:
                    r.dispatch(action,data,OWNER,ENV,transport,clock=lambda:9)
                self.assertEqual(err.exception.status,409)

    def test_runner_artifact_must_be_for_this_run_and_match_reported_digest(self):
        query_hash="c"*64
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as archive:
            archive.writestr("result.json",json.dumps({
                "schema":"office.private-runner-discovery.v1","query_sha256":query_hash,
                "results":[{"title":"Verified fixture","url":"https://example.org/"}]}))
        payload=buf.getvalue()
        artifact={"id":8,"name":"office-result","expired":False,"size_in_bytes":len(payload),
                  "digest":"sha256:"+hashlib.sha256(payload).hexdigest(),
                  "workflow_run":{"id":42,"head_sha":"b"*40}}
        d={"action":"search_runner_result","expected_owner":OWNER,"consent":True,
           "ticket":r.seal({"owner":OWNER,"repo":"owner/private","sha":"b"*40,"run":42,
                           "query_sha256":query_hash,"expires":10},bytes.fromhex("a"*64))}
        for rows, body, expected, calls in (
            ([artifact],payload,"completed",1),
            ([artifact],payload+b"extra",502,1),
            ([{**artifact,"expired":True}],payload,"expired",0),
            ([{**artifact,"workflow_run":{"id":43,"head_sha":"b"*40}}],payload,409,0),
            ([{**artifact,"workflow_run":{"id":42.0,"head_sha":"b"*40}}],payload,409,0),
            ([{**artifact,"id":r.MAX_RUN_ID+1}],payload,502,0),
            ([{**artifact,"digest":"md5:invalid"}],payload,502,0),
            ([artifact,{**artifact,"expired":True}],payload,502,0),
            ([None,artifact],payload,502,0),
        ):
            downloads=[]
            def transport(repo,token,path,**kwargs):
                if path=="/actions/runs/42":
                    return {"id":42,"head_sha":"b"*40,"workflow_id":9,"run_attempt":1,
                            "event":"workflow_dispatch","status":"completed","conclusion":"success"}
                if path.endswith("artifacts?per_page=10"):return {"artifacts":rows}
                if path.endswith("/zip"):return "fixture"
                return start_preflight(repo,path)
            def download(location):
                downloads.append(location)
                return body
            with self.subTest(expected=expected,calls=calls):
                if isinstance(expected,int):
                    with self.assertRaises(r.RunnerProblem) as err:
                        r.dispatch(d["action"],d,OWNER,ENV,transport,download,clock=lambda:9)
                    self.assertEqual(err.exception.status,expected)
                else:
                    result=r.dispatch(d["action"],d,OWNER,ENV,transport,download,clock=lambda:9)
                    self.assertEqual(result["status"],expected)
                self.assertEqual(len(downloads),calls)

    def test_bad_candidate_or_queue_contract_fails_closed(self):
        for value in (None,False,12,[],{},"http://example.org"):
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w") as archive:
                archive.writestr("result.json",json.dumps({
                    "schema":"office.private-runner-discovery.v1","query_sha256":"c"*64,
                    "results":[{"title":"Invalid","url":value}]}))
            with self.assertRaises(r.RunnerProblem):r.decode_result(buf.getvalue(),"c"*64)
        d={"action":"search_runner_start","expected_owner":OWNER,"consent":True,
           "query":"public topic","destination":"owner/private"}
        def transport(repo,token,path):
            if path.endswith("runs?per_page=10"):return {"workflow_runs":[None]}
            return start_preflight(repo,path)
        with self.assertRaises(r.RunnerProblem) as err:
            r.dispatch(d["action"],d,OWNER,ENV,transport,claim=lambda:self.fail("No claim for malformed queue"))
        self.assertEqual(err.exception.status,502)

    def test_cancellation_is_owner_ticket_bound_and_never_forced_or_retried(self):
        d={"action":"search_runner_cancel","expected_owner":OWNER,"consent":True,
           "ticket":r.seal({"owner":OWNER,"repo":"owner/private","sha":"b"*40,"run":42,
                           "query_sha256":"c"*64,"expires":10},bytes.fromhex("a"*64))}
        for state,conclusion,expected,writes in (
            ("in_progress",None,"cancel_requested",1),
            ("pending",None,"cancel_unknown",1),
            ("completed","success","already_finished",0),
            ("completed","cancelled","cancelled",0),
            ("unknown",None,"unknown",0),
        ):
            posts=[]
            def transport(repo,token,path,*args):
                if path=="/actions/runs/42":
                    return {"id":42,"head_sha":"b"*40,"workflow_id":9,"event":"workflow_dispatch",
                            "run_attempt":1,"status":state,"conclusion":conclusion}
                if path.endswith("/cancel"):
                    posts.append((path,args))
                    if expected=="cancel_unknown":raise r.RunnerProblem(503,"timeout")
                    return {"accepted":True}
                return start_preflight(repo,path)
            with self.subTest(expected=expected):
                self.assertEqual(r.dispatch(d["action"],d,OWNER,ENV,transport,clock=lambda:9),
                                 {"status":expected,"run_id":42})
                self.assertEqual(posts,[("/actions/runs/42/cancel",("POST",))]*writes)
        for invalid,clock in (
            ({**d,"consent":False},9),({**d,"run_id":15},9),({**d,"ticket":d["ticket"]+"x"},9),(d,10),
        ):
            with self.assertRaises(r.RunnerProblem):
                r.dispatch(d["action"],invalid,OWNER,ENV,lambda *a:self.fail("Unexpected network"),clock=lambda:clock)

    def test_github_202_is_accepted_only_for_normal_cancel_post(self):
        from unittest.mock import MagicMock
        response=MagicMock(status=202)
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value=response
        with patch("private_runner.build_opener",return_value=opener):
            self.assertEqual(r.api("owner/private","token","/actions/runs/42/cancel","POST"),{"accepted":True})
            response.read.assert_not_called()
            for invalid in ("/actions/runs/42/force-cancel","/actions/workflows/office-research.yml/dispatches"):
                with self.assertRaises(r.RunnerProblem):
                    r.api("owner/private","token",invalid,"POST")

    def test_durable_cancel_consumes_permit_once_and_never_falls_back(self):
        env={**ENV,r.JOURNAL_FLAG:"1"}
        qhash="c"*64
        ticket=r.tracking_ticket(OWNER,"owner/private","b"*40,42,qhash,1750,bytes.fromhex("a"*64))
        data={"action":"search_runner_cancel","expected_owner":OWNER,"consent":True,"ticket":ticket}
        calls=[]
        def transport(repo,token,path,*args,**kw):
            if path=="/actions/runs/42":
                return {"id":42,"head_sha":"b"*40,"workflow_id":9,"event":"workflow_dispatch","run_attempt":1,"status":"in_progress"}
            if path=="/actions/runs/42/cancel":
                calls.append("post")
                return {"accepted":True}
            return start_preflight(repo,path)
        # Derive workflow id from the existing helper, not a fabricated run.
        original=transport
        def transport(repo,token,path,*args,**kw):
            if path=="/actions/runs/42":
                info=start_preflight(repo,"/actions/workflows/"+r.WORKFLOW)
                return {"id":42,"head_sha":"b"*40,"workflow_id":info["id"],"event":"workflow_dispatch","run_attempt":1,"status":"in_progress"}
            return original(repo,token,path,*args,**kw)
        def journal(operation,**fields):
            self.assertEqual(operation,"cancel_claim")
            self.assertEqual(fields,{"destination_sha256":r.text_sha256("owner/private"),"workflow_sha":"b"*40,"query_sha256":qhash,"upstream_run_id":42})
            calls.append("permit")
            return {"claimed":calls.count("permit")==1}
        first=r.dispatch(data["action"],data,OWNER,env,transport,clock=lambda:100,journal=journal)
        second=r.dispatch(data["action"],data,OWNER,env,transport,clock=lambda:100,journal=journal)
        self.assertEqual(first["status"],"cancel_requested")
        self.assertEqual(second["status"],"cancel_unknown")
        self.assertEqual(calls,["permit","post","permit"])
        with self.assertRaises(r.RunnerProblem):
            r.dispatch(data["action"],data,OWNER,env,transport,clock=lambda:100)
        self.assertEqual(calls,["permit","post","permit"])

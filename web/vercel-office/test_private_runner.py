import hashlib
import io
import json
import unittest
import zipfile
import private_runner as r
from search_gateway import dispatch_runner,Problem
ENV={"OFFICE_RUNNER_ENABLED":"1","OFFICE_RUNNER_OWNED_COMPUTE_CONFIRMED":"1","OFFICE_RUNNER_PRIVATE_REPO":"owner/private","OFFICE_RUNNER_GITHUB_TOKEN":"x"*40,"OFFICE_RUNNER_TICKET_KEY":"a"*64,"OFFICE_RUNNER_REF_SHA":"b"*40,"OFFICE_SEARCH_OWNERS":"11111111-1111-1111-1111-111111111111"}
OWNER=ENV["OFFICE_SEARCH_OWNERS"]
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
        start=r.dispatch("search_runner_start",{"action":"search_runner_start",**common,"query":q,"destination":"owner/private"},OWNER,ENV,t,clock=lambda:1)
        self.assertEqual((start["run_id"], start["expires_at"]),(42,1801))
        d={"action":"search_runner_result",**common,"ticket":start["ticket"]}
        res=r.dispatch("search_runner_result",d,OWNER,ENV,t,lambda _:b.getvalue(),clock=lambda:2)
        self.assertEqual(res["results"][0]["verification"],"discovery_only_not_evidence")
        with self.assertRaises(r.RunnerProblem):r.dispatch("search_runner_result",{**d,"ticket":start["ticket"]+"x"},OWNER,ENV,t,clock=lambda:2)
        self.assertEqual(sum(x.endswith("dispatches") for x in calls),1)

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
        with self.assertRaises(r.RunnerProblem):
            r.dispatch("search_runner_result",d,OWNER,ENV,lambda *a:self.fail("Expired approval must not call GitHub"),clock=lambda:10)

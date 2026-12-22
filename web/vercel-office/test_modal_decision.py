import unittest,json,io
from urllib.error import HTTPError
from unittest.mock import patch
from account_ai import dispatch_account,Problem
import decision_engine as engine
import modal_decision as modal
from atlas_cloud import OWNER_EMAIL
OWNER="11111111-1111-1111-1111-111111111111"
REQ="22222222-2222-2222-2222-222222222222"
NOW=1796800000
ENV={"VERCEL_ENV":"production","OFFICE_MODAL_ENABLED":"1","OFFICE_MODAL_COST_APPROVED":"1","OFFICE_INTELLIGENCE_OWNER_ID":OWNER,"OFFICE_MODAL_ENDPOINT":modal.ENDPOINT,"OFFICE_MODAL_KEY":"wk-fixture123","OFFICE_MODAL_SECRET":"ws-fixture123","OFFICE_MODAL_APPROVED_UNTIL":str(NOW+3600)}
class Response(io.BytesIO):
 def __enter__(self):return self
 def __exit__(self,*args):self.close()
class ModalDecision(unittest.TestCase):
 def setUp(self):
  self.calls=[];self.reserved=False;self.email=OWNER_EMAIL
  # Exercise the preserved legacy adapter with only simulated transport.
  hold=patch.object(engine,"MODAL_MAINTENANCE",False);hold.start();self.addCleanup(hold.stop)
 def bridge(self,action,**kw):
  self.calls.append(action)
  if action=="status":return {"user":{"id":OWNER,"email":self.email}}
  if action=="ai_quota_reserve":
   granted=not self.reserved;self.reserved=True;return {"granted":granted}
  if action=="ai_quota_finish":return {"status":kw["status"]}
  raise AssertionError(action)
 def decision(self,env=ENV,**kw):
  return dispatch_account({"action":"ai_account_decision","expected_owner":OWNER,"goal":"Viết bài báo khoa học","engine":"modal","request_id":REQ,"modal_consent":True,**kw},"fixture",self.bridge,env,lambda:NOW)
 def test_inactive_preview_wrong_owner_no_consent_free(self):
  with patch.object(modal,"transport") as api:
   for e in ({},{**ENV,"VERCEL_ENV":"preview"},{**ENV,"OFFICE_MODAL_COST_APPROVED":"0"},{**ENV,"OFFICE_MODAL_APPROVED_UNTIL":str(NOW)},{**ENV,"OFFICE_MODAL_ENDPOINT":"https://bad.invalid"},{**ENV,"OFFICE_INTELLIGENCE_OWNER_ID":REQ}):
    with self.assertRaises(Problem):self.decision(e)
   with self.assertRaises(Problem):self.decision(modal_consent=False)
   with self.assertRaises(Problem):self.decision(free=True)
   self.email="other@example.com"
   with self.assertRaises(Problem):self.decision()
   api.assert_not_called();self.assertNotIn("ai_quota_reserve",self.calls)
 def test_single_reservation_no_replay_or_fallback(self):
  with patch.object(modal,"transport",return_value=engine.recommendation("science","modal",.9)) as api:
   self.assertEqual(self.decision()["status"],"ready");self.assertEqual(self.decision()["status"],"review");api.assert_called_once()
 def test_timeout_no_retry(self):
  with patch.object(modal,"transport",side_effect=TimeoutError("private")) as api:
   result=self.decision();self.assertEqual(result["status"],"review");self.assertNotIn("private",str(result));api.assert_called_once()
 def test_transport_exact_contract_and_rounded_probabilities(self):
  probs={k:.01 for k in engine.PRESETS};probs["science"]=.96
  answer={"model":modal.MODEL,"answers":{"workflow":{"type":"choice","choice":"science","confidence":.95,"probabilities":probs}},"usage":{"input_tokens":200,"output_tokens":50,"reasoning_tokens":64,"secret":"private"},"reasoning":"private"}
  with patch.object(modal,"build_opener") as op:
   op.return_value.open.return_value=Response(json.dumps(answer).encode())
   result=self.decision();self.assertEqual(result["status"],"ready");self.assertEqual(result["usage"]["input_tokens"],200);self.assertNotIn("private",str(result))
   req=op.return_value.open.call_args.args[0];self.assertEqual(req.full_url,modal.ENDPOINT);self.assertEqual(req.get_header("Modal-key"),ENV["OFFICE_MODAL_KEY"]);self.assertEqual(req.get_header("Modal-secret"),ENV["OFFICE_MODAL_SECRET"]);self.assertEqual(op.return_value.open.call_args.kwargs["timeout"],modal.POST_WAIT)
   body=json.loads(req.data);self.assertEqual(body["model"],modal.MODEL);self.assertEqual(body["options"]["max_think"],512);self.assertFalse(body["options"]["return_reasoning"]);self.assertEqual(set(body["questions"]),{"workflow"});op.return_value.open.assert_called_once()
 def test_invalid_response_and_low_confidence(self):
  probs={k:1 if k=="science" else 0 for k in engine.PRESETS};base={"model":modal.MODEL,"answers":{"workflow":{"type":"choice","choice":"science","confidence":.9,"probabilities":probs}}}
  for edit in ({"model":"wrong"},{"answers":{"workflow":{**base["answers"]["workflow"],"choice":"wrong"}}},{"answers":{"workflow":{**base["answers"]["workflow"],"probabilities":{"science":1}}}}):
   with patch.object(modal,"build_opener") as op:
    op.return_value.open.return_value=Response(json.dumps({**base,**edit}).encode())
    with self.assertRaises(ValueError):modal.transport("goal",(ENV["OFFICE_MODAL_KEY"],ENV["OFFICE_MODAL_SECRET"]),engine.PRESETS,engine.CRITERIA)
  with patch.object(modal,"build_opener") as op:
   op.return_value.open.return_value=Response(json.dumps({**base,"answers":{"workflow":{**base["answers"]["workflow"],"confidence":.4}}}).encode())
   self.assertEqual(modal.transport("goal",(ENV["OFFICE_MODAL_KEY"],ENV["OFFICE_MODAL_SECRET"]),engine.PRESETS,engine.CRITERIA)["status"],"review")
 def test_status_read_only_local_never_calls_gpu(self):
  with patch.object(modal,"transport") as api:
   s=dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,ENV,lambda:NOW)
   self.assertTrue(s["modalEnabled"]);self.assertTrue(s["modalConfigured"]);self.assertEqual(s["modalStatus"],"ready")
   s=dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,{**ENV,"OFFICE_MODAL_APPROVED_UNTIL":""},lambda:NOW)
   self.assertFalse(s["modalEnabled"]);self.assertEqual(s["modalStatus"],"approval_expiry_required")
   s=dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,{**ENV,"OFFICE_MODAL_ENABLED":"0"},lambda:NOW)
   self.assertFalse(s["modalEnabled"]);self.assertTrue(s["modalConfigured"])
   self.assertEqual(self.decision(engine="local",goal="Viết lại câu này")["routing_hint"],"local")
   api.assert_not_called();self.assertNotIn("ai_quota_reserve",self.calls)

 def test_revoked_session_after_reserve_never_invokes_transport(self):
  original=self.bridge
  def bridge(action,**kw):
   result=original(action,**kw)
   if action=="ai_quota_reserve":self.email="revoked@example.test"
   return result
  self.bridge=bridge
  with patch.object(modal,"transport") as api:
   self.assertEqual(self.decision()["status"],"review")
   api.assert_not_called();self.assertIn("ai_quota_finish",self.calls)
 def test_unconfirmed_finalization_no_retry(self):
  original=self.bridge
  def bridge(action,**kw):
   if action=="ai_quota_finish":return {"status":"unknown"}
   return original(action,**kw)
  self.bridge=bridge
  with patch.object(modal,"transport",return_value=engine.recommendation("science","modal",.9)) as api:
   result=self.decision();self.assertEqual(result["status"],"review");self.assertNotIn("recorded",result);api.assert_called_once()


 def test_one_shot_commission_uses_fixed_reservation_and_maintenance_default(self):
  env={**ENV,"OFFICE_MODAL_COMMISSION_ID":REQ,"OFFICE_DECISION_SEMANTIC_ENABLED":"1"}
  def invoke(goal,**extra):
   return dispatch_account({"action":"ai_account_decision","expected_owner":OWNER,
    "goal":goal,"engine":"modal","request_id":"33333333-3333-3333-3333-333333333333",
    "modal_consent":True,"protocol":engine.PROTOCOL,**extra},"fixture",self.bridge,env,lambda:NOW)
  with patch.object(engine,"MODAL_MAINTENANCE",True),patch.object(modal,"transport",return_value=engine.recommendation("data","modal",.9)) as api:
   self.assertTrue(dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,env,lambda:NOW)["modalEnabled"])
   for goal,extra in (("Real project",{}),(modal.COMMISSION_GOAL,{"save_decision":True}),(modal.COMMISSION_GOAL,{"free":True}),(modal.COMMISSION_GOAL,{"modal_consent":False})):
    with self.assertRaises(Problem):invoke(goal,**extra)
   api.assert_not_called()
   self.assertEqual(invoke(modal.COMMISSION_GOAL)["request_id"],REQ)
   self.assertEqual(invoke(modal.COMMISSION_GOAL,request_id="44444444-4444-4444-4444-444444444444")["status"],"review")
   api.assert_called_once()
   self.assertEqual(api.call_args.args[0],modal.COMMISSION_GOAL)
   for bad in ({**env,"OFFICE_MODAL_COMMISSION_ID":""},{**env,"OFFICE_MODAL_APPROVED_UNTIL":str(NOW+7201)},{**env,"OFFICE_MODAL_APPROVED_UNTIL":str(NOW)}):
    self.assertFalse(dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,bad,lambda:NOW)["modalEnabled"])


 def test_one_modal_303_result_get_not_second_post(self):
  location=modal.ENDPOINT+"?fixture_request=opaque-123"
  redirect=HTTPError(modal.ENDPOINT,303,"See Other",{"Location":location},io.BytesIO())
  probs={k:1 if k=="science" else 0 for k in engine.PRESETS}
  answer={"model":modal.MODEL,"answers":{"workflow":{"type":"choice","choice":"science","confidence":.95,"probabilities":probs}}}
  with patch.object(modal,"build_opener") as op,patch.object(modal.time,"monotonic",side_effect=[100.,250.]):
   op.return_value.open.side_effect=[redirect,Response(json.dumps(answer).encode())]
   self.assertEqual(self.decision()["status"],"ready")
   first,second=op.return_value.open.call_args_list
   self.assertEqual(first.args[0].get_method(),"POST")
   self.assertEqual(first.kwargs["timeout"],160)
   get=second.args[0]; self.assertEqual(get.get_method(),"GET")
   self.assertEqual(get.full_url,location); self.assertIsNone(get.data)
   self.assertEqual(get.get_header("Modal-key"),ENV["OFFICE_MODAL_KEY"])
   self.assertEqual(second.kwargs["timeout"],120)

 def test_modal_redirect_rejects_untrusted_targets_and_repeats(self):
  locations=["https://evil.example/v1/systemone?result=a",modal.ENDPOINT+"/other?result=a",
             modal.ENDPOINT+"?result=a&again=b",modal.ENDPOINT,modal.ENDPOINT+"?result=",
             modal.ENDPOINT+"?result=a#fragment","http://"+modal.ENDPOINT.split("://")[1]+"?result=a"]
  for location in locations:
   with patch.object(modal,"build_opener") as op:
    op.return_value.open.side_effect=HTTPError(modal.ENDPOINT,303,"See Other",{"Location":location},io.BytesIO())
    with self.assertRaises(ValueError):modal.transport("fixture",(ENV["OFFICE_MODAL_KEY"],ENV["OFFICE_MODAL_SECRET"]),engine.PRESETS,engine.CRITERIA)
    op.return_value.open.assert_called_once()
  with patch.object(modal,"build_opener") as op:
   op.return_value.open.side_effect=[HTTPError(modal.ENDPOINT,303,"See Other",{"Location":modal.ENDPOINT+"?result=a"},io.BytesIO()),HTTPError(modal.ENDPOINT,303,"See Other",{"Location":modal.ENDPOINT+"?result=b"},io.BytesIO())]
   with self.assertRaises(HTTPError):modal.transport("fixture",(ENV["OFFICE_MODAL_KEY"],ENV["OFFICE_MODAL_SECRET"]),engine.PRESETS,engine.CRITERIA)
   self.assertEqual(op.return_value.open.call_count,2)


class AsyncModalReceipt(unittest.TestCase):
 def setUp(self):
  self.now=NOW;self.calls=[];self.reservation=None;self.status=None
  self.env={**ENV,"OFFICE_MODAL_COMMISSION_ID":REQ,"OFFICE_DECISION_SEMANTIC_ENABLED":"1"}
 def bridge(self,action,**kw):
  self.calls.append((action,kw))
  if action=="status":return {"user":{"id":OWNER,"email":OWNER_EMAIL}}
  if action=="ai_quota_reserve":
   if self.reservation:return {"granted":False}
   self.reservation=kw;self.status="reserved";return {"granted":True}
  if action=="ai_quota_get":return {"status":self.status}
  if action=="ai_quota_finish":
   self.assertEqual(self.status,"reserved")
   self.assertEqual({k:v for k,v in kw.items() if k!="status"},self.reservation)
   self.status=kw["status"];return {"status":self.status}
  raise AssertionError(action)
 def dispatch(self,action="ai_account_decision",**kw):
  return dispatch_account({"action":action,"engine":"modal","goal":modal.COMMISSION_GOAL,
   "expected_owner":OWNER,"request_id":"33333333-3333-3333-3333-333333333333",
   "protocol":engine.PROTOCOL,"modal_consent":True,"modal_async":True,**kw},
   "fixture",self.bridge,self.env,lambda:self.now)
 def result(self):
  from decision_questions import questions
  ans={}
  for name,q in questions().items():
   if q["type"]=="noul":ans[name]={"type":"noul","noul":1 if name=="role_leo" else 0}
   elif q["type"]=="score":ans[name]={"type":"score","score":1,"confidence":1,"probabilities":{str(k):int(k==1) for k in range(5)}}
   else:
    choice="data" if name=="intent" else "leo"
    ans[name]={"type":"choice","choice":choice,"confidence":1,"probabilities":{k:int(k==choice) for k in q["criteria"]}}
  return Response(json.dumps({"model":modal.MODEL,"answers":ans}).encode())
 def redirect(self,key="one"):
  return HTTPError(modal.ENDPOINT,303,"See Other",{"Location":modal.ENDPOINT+"?result="+key},io.BytesIO())
 def test_async_150_300_313_seconds_one_post_two_result_gets(self):
  from modal_async import pending
  with patch("modal_async.build_opener") as op:
   op.return_value.open.side_effect=[self.redirect(),self.redirect("two"),self.result()]
   r=self.dispatch();self.assertEqual(r["status"],"pending")
   ticket=r["_modal_ticket"];self.assertTrue(pending(ticket,self.env,OWNER,self.now))
   self.assertNotIn("result=one",ticket);self.assertNotIn(modal.COMMISSION_GOAL,ticket)
   self.assertEqual(self.status,"reserved")
   with self.assertRaises(Problem):self.dispatch(_modal_ticket=ticket)
   self.now+=150
   r=self.dispatch("ai_account_decision_poll",_modal_ticket=ticket)
   self.assertEqual(r["status"],"pending");self.assertNotEqual(r["_modal_ticket"],ticket)
   self.now+=163
   r=self.dispatch("ai_account_decision_poll",_modal_ticket=r["_modal_ticket"])
   self.assertIn(r["status"],("ready","review"))
   self.assertEqual(r["intelligence"]["audit"]["source"],"modal")
   self.assertEqual(r["providerCalls"],1)
   self.assertEqual(r["_modal_ticket"],"")
   methods=[c.args[0].get_method() for c in op.return_value.open.call_args_list]
   self.assertEqual(methods,["POST","GET","GET"])
   self.assertTrue(all(c.args[0].data is None for c in op.return_value.open.call_args_list[1:]))
   self.assertEqual(sum(a=="ai_quota_reserve" for a,_ in self.calls),1)
   self.assertEqual(sum(a=="ai_quota_finish" for a,_ in self.calls),1)
 def test_malformed_wrong_goal_expired_revoked_and_wrong_owner_no_get(self):
  import modal_async
  with patch("modal_async.build_opener") as op:
   op.return_value.open.side_effect=self.redirect()
   r=self.dispatch();ticket=r["_modal_ticket"]
   for bad in ("abc",ticket[:-5]+"AAAAA"):
    with self.assertRaises(Problem):self.dispatch("ai_account_decision_poll",_modal_ticket=bad)
   with self.assertRaises(Problem):self.dispatch("ai_account_decision_poll",goal="different",_modal_ticket=ticket)
   self.assertFalse(modal_async.pending(ticket,self.env,"44444444-4444-4444-4444-444444444444",self.now))
   self.env["OFFICE_MODAL_ENABLED"]="0"
   with self.assertRaises(Problem):self.dispatch("ai_account_decision_poll",_modal_ticket=ticket)
   self.env["OFFICE_MODAL_ENABLED"]="1";self.now+=901
   with self.assertRaises(Problem):self.dispatch("ai_account_decision_poll",_modal_ticket=ticket)
   op.return_value.open.assert_called_once()
 def test_replay_after_terminal_and_invalid_redirect_never_trigger_gpu(self):
  with patch("modal_async.build_opener") as op:
   op.return_value.open.side_effect=[self.redirect(),self.result()]
   ticket=self.dispatch()["_modal_ticket"]
   self.dispatch("ai_account_decision_poll",_modal_ticket=ticket)
   r=self.dispatch("ai_account_decision_poll",_modal_ticket=ticket)
   self.assertEqual(r["status"],"review")
   self.assertEqual(op.return_value.open.call_count,2)
  self.status=None;self.reservation=None
  with patch("modal_async.build_opener") as op:
   op.return_value.open.side_effect=HTTPError(modal.ENDPOINT,303,"See Other",{"Location":"https://outside.invalid/?result=private"},io.BytesIO())
   r=self.dispatch()
   self.assertEqual(r["status"],"review");op.return_value.open.assert_called_once()
 def test_poll_limit_is_bounded(self):
  with patch("modal_async.build_opener") as op:
   op.return_value.open.side_effect=[self.redirect(str(i)) for i in range(5)]
   r=self.dispatch()
   for _ in range(4):r=self.dispatch("ai_account_decision_poll",_modal_ticket=r["_modal_ticket"])
   self.assertEqual(r["status"],"review");self.assertEqual(r["_modal_ticket"],"")
   self.assertEqual([c.args[0].get_method() for c in op.return_value.open.call_args_list],["POST"]+["GET"]*4)

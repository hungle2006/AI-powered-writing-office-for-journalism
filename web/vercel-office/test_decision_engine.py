import unittest,json,io
from unittest.mock import patch
from account_ai import dispatch_account,Problem
import decision_engine as engine
OWNER="11111111-1111-1111-1111-111111111111"
NOW=1796650000
REQ="22222222-2222-2222-2222-222222222222"
ENV={"OFFICE_JEV_ENABLED":"1","OFFICE_JEV_PAID_APPROVED":"1","OFFICE_JEV_OWNER":OWNER,"OFFICE_JEV_KEY":"fixture-key","OFFICE_JEV_APPROVED_UNTIL":str(NOW+3600)}
class Decision(unittest.TestCase):
 def setUp(self):self.calls=[];self.reserved=False
 def bridge(self,action,**kw):
  self.calls.append(action)
  if action=="status":return {"user":{"id":OWNER}}
  if action=="ai_quota_reserve":
   granted=not self.reserved;self.reserved=True;return {"granted":granted}
  if action=="ai_quota_finish":return {"status":kw["status"]}
  raise AssertionError(action)
 def run_decision(self,env=None,**kw):
  return dispatch_account({"action":"ai_account_decision","expected_owner":OWNER,"goal":"Viết bài báo khoa học","engine":"jev","request_id":REQ,"paid_consent":True,**kw},"fixture",self.bridge,env or {},lambda:NOW)
 def test_local_and_disabled(self):
  with patch.object(engine,"jev_choice") as api:
   r=self.run_decision(engine="local");self.assertEqual(r["preset"],"science");self.assertEqual(r["source"],"local")
   with self.assertRaises(Problem):self.run_decision()
   with self.assertRaises(Problem):self.run_decision(ENV,paid_consent=False)
   with self.assertRaises(Problem):self.run_decision({**ENV,"OFFICE_JEV_OWNER":"other"})
   with self.assertRaises(Problem):self.run_decision({**ENV,"OFFICE_JEV_APPROVED_UNTIL":str(NOW)})
   api.assert_not_called();self.assertNotIn("ai_quota_reserve",self.calls)
 def test_paid_opt_in_once_and_no_replay(self):
  with patch.object(engine,"jev_choice",return_value=engine.recommendation("science","jev",0.9)) as api:
   r=self.run_decision(ENV);self.assertTrue(r["recorded"]);self.assertEqual(r["status"],"ready")
   self.assertEqual(self.run_decision(ENV)["status"],"review");api.assert_called_once()
 def test_ambiguous_error_never_retried(self):
  with patch.object(engine,"jev_choice",side_effect=TimeoutError("secret")) as api:
   r=self.run_decision(ENV);self.assertEqual(r["status"],"review");self.assertNotIn("secret",str(r));api.assert_called_once()
 def test_http_contract_and_invalid_choice(self):
  class Response(io.BytesIO):
   def __enter__(self):return self
   def __exit__(self,*args):self.close()
  probs={k:1 if k=="science" else 0 for k in engine.PRESETS}
  for choice,confidence,valid in (("science",0.9,True),("science",0.4,True),("unknown",0.9,False)):
   with self.subTest(choice=choice,confidence=confidence),patch.object(engine,"build_opener") as op:
    op.return_value.open.return_value=Response(json.dumps({"answers":{"workflow":{"type":"choice","choice":choice,"confidence":confidence,"probabilities":probs}}}).encode())
    if valid:self.assertEqual(engine.jev_choice("fixture","fixture-key")["status"],"ready" if confidence>=0.75 else "review")
    else:
     with self.assertRaises(ValueError):engine.jev_choice("fixture","fixture-key")
    req=op.return_value.open.call_args.args[0];body=json.loads(req.data);self.assertEqual(req.full_url,engine.ENDPOINT);self.assertEqual(req.get_header("Authorization"),"Bearer fixture-key");self.assertEqual(body["model"],"jev-latest");self.assertEqual(set(body["questions"]["workflow"]["criteria"]),set(engine.PRESETS))

 def test_recheck_after_reservation_and_ledger_failure(self):
  original=self.bridge
  env=dict(ENV)
  def revoke(action,**kw):
   result=original(action,**kw)
   if action=="ai_quota_reserve":env["OFFICE_JEV_ENABLED"]="0"
   return result
  self.bridge=revoke
  with patch.object(engine,"jev_choice") as api:
   self.assertEqual(self.run_decision(env)["status"],"review");api.assert_not_called()
  self.bridge=original;self.reserved=False
  def fail_finish(action,**kw):
   if action=="ai_quota_finish":return {"status":"unknown"}
   return original(action,**kw)
  self.bridge=fail_finish
  with patch.object(engine,"jev_choice",return_value=engine.recommendation("science","jev",.9)) as api:
   result=self.run_decision(ENV);self.assertEqual(result["status"],"review");self.assertNotIn("recorded",result);api.assert_called_once()

 def test_vietnamese_editing_and_citation_cues(self):
  for goal in ("Đổi tiêu đề cho gọn","Rút gọn đoạn mở bài, không cần nghiên cứu thêm","Viết lại lời mở đầu cho gọn","Rewrite this paragraph without further research"):
   with self.subTest(goal=goal):
    r=dispatch_account({"action":"ai_account_decision","expected_owner":OWNER,"goal":goal,"engine":"local"},"fixture",self.bridge,ENV,lambda:NOW)
    self.assertEqual(r["preset"],"quick")
    self.assertEqual(r["roles"],["atlas","mia","emma"])
    self.assertEqual(r["routing_hint"],"local")
  for goal in ("Tóm tắt các bài đã có, giữ DOI","Đối chiếu 10.1234/example","Tìm tài liệu nghiên cứu","Rút gọn phần mở đầu rồi nghiên cứu các tài liệu mới"):
   with self.subTest(goal=goal):
    self.assertEqual(engine.local_choice(goal),"research")
  self.assertEqual(set(self.calls),{"status"})

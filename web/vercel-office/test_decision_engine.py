import unittest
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
  return dispatch_account({"action":"ai_account_decision","expected_owner":OWNER,"goal":"Viết bài báo khoa học","engine":"local","request_id":REQ,**kw},"fixture",self.bridge,env or {},lambda:NOW)
 def test_local_and_retired_jev(self):
  with patch.object(engine.modal_decision,"transport") as api, patch.object(engine.atlas_cloud,"decide") as clef:
   r=self.run_decision();self.assertEqual(r["preset"],"science");self.assertEqual(r["source"],"local")
   # Stale clients and old credentials cannot revive the removed paid route.
   for env in ({},ENV):
    with self.assertRaises(Problem) as caught:self.run_decision(env,engine="jev",paid_consent=True,save_decision=True)
    self.assertEqual(caught.exception.status,400)
   api.assert_not_called();clef.assert_not_called();self.assertNotIn("ai_quota_reserve",self.calls);self.assertNotIn("ai_decision_reserve",self.calls)
 def test_legacy_status_reports_disabled_and_modal_model(self):
  r=dispatch_account({"action":"ai_account_decision_status"},"fixture",self.bridge,ENV,lambda:NOW)
  self.assertFalse(r["jevEnabled"]);self.assertEqual(r["model"],engine.modal_decision.MODEL)
 def test_vietnamese_editing_and_citation_cues(self):
  for goal in ("Đổi tiêu đề cho gọn","Rút gọn đoạn mở bài, không cần nghiên cứu thêm","Viết lại lời mở đầu cho gọn","Rewrite this paragraph without further research"):
   with self.subTest(goal=goal):
    r=dispatch_account({"action":"ai_account_decision","expected_owner":OWNER,"goal":goal,"engine":"local"},"fixture",self.bridge,ENV,lambda:NOW)
    self.assertEqual(r["preset"],"quick")
    self.assertEqual(r["roles"],["emma"])
    self.assertEqual(r["routing_hint"],"local")
  for goal in ("Tóm tắt các bài đã có, giữ DOI","Đối chiếu 10.1234/example","Tìm tài liệu nghiên cứu","Rút gọn phần mở đầu rồi nghiên cứu các tài liệu mới"):
   with self.subTest(goal=goal):
    self.assertEqual(engine.local_choice(goal),"research")
  self.assertEqual(set(self.calls),{"status"})

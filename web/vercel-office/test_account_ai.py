import unittest,json
from account_ai import dispatch_account,Problem
from live_ai import Problem as Upstream
OWNER="11111111-1111-1111-1111-111111111111";NOW=1796300000
A={"provider":"Groq","model":"test-model","connection":"one"}
B={"provider":"OpenRouter Free","model":"test/model:free","connection":"two"}
ENV={"OFFICE_AI_ACCOUNT_ENABLED":"1","OFFICE_AI_ACCOUNT_OWNERS":OWNER,"OFFICE_AI_KEY_A":"a","OFFICE_AI_KEY_B":"b","OFFICE_AI_FREE_CONNECTIONS":json.dumps([{**A,"key_env":"OFFICE_AI_KEY_A","free_confirmed":True,"approved_until":NOW+1000},{**B,"key_env":"OFFICE_AI_KEY_B","free_confirmed":True,"approved_until":NOW+1000}])}
REQ={"action":"ai_account_run","request_id":"aaaaaaaa-1111-1111-1111-111111111111","payload":{"role":"atlas","mode":"test","free":True,"consent":True,"primary":A,"fallback":B,"auto":True}}
class Account(unittest.TestCase):
 def setUp(self):self.calls=[];self.granted=True;self.finish_error=False
 def bridge(self,action,**kw):
  self.calls.append(action)
  if action=="status":return {"user":{"id":OWNER}}
  if action=="ai_quota_reserve":return {"granted":self.granted,"status":"reserved"}
  if action=="ai_quota_finish":
   if self.finish_error:raise RuntimeError()
   return {"status":kw["status"]}
  raise AssertionError(action)
 def run_req(self,env=ENV,adapter=lambda *a:"OK",req=REQ):return dispatch_account(req,"session",self.bridge,env,lambda:NOW,adapter)
 def test_happy(self):
  self.assertEqual(self.run_req()["status"],"completed");self.assertEqual(self.calls,["status","ai_quota_reserve","ai_quota_finish"])
 def test_duplicate_no_provider(self):
  self.granted=False
  self.assertEqual(self.run_req(adapter=lambda *a:self.fail("unexpected call"))["status"],"paused")
 def test_disabled(self):
  with self.assertRaises(Problem):self.run_req(env={},adapter=lambda *a:self.fail("unexpected call"))
  self.assertEqual(self.calls,["status"])
 def test_owner(self):
  with self.assertRaises(Problem):self.run_req(env={**ENV,"OFFICE_AI_ACCOUNT_OWNERS":""})
 def test_expired(self):
  entries=json.loads(ENV["OFFICE_AI_FREE_CONNECTIONS"])
  for x in entries:x["approved_until"]=NOW
  with self.assertRaises(Problem):self.run_req(env={**ENV,"OFFICE_AI_FREE_CONNECTIONS":json.dumps(entries)})
 def test_429(self):
  def adapter(slot,*args):
   if slot[0]=="Groq":raise Upstream(429,"limit")
   return "OK"
  self.assertEqual(self.run_req(adapter=adapter)["slot"],"fallback")
 def test_ambiguous(self):
  calls=[]
  def adapter(slot,*args):
   calls.append(slot);raise Upstream(503,"unknown")
  self.assertEqual(self.run_req(adapter=adapter)["status"],"review");self.assertEqual(len(calls),1)
 def test_finish_uncertain(self):
  self.finish_error=True;self.assertEqual(self.run_req()["status"],"review")
 def test_no_consent(self):
  with self.assertRaises(Problem):self.run_req(req={**REQ,"payload":{**REQ["payload"],"consent":False}})
 def test_oversized_padded_task_rejected_before_quota_reservation(self):
  with self.assertRaises(Problem):self.run_req(req={**REQ,"payload":{**REQ["payload"],"mode":"task","task":"x"+" "*6000}})
  self.assertEqual(self.calls,["status"])
 def test_not_logged_in(self):
  with self.assertRaises(Problem):dispatch_account(REQ,"session",lambda *a,**k:{"user":None},ENV,lambda:NOW,lambda *a:self.fail("unexpected call"))

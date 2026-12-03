import unittest,json
from live_ai import execute,authorized,Problem,catalog
A={"provider":"Groq","model":"test-model","connection":"primary"}
B={"provider":"OpenRouter Free","model":"test/model:free","connection":"backup"}
ENV={"OFFICE_AI_ACCESS_TOKEN":"x"*40,"OFFICE_AI_KEY_A":"test-key-a","OFFICE_AI_KEY_B":"test-key-b","OFFICE_AI_FREE_CONNECTIONS":json.dumps([{**A,"key_env":"OFFICE_AI_KEY_A","free_confirmed":True},{**B,"key_env":"OFFICE_AI_KEY_B","free_confirmed":True}])}
D={"role":"atlas","mode":"test","free":True,"consent":True,"primary":A,"fallback":B,"auto":True}
class Test(unittest.TestCase):
 def test_auth(self):
  self.assertTrue(authorized("Bearer "+"x"*40,ENV));self.assertFalse(authorized("Bearer bad",ENV));self.assertFalse(authorized("Bearer ",{}))
 def test_primary(self):
  r=execute(D,ENV,lambda *args:"OK");self.assertEqual(r["slot"],"primary")
 def test_429(self):
  def fake(slot,*args):
   if slot[0]=="Groq":raise Problem(429,"limit")
   return "OK"
  self.assertEqual(execute(D,ENV,fake)["slot"],"fallback")
  self.assertEqual(execute({**D,"auto":False},ENV,fake)["status"],"paused")
 def test_no_free(self):
  self.assertEqual(execute(D,{},lambda *args:self.fail("unexpected network"))["status"],"paused")
  with self.assertRaises(Problem):execute({**D,"free":False},ENV)
 def test_consent(self):
  with self.assertRaises(Problem):execute({**D,"consent":False},ENV)
 def test_unauthorized_model(self):
  r=execute({**D,"primary":{**A,"model":"other"},"auto":False},ENV,lambda *args:self.fail("unexpected network"));self.assertEqual(r["status"],"paused")
 def test_no_retry_on_timeout(self):
  calls=[]
  def fake(slot,*args):
   calls.append(slot);raise Problem(504,"timeout")
  self.assertEqual(execute(D,ENV,fake)["status"],"failed");self.assertEqual(len(calls),1)
 def test_paid_openrouter_rejected(self):
  env={**ENV,"OFFICE_AI_FREE_CONNECTIONS":json.dumps([{**B,"model":"paid/model","key_env":"OFFICE_AI_KEY_B","free_confirmed":True}])}
  with self.assertRaises(Problem):catalog(env)
 def test_arbitrary_provider(self):
  with self.assertRaises(Problem):execute({**D,"primary":{**A,"provider":"https://evil.example"}},ENV)
 def test_task_bound(self):
  with self.assertRaises(Problem):execute({**D,"mode":"task","task":"x"*6001},ENV)
if __name__=="__main__":unittest.main()

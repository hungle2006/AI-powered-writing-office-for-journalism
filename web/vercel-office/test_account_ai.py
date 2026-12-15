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
  if action in ("ai_task_list","ai_task_get","ai_quota_get"):return {"status":"completed","tasks":[]}
  if action in ("ai_quota_reserve","ai_task_reserve"):return {"granted":self.granted,"status":"reserved"}
  if action in ("ai_quota_finish","ai_task_finish"):
   if self.finish_error:raise RuntimeError()
   return {"status":kw["status"]}
  raise AssertionError(action)
 def run_req(self,env=ENV,adapter=lambda *a:"OK",req=REQ):return dispatch_account(req,"session",self.bridge,env,lambda:NOW,adapter)
 def test_happy(self):
  result=self.run_req();self.assertEqual(result["status"],"completed");self.assertIs(result["recorded"],True);self.assertEqual(self.calls,["status","ai_quota_reserve","ai_quota_finish"])
 def test_confirmed_review_is_terminal_and_new_id_can_submit_same_payload(self):
  attempts=[]
  def adapter(*args):
   attempts.append(args[0]);raise Upstream(503,"provider temporarily unavailable")
  first=self.run_req(adapter=adapter)
  self.assertEqual(first["status"],"review");self.assertIs(first["recorded"],True)
  second=self.run_req(adapter=adapter,req={**REQ,"request_id":"bbbbbbbb-1111-1111-1111-111111111111"})
  self.assertEqual(second["status"],"review");self.assertIs(second["recorded"],True)
  self.assertEqual(len(attempts),2)
 def test_finish_mismatched_ack_stays_unconfirmed(self):
  def bridge(action,**kw):
   if action=="ai_quota_finish":return {"status":"reserved"}
   return self.bridge(action,**kw)
  result=dispatch_account(REQ,"session",bridge,ENV,lambda:NOW,lambda *a:"OK")
  self.assertEqual(result["status"],"review");self.assertIs(result["recorded"],False)
 def test_duplicate_no_provider(self):
  self.granted=False
  self.assertEqual(self.run_req(adapter=lambda *a:self.fail("unexpected call"))["status"],"paused")
 def test_saved_task_uses_atomic_task_reservation_and_finish(self):
  calls=[]
  def bridge(action,**kw):
   calls.append((action,kw));return self.bridge(action,**kw)
  payload={**REQ["payload"],"mode":"task","task":"fixture","save_history":True}
  result=dispatch_account({**REQ,"payload":payload},"session",bridge,ENV,lambda:NOW,lambda *args:"draft")
  self.assertEqual(result["status"],"completed")
  self.assertEqual([x[0] for x in calls],["status","ai_task_reserve","ai_task_finish"])
  self.assertEqual(calls[1][1]["prompt"],"fixture");self.assertEqual(calls[2][1]["draft"],"draft")
 def test_decision_uses_owner_session_and_never_calls_provider(self):
  calls=[]
  def bridge(action,**kw):
   calls.append((action,kw))
   if action=="ai_task_decide":return {"decision":kw["decision"]}
   return self.bridge(action,**kw)
  data={"action":"ai_account_decide","request_id":REQ["request_id"],"review_sha256":"a"*64,"decision":"approved","owner_id":"untrusted"}
  result=dispatch_account(data,"session",bridge,{},lambda:NOW,lambda *a:self.fail("provider"))
  self.assertEqual(result["decision"],"approved")
  self.assertEqual(calls[-1],("ai_task_decide",{"token_hash":"session","request_id":REQ["request_id"],"review_sha256":"a"*64,"decision":"approved"}))
  with self.assertRaises(Problem):dispatch_account({**data,"review_sha256":"bad"},"session",bridge,{},lambda:NOW,lambda *a:self.fail("provider"))
 def test_overview_read_only_with_session_and_no_provider(self):
  calls=[]
  def bridge(action,**kw):
   calls.append((action,kw))
   if action=="ai_task_overview":return {"schema":"office.command-summary.v1"}
   return self.bridge(action,**kw)
  result=dispatch_account({"action":"ai_account_overview","owner_id":"untrusted"},"session",bridge,{},lambda:NOW,lambda *a:self.fail("provider"))
  self.assertEqual(result["schema"],"office.command-summary.v1")
  self.assertEqual(calls[-1],("ai_task_overview",{"token_hash":"session"}))
 def test_history_available_without_provider_approval(self):
  result=dispatch_account({"action":"ai_account_history"},"session",self.bridge,{},lambda:NOW,lambda *a:self.fail("provider"))
  self.assertEqual(result["tasks"],[]);self.assertEqual(self.calls,["status","ai_task_list"])
 def test_no_inference_when_persistent_reservation_unavailable(self):
  def bridge(action,**kw):
   if action=="ai_task_reserve":raise RuntimeError("migration missing")
   return self.bridge(action,**kw)
  payload={**REQ["payload"],"mode":"task","task":"fixture","save_history":True}
  with self.assertRaises(RuntimeError):dispatch_account({**REQ,"payload":payload},"session",bridge,ENV,lambda:NOW,lambda *a:self.fail("provider"))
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
 def test_partial_is_review_and_saved_only_with_consent(self):
  calls=[]
  def bridge(action,**kw):
   calls.append((action,kw));return self.bridge(action,**kw)
  def adapter(*args):raise Upstream(502,"token limit",{"code":"token_limit","http_status":200},"partial visible text")
  payload={**REQ["payload"],"mode":"task","task":"fixture","save_history":True}
  r=dispatch_account({**REQ,"payload":payload},"session",bridge,ENV,lambda:NOW,adapter)
  self.assertEqual(r["status"],"review");self.assertEqual(r["partial_text"],"partial visible text")
  self.assertEqual(calls[-1][1]["status"],"review");self.assertEqual(calls[-1][1]["draft"],"partial visible text")
  self.assertEqual(len([x for x in calls if x[0]=="ai_task_reserve"]),1)
 def test_finish_uncertain(self):
  self.finish_error=True;result=self.run_req();self.assertEqual(result["status"],"review");self.assertIs(result["recorded"],False)
 def test_no_consent(self):
  with self.assertRaises(Problem):self.run_req(req={**REQ,"payload":{**REQ["payload"],"consent":False}})
 def test_oversized_padded_task_rejected_before_quota_reservation(self):
  with self.assertRaises(Problem):self.run_req(req={**REQ,"payload":{**REQ["payload"],"mode":"task","task":"x"+" "*6000}})
  self.assertEqual(self.calls,["status"])
 def test_not_logged_in(self):
  with self.assertRaises(Problem):dispatch_account(REQ,"session",lambda *a,**k:{"user":None},ENV,lambda:NOW,lambda *a:self.fail("unexpected call"))
 def test_approval_expiring_after_reservation_blocks_primary(self):
  moments=iter((NOW,NOW+1001))
  result=dispatch_account(REQ,"session",self.bridge,ENV,lambda:next(moments),lambda *args:self.fail("expired approval must not invoke a provider"))
  self.assertEqual(result["status"],"failed");self.assertEqual(result["attempts"],[{"slot":"primary","status":"failed","code":403}])
  self.assertEqual(self.calls,["status","ai_quota_reserve","ai_quota_finish"])
 def test_fallback_approval_rechecked_after_primary_rate_limit(self):
  moments=iter((NOW,NOW,NOW+1001));attempted=[]
  def adapter(slot,*args):attempted.append(slot);raise Upstream(429,"limit")
  result=dispatch_account(REQ,"session",self.bridge,ENV,lambda:next(moments),adapter)
  self.assertEqual(len(attempted),1);self.assertEqual(result["status"],"failed")
  self.assertEqual(result["attempts"][-1],{"slot":"fallback","status":"failed","code":403})
 def test_key_change_after_reservation_blocks_stale_credential(self):
  env=dict(ENV)
  def bridge(action,**kwargs):
   if action=="ai_quota_reserve":env["OFFICE_AI_KEY_A"]=""
   return self.bridge(action,**kwargs)
  result=dispatch_account(REQ,"session",bridge,env,lambda:NOW,lambda *args:self.fail("revoked key must not be sent"))
  self.assertEqual(result["status"],"failed");self.assertEqual(result["attempts"][0]["code"],403)
 def test_atlas_routes_each_supported_provider_with_an_expiring_approval(self):
  gemini={"provider":"Google Gemini","model":"fixture-gemini-model","connection":"gemini-fixture"}
  env={**ENV,"OFFICE_AI_KEY_C":"fixture-only","OFFICE_AI_FREE_CONNECTIONS":json.dumps(json.loads(ENV["OFFICE_AI_FREE_CONNECTIONS"])+[{**gemini,"key_env":"OFFICE_AI_KEY_C","free_confirmed":True,"approved_until":NOW+1000}])}
  for slot in (A,B,gemini):
   invoked=[]
   def adapter(selected,*args):invoked.append(selected);return "OK"
   payload={**REQ["payload"],"primary":slot,"fallback":None,"auto":False}
   with self.subTest(provider=slot["provider"]):
    result=self.run_req(env=env,req={**REQ,"payload":payload},adapter=adapter)
    self.assertEqual(result["status"],"completed");self.assertEqual(invoked,[tuple(slot[k] for k in ("provider","model","connection"))])

class Availability(unittest.TestCase):
 def setUp(self):
  self.calls=[];self.quota={"own":0,"ownCap":6,"total":0,"totalCap":24,"windowSeconds":86400}
 def bridge(self,action,**kwargs):
  self.calls.append((action,kwargs))
  if action=="status":return {"user":{"id":OWNER}}
  if action=="ai_quota_status":
   if isinstance(self.quota,Exception):raise self.quota
   return self.quota
  self.fail("Availability check must not reserve quota or perform work")
 def status(self,env=ENV):
  return dispatch_account({"action":"ai_account_status"},"verified-session",self.bridge,env,lambda:NOW,lambda *args:self.fail("Availability must not probe a provider"))
 def connections(self,**changes):
  entries=json.loads(ENV["OFFICE_AI_FREE_CONNECTIONS"])
  for entry in entries:entry.update(changes)
  return {**ENV,"OFFICE_AI_FREE_CONNECTIONS":json.dumps(entries)}
 def test_disabled_does_not_query_missing_cloud_ledger(self):
  result=self.status({})
  self.assertFalse(result["enabled"]);self.assertFalse(result["configured"])
  self.assertEqual(result["code"],"account_disabled");self.assertTrue(result["freeOnly"])
  self.assertEqual(self.calls,[("status",{"token_hash":"verified-session"})])
 def test_configuration_reasons_distinguish_missing_approval_expiry_and_keys(self):
  cases=[({**ENV,"OFFICE_AI_FREE_CONNECTIONS":"[]"},"connections_missing"),(self.connections(free_confirmed=False),"free_approval_required"),(self.connections(approved_until=NOW),"approval_expired"),(self.connections(approved_until=NOW+32*86400),"approval_invalid"),(self.connections(approved_until=True),"approval_invalid"),({**ENV,"OFFICE_AI_KEY_A":"","OFFICE_AI_KEY_B":""},"credentials_missing")]
  for env,code in cases:
   self.calls=[]
   with self.subTest(code=code):
    result=self.status(env);self.assertEqual(result["code"],code);self.assertFalse(result["enabled"])
    self.assertEqual([call[0] for call in self.calls],["status"])
 def test_invalid_configuration_is_safe_diagnostic_not_ready(self):
  for raw in ("not-json",'[{"private_key":"do-not-expose"}]',"{}"):
   with self.subTest(raw=raw):
    result=self.status({**ENV,"OFFICE_AI_FREE_CONNECTIONS":raw})
    self.assertFalse(result["enabled"])
    self.assertNotIn("do-not-expose",json.dumps(result))
 def test_ready_requires_valid_quota_and_does_not_claim_provider_connectivity(self):
  result=self.status()
  self.assertTrue(result["enabled"]);self.assertTrue(result["configured"])
  self.assertEqual(result["code"],"ready");self.assertEqual(result["remainingRequests"],3)
  self.assertEqual(result["approvedConnectionCount"],2)
  self.assertEqual(result["approvedConnections"],[A,B])
  self.assertNotIn("key_env",json.dumps(result["approvedConnections"]))
  self.assertEqual([call[0] for call in self.calls],["status","ai_quota_status"])
  self.assertIn("chưa xác minh kết nối",result["reason"])
 def test_one_valid_connection_remains_available_when_other_approval_expires(self):
  entries=json.loads(ENV["OFFICE_AI_FREE_CONNECTIONS"]);entries[0]["approved_until"]=NOW
  result=self.status({**ENV,"OFFICE_AI_FREE_CONNECTIONS":json.dumps(entries)})
  self.assertTrue(result["enabled"]);self.assertEqual(result["approvedConnectionCount"],1)
 def test_missing_ledger_and_invalid_quota_never_report_ready(self):
  for quota in (RuntimeError("private SQL/table details"),None,{}, {**self.quota,"own":True},{**self.quota,"own":-1},{**self.quota,"ownCap":0},{**self.quota,"windowSeconds":"86400"},{**self.quota,"own":2,"total":1}):
   with self.subTest(quota=quota):
    self.quota=quota;result=self.status()
    self.assertFalse(result["enabled"]);self.assertTrue(result["configured"])
    self.assertEqual(result["code"],"quota_unavailable");self.assertNotIn("private",json.dumps(result))
 def test_two_reserved_attempts_required_for_account_or_global_quota(self):
  for own,total,remaining in ((4,4,1),(5,5,0),(6,6,0),(0,23,0),(0,24,0),(0,22,1)):
   self.quota={"own":own,"ownCap":6,"total":total,"totalCap":24,"windowSeconds":86400}
   with self.subTest(own=own,total=total):
    result=self.status();self.assertEqual(result["remainingRequests"],remaining)
    self.assertEqual(result["enabled"],remaining>0)
    self.assertEqual(result["code"],"ready" if remaining else "quota_exhausted")
 def test_unlimited_mode_requires_explicit_worker_confirmation(self):
  self.quota={"appRateLimited":False,"ownCap":None,"totalCap":None,"nextAvailableAt":None,"private":"not returned"}
  result=self.status()
  self.assertTrue(result["enabled"]);self.assertTrue(result["taskNoAppRateLimit"]);self.assertIsNone(result["remainingRequests"]);self.assertEqual(result["code"],"ready")
  self.assertNotIn("private",json.dumps(result))
  for invalid in ({"appRateLimited":False},{**self.quota,"ownCap":6},{**self.quota,"nextAvailableAt":NOW+60}):
   self.quota=invalid;self.assertEqual(self.status()["code"],"quota_unavailable")
 def test_expiry_hint_and_configured_caps(self):
  self.quota={"own":24,"ownCap":24,"total":24,"totalCap":96,"windowSeconds":86400,"nextAvailableAt":NOW+120}
  result=self.status();self.assertEqual(result["remainingRequests"],0);self.assertEqual(result["quota"]["nextAvailableAt"],NOW+120)
  self.quota["nextAvailableAt"]="unsafe";self.assertNotIn("nextAvailableAt",self.status()["quota"])
 def test_auth_errors_are_not_downgraded_to_configuration_diagnostics(self):
  for code in (401,403):
   self.quota=Problem(code,"auth failure")
   with self.subTest(code=code),self.assertRaises(Problem) as error:self.status()
   self.assertEqual(error.exception.status,code)
  with self.assertRaises(Problem) as error:self.status({**ENV,"OFFICE_AI_ACCOUNT_OWNERS":""})
  self.assertEqual(error.exception.status,403)
 def test_status_exposes_only_quota_fields_not_unknown_metadata_or_credentials(self):
  self.quota["unexpected_secret"]="never-return-this"
  result=self.status();encoded=json.dumps(result)
  self.assertNotIn("never-return-this",encoded);self.assertNotIn("OFFICE_AI_KEY",encoded)
  self.assertEqual(set(result["quota"]),{"own","ownCap","total","totalCap","windowSeconds"})

class VaultAccount(unittest.TestCase):
 def test_role_scoped_credentials_and_no_browser_secret(self):
  env={"OFFICE_AI_VAULT_ENABLED":"1"};calls=[]
  primary={"provider":"Groq","model":"fixture","connection":"vault-mia-primary"}
  secret="fixture-key-mia"
  def bridge(action,**kw):
   calls.append(action)
   if action=="status":return {"user":{"id":OWNER}}
   if action=="ai_vault_credentials":
    self.assertEqual(kw["role"],"mia")
    return {"revision":1,"primary":{**primary,"api_key":secret,"approved_until":NOW+1000},"fallback":None,"auto":False}
   if action=="ai_vault_list":return {"roles":[{"role":"mia","revision":1,"primary":{**primary,"has_key":True,"approved_until":NOW+1000,"api_key":secret},"fallback":None,"auto":False}]}
   if action=="ai_quota_status":return {"own":0,"ownCap":6,"total":0,"totalCap":24,"windowSeconds":86400}
   if action=="ai_quota_reserve":return {"granted":True}
   if action=="ai_quota_finish":return {"status":kw["status"]}
   raise AssertionError(action)
  def run(d,adapter=lambda *a:self.fail("provider")):return dispatch_account(d,"session",bridge,env,lambda:NOW,adapter)
  self.assertNotIn(secret,json.dumps(run({"action":"ai_account_vault_list"})))
  self.assertNotIn(secret,json.dumps(run({"action":"ai_account_status","role":"mia"})))
  payload={**REQ["payload"],"role":"mia","primary":primary,"fallback":None,"auto":False,"vault_owner":OWNER,"vault_revision":1}
  invoked=[]
  def adapter(slot,key,*args):invoked.append(key);return "OK"
  self.assertEqual(run({**REQ,"payload":payload},adapter)["status"],"completed")
  self.assertEqual(invoked,[secret])
  with self.assertRaises(Problem):run({**REQ,"payload":{**payload,"primary":A}},adapter)
  self.assertEqual(len(invoked),1)
  with self.assertRaises(Problem):run({**REQ,"payload":{**payload,"vault_owner":"other"}},adapter)
  with self.assertRaises(Problem):run({**REQ,"payload":{**payload,"vault_revision":0}},adapter)
  with self.assertRaises(Problem):run({"action":"ai_account_vault_save","expected_owner":"other"})

class ExtendedCapability(unittest.TestCase):
 def test_worker_and_web_both_required_for_new_vault_slot(self):
  from account_ai import vault_context
  from live_ai import catalog
  slot={"provider":"Z.ai","model":"glm-4.7-flash","connection":"vault-atlas-primary","api_key":"synthetic-key","approved_until":NOW+1000}
  web={"OFFICE_AI_EXTENDED_FREE_PROVIDERS":"Z.ai"}
  def read(providers):
   return lambda action,**kw:{"revision":1,"primary":slot,"fallback":None,"auto":False,**({"providers":providers} if providers is not None else {})}
  for worker,env in ((None,web),(["Groq","Z.ai"],{}),(["Groq"],web)):
   clean,_,_=vault_context(OWNER,"fixture",read(worker),"atlas",NOW,env)
   self.assertEqual(catalog(clean),{})
  clean,_,_=vault_context(OWNER,"fixture",read(["Groq","Z.ai"]),"atlas",NOW,web)
  self.assertEqual(len(catalog(clean)),1)

class IndependentConnectionTest(unittest.TestCase):
 def test_no_task_reservation_and_fixed_probe_even_if_task_quota_exhausted(self):
  env={**ENV,"OFFICE_AI_TEST_QUOTA_ENABLED":"1"};calls=[];sent=[]
  def bridge(action,**kw):
   calls.append(action)
   if action=="status":return {"user":{"id":OWNER}}
   if action=="ai_test_status":return {"enabled":True,"countsTowardTaskQuota":False,"appRateLimited":False}
   if action=="ai_quota_status":return {"own":6,"ownCap":6,"total":24,"totalCap":24,"windowSeconds":86400}
   if action=="ai_test_reserve":return {"granted":True}
   if action=="ai_test_finish":return {"status":kw["status"]}
   raise AssertionError(action)
  status=dispatch_account({"action":"ai_account_status"},"session",bridge,env,lambda:NOW,lambda *a:self.fail("provider"))
  self.assertFalse(status["enabled"]);self.assertTrue(status["testEnabled"]);self.assertTrue(status["testNoAppRateLimit"])
  calls.clear()
  def probe(slot,key,role,task,mode):sent.append((task,mode));return "OK"
  result=dispatch_account({**REQ,"payload":{**REQ["payload"],"task":"private task must not be sent"}},"session",bridge,env,lambda:NOW,probe)
  self.assertEqual(result["status"],"completed")
  self.assertEqual(sent,[("Reply only: OK.","test")])
  self.assertEqual(calls,["status","ai_test_reserve","ai_test_finish"])
 def test_rate_limit_never_falls_back_to_task_ledger_or_provider(self):
  def bridge(action,**kw):
   if action=="status":return {"user":{"id":OWNER}}
   if action=="ai_test_reserve":return {"granted":False,"status":"test_rate_limited"}
   raise AssertionError(action)
  result=dispatch_account(REQ,"session",bridge,{**ENV,"OFFICE_AI_TEST_QUOTA_ENABLED":"1"},lambda:NOW,lambda *a:self.fail("provider"))
  self.assertEqual(result["reservation"],"test_rate_limited")

class EvaluationProbe(unittest.TestCase):
 def test_only_synthetic_probe_can_use_evaluation_vault_and_worker_intersection(self):
  env={"OFFICE_AI_VAULT_ENABLED":"1","OFFICE_AI_TEST_QUOTA_ENABLED":"1","OFFICE_AI_EVAL_TEST_PROVIDERS":"NVIDIA NIM","VERCEL_ENV":"production"}
  primary={"provider":"NVIDIA NIM","model":"fixture/model","connection":"vault-atlas-primary"}
  secret="synthetic-nim-key";calls=[];sent=[]
  def bridge(action,**kw):
   calls.append(action)
   if action=="status":return {"user":{"id":OWNER}}
   if action=="ai_vault_credentials":return {"revision":1,"primary":{**primary,"api_key":secret,"approved_until":NOW+1000},"fallback":None,"auto":False,"providers":["Groq"],"testProviders":["Groq","NVIDIA NIM"]}
   if action=="ai_test_status":return {"enabled":True,"countsTowardTaskQuota":False,"appRateLimited":False}
   if action=="ai_test_reserve":return {"granted":True}
   if action=="ai_test_finish":return {"status":kw["status"]}
   self.fail(action)
  def run(d):return dispatch_account(d,"session",bridge,env,lambda:NOW,lambda slot,key,role,task,mode:sent.append((task,mode)) or "OK")
  status=run({"action":"ai_account_status","role":"atlas"})
  self.assertFalse(status["enabled"]);self.assertTrue(status["testEnabled"]);self.assertEqual(status["code"],"evaluation_only");self.assertEqual(status["approvedConnections"],[]);self.assertEqual(status["approvedTestConnections"],[primary]);self.assertNotIn(secret,json.dumps(status))
  payload={**REQ["payload"],"primary":primary,"fallback":None,"auto":False,"vault_owner":OWNER,"vault_revision":1,"task":"do not send this"}
  calls.clear();self.assertEqual(run({**REQ,"payload":payload})["status"],"completed");self.assertEqual(sent,[("Reply only: OK.","test")]);self.assertIn("ai_test_reserve",calls);self.assertNotIn("ai_quota_reserve",calls)
  calls.clear()
  with self.assertRaises(Problem):run({**REQ,"payload":{**payload,"mode":"task"}})
  self.assertNotIn("ai_test_reserve",calls);self.assertNotIn("ai_quota_reserve",calls);self.assertEqual(len(sent),1)

class SharedProviderAdmission(unittest.TestCase):
 """AccountAI uses one Worker action immediately before each provider attempt."""
 def setUp(self):
  self.calls=[];self.sent=[];self.admissions=[];self.granted=True
  self.env={'OFFICE_AI_VAULT_ENABLED':'1','OFFICE_AI_PROVIDER_QUOTA_ENABLED':'1'}
  self.primary={'provider':'Groq','model':'openai/gpt-oss-120b','connection':'vault-atlas-primary'}
  self.fallback=None
 def bridge(self,action,**fields):
  self.calls.append(action)
  if action=='status':return {'user':{'id':OWNER}}
  if action=='ai_vault_credentials':
   return {'revision':3,'auto':self.fallback is not None,
           'primary':{**self.primary,'approved_until':NOW+1000,'api_key':'private-fixture-primary'},
           'fallback':None if self.fallback is None else {**self.fallback,'approved_until':NOW+1000,'api_key':'private-fixture-fallback'}}
  if action in ('ai_task_reserve','ai_quota_reserve','ai_test_reserve'):
   return {'granted':True,'status':'reserved'}
  if action=='ai_provider_reserve':
   self.admissions.append(fields)
   return {'granted':self.granted,'status':'reserved' if self.granted else 'provider_rate_limited'}
  if action in ('ai_task_finish','ai_quota_finish','ai_test_finish'):return {'status':fields['status']}
  raise AssertionError(action)
 def request(self,mode='task'):
  return {**REQ,'payload':{'role':'atlas','mode':mode,'free':True,'consent':True,
   'task':'Nghiên cứu dữ liệu có bằng chứng.','save_history':mode=='task',
   'vault_owner':OWNER,'vault_revision':3,'primary':self.primary,
   'fallback':self.fallback,'auto':self.fallback is not None}}
 def execute(self,request=None,adapter=None,**kwargs):
  def default(slot,key,role,task,mode):
   self.sent.append((slot,task,mode));self.assertEqual(self.calls[-1],'ai_provider_reserve');return 'OK'
  return dispatch_account(request or self.request(),'session',self.bridge,self.env,lambda:NOW,adapter or default,**kwargs)
 def test_exact_existing_budget_and_lease_are_reserved_without_key_or_prompt(self):
  from live_ai import system_prompt
  from token_policy import harness_output_budget
  request=self.request();result=self.execute(request)
  self.assertEqual(result['status'],'completed')
  admission,=self.admissions
  output,_=harness_output_budget('Groq','openai/gpt-oss-120b','atlas',request['payload']['task'],'task')
  self.assertEqual(admission['max_output_tokens'],output)
  self.assertEqual(admission['mode'],'task')
  self.assertEqual(admission['system_prompt_utf8_bytes'],len(system_prompt('atlas').encode()))
  self.assertEqual(admission['reserved_tokens'],len(request['payload']['task'].encode())+len(system_prompt('atlas').encode())+output+256)
  self.assertEqual((admission['request_id'],admission['vault_revision'],admission['connection']),
                   (REQ['request_id'],3,'vault-atlas-primary'))
  self.assertEqual(len(admission['fingerprint']),64);self.assertEqual(len(admission['lease']),64)
  self.assertNotIn('private-fixture',json.dumps(admission))
  self.assertNotIn(request['payload']['task'],json.dumps(admission))
 def test_probe_reserves_fixed_synthetic_prompt_and_same_output_allowance(self):
  result=self.execute(self.request('test'))
  self.assertEqual(result['status'],'completed')
  admission,=self.admissions
  self.assertEqual(admission['system_prompt_utf8_bytes'],0)
  self.assertEqual(admission['mode'],'test')
  self.assertEqual(admission['max_output_tokens'],256)
  self.assertEqual(admission['reserved_tokens'],len('Reply only: OK.'.encode())+256+256)
  self.assertEqual(self.sent[0][1],'Reply only: OK.')
 def test_denied_unknown_or_malformed_admission_never_calls_or_falls_back(self):
  self.fallback={'provider':'OpenRouter Free','model':'test/model:free','connection':'vault-atlas-fallback'}
  self.granted=False
  result=self.execute()
  self.assertEqual(result['status'],'failed');self.assertEqual(self.sent,[]);self.assertEqual(len(self.admissions),1)
  self.assertIs(result['diagnostic']['provider_dispatched'],False)
  original=self.bridge
  for response in (None,{}, {'granted':1}):
   self.bridge=lambda action,_response=response,**fields: _response if action=='ai_provider_reserve' else original(action,**fields)
   self.assertEqual(self.execute()['status'],'failed');self.assertEqual(self.sent,[])
 def test_bridge_failure_holds_without_exposing_error_or_sending(self):
  original=self.bridge
  def bridge(action,**fields):
   if action=='ai_provider_reserve':raise RuntimeError('private-fixture internal error')
   return original(action,**fields)
  self.bridge=bridge
  result=self.execute()
  self.assertEqual(result['status'],'failed');self.assertEqual(self.sent,[])
  self.assertNotIn('private-fixture',json.dumps(result))
 def test_explicit_provider_429_admits_approved_fallback_separately(self):
  self.fallback={'provider':'OpenRouter Free','model':'test/model:free','connection':'vault-atlas-fallback'}
  def adapter(slot,key,role,task,mode):
   self.sent.append(slot);self.assertEqual(self.calls[-1],'ai_provider_reserve')
   if slot[0]=='Groq':raise Upstream(429,'rate limit')
   return 'OK'
  result=self.execute(adapter=adapter)
  self.assertEqual(result['status'],'completed');self.assertEqual(result['slot'],'fallback')
  self.assertEqual([r['provider'] for r in self.admissions],['Groq','OpenRouter Free'])
  self.assertEqual(len({r['request_id'] for r in self.admissions}),1)
  self.assertEqual(len({r['lease'] for r in self.admissions}),1)
 def test_scoped_quota_shares_the_pilot_budget_but_preserves_other_foreground_routes(self):
  self.env['OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED']='1'
  self.env['OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE']=json.dumps([self.primary['provider'],self.primary['model']])
  self.assertEqual(self.execute()['status'],'completed')
  self.assertEqual(len(self.admissions),1)
  self.primary={'provider':'OpenRouter Free','model':'test/model:free','connection':'vault-atlas-primary'}
  runtime_adapter=lambda slot,key,role,task,mode:self.sent.append(slot) or 'OK'
  self.assertEqual(self.execute(adapter=runtime_adapter)['status'],'completed')
  self.assertEqual(len(self.admissions),1)
  self.assertEqual(len(self.sent),2)
  self.assertEqual(self.execute(adapter=runtime_adapter,background_model=True)['status'],'failed')
  self.assertEqual(len(self.sent),2)
 def test_malformed_quota_pilot_does_not_fall_back_to_unmetered(self):
  for scope in ('', '{}', '["Groq"]', '["Groq","bad model"]'):
   with self.subTest(scope=scope):
    self.env['OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE']=scope
    result=self.execute()
    self.assertEqual(result['status'],'failed')
    self.assertIs(result['diagnostic']['provider_dispatched'],False)
    self.assertEqual(self.sent,[])
    self.assertEqual(self.admissions,[])
 def test_background_flag_cannot_bypass_missing_shared_policy_flag(self):
  del self.env['OFFICE_AI_PROVIDER_QUOTA_ENABLED'];self.env['OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED']='1'
  self.assertEqual(self.execute()['status'],'failed');self.assertEqual(self.admissions,[]);self.assertEqual(self.sent,[])
 def test_flag_on_nonvault_is_held_while_legacy_flag_off_stays_available(self):
  calls=[]
  def bridge(action,**fields):
   if action=='status':return {'user':{'id':OWNER}}
   if action=='ai_quota_reserve':return {'granted':True}
   if action=='ai_quota_finish':return {'status':fields['status']}
   raise AssertionError(action)
  for enabled in (False,True):
   result=dispatch_account(REQ,'session',bridge,{**ENV,**({'OFFICE_AI_PROVIDER_QUOTA_ENABLED':'1'} if enabled else {})},lambda:NOW,lambda *args:calls.append(args) or 'OK')
   self.assertEqual(result['status'],'failed' if enabled else 'completed')
  self.assertEqual(len(calls),1)
 def test_all_twelve_roles_use_the_same_admission_callback(self):
  import uuid
  from agent_registry import ROLE_IDS
  for role in ROLE_IDS:
   self.primary={**self.primary,'connection':'vault-'+role+'-primary'}
   request=self.request('test');request['payload']['role']=role
   request['request_id']=str(uuid.uuid5(uuid.UUID(REQ['request_id']),role))
   self.assertEqual(self.execute(request)['status'],'completed')
   self.assertEqual(self.admissions[-1]['role'],role)
   self.assertEqual(self.admissions[-1]['connection'],'vault-'+role+'-primary')
  self.assertEqual(len(self.sent),12)
 def test_harness_uses_existing_assisted_output_allowance_without_changing_it(self):
  self.primary={'provider':'Google Gemini','model':'gemini-fixture','connection':'vault-atlas-primary'}
  request=self.request();request['harness_assisted']=True
  original=self.bridge
  self.bridge=lambda action,**fields: {'allowed':True} if action=='ai_workflow_runtime_gate' else original(action,**fields)
  result=self.execute(request,runtime=True,workflow_id='bbbbbbbb-1111-1111-1111-111111111111')
  self.assertEqual(result['status'],'completed')
  self.assertEqual(self.admissions[-1]['max_output_tokens'],4096)
 def test_unknown_provider_outcome_keeps_one_admission_and_no_refund(self):
  def adapter(*args):self.sent.append(args);raise Upstream(504,'unknown outcome')
  result=self.execute(adapter=adapter)
  self.assertEqual(result['status'],'review');self.assertEqual(len(self.sent),1);self.assertEqual(len(self.admissions),1)
  self.assertNotIn('ai_provider_refund',self.calls)

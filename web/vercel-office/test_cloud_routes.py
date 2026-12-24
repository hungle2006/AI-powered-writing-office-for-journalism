"""Exercise the committed HTTP gateway, with a controlled in-memory upstream."""
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import HTTPServer
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("canonical_cloud_gateway",ROOT/"api/cloud.py")
cloud=importlib.util.module_from_spec(spec);spec.loader.exec_module(cloud)
OWNER="11111111-1111-1111-1111-111111111111"
SESSION="s"*43
HASH=hashlib.sha256(SESSION.encode()).hexdigest()

class CloudColdStart(unittest.TestCase):
 def test_editorial_runtime_import_is_deferred_until_valid_execution(self):
  # A separate process cannot inherit imports from other test modules.
  script="""
import importlib.util
import sys
spec=importlib.util.spec_from_file_location('gateway','api/cloud.py')
cloud=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloud)
import editorial
assert cloud.execute is editorial.execute
assert 'langgraph.graph' not in sys.modules
try:
    cloud.execute({})
except ValueError:
    pass
else:
    raise AssertionError('Invalid input unexpectedly accepted')
assert 'langgraph.graph' not in sys.modules
source='Unique fixture source with sufficient text.'
result=cloud.execute({'topic':'Offline test','sources':[{'title':'Fixture','text':source}]})
assert 'langgraph.graph' not in sys.modules
assert not hasattr(editorial, 'compiled_graph')
assert result['evidence']==[{'source':'S1','quote':source}]
assert result['status']=='awaiting_approval' and len(result['notes'])==12
"""
  result=subprocess.run([sys.executable,"-c",script],cwd=ROOT,capture_output=True,text=True,timeout=30)
  self.assertEqual(result.returncode,0,result.stderr)

class CloudRoutes(unittest.TestCase):
 def setUp(self):
  self.calls=[]
  self.env=patch.dict(os.environ,{},clear=True);self.env.start()
  self.upstream=patch.object(cloud,"bridge",side_effect=self.bridge);self.upstream.start()
  self.logs=patch.object(cloud.handler,"log_message");self.logs.start()
  self.provider=patch("live_ai.build_opener");self.provider_mock=self.provider.start()
  self.provider_mock.side_effect=AssertionError("Unexpected provider request")
  self.server=HTTPServer(("127.0.0.1",0),cloud.handler)
  self.worker=threading.Thread(target=self.server.serve_forever,daemon=True);self.worker.start()
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.worker.join(timeout=2)
  self.provider_mock.assert_not_called()
  self.provider.stop();self.logs.stop();self.upstream.stop();self.env.stop()
 def bridge(self,action,**kwargs):
  self.calls.append((action,kwargs))
  if action=="status":return {"user":{"id":OWNER}}
  if action=="device_list":return {"devices":[]}
  if action=="device_redeem":return {"device":{"id":"paired"}}
  raise AssertionError("Unexpected upstream action: "+action)
 def post(self,data,*,cookie=True,origin=True):
  host="127.0.0.1:"+str(self.server.server_port)
  headers={"Content-Type":"application/json","Host":host}
  if cookie:headers["Cookie"]=cloud.COOKIE+"="+SESSION
  if origin:headers["Origin"]="https://"+host
  conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=3)
  try:
   conn.request("POST","/api/cloud",json.dumps(data),headers)
   response=conn.getresponse();body=json.loads(response.read())
   return response.status,body,dict(response.getheaders())
  finally:conn.close()
 def test_harness_timing_attributes_planner_work_separately_from_auth_and_decision(self):
  import harness_performance as perf
  import harness_runtime
  os.environ.update({"OFFICE_HARNESS_ENABLED":"1","OFFICE_HARNESS_ASSISTED_ENABLED":"1",
                     "OFFICE_HARNESS_TOOL_ADVICE_ENABLED":"1","OFFICE_SCIENTIFIC_ENABLED":"1"})
  now=[0]
  def tick(ms):
   now[0]+=ms*1_000_000
  def status(action,**fields):
   self.assertEqual(fields,{"token_hash":HASH})
   tick(25)
   return self.bridge(action,**fields)
  def fixed_decision(*args,**kwargs):
   tick(40)
   return {"roles":["sofia"]}
  def add_known_time(fn):
   def wrapped(*args,**kwargs):
    tick(3)
    return fn(*args,**kwargs)
   return wrapped
  base={"expected_owner":OWNER,"free":True,"goal":"Tìm tài liệu khoa học"}
  requests=[
   ({**base,"action":"ai_account_harness_assisted_plan","inputs":{"project_query":"local fixture"}},
    "h_plan;dur=3.000, h_request;dur=28.000"),
   ({**base,"action":"ai_account_harness_assisted_tool_advice_plan"},
    "h_plan;dur=3.000, h_request;dur=28.000"),
   ({**base,"action":"ai_account_harness_plan","engine":"local"},
    "h_decision_roundtrip;dur=65.000, h_plan;dur=3.000, h_request;dur=93.000"),
  ]
  with patch.object(cloud,"bridge",side_effect=status),patch(
       "decision_engine.dispatch",side_effect=fixed_decision),patch(
       "harness_assisted.suggest",side_effect=add_known_time(harness_runtime.harness_assisted.suggest)),patch(
       "harness_runtime.propose",side_effect=add_known_time(harness_runtime.propose)),patch(
       "harness_tool_advice.plan_advice",side_effect=add_known_time(harness_runtime.advice.plan_advice)):
   for data,expected in requests:
    with self.subTest(action=data["action"]),patch.object(
        perf,"Recorder",return_value=perf.Recorder(clock=lambda:now[0])):
     code,result,headers=self.post(data)
     self.assertEqual(code,200,result)
     self.assertFalse(result["execution"])
     self.assertEqual(headers["Server-Timing"],expected)
     code,_,headers=self.post(data,cookie=False)
     self.assertEqual(code,401)
     self.assertNotIn("Server-Timing",headers)
  self.assertEqual([action for action,_ in self.calls],["status"]*4)

 def test_scientific_ncbi_gates_owner_revision_destination_and_shared_lease(self):
  from ncbi_pmc_oai import FLAG
  os.environ.update({"OFFICE_SCIENTIFIC_ENABLED":"1",FLAG:"1"})
  data={"action":"scientific_run","id":OWNER,"revision":2,"operation":"evidence","expected_owner":OWNER,
        "parameters":{"pmcid":"PMC9992853","pmc_provider":"ncbi","approved_destination":"pmc.ncbi.nlm.nih.gov",
                      "approved_public_value":"PMC9992853"}}
  allow=True
  def upstream(action,**fields):
   self.calls.append((action,fields))
   self.assertEqual(fields["token_hash"],HASH)
   if action=="get":return {"project":{"revision":2,"draft":"private text","sources":[]}}
   if action=="status":return {"user":{"id":OWNER}}
   self.assertEqual(fields["expected_owner"],OWNER)
   self.assertEqual(set(fields),{"token_hash","expected_owner","nonce"})
   if action=="ncbi_pmc_lease_claim":return {"claimed":allow}
   if action=="ncbi_pmc_lease_finish":return {"released":True}
   self.fail(action)
  with patch.object(cloud,"bridge",side_effect=upstream),patch("ncbi_pmc_oai.fetch_record",return_value=b"fixture") as fetch,patch(
    "ncbi_pmc_oai.extract_record",return_value=("Education","https://creativecommons.org/licenses/by/4.0/","Data",
    [{"start":0,"end":4,"section_title":"Results","text":"Data"}],["Fixture Author"])),patch("scientific_fulltext.fetch_xml") as ebi:
   for request,status,kwargs in [(data,401,{"cookie":False}),({**data,"revision":1},409,{}),
                                 ({**data,"expected_owner":"stale"},409,{}),
                                 ({**data,"parameters":{**data["parameters"],"approved_destination":"europepmc.org"}},400,{})]:
    self.assertEqual(self.post(request,**kwargs)[0],status)
   self.assertFalse(any(action.startswith("ncbi_pmc_lease_") for action,_ in self.calls))
   allow=False
   status,_,_=self.post(data)
   self.assertEqual(status,429);fetch.assert_not_called()
   allow=True
   status,result,headers=self.post(data)
   self.assertEqual(status,200);self.assertEqual(headers["Cache-Control"],"no-store")
   self.assertEqual(result["document"]["url"],"https://pmc.ncbi.nlm.nih.gov/articles/PMC9992853/")
   self.assertEqual(result["matches"][0]["text"],"Data");self.assertEqual(result["ai_tokens"],0)
   fetch.assert_called_once_with("PMC9992853")
   self.assertEqual([x[0] for x in self.calls[-3:]],["status","ncbi_pmc_lease_claim","ncbi_pmc_lease_finish"])
   self.assertEqual(self.calls[-2][1]["nonce"],self.calls[-1][1]["nonce"])
   ebi.assert_not_called()
 def test_scientific_route_auth_revision_and_zero_llm(self):
  project={"revision":2,"sources":[],"draft":"# Methods"}
  data={"action":"scientific_run","id":OWNER,"revision":2,"operation":"statistics","parameters":{"values":[1,2,3]}}
  status,_,_=self.post(data,cookie=False)
  self.assertEqual(status,401);self.assertEqual(self.calls,[])
  status,_,_=self.post(data)
  self.assertEqual(status,503);self.assertEqual(self.calls,[])
  os.environ["OFFICE_SCIENTIFIC_ENABLED"]="1"
  def upstream(action,**kw):
   self.calls.append((action,kw))
   self.assertEqual(action,"get");self.assertEqual(kw,{"token_hash":HASH,"id":OWNER})
   return {"project":project}
  with patch.object(cloud,"bridge",side_effect=upstream):
   status,_,_=self.post(dict(data,revision=1))
   self.assertEqual(status,409)
   status,body,_=self.post(data)
   self.assertEqual(status,200);self.assertEqual(body["mean"],2)
   self.assertEqual(body["llm_calls"],0)
  self.assertEqual(len(self.calls),2)
 def test_doaj_capability_needs_owner_session_and_both_flags(self):
  os.environ["OFFICE_SCIENTIFIC_DOAJ_ENABLED"]="1"
  with patch.object(cloud,"ALLOWED_EMAIL","owner@example.invalid"),patch.object(cloud,"bridge",side_effect=[{},{"user":{"id":OWNER}},{},{"user":{"id":OWNER}}]):
   status,body,_=self.post({"action":"status"},cookie=False)
   self.assertEqual(status,200);self.assertNotIn("scientificDoajEnabled",body)
   status,body,_=self.post({"action":"status"})
   self.assertEqual(status,200);self.assertIs(body["scientificDoajEnabled"],False)
   os.environ["OFFICE_SCIENTIFIC_ENABLED"]="1"
   status,body,_=self.post({"action":"status"})
   self.assertEqual(status,200);self.assertIs(body["scientificDoajEnabled"],True)

 def test_doaj_route_is_owner_only_default_off_and_never_retries(self):
  os.environ["OFFICE_SCIENTIFIC_ENABLED"]="1"
  data={"action":"scientific_run","id":OWNER,"revision":2,"operation":"search",
        "parameters":{"registry":"doaj","query":"wind energy","approved_public_value":"wind energy"}}
  with patch("scientific_runtime.registry",return_value=({"results":[]},"a"*64)) as network:
   status,_,_=self.post(data,cookie=False);self.assertEqual(status,401)
   status,_,_=self.post(data);self.assertEqual(status,503)
   self.assertEqual(self.calls,[]);network.assert_not_called()
   os.environ["OFFICE_SCIENTIFIC_DOAJ_ENABLED"]="1"
   with patch.object(cloud,"bridge",return_value={"project":{"revision":2,"sources":[]}}) as upstream:
    status,_,_=self.post(dict(data,parameters={**data["parameters"],"approved_public_value":"other"}))
    self.assertEqual(status,400);network.assert_not_called()
    status,body,_=self.post(data);self.assertEqual(status,200)
    self.assertEqual(body["registry"],"doaj");self.assertEqual(body["llm_calls"],0)
    network.assert_called_once()
    self.assertTrue(all(call.args==("get",) and call.kwargs=={"id":OWNER,"token_hash":HASH}
                        for call in upstream.call_args_list))

 def test_only_explicit_scientific_ocr_can_use_the_larger_request_budget(self):
  os.environ["OFFICE_SCIENTIFIC_ENABLED"]="1"
  data={"action":"scientific_run","id":OWNER,"revision":2,"operation":"evidence",
        "parameters":{"pdf_base64":"A"*700000,"pdf_ocr":True}}
  with patch.object(cloud,"bridge",return_value={"project":{"revision":2,"sources":[]}}) as bridge:
   with patch("scientific_formats.extract_pdf",return_value={"pages":[{"page":1,"text":"fixture"}]}) as extract:
    # Without a session, the server must reject before reading a large body.
    host="127.0.0.1:"+str(self.server.server_port)
    conn=http.client.HTTPConnection(host,timeout=3)
    try:
     conn.request("POST","/api/cloud",headers={"Origin":"https://"+host,"Content-Type":"application/json","Content-Length":"700000"})
     denied=conn.getresponse()
     self.assertEqual(denied.status,413)
     denied.read()
    finally:conn.close()
    status,_,_=self.post(dict(data,operation="statistics"))
    self.assertEqual(status,413)
    status,_,_=self.post(dict(data,parameters={**data["parameters"],"pdf_ocr":False}))
    self.assertEqual(status,413)
    bridge.assert_not_called();extract.assert_not_called()
    status,body,_=self.post(data)
    self.assertEqual(status,200);self.assertFalse(body["network_used"])
    self.assertEqual(extract.call_args.kwargs,{"ocr":True,"page_start":1})
 def test_scientific_retention_uses_existing_owner_revision_and_preserves_records(self):
  os.environ["OFFICE_SCIENTIFIC_ENABLED"]="1"
  project={"id":OWNER,"revision":2,"topic":"Paper","kind":"academic","sources":[],"draft":"Draft","notes":[],"checks":[],"status":"draft"}
  def upstream(action,**kw):
   self.assertEqual(kw["token_hash"],HASH)
   self.assertEqual(kw["id"],OWNER)
   if action=="get":return {"project":dict(project)}
   self.assertEqual(action,"save");self.assertEqual(kw["revision"],project["revision"])
   project.update(kw["project"]);project["revision"]+=1
   return {"project":dict(project)}
  with patch.object(cloud,"bridge",side_effect=upstream):
   data={"action":"scientific_run","id":OWNER,"revision":2,"operation":"statistics","parameters":{"values":[1,2,3]},"retain":True}
   status,body,_=self.post(data)
   self.assertEqual(status,200);self.assertTrue(body["retained"]);self.assertEqual(project["revision"],3)
   self.assertEqual(len(project["scientific_records"]),1)
   status,_,_=self.post(data);self.assertEqual(status,409)
   status,_,_=self.post({"action":"save","id":OWNER,"revision":3,"project":{"topic":"Edited","kind":"academic","sources":[],"draft":"New","scientific_records":[]}})
   self.assertEqual(status,200);self.assertEqual(len(project["scientific_records"]),1)
   status,_,_=self.post({"action":"scientific_record_delete","id":OWNER,"revision":4,"record_id":body["record_id"],"consent":True})
   self.assertEqual(status,200);self.assertEqual(project["scientific_records"],[])
 def test_account_route_is_reachable_but_disabled(self):
  status,body,headers=self.post({"action":"ai_account_status"})
  self.assertEqual(status,200);self.assertIs(body["enabled"],False)
  self.assertEqual(self.calls,[("status",{"token_hash":HASH})])
  self.assertEqual(headers["Cache-Control"],"no-store")
 def test_downloads_use_existing_google_session(self):
  with patch("downloads._catalog",SimpleNamespace(list=lambda page:{"schema":"office.downloads.v1","items":[],"page":page})):
   status,body,_=self.post({"action":"downloads_list","page":1,"token_hash":"caller-controlled"})
  self.assertEqual(status,200);self.assertEqual(body["page"],1)
  self.assertEqual(self.calls,[("status",{"token_hash":HASH})])
 def test_disabled_run_never_reserves_or_calls_provider(self):
  status,_,_=self.post({"action":"ai_account_run","owner_id":"caller-controlled"})
  self.assertEqual(status,503);self.assertEqual(self.calls,[("status",{"token_hash":HASH})])
 def test_vault_routes_require_session_and_never_expose_raw_credentials(self):
  status,_,_=self.post({"action":"ai_account_vault_list"},cookie=False)
  self.assertEqual(status,401);self.assertEqual(self.calls,[])
  status,body,_=self.post({"action":"ai_account_vault_list"})
  self.assertEqual(status,200);self.assertFalse(body["enabled"])
  os.environ["OFFICE_AI_VAULT_ENABLED"]="1"
  status,_,_=self.post({"action":"ai_account_vault_save","expected_owner":"different"})
  self.assertEqual(status,409)
  self.assertFalse(any(action=="ai_vault_save" for action,_ in self.calls))
  status,_,_=self.post({"action":"ai_vault_credentials","role":"atlas"})
  self.assertEqual(status,400)
  self.assertFalse(any(action=="ai_vault_credentials" for action,_ in self.calls))
 def test_local_decision_route_requires_session(self):
  status,_,_=self.post({"action":"ai_account_decision_status"},cookie=False)
  self.assertEqual(status,401);self.assertEqual(self.calls,[])
  status,body,_=self.post({"action":"ai_account_decision_status"})
  self.assertEqual(status,200);self.assertFalse(body["jevEnabled"])
  status,body,_=self.post({"action":"ai_account_decision","expected_owner":OWNER,"engine":"local","goal":"Viết bài báo khoa học"})
  self.assertEqual(status,200);self.assertEqual(body["preset"],"science")
  self.assertTrue(all(action=="status" for action,_ in self.calls))
 def test_retired_jev_rejects_legacy_clients_without_reservation_or_modal_fallback(self):
  os.environ.update({"OFFICE_JEV_ENABLED":"1","OFFICE_JEV_KEY":"retired-fixture"})
  legacy={"action":"ai_account_decision","expected_owner":OWNER,"engine":"jev","goal":"fixture","paid_consent":True}
  status,_,_=self.post(legacy,cookie=False)
  self.assertEqual(status,401);self.assertEqual(self.calls,[])
  with patch("modal_decision.transport") as modal, patch("decision_store.store_context") as reserve:
   status,body,_=self.post(legacy)
   self.assertEqual(status,400)
   self.assertEqual(body["error"],"Decision Engine không hợp lệ")
   self.assertEqual(self.calls,[("status",{"token_hash":HASH})])
   modal.assert_not_called();reserve.assert_not_called()
 def test_search_routes_are_disabled_and_authenticated(self):
  status,_,_=self.post({"action":"search_status"},cookie=False)
  self.assertEqual(status,401);self.assertEqual(self.calls,[])
  status,body,_=self.post({"action":"search_status"})
  self.assertEqual(status,200);self.assertFalse(body["enabled"])
  status,_,_=self.post({"action":"search_query","query":"public"})
  self.assertEqual(status,503)
 def test_runner_recovery_http_is_owner_bound_no_store_and_never_sends(self):
  from private_runner import JOURNAL_FLAG
  os.environ.update(OFFICE_RUNNER_ENABLED="1",OFFICE_RUNNER_OWNED_COMPUTE_CONFIRMED="1",
                    OFFICE_RUNNER_PRIVATE_REPO="owner/private",OFFICE_RUNNER_GITHUB_TOKEN="x"*40,
                    OFFICE_RUNNER_TICKET_KEY="a"*64,OFFICE_RUNNER_REF_SHA="b"*40,OFFICE_SEARCH_OWNERS=OWNER)
  d={"action":"search_runner_recover","expected_owner":OWNER,"consent":True}
  status,_,headers=self.post(d,cookie=False)
  self.assertEqual(status,401);self.assertEqual(headers["Cache-Control"],"no-store")
  self.assertEqual(self.calls,[])
  status,_,_=self.post(d)
  self.assertEqual(status,503)
  self.assertEqual([action for action,_ in self.calls],["status"])
  os.environ[JOURNAL_FLAG]="1"
  with patch.object(cloud,"bridge",side_effect=[{"user":{"id":OWNER}},{"checkpoint":None}]) as upstream:
   status,body,headers=self.post(d)
   self.assertEqual((status,body),(200,{"status":"no_active_checkpoint"}))
   self.assertEqual(headers["Cache-Control"],"no-store")
   self.assertEqual(upstream.call_count,2)
   self.assertEqual(upstream.call_args.args,("research_runner_checkpoint_recover",))
   self.assertEqual(upstream.call_args.kwargs,{"token_hash":HASH,"expected_owner":OWNER,
    "destination_sha256":hashlib.sha256(b"owner/private").hexdigest(),"workflow_sha":"b"*40})
  with patch.object(cloud,"bridge",side_effect=[{"user":{"id":OWNER}},cloud.Problem(503,"upstream")]) as upstream:
   status,body,_=self.post(d)
   self.assertEqual(status,503)
   self.assertEqual(body,{"error":"Không xác minh được checkpoint runner"})
   self.assertEqual(upstream.call_count,2)
 def test_enabled_search_route_uses_verified_owner(self):
  os.environ.update({"OFFICE_SEARCH_ENABLED":"1","OFFICE_SEARCH_OWNERS":OWNER,
   "OFFICE_SEARCH_URL":"https://search.example.org","OFFICE_SEARCH_TOKEN":"a"*64,
   "OFFICE_SEARCH_ACCESS_ID":"b"*32,"OFFICE_SEARCH_ACCESS_SECRET":"c"*64})
  def send(url,headers,path,payload):
   self.assertEqual(url,"https://search.example.org")
   self.assertEqual(path,"/v1/tools/execute")
   self.assertEqual(payload,{"name":"web_search","args":{"query":"public evidence","limit":5}})
   self.assertEqual(headers["Authorization"],"Bearer "+"a"*64)
   return {"results":[],"scope":"local public index"}
  with patch("search_gateway.upstream",side_effect=send) as transport:
   # dispatch's default parameter is bound at definition; patch the call site
   original=cloud.search_gateway.dispatch
   with patch.object(cloud.search_gateway,"dispatch",side_effect=lambda d,t,b,o:original(d,t,b,o,transport=transport)):
    status,body,_=self.post({"action":"search_query","expected_owner":OWNER,"consent":True,"query":"public evidence"})
    self.assertEqual(status,200);self.assertEqual(body["results"],[])
    status,_,_=self.post({"action":"search_query","expected_owner":"22222222-2222-2222-2222-222222222222","consent":True,"query":"public evidence"})
    self.assertEqual(status,409)
    status,_,_=self.post({"action":"search_query","expected_owner":OWNER,"consent":True,"query":"public evidence","project":"private"})
    self.assertEqual(status,400)
    transport.assert_called_once()
  self.assertTrue(all(a=="status" and kw=={"token_hash":HASH} for a,kw in self.calls))
 def test_account_route_requires_session(self):
  status,_,_=self.post({"action":"ai_account_status"},cookie=False)
  self.assertEqual(status,401);self.assertEqual(self.calls,[])
 def test_account_owner_derived_from_verified_session(self):
  os.environ.update({"OFFICE_AI_ACCOUNT_ENABLED":"1","OFFICE_AI_ACCOUNT_OWNERS":"22222222-2222-2222-2222-222222222222"})
  status,_,_=self.post({"action":"ai_account_run","owner_id":"22222222-2222-2222-2222-222222222222"})
  self.assertEqual(status,403);self.assertEqual(self.calls,[("status",{"token_hash":HASH})])
 def test_legacy_agent_creation_is_closed_before_any_upstream_call(self):
  for provider in ("workers-ai","openai"):
   status,body,_=self.post({"action":"agent_create","provider":provider,"prompt":"fixture","environment":"cloud"})
   self.assertEqual(status,403);self.assertIn("lịch sử",body["error"])
  self.assertEqual(self.calls,[])
 def test_legacy_agent_history_still_uses_authenticated_session(self):
  with patch.object(cloud,"bridge",return_value={"tasks":[]}) as bridge:
   status,body,_=self.post({"action":"agent_list"})
   self.assertEqual(status,200);self.assertEqual(body,{"tasks":[]})
   bridge.assert_called_once_with("agent_list",token_hash=HASH)
 def test_device_route_disabled_without_upstream(self):
  status,_,_=self.post({"action":"device_list"})
  self.assertEqual(status,503);self.assertEqual(self.calls,[])
 def test_device_owner_route_requires_session(self):
  os.environ["OFFICE_DEVICE_ENABLED"]="1"
  status,_,_=self.post({"action":"device_list"},cookie=False)
  self.assertEqual(status,401);self.assertEqual(self.calls,[])
 def test_device_owner_scope_uses_cookie_hash(self):
  os.environ["OFFICE_DEVICE_ENABLED"]="1"
  status,body,_=self.post({"action":"device_list","token_hash":"caller-controlled"})
  self.assertEqual(status,200);self.assertEqual(body,{"devices":[]})
  self.assertEqual(self.calls,[("device_list",{"token_hash":HASH})])
 def test_device_redemption_route_uses_hashes_without_user_cookie(self):
  os.environ["OFFICE_DEVICE_ENABLED"]="1"
  status,body,_=self.post({"action":"device_redeem","pair_code":"p"*43},cookie=False)
  self.assertEqual(status,200);self.assertEqual(len(body["device_token"]),43)
  action,args=self.calls[0];self.assertEqual(action,"device_redeem")
  self.assertEqual(args["code_hash"],hashlib.sha256(("p"*43).encode()).hexdigest())
  self.assertEqual(args["token_hash"],hashlib.sha256(body["device_token"].encode()).hexdigest())
 def test_origin_required_before_any_route(self):
  status,_,_=self.post({"action":"device_list"},origin=False)
  self.assertEqual(status,403);self.assertEqual(self.calls,[])
 def test_session_cookie_scope_is_preserved(self):
  h=SimpleNamespace(cookies=[])
  cloud.handler.set_session(h,SESSION)
  self.assertIn("Path=/api/cloud;",h.cookies[0]);self.assertIn("Secure; HttpOnly; SameSite=Strict",h.cookies[0])

class HistoricalPatchCompatibility(unittest.TestCase):
 def test_canonical_gateway_patches_are_repeatable_without_mutation(self):
  original=(ROOT/"api/cloud.py").read_bytes()
  with tempfile.TemporaryDirectory() as temp:
   directory=Path(temp);(directory/"api").mkdir();target=directory/"api/cloud.py";target.write_bytes(original)
   for _ in range(2):
    for script in ("patch_account_ai.py","patch_device_gateway.py"):
     result=subprocess.run([sys.executable,str(ROOT/script)],cwd=directory,capture_output=True,text=True)
     self.assertEqual(result.returncode,0,result.stderr)
     self.assertEqual(target.read_bytes(),original)
 def test_partial_account_route_fails_closed(self):
  original=(ROOT/"api/cloud.py").read_text(encoding="utf-8")
  broken=original.replace('  try:return dispatch_account(d,t,bridge)','  try:return {"enabled":True}')
  self.assertNotEqual(broken,original)
  with tempfile.TemporaryDirectory() as temp:
   directory=Path(temp);(directory/"api").mkdir();target=directory/"api/cloud.py";target.write_text(broken, encoding="utf-8")
   result=subprocess.run([sys.executable,str(ROOT/"patch_account_ai.py")],cwd=directory,capture_output=True,text=True)
   self.assertNotEqual(result.returncode,0);self.assertIn("partial or misplaced",result.stderr)
   self.assertEqual(target.read_text(encoding="utf-8"),broken)

if __name__=="__main__":unittest.main()


class ModalReceiptCookie(unittest.TestCase):
 def test_cookie_is_httponly_and_json_cannot_inject_or_read_receipt(self):
  from modal_async import COOKIE
  h=SimpleNamespace(headers={"Cookie":cloud.COOKIE+"="+SESSION+"; "+COOKIE+"=existing-receipt"},cookies=[])
  with patch.object(cloud,"dispatch_account",return_value={"status":"pending","_modal_ticket":"new-receipt"}) as dispatch:
   result=cloud.dispatch(h,{"action":"ai_account_decision_poll","_modal_ticket":"malicious"})
   self.assertEqual(dispatch.call_args.args[0]["_modal_ticket"],"existing-receipt")
   self.assertEqual(result,{"status":"pending"})
   self.assertEqual(len(h.cookies),1)
   self.assertIn(COOKIE+"=new-receipt; Path=/api/cloud;",h.cookies[0])
   self.assertIn("Secure; HttpOnly; SameSite=Strict",h.cookies[0])
  with patch.object(cloud,"dispatch_account",return_value={"status":"ready","_modal_ticket":""}):
   result=cloud.dispatch(h,{"action":"ai_account_decision_poll"})
   self.assertEqual(result,{"status":"ready"});self.assertIn("Max-Age=0",h.cookies[-1])

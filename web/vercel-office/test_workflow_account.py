import unittest
from account_ai import dispatch_account,Problem
from live_ai import Problem as Upstream,ROLE_INSTRUCTIONS,ROLES
OWNER="11111111-1111-1111-1111-111111111111"
WID="cccccccc-1111-1111-1111-111111111111"
NOW=1796520000
ENV={"OFFICE_AI_VAULT_ENABLED":"1","OFFICE_AI_WORKFLOW_ENABLED":"1"}
class Workflow(unittest.TestCase):
 def setUp(self):
  self.plan=None;self.goal=None;self.records={};self.attempts=[];self.rev=1;self.fail=False;self.env=dict(ENV);self.providers=["Groq"];self.primary_provider="Groq";self.fallback_provider=None
 def vault(self,role,public=False):
  slot={"provider":self.primary_provider,"model":"fixture","connection":"vault-"+role+"-primary","approved_until":NOW+1000,**({"has_key":True} if public else {"api_key":"fixture-key-"+role})}
  fallback={**slot,"provider":self.fallback_provider,"connection":"vault-"+role+"-fallback"} if self.fallback_provider else None
  return {"role":role,"revision":self.rev,"primary":slot,"fallback":fallback,"auto":fallback is not None}
 def workflow(self):
  return {"workflow":{"workflow_id":WID,"goal":self.goal,"stages":[{**s,"status":self.records.get(s["request_id"],{}).get("status","pending"),"has_draft":bool(self.records.get(s["request_id"],{}).get("draft")),"decision":None} for s in self.plan]}}
 def bridge(self,action,**kw):
  if action=="status":return {"user":{"id":OWNER}}
  if action=="get":return {"project":self.scientific_project}
  if action=="ai_vault_list":return {"roles":[self.vault(r,True) for r in ROLES],"providers":self.providers,"testProviders":[*self.providers,"Cohere"]}
  if action=="ai_vault_credentials":return self.vault(kw["role"])
  if action=="ai_workflow_create":self.plan=kw["plan"];self.goal=kw["goal"];return self.workflow()
  if action=="ai_workflow_get":return self.workflow()
  if action=="ai_workflow_list":return {"workflows":[]}
  if action=="ai_quota_status":return {"own":0,"ownCap":24,"total":0,"totalCap":96,"windowSeconds":86400}
  if action=="ai_task_get":return {"task":self.records.get(kw["request_id"])}
  if action=="ai_task_reserve":
   self.assertEqual(kw["workflow_id"],WID)
   if kw["request_id"] in self.records:return {"granted":False,"status":"reserved"}
   self.records[kw["request_id"]]={"status":"reserved","role":kw["role"]};return {"granted":True}
  if action=="ai_task_finish":self.records[kw["request_id"]].update(kw);return {"status":kw["status"]}
  raise AssertionError(action)
 def adapter(self,slot,key,role,task,mode):
  self.assertEqual(key,"fixture-key-"+role);self.attempts.append((role,task))
  if self.fail:raise Upstream(503,"provider unavailable")
  return "draft from "+role
 def request(self,action,**kw):
  return dispatch_account({"action":"ai_account_workflow_"+action,"workflow_id":WID,"expected_owner":OWNER,"consent":True,**kw},"fixture-session",self.bridge,self.env,lambda:NOW,self.adapter)
 def step(self,request_id):
  preview=self.request("preview",request_id=request_id)
  if preview["status"]=="ready":
   return self.request("step",request_id=request_id,input_sha256=preview["input_sha256"])
  return preview
 def test_exact_preview_required_and_changed_context_not_sent(self):
  self.create()
  first,second=self.plan[:2]
  p=self.request("preview",request_id=first["request_id"])
  self.assertIn("Research plan",p["prompt"])
  self.assertEqual(self.attempts,[]);self.assertEqual(self.records,{})
  for approval in ({},{"input_sha256":"0"*64},{"input_sha256":p["input_sha256"],"consent":False}):
   with self.assertRaises(Problem):self.request("step",request_id=first["request_id"],**approval)
  self.assertEqual(self.attempts,[])
  self.assertEqual(self.request("step",request_id=first["request_id"],input_sha256=p["input_sha256"])["status"],"completed")
  p2=self.request("preview",request_id=second["request_id"])
  self.assertIn("draft from atlas",p2["prompt"])
  self.records[first["request_id"]]["draft"]="changed draft"
  with self.assertRaises(Problem):self.request("step",request_id=second["request_id"],input_sha256=p2["input_sha256"])
  self.assertEqual(len(self.attempts),1)
  self.assertNotIn(second["request_id"],self.records)
 def create(self,**kw):
  return self.request("create",**{"goal":"Research plan","roles":["atlas","mia","eva"],"revisions":{"atlas":1,"mia":1,"eva":1},"free":True,"save_history":True,**kw})
 def test_full_sequence_uses_each_roles_key_and_saved_predecessor(self):
  self.create();self.assertEqual(self.attempts,[])
  for i,s in enumerate(self.plan):
   result=self.step(s["request_id"]);self.assertEqual(result["status"],"completed")
   self.assertEqual(self.request("step",request_id=s["request_id"])["dispatched"],False)
   self.assertEqual(len(self.attempts),i+1)
  self.assertIn("draft from atlas",self.attempts[1][1]);self.assertIn("draft from mia",self.attempts[2][1])
  self.assertEqual([x[0] for x in self.attempts],["atlas","mia","eva"])
 def test_requires_consent_saved_keys_and_order(self):
  for kw in ({"consent":False},{"save_history":False},{"roles":["mia","atlas"],"revisions":{"mia":1,"atlas":1}},{"revisions":{"atlas":2,"mia":1,"eva":1}}):
   with self.assertRaises(Problem):self.create(**kw)
  self.assertEqual(self.attempts,[])
 def test_test_only_and_mismatched_provider_rejected_before_plan_write(self):
  for primary,fallback,providers in (("Cohere",None,["Groq"]),("Groq","Cohere",["Groq"]),("Cohere",None,["Groq","Cohere"]),("SambaNova",None,["Groq","SambaNova"])):
   with self.subTest(primary=primary,fallback=fallback,providers=providers):
    self.primary_provider=primary;self.fallback_provider=fallback;self.providers=providers
    with self.assertRaises(Problem) as caught:self.create()
    self.assertEqual(caught.exception.status,409)
    self.assertIsNone(self.plan);self.assertEqual(self.records,{});self.assertEqual(self.attempts,[])
 def test_explicit_preview_provider_accepted_at_both_boundaries(self):
  self.primary_provider="Cohere";self.providers=["Groq","Cohere"]
  self.env.update(OFFICE_AI_EXTENDED_FREE_PROVIDERS="Cohere",OFFICE_AI_EVALUATION_MODE="1",VERCEL_ENV="preview")
  self.create();self.assertEqual(self.plan[0]["primary"]["provider"],"Cohere");self.assertEqual(self.attempts,[])
 def test_out_of_order_and_ambiguous_stop(self):
  self.create();self.assertFalse(self.request("step",request_id=self.plan[1]["request_id"])["dispatched"])
  self.fail=True;self.assertEqual(self.step(self.plan[0]["request_id"])["status"],"review")
  for s in self.plan:self.assertFalse(self.request("step",request_id=s["request_id"])["dispatched"])
  self.assertEqual(len(self.attempts),1)
 def test_changed_route_requires_new_plan(self):
  self.create();self.rev=2
  with self.assertRaises(Problem):self.request("step",request_id=self.plan[0]["request_id"])
  self.assertEqual(self.attempts,[])
 def test_all_12_roles_have_distinct_instruction(self):
  self.assertEqual(set(ROLE_INSTRUCTIONS),set(ROLES));self.assertEqual(len(set(ROLE_INSTRUCTIONS.values())),12)

 def test_editor_gets_draft_and_critique_and_bounded_context(self):
  self.create(roles=["atlas","mia","eva","emma"],revisions={"atlas":1,"mia":1,"eva":1,"emma":1})
  for s in self.plan:self.assertEqual(self.step(s["request_id"])["status"],"completed")
  self.assertIn("draft from mia",self.attempts[-1][1]);self.assertIn("draft from eva",self.attempts[-1][1])
  self.assertLessEqual(len(self.attempts[-1][1].encode("utf-16-le"))//2,6000)

 def test_handoff_exact_duplicate_only_and_no_internal_ids(self):
  from workflow_account import handoff_context,handoff_prompt
  a="Dữ kiện  \\n \"nguồn\" 🌿"
  equal=handoff_context([("eva",a),("mia",a)])
  self.assertEqual(equal,[{"roles":["eva","mia"],"draft_excerpt":a,"truncated":False}])
  prompt=handoff_prompt("Mục tiêu",3,4,"emma",equal)
  self.assertEqual(prompt.count("draft_excerpt"),1)
  self.assertNotIn("request_id",prompt)
  # Equal prefix is not equal draft; distinct text and its truncation markers stay separate.
  different=handoff_context([("eva","a"*1800+"X"),("mia","a"*1800+"Y")])
  self.assertEqual(len(different),2);self.assertTrue(all(x["truncated"] for x in different))
  self.assertEqual([x["roles"] for x in different],[["eva"],["mia"]])
 def test_optimized_preview_is_exact_dispatched_text_and_no_metadata_leak(self):
  self.create(roles=["atlas","mia","eva","emma"],revisions={"atlas":1,"mia":1,"eva":1,"emma":1})
  for s in self.plan[:3]:self.assertEqual(self.step(s["request_id"])["status"],"completed")
  self.records[self.plan[1]["request_id"]]["draft"]="same source "*100
  self.records[self.plan[2]["request_id"]]["draft"]="same source "*100
  last=self.plan[-1];p=self.request("preview",request_id=last["request_id"])
  self.assertEqual(p["prompt"].count("same source "),100)
  self.assertNotIn(self.plan[1]["request_id"],p["prompt"])
  self.assertNotIn(self.plan[2]["request_id"],p["prompt"])
  self.assertEqual(self.request("step",request_id=last["request_id"],input_sha256=p["input_sha256"])["status"],"completed")
  self.assertEqual(self.attempts[-1][1],p["prompt"])

 def test_cohere_production_needs_exact_reviewed_slot_and_skips_probe(self):
  from unittest.mock import patch
  def cohere_vault(role,public=False):
   row=original(role,public)
   if not public:row.update(providers=self.providers,testProviders=self.providers)
   if role=="emma":
    row["primary"].update(provider="Cohere",model="command-a-plus-05-2026",task_allowed=self.worker_cohere_allowed)
   return row
  original=self.vault
  self.worker_cohere_allowed=False
  self.vault=cohere_vault
  self.providers=["Groq","Cohere"]
  self.env.update(VERCEL_ENV="production",OFFICE_AI_EXTENDED_FREE_PROVIDERS="Cohere",
                  OFFICE_AI_EVALUATION_MODE="1",OFFICE_AI_TEST_QUOTA_ENABLED="1",
                  OFFICE_AI_EVAL_TEST_PROVIDERS="Cohere")
  target={"roles":["atlas","emma"],"revisions":{"atlas":1,"emma":1}}
  with patch("provider_policy.time.time",return_value=NOW):
   with self.assertRaises(Problem):self.create(**target)
   self.env["OFFICE_AI_COHERE_PRODUCTION_UNTIL"]=str(NOW+600)
   for denied_slots in ("emma:2:primary","emma:1:fallback","emma:1:primary,invalid"):
    self.env["OFFICE_AI_COHERE_PRODUCTION_SLOTS"]=denied_slots
    with self.assertRaises(Problem):self.create(**target)
   self.env["OFFICE_AI_COHERE_PRODUCTION_SLOTS"]="emma:1:primary"
   with self.assertRaises(Problem):self.create(**target)
   self.worker_cohere_allowed=True
   self.create(**target)
   self.assertEqual(self.step(self.plan[0]["request_id"])["status"],"completed")
   p=self.request("preview",request_id=self.plan[1]["request_id"])
   self.assertEqual(p["status"],"ready",p)
   self.assertEqual(p["primary"]["provider"],"Cohere")
   self.assertIn("draft from atlas",p["prompt"])
   self.assertEqual(self.request("step",request_id=self.plan[1]["request_id"],input_sha256=p["input_sha256"])["status"],"completed")
   self.assertEqual([r for r,_ in self.attempts],["atlas","emma"])

 def test_scientific_context_is_exact_preview(self):
  self.env["OFFICE_SCIENTIFIC_ENABLED"]="1"
  self.scientific_project={"revision":1,"sources":[{"title":"Fixture","text":"Evidence says results are mixed."}],"draft":""}
  self.create()
  first=self.plan[0]["request_id"]
  spec={"id":OWNER,"revision":1,"operation":"knowledge","query":"results"}
  p=self.request("preview",request_id=first,scientific_context=spec)
  self.assertIn("Evidence says results are mixed",p["prompt"])
  self.assertEqual(self.attempts,[])
  with self.assertRaises(Problem):self.request("step",request_id=first,input_sha256=p["input_sha256"])
  self.scientific_project["sources"][0]["text"]="Other results are mixed."
  with self.assertRaises(Problem):self.request("step",request_id=first,input_sha256=p["input_sha256"],scientific_context=spec)
  self.assertEqual(self.attempts,[])
  p=self.request("preview",request_id=first,scientific_context=spec)
  self.assertEqual(self.request("step",request_id=first,input_sha256=p["input_sha256"],scientific_context=spec)["status"],"completed")
  self.assertEqual(self.attempts[0][1],p["prompt"])

 def test_compact_preserves_unicode_doi_tail_and_fences_changes(self):
  self.env["OFFICE_WORKFLOW_COMPACT_CONTEXT_ENABLED"]="1"
  self.create()
  atlas,mia=self.plan[:2]
  self.assertEqual(self.step(atlas["request_id"])["status"],"completed")
  tail='\nDOI: 10.5555/critical-tail; Δ −12,4 °C; Dữ liệu: "cốt lõi" 🌿'
  draft="a"*2600+tail
  self.records[atlas["request_id"]]["draft"]=draft
  preview=self.request("preview",context_mode="lossless",request_id=mia["request_id"])
  self.assertEqual(preview["status"],"ready")
  import json
  packet=json.loads(preview["prompt"].split("\n",2)[2])
  self.assertEqual(packet,[{"roles":["atlas"],"draft":draft}])
  self.assertNotIn(atlas["request_id"],preview["prompt"])
  self.records[atlas["request_id"]]["draft"]=draft.replace("critical-tail","edited-tail")
  revised=self.request("preview",context_mode="lossless",request_id=mia["request_id"])
  self.assertNotEqual(revised["input_sha256"],preview["input_sha256"])
  with self.assertRaises(Problem) as caught:
   self.request("step",context_mode="lossless",request_id=mia["request_id"],input_sha256=preview["input_sha256"])
  self.assertEqual(caught.exception.status,409)
  self.assertNotIn(mia["request_id"],self.records)
  self.assertEqual(len(self.attempts),1)
  self.assertEqual(self.request("step",context_mode="lossless",request_id=mia["request_id"],input_sha256=revised["input_sha256"])["status"],"completed")
  self.assertEqual(self.attempts[-1][1],revised["prompt"])

 def test_compact_keeps_exact_duplicates_once_and_never_shortens_distinct_drafts(self):
  self.create(roles=["atlas","mia","eva","emma"],revisions={"atlas":1,"mia":1,"eva":1,"emma":1})
  for s in self.plan[:3]:self.assertEqual(self.step(s["request_id"])["status"],"completed")
  self.env["OFFICE_WORKFLOW_COMPACT_CONTEXT_ENABLED"]="1"
  mia,eva,emma=self.plan[1:]
  draft="a"*3600+"\nDOI: 10.5555/end"
  self.records[mia["request_id"]]["draft"]=draft
  self.records[eva["request_id"]]["draft"]=draft
  p=self.request("preview",context_mode="lossless",request_id=emma["request_id"])
  self.assertEqual(p["status"],"ready")
  self.assertEqual(p["prompt"].count("10.5555/end"),1)
  self.assertIn('"roles":["eva","mia"]',p["prompt"])
  # Identical prefixes must not hide distinct evidence tails, even with a prior approval.
  self.records[eva["request_id"]]["draft"]=draft+"2"
  for action in ("preview","step"):
   held=self.request(action,context_mode="lossless",request_id=emma["request_id"],input_sha256=p["input_sha256"])
   self.assertEqual((held["status"],held["code"],held["dispatched"]),("paused","context_budget_exceeded",False))
   self.assertIn("Không cắt bản nháp",held["message"])
   self.assertNotIn("prompt",held)
   self.assertEqual(held["workflow"]["stages"][-1]["status"],"pending")
  self.assertNotIn(emma["request_id"],self.records)
  self.assertEqual(len(self.attempts),3)

 def test_compact_budget_accounts_for_utf16_goal_rules_and_science_together(self):
  from unittest.mock import patch
  self.env.update(OFFICE_WORKFLOW_COMPACT_CONTEXT_ENABLED="1",OFFICE_SCIENTIFIC_ENABLED="1")
  self.scientific_project={"revision":1,"sources":[],"draft":""}
  self.create(goal="Mục tiêu"+"a"*1100)
  atlas,mia=self.plan[:2]
  self.assertEqual(self.step(atlas["request_id"])["status"],"completed")
  self.records[atlas["request_id"]]["draft"]="🌿"*2100+"\nUnicode tail"
  spec={"id":OWNER,"revision":1,"operation":"knowledge","query":"results"}
  preview=self.request("preview",context_mode="lossless",request_id=mia["request_id"])
  self.assertEqual(preview["status"],"ready")
  with patch("scientific_tools.context",return_value="\nScalar result: "+("x"*500)) as compile_science:
   held=self.request("preview",context_mode="lossless",request_id=mia["request_id"],scientific_context=spec)
   compile_science.assert_called_once_with("mia",self.scientific_project,spec)
  self.assertEqual(held["code"],"context_budget_exceeded")
  self.assertLess(len(preview["prompt"])+516,6000)
  self.assertGreater(len(preview["prompt"].encode("utf-16-le"))//2+516,6000)
  self.assertNotIn(mia["request_id"],self.records)
  self.assertEqual(len(self.attempts),1)

 def test_compact_flag_off_keeps_legacy_excerpt_and_fingerprint(self):
  from workflow_account import handoff_context,handoff_prompt
  self.create()
  atlas,mia=self.plan[:2]
  self.assertEqual(self.step(atlas["request_id"])["status"],"completed")
  draft="a"*2600+"DOI: 10.5555/end"
  self.records[atlas["request_id"]]["draft"]=draft
  default=self.request("preview",request_id=mia["request_id"])
  self.assertEqual(default["prompt"],handoff_prompt(self.goal,1,3,"mia",handoff_context([("atlas",draft)])))
  self.assertNotIn("10.5555/end",default["prompt"])
  for value in ("0","true",""):
   self.env["OFFICE_WORKFLOW_COMPACT_CONTEXT_ENABLED"]=value
   self.assertEqual(default,self.request("preview",request_id=mia["request_id"]))
  self.env["OFFICE_WORKFLOW_COMPACT_CONTEXT_ENABLED"]="1"
  self.assertEqual(default,self.request("preview",request_id=mia["request_id"]))
  with self.assertRaises(Problem):
   self.request("step",context_mode="lossless",request_id=mia["request_id"],input_sha256=default["input_sha256"])
  self.assertEqual(len(self.attempts),1)

 def test_all_twelve_roles_use_exact_lossless_consent_serially(self):
  from agent_registry import WORKFLOW_ORDER
  chosen=list(WORKFLOW_ORDER)
  self.env["OFFICE_WORKFLOW_COMPACT_CONTEXT_ENABLED"]="1"
  self.create(roles=chosen,revisions={r:1 for r in chosen})
  self.assertTrue(self.request("list")["compact_context"])
  for i,stage in enumerate(self.plan):
   request_id=stage["request_id"]
   approval=self.request("preview",context_mode="lossless",request_id=request_id)
   self.assertEqual((approval["status"],approval["dispatched"],len(self.attempts)),("ready",False,i))
   self.assertEqual(self.request("step",context_mode="lossless",request_id=request_id,input_sha256=approval["input_sha256"])["status"],"completed")
   self.assertEqual(self.attempts[-1],(stage["role"],approval["prompt"]))
  self.assertEqual([x[0] for x in self.attempts],chosen)
  self.assertFalse(self.request("step",context_mode="lossless",request_id=self.plan[-1]["request_id"])["dispatched"])
  self.assertEqual(len(self.attempts),12)

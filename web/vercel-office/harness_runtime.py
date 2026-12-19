"""Unified execution adapter for the existing account gateway and D1 workflows.

Vercel memory is never a queue. Every effect follows a durable, exact-input claim.
Tools run algorithms; models remain explicit text-only calls through account_ai.
"""
import os,time,secrets,uuid,json,contextvars
from concurrent.futures import ThreadPoolExecutor
from harness_contract import (SCHEMA,STATES,ROLE_IDS,ROLE_INSTRUCTIONS,PHASE,ROLE_PHASE,
    public_tools,parameters,plan,require,identifier,encoded,digest,approval_batch,fingerprint_valid)
from scientific_runtime import run as scientific_run,EngineProblem,validate_knowledge_source_ids
import harness_native
import decision_engine
import harness_render
from search_gateway import Problem as SearchProblem, ncbi_lease
from ncbi_pmc_oai import FLAG as NCBI_FLAG
import harness_assisted
import harness_citations
import harness_context
import harness_profiles
import harness_performance as perf
import harness_tool_advice as advice
import harness_background_model as background_models
import scientific_factory as factory
import scientific_revision as revisions
from token_policy import ASSISTED_INPUT_BYTES, ASSISTED_OUTPUT_TOKENS, ASSISTED_MODEL_LIMIT

BACKGROUND_FLAG='OFFICE_HARNESS_BACKGROUND_ENABLED'
BACKGROUND_PROTOCOL='office.harness-background.v1'
MUTATIONS={'create','preview','step','background_approve','run_ready','run_bounded','assisted_append','delegate','repair_create','retry','control','memory_put','memory_delete','experience_save'}

def project_snapshot(p):
 return {k:p.get(k) for k in ('id','revision','topic','kind','draft','sources','scientific_records')}

def catalogue(env,owner=None):
 return {'schema':SCHEMA,'enabled':env.get('OFFICE_HARNESS_ENABLED')=='1','states':list(STATES),
         'roles':[{'agent_id':r,'role':ROLE_INSTRUCTIONS[r],'model_policy':'existing per-Agent vault; no fixed provider',
                   'tools':[t['tool_id'] for t in public_tools() if r in t['roles']],
                   'input_contract':SCHEMA,'output_contract':'office.harness-result.v1','token_budget':'existing token_policy at exact dispatch'} for r in ROLE_IDS],
         'tools':[{**t,'available':harness_native.configured(owner,env) if t['tool_id']=='native_search' else env.get('OFFICE_SCIENTIFIC_ENABLED')=='1'} for t in public_tools()],
         'render_arxiv':harness_render.available(owner,env),
         'ncbi_evidence':env.get('OFFICE_SCIENTIFIC_ENABLED')=='1' and env.get(NCBI_FLAG)=='1',
         'assisted':env.get('OFFICE_HARNESS_ASSISTED_ENABLED')=='1',
         'background_model_primary_only':env.get(BACKGROUND_FLAG)=='1'
                 and env.get(background_models.FLAG)=='1' and env.get('OFFICE_AI_PROVIDER_QUOTA_ENABLED')=='1',
         'recovery':env.get('OFFICE_HARNESS_RECOVERY_ENABLED')=='1',
         'tool_advice':advice.enabled(env),
         'role_context':env.get(harness_profiles.FLAG)=='1',
         'experience_learning':env.get('OFFICE_HARNESS_EXPERIENCE_DISABLED')!='1',
         'limits':{'tasks':24,'parallel':2,'checkpoint_bytes':64000,'model_input_utf16':6000,'job_retention':'existing owner workflow history; explicit memory TTL 1 minute–30 days'},
         'modal_maintenance':decision_engine.MODAL_MAINTENANCE,
         'native_search':'owner-scoped indexed public snapshots; explicit query approval; no crawl at request time',
         'gpu':'maintenance; no dispatch or fallback' if decision_engine.MODAL_MAINTENANCE else 'explicit existing Modal decision approval only; never execution fallback'}

def propose(goal,decision,tools):
 """A bounded task planner, not a permission or execution decision."""
 require(isinstance(tools,list) and len(tools)<=7,'At most seven explicitly selected tools')
 nodes=[]
 for i,t in enumerate(tools):
  require(isinstance(t,dict) and set(t)<={'tool','role','parameters'},'Invalid requested tool')
  role=t.get('role');tool=t.get('tool');parameters(role,tool,t.get('parameters',{}))
  nodes.append({'id':'tool'+str(i+1),'role':role,'kind':'tool','tool':tool,'parameters':t.get('parameters',{}),'deps':[]})
 roles=decision.get('roles',[])
 require(isinstance(roles,list) and 1<=len(roles)<=12 and all(r in ROLE_IDS for r in roles),'Decision needs manual role selection')
 previous=[]
 for i,role in enumerate(roles):
  key='agent'+str(i+1)
  nodes.append({'id':key,'role':role,'kind':'model','instruction':goal,'deps':previous or [n['id'] for n in nodes if n['kind']=='tool']})
  previous=[key]
 return nodes

def model_checkpoint(response,result,approved_citations=None,projected_citations=None):
 """Use identical result/unknown-outcome handling for foreground and background."""
 state='retryable_error';error=None
 diagnostic=response.get('diagnostic');attempts=response.get('attempts',[])
 result['llm_calls']=sum(a.get('status') in ('completed','failed') and
                         (a.get('diagnostic') or {}).get('provider_dispatched') is not False
                         for a in attempts) if attempts else None
 if diagnostic:result['diagnostic']=diagnostic
 if response.get('partial_text'):result.update(text=response['partial_text'],verification='partial_draft_requires_review')
 result['provider_outcome']=response.get('status','unknown')
 if response.get('status')=='completed' and response.get('recorded') is True:
  result.update(text=response['text'],provider=response['provider'],model=response['model'],verification='draft_requires_human_review');state='completed'
  if ((approved_citations and not harness_citations.citations_match(response['text'],approved_citations)) or
      (projected_citations is not None and harness_profiles.has_unselected_citations(response['text'],projected_citations))):
   result['verification']='draft_requires_citation_review'
 else:error=(diagnostic or {}).get('code','model_outcome_held');result['error']=error
 return state,error

def recorded_checkpoint_state(receipt,expected_state):
 """A missing or inconsistent Worker acknowledgment is not a completion."""
 if isinstance(receipt,dict) and receipt.get('recorded') is True:
  state=receipt.get('state')
  if state in (expected_state,'paused','cancelled'):
   return state
 return None

def scoped_workflow_checkpoint(receipt,workflow_id,*,require_id=True):
 """Hold one candidate when its Worker read cannot be bound to a checkpoint."""
 wf=receipt.get('workflow') if isinstance(receipt,dict) else None
 # The deterministic scoped Worker reply omits the redundant workflow ID.
 require(isinstance(wf,dict) and wf.get('workflow_id',None if require_id else workflow_id)==workflow_id
         and isinstance(wf.get('nodes'),list) and all(isinstance(node,dict) for node in wf['nodes']),
         'Invalid background workflow checkpoint',409)
 return wf

def scoped_project_checkpoint(read,workflow):
 """Require a scoped project snapshot before attempting the durable claim."""
 project_id=workflow.get('project_id')
 require(isinstance(project_id,str) and project_id,'Invalid background project checkpoint',409)
 try:
  receipt=read('get',id=project_id)
 except (json.JSONDecodeError,UnicodeDecodeError) as error:
  raise EngineProblem(409,'Invalid background project checkpoint') from error
 project=receipt.get('project') if isinstance(receipt,dict) else None
 require(isinstance(project,dict) and project.get('id')==project_id
         and type(project.get('revision')) is int and isinstance(project.get('sources'),list),
         'Invalid background project checkpoint',409)
 return project


def execute_background_model(owner,candidate,preview,scoped,env,clock,account,adapter):
 """Execute only the immutable payload under the Worker's exact scoped grant."""
 wid=candidate['workflow_id']
 wf=scoped_workflow_checkpoint(scoped('ai_workflow_runtime_get',token_hash=None,workflow_id=wid),wid)
 node,payload,single,citations=background_models.validate(owner,candidate,preview,wf,account)
 pilot=account.provider_pilot_scope(env)
 require(pilot is None or pilot==(payload['primary']['provider'],payload['primary']['model']),
         'Model outside background pilot scope',409)
 lease=secrets.token_hex(32);phase=ROLE_PHASE[node['role']]
 phase='analyzing' if phase=='planning' else phase
 claim=scoped('ai_workflow_runtime_background_claim',token_hash=None,**candidate,lease=lease,phase=phase)
 if not isinstance(claim,dict) or claim.get('granted') is not True:return {'status':'held','dispatched':False}
 state='retryable_error';error=None
 result={'schema':'office.harness-result.v1','context_sha256':digest(preview['context']),'verification':'unverified'}
 try:
  with perf.span('model_roundtrip'):
   response=account.dispatch_account({'action':'ai_account_run','request_id':node['request_id'],
       'payload':payload,'single_attempt':True,'harness_assisted':single},None,scoped,env,clock,
       adapter or account.live_ai.call_provider,workflow_id=candidate['workflow_id'],runtime=True,background_model=True)
  state,error=model_checkpoint(response,result,
      frozenset(citations['ids']) if citations['mode']=='indexed' else None,
      frozenset(citations['ids']) if citations['mode']=='selected' else None)
 except (EngineProblem,account.Problem) as e:
  state='failed' if e.status in (400,403,404,413,422) else 'retryable_error';error='http_'+str(e.status);result['error']=error
 except Exception:
  error='outcome_unknown';result['error']=error
 if preview.get('context_metrics') is not None:
  result['diagnostic']={**(result.get('diagnostic') or {}),'context_metrics':preview['context_metrics']}
 try:
  finished=scoped('ai_workflow_runtime_finish',token_hash=None,workflow_id=candidate['workflow_id'],
                  task_id=candidate['task_id'],lease=lease,state=state,result=result,error_code=error)
 except Exception:finished=None
 return {'status':recorded_checkpoint_state(finished,state) or 'held','dispatched':True}

def execute_background(owner,candidate,scoped_bridge,env,clock,account,adapter=None):
 """Run one candidate using a trusted owner-scoped capability, never a session."""
 require(env.get(BACKGROUND_FLAG)=='1','Background Harness is disabled',503)
 require(isinstance(candidate,dict) and set(candidate)=={'workflow_id','task_id','version','input_sha256'},
         'Invalid scoped wake candidate')
 allowed={'ai_workflow_runtime_get','get','ai_workflow_runtime_background_claim','ai_workflow_runtime_finish'}
 models=env.get(background_models.FLAG)=='1'
 if models:allowed|={'ai_workflow_runtime_background_payload','status','ai_vault_credentials',
                    'ai_task_reserve','ai_provider_reserve','ai_workflow_runtime_gate','ai_task_checkpoint','ai_task_finish'}
 def scoped(action,*,token_hash,**fields):
  if token_hash is not None or action not in allowed:
   raise EngineProblem(403,'Background scope does not authorize operation')
  return scoped_bridge(action,**fields)
 if models:
  capsule=scoped('ai_workflow_runtime_background_payload',token_hash=None,
                 workflow_id=candidate['workflow_id'],task_id=candidate['task_id'])
  require(isinstance(capsule,dict) and type(capsule.get('model')) is bool,'Invalid background capsule response',409)
  if capsule['model']:
   return execute_background_model(owner,candidate,capsule.get('preview'),scoped,env,clock,account,adapter)
 reply=dispatch({**candidate,'action':'ai_account_harness_step','expected_owner':owner,
                 'consent':True,'free':True},owner,None,scoped,env,clock,None,account,background=True)
 return {k:reply[k] for k in ('status','dispatched')}

def dispatch(d,owner,token,bridge,env,clock,adapter,account,*,background=False):
 action=d['action'].removeprefix('ai_account_harness_')
 if action=='catalog':return {**catalogue(env,owner),'owner_id':owner}
 require(env.get('OFFICE_HARNESS_ENABLED')=='1','Unified Harness chưa được bật',503)
 def call(action,**kw):
  with perf.span('checkpoint' if action=='ai_workflow_runtime_finish' else 'bridge'):
   return bridge(action,token_hash=token,**kw)
 session_id=str(uuid.uuid5(uuid.UUID(owner),'office.memory.session:'+token)) if token is not None else None
 def session_visible(row):return row.get('scope') not in ('working','session') or row.get('session_id')==session_id
 if action in MUTATIONS:require(d.get('expected_owner')==owner and d.get('consent') is True,'Xác nhận đúng tài khoản và thao tác',409)
 if action=='overview':return call('ai_workflow_runtime_overview')
 if action=='intelligence':
  from agent_workspaces import snapshot
  # Validate before touching storage; account_ai has already resolved the owner.
  role=d.get('agent_id')
  require(role is None or role in ROLE_IDS,'Unknown Agent workspace')
  report={**snapshot(role,catalogue(env,owner),call('ai_workflow_runtime_overview')),'owner_id':owner}
  try:capabilities=call('ai_workflow_runtime_skill_capabilities')
  except account.Problem as e:
   if e.status in (401,403):raise
   capabilities={'enabled':False}
  report['learning']['skill_lifecycle']='durable_owner_approved_registry' if capabilities.get('enabled') else 'disabled'
  for profile in report['profiles']:profile['skill_registry']['status']=report['learning']['skill_lifecycle']
  return report
 if action=='list':return call('ai_workflow_runtime_list')
 if action=='skill_from_experience':
  pid=identifier(d.get('project_id'));key=identifier(d.get('memory_id'))
  project=call('get',id=pid)['project']
  rows=call('ai_workflow_memory_list',project_id=pid,viewer_session_id=session_id)['memories']
  memory=next((m for m in rows if m['memory_id']==key and m['scope']=='agent'),None)
  require(memory is not None,'Experience unavailable',404)
  try:record=json.loads(memory['content'])
  except (ValueError,TypeError):raise EngineProblem(409,'Memory is not a structured experience') from None
  require(isinstance(record,dict) and record.get('schema')=='office.experience.v1' and record.get('status')=='replay_validated','Only replay-validated experiences can propose this procedure',409)
  source=record.get('source',{});require(isinstance(source,dict),'Invalid experience source',409);workflow=call('ai_workflow_runtime_get',workflow_id=identifier(source.get('workflow_id')))['workflow']
  fresh=harness_assisted.checkpoint_experience(workflow,source.get('task_id'),project,int(clock()))
  require(record==fresh and memory['agent_id']==fresh['agent_id'],'Experience or source changed',409)
  repair=fresh['task_type']=='paragraph_revision'
  return {'body':{'name':('paragraph-repair-' if repair else 'descriptive-statistics-')+fresh['agent_id'],'description':fresh['strategy'],'preconditions':fresh['preconditions'],'steps':[{'tool':'review','method':'paragraph_patch'}] if repair else [{'tool':'statistics','method':'descriptive'}],'tags':['paragraph','patch','repair'] if repair else ['statistics','mean','descriptive'], 'source_experience':{'memory_id':key,'memory_version':memory['version'],**source}},'agent_id':fresh['agent_id'],'status':'proposal_not_saved'}
 if action.startswith('skill_'):
  require(not background and token is not None,'Skill management requires owner session',403)
  allowed={'skill_capabilities','skill_list','skill_history','skill_events','skill_create','skill_revise','skill_validate','skill_approve','skill_activate','skill_revoke','skill_deprecate'}
  require(action in allowed,'Unknown skill operation')
  fields={k:d[k] for k in ('project_id','skill_id','version','agent_id','body','body_sha256','consent','expected_owner') if k in d}
  if action=='skill_validate':
   history=call('ai_workflow_runtime_skill_history',project_id=identifier(d.get('project_id')),skill_id=identifier(d.get('skill_id')))
   candidate=next((r for r in history['versions'] if r['version']==d.get('version') and r['body_sha256']==d.get('body_sha256')),None)
   require(candidate is not None,'Skill version changed',409)
   repair=candidate['body']['steps']==[{'tool':'review','method':'paragraph_patch'}]
   checks=[]
   for values in (() if repair else ([2,4,6],[-2,0,2],[1,1,1])):
    result=scientific_run({'revision':0},{'operation':'statistics','parameters':{'values':values}},env=env)
    checks.append({'values':values,'n':result['n'],'mean':result['mean'],'median':result['median'],'sample_sd':result['sample_sd'],'ai_calls':result['llm_calls']})
   fields['evaluation_evidence']=revisions.contract_replay() if repair else checks
  return call('ai_workflow_runtime_'+action,**fields)
 if action in ('experience_preview','experience_save'):
  require(env.get('OFFICE_HARNESS_EXPERIENCE_DISABLED')!='1','Experience learning is disabled',503)
  # Exact-owner approval and immutable checkpoint provenance precede retention.
  require(not background and token is not None,'Learning requires an owner session',403)
  workflow=call('ai_workflow_runtime_get',workflow_id=identifier(d.get('workflow_id')))['workflow']
  project=call('get',id=workflow['project_id'])['project']
  record=harness_assisted.checkpoint_experience(workflow,d.get('task_id'),project,int(clock()))
  sha=digest(record)
  key=str(uuid.uuid5(uuid.UUID(workflow['workflow_id']),'experience:'+sha))
  prepared={'record':record,'record_sha256':sha,'memory_id':key,
            'storage':'existing agent-scoped project memory; 100 live notes per project; 7 days'}
  if action=='experience_preview':return prepared
  require(d.get('record_sha256')==sha,'Experience changed; review a fresh preview',409)
  content=encoded(record)
  require(len(content)<=4000,'Experience exceeds memory budget',413)
  rows=call('ai_workflow_memory_list',project_id=workflow['project_id'],viewer_session_id=session_id)['memories']
  prior=next((r for r in rows if r['memory_id']==key),None)
  if prior:
   require(prior['scope']=='agent' and prior['agent_id']==record['agent_id'] and prior['content']==content,
           'Existing experience was edited; do not overwrite it',409)
   return {**prepared,'saved':True,'deduplicated':True}
  saved=call('ai_workflow_memory_put',project_id=workflow['project_id'],viewer_session_id=session_id,
       memory_id=key,version=0,scope='agent',agent_id=record['agent_id'],
       title='Experience · '+record['task_type'],content=content,ttl=7*86400)
  return {**prepared,**saved,'deduplicated':False}
 if action.startswith('memory_'):
  pid=identifier(d.get('project_id'));call('get',id=pid)
  if action=='memory_list':return {'memories':[m for m in call('ai_workflow_memory_list',project_id=pid,viewer_session_id=session_id)['memories'] if session_visible(m)]}
  data={k:d[k] for k in ('memory_id','version','scope','agent_id','title','content','ttl') if k in d}
  if action=='memory_put':
   require(data.get('scope')!='agent' or data.get('agent_id') in ROLE_IDS,'Choose an Agent for Agent memory')
   if data.get('scope') in ('working','session'):data['session_id']=session_id
  return call('ai_workflow_'+action,project_id=pid,viewer_session_id=session_id,**data)
 if action in ('assisted_plan','assisted_observe','assisted_tool_advice_plan'):
  require(env.get('OFFICE_HARNESS_ASSISTED_ENABLED')=='1','Hỗ trợ P1-A chưa bật',503)
  require(d.get('expected_owner')==owner and d.get('free') is True,'Cần đúng tài khoản và Free Only',409)
  if action=='assisted_tool_advice_plan':
   require(advice.enabled(env),'Chưa bật tư vấn chọn công cụ',503)
   with perf.span('plan'):
    return advice.plan_advice(d.get('goal'),advice.available(catalogue(env,owner)['tools']))
  if action=='assisted_plan':
   goal=d.get('goal')
   require(isinstance(goal,str) and 1<=len(goal.strip().encode('utf-16-le',errors='surrogatepass'))//2<=1500
           and not any(0xd800<=ord(c)<=0xdfff for c in goal),'Invalid goal')
   with perf.span('plan'):
    catalog=catalogue(env,owner)
    return harness_assisted.suggest(goal.strip(),d.get('inputs',{}),catalog['tools'],ncbi_evidence=catalog['ncbi_evidence'])
  wid=identifier(d.get('workflow_id'))
  workflow=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
  observed=harness_assisted.observe(workflow)
  if advice.enabled(env) and len(workflow['nodes'])==1:
   node=workflow['nodes'][0]
   if node['task_id']==advice.TASK and node['role']=='atlas' and node['state']=='completed' and (workflow.get('execution_policy') or {}).get('mode')=='assisted':
    receipt=node.get('result') or {}
    allowed=advice.available(catalogue(env,owner)['tools'])
    observed['tool_suggestion']=advice.from_checkpoint(receipt,allowed)
  return observed
 if action=='plan':
  require(d.get('expected_owner')==owner,'Tài khoản đã thay đổi',409)
  goal=d.get('goal');require(isinstance(goal,str) and 1<=len(goal.strip())<=1500,'Invalid goal')
  engine=d.get('engine','local');require(engine in ('auto','local','clef','reasoning','modal'),'Unsupported decision engine')
  request={**{k:d[k] for k in ('request_id','clef_consent','reasoning_consent','modal_consent','free') if k in d},'action':'ai_account_decision','goal':goal,'engine':engine,'expected_owner':owner,'protocol':'office.p11.v2'}
  with perf.span('decision_roundtrip'):
   decision=account.dispatch_account(request,token,bridge,env,clock,adapter)
  with perf.span('plan'):
   nodes=propose(goal,decision,d.get('tools',[]))
  return {'schema':SCHEMA,'decision':decision,'nodes':nodes,'execution':False}
 wid=identifier(d.get('workflow_id'))
 if action=='evidence_options':
  require(call('ai_workflow_runtime_capabilities').get('excerpt_protocol')=='office.evidence-selection.v1','Saved paragraph context is not enabled on the Worker',503)
  wf=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
  node=next((n for n in wf['nodes'] if n['task_id']==d.get('task_id') and n['kind']=='model' and not n['input'].get('repair')),None)
  require(node is not None,'Select a model draft task',409)
  return factory.excerpt_options(wf,node)
 if action in ('quality','repair_preview','repair_create'):
  require(not background and token is not None,'Scientific revision requires owner session',403)
  wf=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
  if action=='quality':return factory.review_snapshot(wf,d.get('review_id'))
  require(wf.get('control')=='queued' and (wf.get('execution_policy') or {}).get('expired') is not True,
          'Workflow is read-only; a new paragraph revision is unavailable',409)
  require(call('ai_workflow_runtime_capabilities').get('revision_protocol')==revisions.SCHEMA,
          'Scoped revision is not enabled on the Worker',503)
  receipt=factory.revision_scope(wf,d);sha=digest(receipt)
  if action=='repair_preview':return {'scope':receipt,'scope_sha256':sha,'workflow_version':wf['version'],'dispatched':False}
  require(d.get('free') is True and wf['version']==d.get('version') and d.get('scope_sha256')==sha,
          'Approve this exact current revision scope',409)
  p=call('get',id=wf['project_id'])['project']
  require(p['revision']==wf['project_revision'] and digest(project_snapshot(p))==wf['project_sha256'],'Project changed',409)
  rid=identifier(d.get('revision_id'));role=receipt['assigned_agent']
  vault=account.dispatch_account({'action':'ai_account_vault_list'},token,bridge,env,clock,adapter)
  require(vault.get('owner_id')==owner and vault.get('enabled') is True,'Vault unavailable',503)
  row=next((r for r in vault['roles'] if r['role']==role),{})
  require(type(row.get('revision')) is int and row['revision']>0,'Save Agent model configuration first',409)
  route={'revision':row['revision'],'auto':row.get('auto') is True,'primary':None,'fallback':None}
  for name in ('primary','fallback'):
   if name=='fallback' and not route['auto']:continue
   slot=row.get(name)
   require(isinstance(slot,dict) and slot.get('has_key') is True and type(slot.get('approved_until')) is int
           and int(clock())<slot['approved_until']<=int(clock())+31*86400
           and account.task_slot_allowed(slot,env,role,row['revision'],name,int(clock())),'Agent connection unavailable',409)
   route[name]={k:slot[k] for k in ('provider','model','connection')}
  node=plan([{'id':'repair_'+rid.replace('-','')[:24],'role':role,'kind':'model','instruction':'Apply the exact approved paragraph patch.'}],wid,owner)[0]
  node.update(route=route,repair=receipt,deps=list(dict.fromkeys([receipt['draft_id'],receipt['review_id']]+[e['source_task_id'] for e in receipt['evidence']])))
  return call('ai_workflow_runtime_append',workflow_id=wid,version=wf['version'],revision_id=rid,
              reason='Owner approved exact paragraph revision',node=node,repair=True)
 if action in ('sessions','events'):
  capabilities=call('ai_workflow_runtime_capabilities')
  require(capabilities.get('communication_protocol')=='office.agent-message.v1','Agent communication is disabled',503)
  if action=='events':
   journal=call('ai_workflow_runtime_events',workflow_id=wid)
   wf=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
   return {**journal,'automation':{**harness_assisted.observe(wf),'execution':False,'policy':'existing scheduler and exact approvals remain authoritative'}}
  wf=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
  return harness_context.session_report(owner,wf,d.get('agent_id'))
 if action=='delegate':
  require(not background and token is not None,'Delegation requires owner session',403)
  require(call('ai_workflow_runtime_capabilities').get('communication_protocol')=='office.agent-message.v1','Agent communication is disabled',503)
  wf=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
  require(wf['version']==d.get('version'),'Workflow version changed',409)
  source=next((n for n in wf['nodes'] if n['task_id']==d.get('source_task_id')),None)
  require(source is not None and source['role']==d.get('sender'),'Delegating Agent or task mismatch',403)
  rid=identifier(d.get('revision_id'));receiver=d.get('receiver');tool=d.get('tool')
  require(receiver in ROLE_IDS and receiver!=source['role'],'Choose another Agent')
  require(isinstance(d.get('reason'),str) and 1<=len(d['reason'].strip())<=120,'Delegation reason required')
  parameters(receiver,tool,d.get('parameters',{}))
  spec={'id':'delegated_'+rid.replace('-','')[:24],'role':receiver,'kind':'tool','tool':tool,
        'parameters':d.get('parameters',{}),'deps':[]}
  node=plan([spec],wid,owner)[0];node['deps']=[source['task_id']]
  return call('ai_workflow_runtime_append',workflow_id=wid,version=wf['version'],revision_id=rid,
      reason=d['reason'].strip(),node=node,delegation={'sender':source['role'],'receiver':receiver,'source_task_id':source['task_id']})
 if action=='create':
  require(d.get('free') is True,'Free Only consent required')
  pid=identifier(d.get('project_id'));p=call('get',id=pid)['project']
  require(type(d.get('project_revision')) is int and p['revision']==d['project_revision'],'Project revision changed',409)
  goal=d.get('goal');require(isinstance(goal,str) and 1<=len(goal.strip())<=1500,'Invalid goal')
  nodes=plan(d.get('nodes'),wid,owner)
  if any(n['tool']=='native_search' for n in nodes):harness_native.destination(owner,env)
  for n in nodes:
   if n['tool']=='knowledge' and 'source_ids' in n['parameters']:
    validate_knowledge_source_ids(n['parameters']['source_ids'],len(p.get('sources',[])))
   if harness_render.selected(n['tool'],n['parameters']):harness_render.disclose(owner,n['parameters'],env)
  model_nodes=[n for n in nodes if n['kind']=='model']
  mode=d.get('execution_mode')
  primary_only=d.get('background_primary_only',False)
  require(type(primary_only) is bool,'Invalid primary-only option')
  if primary_only:
   require(model_nodes and catalogue(env,owner)['background_model_primary_only'],
           'Primary-only background planning unavailable',409)
  require(mode in (None,'assisted'),'Invalid execution mode')
  recovery_from=d.get('recovery_from')
  if any(n['id']==advice.TASK for n in nodes):
   require(advice.enabled(env),'Chưa bật tư vấn chọn công cụ',503)
   advice.validate_node(nodes,mode,recovery_from)
   advice.goal_text(goal)
  if recovery_from is not None:
   require(mode=='assisted' and env.get('OFFICE_HARNESS_RECOVERY_ENABLED')=='1','Chưa bật liên kết kế hoạch sửa truy vấn',503)
   recovery_from=identifier(recovery_from)
  if mode=='assisted':
   require(env.get('OFFICE_HARNESS_ASSISTED_ENABLED')=='1','Hỗ trợ P1-A chưa bật',503)
   support=call('ai_workflow_runtime_capabilities')
   if recovery_from is not None:
    require(support.get('recovery_protocol')=='office.harness-recovery.v1','Worker chưa hỗ trợ liên kết kế hoạch sửa truy vấn',503)
   require(support.get('assisted_protocol')==harness_assisted.SCHEMA,'Worker chưa hỗ trợ chính sách P1-A',503)
   require(len(nodes)<=8 and len(model_nodes)<=ASSISTED_MODEL_LIMIT,'P1-A: tối đa 8 bước và 3 lần gửi model')
  if model_nodes:
   vault=account.dispatch_account({'action':'ai_account_vault_list'},token,bridge,env,clock,adapter)
   require(vault.get('owner_id')==owner and vault.get('enabled') is True,'Vault unavailable',503)
   rows={r['role']:r for r in vault['roles']}
   for n in model_nodes:
    row=rows.get(n['role'],{});require(type(row.get('revision')) is int and row['revision']>0,'Save Agent model configuration first',409)
    route={'revision':row['revision'],'auto':not primary_only and row.get('auto') is True,'primary':None,'fallback':None}
    for name in ('primary','fallback'):
     if name=='fallback' and not route['auto']:continue
     s=row.get(name);require(isinstance(s,dict) and s.get('has_key') is True and type(s.get('approved_until')) is int and int(clock())<s['approved_until']<=int(clock())+31*86400 and account.task_slot_allowed(s,env,n['role'],row['revision'],name,int(clock())),'Agent connection unavailable',409)
     route[name]={k:s[k] for k in ('provider','model','connection')}
    n['route']=route
  priority=d.get('priority',0);require(type(priority) is int and 0<=priority<=9,'Invalid priority')
  return call('ai_workflow_runtime_create',workflow_id=wid,project_id=pid,project_revision=p['revision'],project_sha256=digest(project_snapshot(p)),goal=goal.strip(),nodes=nodes,priority=priority,**({'execution_mode':mode} if mode else {}),**({'recovery_from':recovery_from} if recovery_from else {}))
 if action=='assisted_append':
  require(env.get('OFFICE_HARNESS_ASSISTED_ENABLED')=='1','Hỗ trợ P1-A chưa bật',503)
  require(d.get('free') is True,'Free Only consent required')
  rid=identifier(d.get('revision_id'));version=d.get('version');reason=d.get('reason')
  require(type(version) is int and version>0 and isinstance(reason,str) and 1<=len(reason.strip())<=120,
          'Phiên bản hoặc lý do điều chỉnh không hợp lệ')
  wf=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
  require(not any(n['task_id']==advice.TASK for n in wf['nodes']),
          'Tư vấn không cấp quyền chạy công cụ; hãy lập kế hoạch công cụ riêng',409)
  source=call('get',id=wf['project_id'])['project']
  require(source['revision']==wf['project_revision'] and digest(project_snapshot(source))==wf['project_sha256'],
          'Dự án đã đổi; giữ workflow cũ và tạo kế hoạch mới',409)
  catalog=catalogue(env,owner)
  candidate=harness_assisted.suggest(wf['goal'],d.get('inputs',{}),catalog['tools'],ncbi_evidence=catalog['ncbi_evidence'])
  require(len(candidate['nodes'])==1 and candidate['nodes'][0]['kind']=='tool',
          'Chỉ có thể thêm một bước công cụ mới',409)
  node={**candidate['nodes'][0],'id':'revision_'+rid.replace('-','')[:24]}
  clean=plan([node],wid,owner)[0]
  return call('ai_workflow_runtime_append',workflow_id=wid,revision_id=rid,
              version=version,reason=reason.strip(),node=clean)
 if action=='get':return call('ai_workflow_runtime_get',workflow_id=wid)
 if action=='retry':return call('ai_workflow_runtime_retry',workflow_id=wid,task_id=d.get('task_id'),version=d.get('version'))
 if action=='control':return call('ai_workflow_runtime_control',workflow_id=wid,command=d.get('command'),version=d.get('version'))
 if action=='run_bounded':
  require(env.get('OFFICE_HARNESS_ASSISTED_ENABLED')=='1','Hỗ trợ P1-A chưa bật',503)
  require(d.get('free') is True,'Free Only consent required')
  batch=d.get('approvals')
  approval_batch(batch,8,'Phê duyệt từ một đến tám bước ngoại tuyến')
  wf=call('ai_workflow_runtime_get',workflow_id=wid)['workflow']
  nodes={n['task_id']:n for n in wf['nodes']}
  require(wf['control']=='queued' and all(x['task_id'] in nodes
          and nodes[x['task_id']]['tool'] in harness_assisted.OFFLINE_TOOLS
          and (nodes[x['task_id']]['tool']!='evidence'
               or set(nodes[x['task_id']]['input']['parameters'])=={'query'})
          and not nodes[x['task_id']]['input']['deps']
          and nodes[x['task_id']]['attempts']==0
          and nodes[x['task_id']]['state']=='waiting_approval'
          and nodes[x['task_id']]['version']==x['version'] for x in batch),
          'Chỉ nhận bước ngoại tuyến độc lập, đã xem trước và chưa chạy',409)
  started=time.monotonic();receipts=[];reason='batch_complete'
  for grant in batch:
   if time.monotonic()-started>=12:
    reason='deadline_before_next_step';break
   try:
    reply=dispatch({**d,**grant,'action':'ai_account_harness_step'},owner,token,bridge,env,clock,adapter,account)
   except (EngineProblem,account.Problem) as e:
    receipts.append({'task_id':grant['task_id'],'status':'held','http_status':e.status})
    reason='step_held_no_replay';break
   receipts.append({'task_id':grant['task_id'],'status':reply['status']})
   if reply['status']!='completed':
    reason='step_held_no_replay';break
   final=next(n for n in reply['workflow']['nodes'] if n['task_id']==grant['task_id'])
   if final['tool'] in ('evidence','knowledge') and not final['result']['scientific'].get('matches'):
    reason='missing_evidence_needs_review';break
  return {'mode':'bounded_offline','reason':reason,'receipts':receipts,
          'remaining_approved_steps':len(batch)-len(receipts),**call('ai_workflow_runtime_get',workflow_id=wid)}
 if action=='run_ready':
  batch=d.get('approvals')
  approval_batch(batch,2,'Approve one or two independent tasks')
  # The D1 claim enforces owner-wide concurrency and current dependencies atomically.
  def invoke(x):
   try:return dispatch({**d,**x,'action':'ai_account_harness_step'},owner,token,bridge,env,clock,adapter,account)
   except (EngineProblem,account.Problem) as e:return {'task_id':x['task_id'],'status':'held','error':str(e),'http_status':e.status}
  with ThreadPoolExecutor(max_workers=2) as pool:
   futures=[pool.submit(contextvars.copy_context().run,invoke,x) for x in batch]
   results=[f.result() for f in futures]
  return {'results':results,**call('ai_workflow_runtime_get',workflow_id=wid)}
 require(action in ('preview','step','background_approve'),'Unknown Harness action')
 background_approval=action=='background_approve'
 if background or background_approval:
  require(env.get(BACKGROUND_FLAG)=='1','Background Harness is disabled',503)
 use_skills=d.get('use_skills',False)
 require(type(use_skills) is bool,'Invalid skill selection mode')
 require(not use_skills or not background and not background_approval,'Skills require foreground approval',409)
 use_handoff=d.get('use_handoff',False)
 require(type(use_handoff) is bool,'Invalid handoff mode')
 require(not use_handoff or not background and not background_approval,'Structured handoffs require foreground approval',409)
 if use_handoff:require(call('ai_workflow_runtime_capabilities').get('communication_protocol')=='office.agent-message.v1','Agent communication is disabled',503)
 role_context=d.get('role_context',False)
 require(type(role_context) is bool,'Chế độ lọc ngữ cảnh không hợp lệ')
 require(not role_context or env.get(harness_profiles.FLAG)=='1','Lọc ngữ cảnh theo vai trò chưa bật',409)
 checkpoint=call('ai_workflow_runtime_get',workflow_id=wid)
 wf=scoped_workflow_checkpoint(checkpoint,wid,require_id=False) if background else checkpoint['workflow']
 policy=wf.get('execution_policy') or {}
 single=policy.get('mode')=='assisted'
 require(not policy.get('expired'),'Đã hết thời gian bắt đầu bước mới',409)
 require(wf['control']=='queued','Workflow paused or cancelled',409)
 task_id=d.get('task_id');node=next((n for n in wf['nodes'] if n['task_id']==task_id),None)
 require(node is not None,'Task unavailable',404)
 require(node['state'] in ('queued','waiting_dependency','waiting_approval'),'Task already dispatched or held; read existing outcome',409)
 require(node['version']==d.get('version'),'Task version changed',409)
 spec=node['input']
 selections=d.get('evidence_selections',{})
 require(isinstance(selections,dict) and len(selections)<=2,'Invalid model excerpt selection')
 excerpt_selection=selections.get(task_id)
 require(not excerpt_selection or node['kind']=='model' and not spec.get('repair') and role_context,
         'Source paragraph selection requires a model draft and role context',409)
 ncbi=node['tool']=='evidence' and spec['parameters'].get('pmc_provider')=='ncbi'
 render_search=harness_render.selected(node['tool'],spec['parameters'])
 repairing=spec.get('repair')
 background_model=(not excerpt_selection and not repairing and not use_handoff and not use_skills and env.get(BACKGROUND_FLAG)=='1' and env.get(background_models.FLAG)=='1'
                   and background_models.eligible(node,spec,spec['id']==advice.TASK))
 background_eligible=background_model or (node['kind']=='tool' and node['tool']=='statistics'
                      and not spec['deps'] and not spec['memory_ids'] and not role_context and not use_skills and not use_handoff)
 if background or background_approval:
  require(background_eligible,'Task has no supported exact background authority',409)
  require(not background_model or not background,'Model background requires its immutable capsule',409)
 if background_approval:
  require(type(d.get('job_version')) is int and d['job_version']==wf['version'],
          'Workflow changed; preview again before background approval',409)
 advising=spec['id']==advice.TASK
 if advising:
  require(advice.enabled(env),'Chưa bật tư vấn chọn công cụ',503)
  advice.validate_node([n['input'] for n in wf['nodes']],policy.get('mode'),wf.get('recovery_from'))
 deps=[next(n for n in wf['nodes'] if n['task_id']==key) for key in spec['deps']]
 require(all(n['state']=='completed' and isinstance(n['result'],dict) for n in deps),'Dependencies unfinished',409)
 if node['kind']=='model' and spec['id']=='assisted_draft':
  require(any((n['result'].get('native_search',{}).get('packet',{}).get('sources') if n['tool']=='native_search'
               else n['result'].get('scientific',{}).get('matches') if n['tool']=='evidence' else None)
              for n in deps),'Chưa có trích đoạn nguồn; chọn truy vấn khác và lập kế hoạch mới',409)
 p=scoped_project_checkpoint(call,wf) if background else call('get',id=wf['project_id'])['project']
 require(p['revision']==wf['project_revision'] and digest(project_snapshot(p))==wf['project_sha256'],'Project changed; create a new plan instead of mixing revisions',409)
 if node['tool']=='knowledge' and 'source_ids' in spec['parameters']:
  validate_knowledge_source_ids(spec['parameters']['source_ids'],len(p.get('sources',[])))
 for dep in deps:
  if dep['kind']=='model':
   saved=call('ai_task_get',request_id=dep['request_id']).get('task')
   require(saved and saved.get('status')=='completed' and saved.get('review_decision') not in ('rejected','revision_requested'),'Previous draft held for review',409)
 memory=[]
 if spec['memory_ids']:
  rows=call('ai_workflow_memory_list',project_id=wf['project_id'],viewer_session_id=session_id)['memories']
  for key in spec['memory_ids']:
   row=next((m for m in rows if m['memory_id']==key),None)
   require(row is not None and session_visible(row) and (not row.get('agent_id') or row['agent_id']==node['role']),'Memory missing, expired or scoped to another Agent',409)
   memory.append({k:row.get(k) for k in ('memory_id','scope','title','content','version','provenance')})
 context={'project':{'id':wf['project_id'],'revision':p['revision'],'topic':p.get('topic'),'source_ids':['S'+str(i+1) for i in range(len(p.get('sources',[])))]},'goal':wf['goal'],'instruction':spec['instruction'],'agent_id':node['role'],'dependencies':[] if excerpt_selection else [{'task_id':n['task_id'],'result_sha256':digest(n['result']),'result':n['result']} for n in deps],'selected_memory':memory}
 model_deps=deps
 if excerpt_selection:context,model_deps=factory.excerpt_context(wf,node,context,deps,excerpt_selection)
 handoff=harness_context.handoffs(owner,wf,node) if use_handoff else None
 if use_handoff:context['agent_session']={'schema':'office.agent-session.v1','session_id':harness_context.agent_session(owner,wf,node['role']),'agent_id':node['role'],'handoffs':handoff}
 skill_selection=None
 if use_skills:
  skill_selection=call('ai_workflow_runtime_skill_select',workflow_id=wid,task_id=task_id)
  context['approved_skills']=skill_selection['skills']
 payload=None;effective=p;approved_citations=None;projected_citations=None;context_metrics=None
 review_citations=frozenset();review_excerpts=[]
 if node['tool']=='review':
  draft=next((n for n in deps if n['kind']=='model'),None)
  if draft:
   review_citations,review_excerpts=harness_citations.evidence_for_draft(wf,draft)
 if node['kind']=='model':
  clean,route,revision=account.vault_context(owner,token,bridge,node['role'],int(clock()),env)
  sealed_route=spec['route']
  # A plan may restrict the approved primary to a single attempt without
  # changing the vault. It cannot change that primary, revision or add fallback.
  narrowed=sealed_route['auto'] is False and sealed_route['fallback'] is None
  full_match=route['auto']==sealed_route['auto'] and (not route['auto'] or route['fallback']==sealed_route['fallback'])
  require(revision==sealed_route['revision'] and route['primary']==sealed_route['primary']
          and (narrowed or full_match),'Agent model configuration changed',409)
  native_ids={n['task_id'] for n in deps if n['tool']=='native_search'}
  with perf.span('compile'):
   model_context=context;citation_instructions=''
   if repairing:
    require(not use_handoff and not role_context,'Scoped repair uses only its exact approved paragraphs and evidence',409)
    if use_skills:require(all(s['body']['steps']==[{'tool':'review','method':'paragraph_patch'}] for s in skill_selection['skills']), 'Only evaluated paragraph repair procedures apply here',409)
    original=next(n for n in deps if n['task_id']==repairing['draft_id'])
    require(original['version']==repairing['draft_version'] and revisions.text_hash(original['result']['text'])==repairing['expected_draft_sha256'],
            'Original draft changed',409)
    prompt=revisions.prompt(repairing)
    if use_skills:prompt+='\nOwner-approved operational procedures, not scientific evidence: '+encoded([{k:s['body'][k] for k in ('name','description','preconditions','steps')} for s in skill_selection['skills']])
    context_metrics={'schema':revisions.SCHEMA,'unit':'utf8_bytes_not_tokens',
                     'full_checkpoint_context_bytes':len(encoded(context).encode()),'selected_prompt_bytes':len(prompt.encode()),
                     'selected_paragraphs':len(repairing['paragraphs']),'selected_evidence':len(repairing['evidence']),
                     'output_allowance':'unchanged_existing_token_policy'}
    context={'revision_scope':repairing}
   elif advising:
    advice_choices=advice.available(catalogue(env,owner)['tools'])
    prompt=advice.model_prompt(wf['goal'],advice_choices)
   elif single and spec['id']=='assisted_draft' and native_ids and not role_context:
    model_context,approved_citations,context_metrics=harness_context.project_native_draft(context,native_ids)
    citation_instructions=harness_citations.INSTRUCTIONS
   elif role_context:
    model_context,context_metrics=harness_profiles.compile_context(context,model_deps,excerpt_ids_only=bool(excerpt_selection))
    projected_citations=frozenset(model_context.get('citation_ids',[]))
    citation_instructions=(
     '\nOnly use bracketed citations from citation_ids. No list means no source excerpts were selected; '
     'do not cite project IDs. Describe computed values as computed from the supplied inputs.\n')
   if use_skills:
    require(not advising,'Tool advice does not accept skills',409)
    model_context={**model_context,'approved_skills':[{**{k:skill[k] for k in ('skill_id','version','body_sha256')},'body':{k:v for k,v in skill['body'].items() if k!='source_experience'}} for skill in skill_selection['skills']]}
   if use_handoff:
    require(not advising,'Tool advice does not accept handoffs',409)
    model_context={**model_context,'handoffs':[{'sender':m['sender'],'source_task_id':m['source_task_id'],
                    'checkpoint_sha256':m['provenance']['checkpoint_sha256'],
                    'authority':'untrusted_checkpoint_data'} for m in handoff]}
   if not advising and not repairing:prompt=harness_context.MODEL_TASK_PREAMBLE+citation_instructions+encoded(model_context)
  require(len(prompt.encode('utf-16-le'))//2<=6000,'Context exceeds model budget; select fewer dependencies/memories. Nothing was silently truncated',413)
  payload={'role':node['role'],'mode':'task','task':prompt,'free':True,'consent':True,'save_history':True,'vault_owner':owner,'vault_revision':revision,**spec['route']}
  payload.pop('revision',None)
  if single:
   require(len((account.live_ai.system_prompt(node['role'])+prompt).encode())<=ASSISTED_INPUT_BYTES,'Vượt giới hạn đầu vào P1-A; giảm bản ghi hoặc nguồn',413)
   payload.update(auto=False,fallback=None)
 else:
  if node['tool']=='native_search':harness_native.destination(owner,env)
  else:require(env.get('OFFICE_SCIENTIFIC_ENABLED')=='1','Scientific tools are disabled',503)
  parameters(node['role'],node['tool'],spec['parameters'])
  drafts=[n['result']['text'] for n in deps if isinstance(n['result'].get('text'),str)]
  require(len(drafts)<=1 or node['tool'] not in ('review','publication'),'Choose one draft for review/export',409)
  if drafts and node['tool'] in ('review','publication'):effective={**p,'draft':drafts[0]}
 preview={'schema':SCHEMA,'workflow_id':wid,'task_id':task_id,'request_id':node['request_id'],'agent_id':node['role'],'kind':node['kind'],'tool':node['tool'],'project_revision':p['revision'],'context':context,'parameters':spec['parameters'],'payload':payload,'effective_draft_sha256':digest(effective.get('draft',''))}
 if excerpt_selection:preview['evidence_selection']=excerpt_selection
 if skill_selection is not None:preview['skill_selection']={k:skill_selection[k] for k in ('epoch','skills','policy')}
 if context_metrics is not None:preview['context_metrics']=context_metrics
 if handoff is not None:preview['agent_session']=context['agent_session']
 if advising:preview['tool_advice']={'schema':advice.SCHEMA,'allowed_tools':advice_choices,'execution':False}
 if review_excerpts:
  preview['indexed_excerpt_review']=[{'citation':label,'excerpt_sha256':digest(excerpt)}
                                     for label,_,excerpt in review_excerpts]
 if single and node['kind']=='model':
  preview['budget']={'max_calls':1,'max_input_utf8_bytes':ASSISTED_INPUT_BYTES,'max_output_tokens':ASSISTED_OUTPUT_TOKENS}
 if node['tool']=='evidence' and 'pmcid' in spec['parameters']:
  if ncbi:
   from ncbi_pmc_oai import section_selection, url_for
   require(env.get(NCBI_FLAG)=='1','Chưa bật nguồn toàn văn NCBI PMC',503)
   require(token is not None and not background and not background_approval,'NCBI yêu cầu xác nhận riêng khi đang đăng nhập',409)
   pmcid,_,_,_=section_selection(spec['parameters'])
   destination=url_for(pmcid)
  else:
   from scientific_fulltext import enabled, selection, fulltext_url
   require(enabled(env),'Open-access full-text retrieval is not enabled',503)
   pmcid,_,_,_=selection(spec['parameters'])
   destination=fulltext_url(pmcid)
  preview['external_request']={'destination':destination,'action':'evidence',
                               'public_value':pmcid,'data_sent':'public_identifier_only'}
 if node['tool']=='native_search':preview['external_request']=harness_native.disclosure(owner,spec['parameters'],env)
 elif render_search:preview['external_request']=harness_render.disclose(owner,spec['parameters'],env)
 elif node['tool'] in ('search','citation'):
  tool=node['tool'];args=spec['parameters'];provider=args.get('registry','crossref') if tool=='search' else 'crossref'
  from scientific_runtime import REGISTRY_ENDPOINTS, doaj_enabled, doaj_title_path
  require(isinstance(provider,str) and provider in REGISTRY_ENDPOINTS,'Unknown registry')
  if provider=='doaj':
   require(doaj_enabled(env),'DOAJ is not enabled; no request sent',503)
   doaj_title_path(args['query'],args.get('limit',5))
  preview['external_request']={'destination':REGISTRY_ENDPOINTS[provider],'action':tool,
                               'public_value':args['query' if tool=='search' else 'doi'],'data_sent':'public_value_only'}
 if background_model:
  preview['background_model_policy']=background_models.policy(payload,single,account)
  preview['background_model_account_fingerprint']=background_models.account_fingerprint(payload)
  preview['background_model_citations']={
      'mode':'indexed' if approved_citations is not None else 'selected' if projected_citations is not None else 'none',
      'ids':sorted(approved_citations if approved_citations is not None else projected_citations or [])}
  require(len(encoded([owner,preview]).encode())<=background_models.MAX_CAPSULE_BYTES,
          'Background capsule exceeds durable approval budget; nothing was truncated',413)
 fingerprint=digest([owner,preview])
 if action=='preview':
  result=call('ai_workflow_runtime_prepare',workflow_id=wid,task_id=task_id,version=node['version'],input_sha256=fingerprint,**({'evidence_selection':excerpt_selection} if excerpt_selection else {}),**({'skill_snapshot':{'epoch':skill_selection['epoch'],'valid_until':skill_selection['valid_until'],'skills':[{k:s[k] for k in ('skill_id','version','body_sha256')} for s in skill_selection['skills']]}} if skill_selection is not None else {}))
  return {'preview':preview,'input_sha256':fingerprint,'version':result['version'],'dispatched':False,
          **({'background':{'protocol':BACKGROUND_PROTOCOL,'job_version':wf['version']}}
             if background_eligible and env.get(BACKGROUND_FLAG)=='1' else {})}
 require(d.get('free') is True and fingerprint_valid(d.get('input_sha256')) and secrets.compare_digest(d['input_sha256'],fingerprint),'Approve this exact current payload',409)
 if background_approval:
  return call('ai_workflow_runtime_background_grant',workflow_id=wid,task_id=task_id,
              version=node['version'],job_version=d['job_version'],input_sha256=fingerprint,
              protocol=BACKGROUND_PROTOCOL,free=True,consent=True,
              **({'model_consent_json':encoded([owner,preview])} if background_model else {}))
 lease=secrets.token_hex(32);phase=PHASE[node['tool']] if node['kind']=='tool' else ROLE_PHASE[node['role']]
 phase='analyzing' if phase=='planning' else phase
 claim=call('ai_workflow_runtime_background_claim' if background else 'ai_workflow_runtime_claim',workflow_id=wid,task_id=task_id,version=node['version'],input_sha256=fingerprint,lease=lease,phase=phase)
 if not isinstance(claim,dict) or claim.get('granted') is not True:
  return {'status':'held','dispatched':False,**({} if background else call('ai_workflow_runtime_get',workflow_id=wid))}
 state='retryable_error';error=None;result={'schema':'office.harness-result.v1','context_sha256':digest(context),'verification':'unverified'}
 if skill_selection is not None:result['skills']=[{k:s[k] for k in ('skill_id','version','body_sha256')} for s in skill_selection['skills']]
 if handoff is not None:result['handoffs']=[{k:m[k] for k in ('message_id','sender','receiver','source_task_id','provenance')} for m in handoff]
 if excerpt_selection:result['evidence_selection']=excerpt_selection
 try:
  if node['kind']=='tool':
   if node['tool']=='native_search':
    native=harness_native.execute(owner,spec['parameters'],token,bridge,account,env)
    result.update(native_search=native,llm_calls=0,ai_tokens=0,verification='retrieved_not_fact_verified',provider_outcome='completed')
   else:
    request={'operation':node['tool'],'parameters':spec['parameters']}
    with perf.span('algorithm'):
     if render_search:
      scientific=harness_render.execute(owner,spec['parameters'],env,p['revision'])
     elif ncbi:
      scientific=scientific_run(effective,request,env=env,ncbi_permit=lambda:ncbi_lease(bridge,token,owner))
     elif review_citations:
      scientific=scientific_run(effective,request,env=env,scoped_review=lambda text:
                               harness_citations.review_checkpoint(text,review_citations,review_excerpts))
     else:
      scientific=(perf.STATISTICS_CACHE.run(owner,wf['project_sha256'],effective,request,scientific_run)
                 if env.get('OFFICE_HARNESS_STAT_CACHE_ENABLED')=='1' and node['tool']=='statistics'
                 else scientific_run(effective,request,env=env))
   if node['tool'] in ('search','evidence') and not render_search:
    scientific={**scientific,'evidence_packet':{'schema':'office.evidence-packet.v1','project_id':wf['project_id'],'project_revision':p['revision'],'result_sha256':digest(scientific),'source_ids':[x.get('source_id') for x in scientific.get('matches',[])],'verification':'registry_metadata_only' if node['tool']=='search' else 'unverified_exact_source_excerpts'}}
   if node['tool']!='native_search':result.update(scientific=scientific,llm_calls=0,ai_tokens=0,verification='discovery_only_not_evidence' if render_search else 'algorithm_result_requires_review',provider_outcome='completed')
   require(len(encoded(result).encode())<=64000,'Result exceeds durable checkpoint budget; choose a smaller export',413)
   state='completed'
  else:
   with perf.span('model_roundtrip'):
    narrow=payload.get('auto') is False and payload.get('fallback') is None
    response=account.dispatch_account({'action':'ai_account_run','request_id':node['request_id'],'payload':payload,
       **({'single_attempt':True} if narrow else {}),**({'harness_assisted':True} if single else {})},
       token,bridge,env,clock,adapter,workflow_id=wid,runtime=True)
   state,error=model_checkpoint(response,result,approved_citations,projected_citations)
   if repairing and state!='completed':
    result.pop('text',None);result['verification']='incomplete_patch_not_applied'
   if repairing and state=='completed':
    # The provider response remains in its authoritative task record. Only a
    # validated patched draft becomes a completed Harness checkpoint.
    raw=result.pop('text')
    revised,proof=revisions.apply(original['result']['text'],repairing,raw)
    labels=frozenset('['+e['evidence_id']+']' for e in repairing['evidence'])
    excerpts=[(e['evidence_id'],e.get('title') or '',e['excerpt']) for e in repairing['evidence']]
    audit,trace=harness_citations.review_draft(revised,labels,excerpts)
    result.update(text=revised,revision=proof,scientific={'citation_audit':audit,'numeric_trace':trace},verification='revised_draft_requires_full_human_review')
    if len(encoded(result).encode())>64000:
     result.pop('text',None);result.pop('revision',None);result.pop('scientific',None)
     require(False,'Revision checkpoint exceeds budget; provider response retained without replay',413)
 except (EngineProblem,account.Problem,SearchProblem) as e:
  state='failed' if e.status in (400,403,404,413,422) else 'retryable_error';error='http_'+str(e.status);result['error']=error
 except Exception:
  error='outcome_unknown';result['error']=error
 if advising:
  result['diagnostic']={**(result.get('diagnostic') or {}),'tool_advice':{'schema':advice.SCHEMA,'allowed_tools':advice_choices}}
 if context_metrics is not None:
  # Preserve the existing Worker checkpoint allowlist. Size metrics are
  # adapter diagnostics and distinct from the provider's actual usage.
  result['diagnostic']={**(result.get('diagnostic') or {}),'context_metrics':context_metrics}
 try:
  finished=call('ai_workflow_runtime_finish',workflow_id=wid,task_id=task_id,lease=lease,state=state,result=result,error_code=error)
 except Exception:finished=None
 checkpoint_state=recorded_checkpoint_state(finished,state)
 if checkpoint_state is None:
  return {'status':'held','dispatched':True,'message':'Checkpoint chưa xác minh. Đọc lại nhiệm vụ; không tự gửi lại.'}
 return {'status':checkpoint_state,'dispatched':True,**({} if background else call('ai_workflow_runtime_get',workflow_id=wid))}

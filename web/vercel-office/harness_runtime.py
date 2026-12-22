"""Unified execution adapter for the existing account gateway and D1 workflows.

Vercel memory is never a queue. Every effect follows a durable, exact-input claim.
Tools run algorithms; models remain explicit text-only calls through account_ai.
"""
import secrets,uuid
from harness_contract import (SCHEMA,STATES,ROLE_IDS,ROLE_INSTRUCTIONS,ROLE_PHASE,
    BACKGROUND_FLAG,BACKGROUND_PROTOCOL,public_tools,parameters,plan,require,identifier,digest)
from harness_checkpoint import (model_checkpoint,project_snapshot,recorded_checkpoint_state,
    scoped_project_checkpoint,scoped_workflow_checkpoint)
from harness_step import execute_step
from scientific_runtime import run as scientific_run,EngineProblem,validate_knowledge_source_ids
import harness_native
from search_gateway import ncbi_lease
import decision_engine
import harness_render
from ncbi_pmc_oai import FLAG as NCBI_FLAG
from office_diagnostics import log_failure
import harness_assisted
import harness_batch
import harness_learning
import harness_context
import harness_profiles
import harness_performance as perf
import harness_tool_advice as advice
import harness_background_model as background_models
import scientific_factory as factory
import scientific_revision as revisions
from token_policy import ASSISTED_MODEL_LIMIT

MUTATIONS={'create','preview','step','background_approve','run_ready','run_bounded','assisted_append','delegate','repair_create','retry','control','memory_put','memory_delete','experience_save'}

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
  log_failure('harness_background_outcome_unknown')
  error='outcome_unknown';result['error']=error
 if preview.get('context_metrics') is not None:
  result['diagnostic']={**(result.get('diagnostic') or {}),'context_metrics':preview['context_metrics']}
 try:
  finished=scoped('ai_workflow_runtime_finish',token_hash=None,workflow_id=candidate['workflow_id'],
                  task_id=candidate['task_id'],lease=lease,state=state,result=result,error_code=error)
 except Exception:finished=None
 checkpoint_state=recorded_checkpoint_state(finished,state)
 if checkpoint_state is None:log_failure('harness_background_checkpoint_unconfirmed')
 return {'status':checkpoint_state or 'held','dispatched':True}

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
 if action.startswith(('skill_','memory_')) or action in ('experience_preview','experience_save'):
  return harness_learning.dispatch(action,d,call,background=background,token=token,
      session_id=session_id,session_visible=session_visible,env=env,clock=clock,scientific_run=scientific_run)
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
 if action in ('run_bounded','run_ready'):
  def dispatch_step(grant):
   return dispatch({**d,**grant,'action':'ai_account_harness_step'},owner,token,bridge,env,clock,adapter,account)
  if action=='run_bounded':return harness_batch.run_bounded(d,wid,call,env,account,dispatch_step)
  return harness_batch.run_ready(d,wid,call,account,dispatch_step)
 return execute_step(action,d,wid,owner,token,bridge,env,clock,adapter,account,
     call=call,session_id=session_id,session_visible=session_visible,background=background,
     catalogue=catalogue,scientific_run=scientific_run,ncbi_lease=ncbi_lease)

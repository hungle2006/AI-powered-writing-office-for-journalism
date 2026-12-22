"""Single-step preview, exact approval, claim and checkpoint execution."""
import secrets

import harness_background_model as background_models
import harness_citations
import harness_context
import harness_native
import harness_performance as perf
import harness_profiles
import harness_render
import harness_tool_advice as advice
import scientific_factory as factory
import scientific_revision as revisions
from harness_checkpoint import (model_checkpoint,project_snapshot,recorded_checkpoint_state,
    scoped_project_checkpoint,scoped_workflow_checkpoint)
from harness_contract import (BACKGROUND_FLAG,BACKGROUND_PROTOCOL,PHASE,ROLE_PHASE,SCHEMA,
    digest,encoded,fingerprint_valid,parameters,require)
from ncbi_pmc_oai import FLAG as NCBI_FLAG
from office_diagnostics import log_failure
from scientific_runtime import EngineProblem,validate_knowledge_source_ids
from search_gateway import Problem as SearchProblem
from token_policy import ASSISTED_INPUT_BYTES,ASSISTED_OUTPUT_TOKENS


def execute_step(action,d,wid,owner,token,bridge,env,clock,adapter,account,*,
                 call,session_id,session_visible,background,catalogue,scientific_run,ncbi_lease):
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
  log_failure('harness_step_outcome_unknown')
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
  log_failure('harness_step_checkpoint_unconfirmed')
  return {'status':'held','dispatched':True,'message':'Checkpoint chưa xác minh. Đọc lại nhiệm vụ; không tự gửi lại.'}
 return {'status':checkpoint_state,'dispatched':True,**({} if background else call('ai_workflow_runtime_get',workflow_id=wid))}

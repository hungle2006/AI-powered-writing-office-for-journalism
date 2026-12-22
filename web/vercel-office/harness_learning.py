"""Harness skill, experience and project memory routes.

The caller owns the common feature and consent gates. The scoped bridge and
session visibility predicate are supplied by the runtime gateway.
"""
import json,uuid

import harness_assisted
import scientific_revision as revisions
from harness_contract import ROLE_IDS, require, identifier, encoded, digest
from scientific_runtime import EngineProblem


def dispatch(action,d,call,*,background,token,session_id,session_visible,env,clock,scientific_run):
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
 else:
  pid=identifier(d.get('project_id'));call('get',id=pid)
  if action=='memory_list':return {'memories':[m for m in call('ai_workflow_memory_list',project_id=pid,viewer_session_id=session_id)['memories'] if session_visible(m)]}
  data={k:d[k] for k in ('memory_id','version','scope','agent_id','title','content','ttl') if k in d}
  if action=='memory_put':
   require(data.get('scope')!='agent' or data.get('agent_id') in ROLE_IDS,'Choose an Agent for Agent memory')
   if data.get('scope') in ('working','session'):data['session_id']=session_id
  return call('ai_workflow_'+action,project_id=pid,viewer_session_id=session_id,**data)

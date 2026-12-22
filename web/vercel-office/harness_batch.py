"""Run approved Harness batches through the ordinary single-step dispatcher."""
import contextvars,time
from concurrent.futures import ThreadPoolExecutor

import harness_assisted
from harness_contract import approval_batch,require
from scientific_runtime import EngineProblem


def run_bounded(d,wid,call,env,account,dispatch_step):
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
   reply=dispatch_step(grant)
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

def run_ready(d,wid,call,account,dispatch_step):
 batch=d.get('approvals')
 approval_batch(batch,2,'Approve one or two independent tasks')
 # The D1 claim enforces owner-wide concurrency and current dependencies atomically.
 def invoke(x):
  try:return dispatch_step(x)
  except (EngineProblem,account.Problem) as e:return {'task_id':x['task_id'],'status':'held','error':str(e),'http_status':e.status}
 with ThreadPoolExecutor(max_workers=2) as pool:
  futures=[pool.submit(contextvars.copy_context().run,invoke,x) for x in batch]
  results=[f.result() for f in futures]
 return {'results':results,**call('ai_workflow_runtime_get',workflow_id=wid)}

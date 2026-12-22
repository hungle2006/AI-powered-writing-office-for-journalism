"""Project snapshots and durable checkpoint receipts shared by Harness paths."""
import json

import harness_citations
import harness_profiles
from harness_contract import require
from scientific_runtime import EngineProblem


def project_snapshot(p):
 return {k:p.get(k) for k in ('id','revision','topic','kind','draft','sources','scientific_records')}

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

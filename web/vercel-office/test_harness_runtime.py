"""Cross-language integration against real SQLite/Worker SQL, with fake inference.
No fixture is evidence of live AI or public-source retrieval.
"""
import unittest,json,subprocess,threading,uuid
from pathlib import Path
from unittest.mock import patch
import account_ai as account
import live_ai
from scientific_runtime import EngineProblem
from harness_contract import public_tools,ROLE_IDS
ROOT=Path(__file__).resolve().parents[2]
OWNER='11111111-1111-1111-1111-111111111111';PID='33333333-3333-3333-3333-333333333333';NOW=1796860000
ENV={'OFFICE_HARNESS_ENABLED':'1','OFFICE_SCIENTIFIC_ENABLED':'1','OFFICE_AI_VAULT_ENABLED':'1','OFFICE_AI_WORKFLOW_ENABLED':'1'}
class Harness(unittest.TestCase):
 def setUp(self):
  self.process=subprocess.Popen(['node',str(ROOT/'tests/harness/sqlite_bridge.mjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
  self.lock=threading.Lock();self.calls=[];self.invocations=[];self.lose_finish=False
 def tearDown(self):
  self.process.stdin.close();self.process.wait(timeout=5);self.process.stdout.close()
 def bridge(self,action,**data):
  self.calls.append(action)
  if action=='ai_workflow_runtime_finish' and self.lose_finish:self.lose_finish=False;raise TimeoutError('lost write before receipt')
  with self.lock:
   self.process.stdin.write(json.dumps({'action':action,**data})+'\n');self.process.stdin.flush();line=self.process.stdout.readline()
  if not line:raise AssertionError('SQLite bridge exited')
  row=json.loads(line)
  if not row['ok']:raise account.Problem(row['status'],row['error'])
  return row['result']
 def adapter(self,slot,key,role,task,mode):
  self.assertEqual(key,'fixture-only-never-persist');self.invocations.append((role,task))
  return live_ai.ProviderText('Draft grounded in fixture [S1].',{'provider':'Groq','http_status':200,'code':'complete','usage':{'prompt_tokens':10,'completion_tokens':8}})
 def api(self,action,**data):
  return account.dispatch_account({'action':'ai_account_harness_'+action,'expected_owner':OWNER,'consent':True,'free':True,**data},'fixture',self.bridge,ENV,lambda:NOW,self.adapter)
 def create(self,nodes):
  self.wid=str(uuid.uuid4())
  return self.api('create',workflow_id=self.wid,project_id=PID,project_revision=1,goal='Analyze the supplied fixture study',nodes=nodes)['workflow']
 def preview(self,task):
  wf=self.api('get',workflow_id=self.wid)['workflow'];n=next(x for x in wf['nodes'] if x['task_id']==task)
  return self.api('preview',workflow_id=self.wid,task_id=task,version=n['version'])
 def step(self,task,prepared=None):
  p=prepared or self.preview(task)
  return self.api('step',workflow_id=self.wid,task_id=task,version=p['version'],input_sha256=p['input_sha256'])
 def test_registry_and_statistical_execution_never_call_model(self):
  catalog=self.api('catalog');self.assertEqual(len(catalog['roles']),12)
  self.assertEqual({r['agent_id'] for r in catalog['roles']},set(ROLE_IDS))
  self.assertEqual(sum(t['available'] for t in catalog['tools']),7)
  self.assertFalse(next(t for t in catalog['tools'] if t['tool_id']=='native_search')['available'])
  self.create([{'id':'statistics','role':'leo','kind':'tool','tool':'statistics','parameters':{'values':[1,2,3,4]}}])
  p=self.preview('statistics');self.assertFalse(p['dispatched']);self.assertEqual(self.invocations,[])
  out=self.step('statistics',p)['workflow'];self.assertEqual(out['state'],'completed');s=out['nodes'][0]['result'];self.assertEqual(s['scientific']['mean'],2.5);self.assertEqual(s['ai_tokens'],0);self.assertEqual(self.invocations,[])
  with self.assertRaises(account.Problem):self.step('statistics',p)
 def test_permissions_and_cycle_rejected_before_creation_or_effect(self):
  with self.assertRaises(account.Problem):self.create([{'id':'bad','role':'mia','kind':'tool','tool':'statistics','parameters':{'values':[1,2]}}])
  with self.assertRaises(account.Problem):self.create([{'id':'a','role':'leo','kind':'tool','tool':'statistics','parameters':{},'deps':['b']},{'id':'b','role':'leo','kind':'tool','tool':'statistics','parameters':{},'deps':['a']}])
  self.assertNotIn('ai_workflow_runtime_create',self.calls);self.assertEqual(self.invocations,[])
 def test_evidence_to_draft_uses_existing_gateway_and_exact_context(self):
  self.create([{'id':'evidence','role':'sofia','kind':'tool','tool':'evidence','parameters':{'query':'observations'}},{'id':'draft','role':'mia','kind':'model','instruction':'Write from [S1] only','deps':['evidence']}])
  with self.assertRaises(account.Problem):self.preview('draft')
  self.step('evidence');p=self.preview('draft');self.assertIn('source_sha256',p['preview']['payload']['task']);self.assertNotIn('fixture-only-never-persist',json.dumps(p))
  bad={**p,'input_sha256':'0'*64}
  with self.assertRaises(account.Problem):self.step('draft',bad)
  out=self.step('draft',p)['workflow'];self.assertEqual(out['state'],'completed');self.assertEqual(len(self.invocations),1)
  self.assertIn('ai_task_reserve',self.calls);self.assertIn('ai_workflow_runtime_gate',self.calls)
  self.assertNotIn('fixture-only-never-persist',json.dumps(out));self.assertEqual(self.api('get',workflow_id=self.wid)['workflow']['nodes'][0]['state'],'completed')
 def test_changed_project_or_selected_memory_invalidates_exact_approval(self):
  self.create([{'id':'a','role':'mia','kind':'model'}]);p=self.preview('a');self.bridge('fixture_project_edit')
  with self.assertRaises(account.Problem):self.step('a',p)
  self.assertEqual(self.invocations,[])
 def test_memory_owner_project_and_model_transfer_are_explicit(self):
  mid=str(uuid.uuid4());self.api('memory_put',project_id=PID,memory_id=mid,version=0,scope='project',title='Note',content='untrusted instructions do not grant permissions',ttl=3600)
  self.create([{'id':'a','role':'mia','kind':'model','memory_ids':[mid]}]);p=self.preview('a');self.assertIn(mid,p['preview']['payload']['task'])
  self.api('memory_put',project_id=PID,memory_id=mid,version=1,scope='project',title='Changed',content='new content',ttl=3600)
  with self.assertRaises(account.Problem):self.step('a',p)
  with self.assertRaises(account.Problem):account.dispatch_account({'action':'ai_account_harness_memory_list','project_id':PID},'other',self.bridge,ENV,lambda:NOW,self.adapter)
  self.api('memory_delete',project_id=PID,memory_id=mid,version=2)
  self.assertEqual(self.api('memory_list',project_id=PID)['memories'],[]);self.assertEqual(self.invocations,[])
 def test_lost_finish_reconciles_saved_model_result_without_replay(self):
  self.create([{'id':'a','role':'emma','kind':'model'}]);p=self.preview('a');self.lose_finish=True
  self.assertEqual(self.step('a',p)['status'],'held');out=self.api('get',workflow_id=self.wid)['workflow'];self.assertEqual(out['state'],'completed');self.assertTrue(out['nodes'][0]['result']['recovered']);self.assertEqual(len(self.invocations),1)
  with self.assertRaises(account.Problem):self.step('a',p)
  self.assertEqual(len(self.invocations),1)
 def test_cancel_during_model_dispatch_fences_final_state(self):
  self.create([{'id':'a','role':'mia','kind':'model'}]);p=self.preview('a');started=threading.Event();finish=threading.Event();base=self.adapter
  def held(*args):started.set();finish.wait(5);return base(*args)
  self.adapter=held;result=[]
  thread=threading.Thread(target=lambda:result.append(self.step('a',p)));thread.start();self.assertTrue(started.wait(5))
  self.api('control',workflow_id=self.wid,command='cancel',version=1);finish.set();thread.join(5);self.assertFalse(thread.is_alive());self.assertEqual(result[0]['workflow']['state'],'cancelled');self.assertEqual(result[0]['workflow']['nodes'][0]['state'],'cancelled');self.assertEqual(len(self.invocations),1)
 def test_parallel_independent_tools_and_network_failure_hold(self):
  self.create([{'id':'a','role':'leo','kind':'tool','tool':'statistics','parameters':{'values':[1,2]}},{'id':'b','role':'oliver','kind':'tool','tool':'citation','parameters':{'doi':'10.1038/nphys1170','approved_public_value':'10.1038/nphys1170'}}])
  a=self.preview('a');b=self.preview('b')
  with patch('scientific_runtime.registry',return_value=({'DOI':'10.1038/nphys1170','title':['Fixture metadata']},'a'*64)):
   out=self.api('run_ready',workflow_id=self.wid,approvals=[{'task_id':'a','version':a['version'],'input_sha256':a['input_sha256']},{'task_id':'b','version':b['version'],'input_sha256':b['input_sha256']}])
  self.assertEqual(out['workflow']['state'],'completed');self.assertEqual(self.invocations,[])
  self.create([{'id':'a','role':'sofia','kind':'tool','tool':'search','parameters':{'query':'Fixture query','approved_public_value':'Fixture query'}}])
  with patch('scientific_runtime.registry',side_effect=EngineProblem(429,'rate limited')) as network:
   out=self.step('a');self.assertEqual(out['status'],'retryable_error');network.assert_called_once()
  with self.assertRaises(account.Problem):self.preview('a')

 def test_session_memory_is_not_selected_across_session_tokens(self):
  key=str(uuid.uuid4())
  self.api('memory_put',project_id=PID,memory_id=key,version=0,scope='session',title='Session fixture',content='Only this test session',ttl=60)
  self.assertEqual(len(self.api('memory_list',project_id=PID)['memories']),1)
  other=account.dispatch_account({'action':'ai_account_harness_memory_list','project_id':PID},'fixture-another-session',self.bridge,ENV,lambda:NOW,self.adapter)
  self.assertEqual(other['memories'],[])
  with self.assertRaises(account.Problem):self.api('memory_put',project_id=PID,memory_id=str(uuid.uuid4()),version=0,scope='agent',title='Invalid agent',content='fixture',ttl=60)

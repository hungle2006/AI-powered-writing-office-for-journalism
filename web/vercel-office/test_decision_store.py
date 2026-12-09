import json,unittest,time
from unittest.mock import patch
import account_ai
import decision_engine
from decision_store import fingerprint
from decision_questions import PROTOCOL
import test_decision_intelligence as fixture_source
from test_decision_intelligence import OWNER,NOW
from test_decision_contract import fixture

REQ='33333333-3333-3333-3333-333333333333'
class Store(unittest.TestCase):
 def setUp(self):
  self.base=fixture_source.Intelligence();self.base.setUp();self.rows={};self.calls=[]
  self.env={'OFFICE_AI_VAULT_ENABLED':'1','OFFICE_DECISIONS_ENABLED':'1'}
 def bridge(self,action,**kw):
  self.calls.append(action)
  if action in ('status','ai_vault_list','ai_quota_status'):return self.base.bridge(action,**kw)
  if action=='ai_decision_cache':return {'decision':None}
  if action=='ai_decision_reserve':
   req=kw['request_id'];granted=req not in self.rows
   if granted:self.rows[req]={'state':'analyzing','result':None}
   return {'granted':granted,'decision':self.rows[req]}
  if action=='ai_decision_finish':self.rows[kw['request_id']]={'state':kw['state'],'result':kw['result']};return {'recorded':True}
  if action=='ai_decision_list':return {'decisions':list(self.rows.values())}
  if action=='ai_decision_get':return {'decision':self.rows.get(kw['request_id'])}
  raise AssertionError(action)
 def decide(self,**kw):return account_ai.dispatch_account({'action':'ai_account_decision','goal':'Dịch đoạn văn','engine':'local','protocol':PROTOCOL,'expected_owner':OWNER,'request_id':REQ,'save_decision':True,**kw},'fixture',self.bridge,self.env,lambda:NOW)
 def test_opt_in_snapshot_without_goal_and_duplicate_no_replay(self):
  r=self.decide();self.assertTrue(r['decisionRecorded']);stored=json.dumps(self.rows,ensure_ascii=False)
  self.assertNotIn('Dịch đoạn văn',stored);self.assertNotIn('MUST-NOT-LEAK',stored)
  with patch.object(decision_engine,'_dispatch') as dispatch:
   r=self.decide();self.assertEqual(r['status'],'review');dispatch.assert_not_called()
 def test_no_consent_no_storage_and_disabled_fails_closed(self):
  r=self.decide(save_decision=False);self.assertNotIn('ai_decision_reserve',self.calls)
  self.env['OFFICE_DECISIONS_ENABLED']='0'
  with self.assertRaises(account_ai.Problem):self.decide()
 def test_fingerprint_is_owner_project_config_and_build_scoped(self):
  args=['goal',OWNER,'project','local',{},{}];first=fingerprint(*args)
  for index,value in [(1,'other'),(2,'other-project'),(3,'clef'),(4,{'revision':2}),(5,{'VERCEL_GIT_COMMIT_SHA':'next'})]:
   edited=list(args);edited[index]=value;self.assertNotEqual(first,fingerprint(*edited))
 def test_missing_paid_consent_never_reserves(self):
  with self.assertRaises(account_ai.Problem):self.decide(engine='modal')
  self.assertNotIn('ai_decision_reserve',self.calls)
 def test_auto_uses_no_ai_without_free_cloud_consent(self):
  with patch('atlas_cloud.decide') as provider:
   r=self.decide(engine='auto',goal='Có những công trình nào liên quan vấn đề này?',save_decision=False)
   self.assertEqual(r['source'],'local');self.assertTrue(r['intelligence']['needsReview']);provider.assert_not_called()
 def test_auto_clear_local_never_calls_cloud_even_when_consented(self):
  with patch('atlas_cloud.decide') as provider:
   r=self.decide(engine='auto',goal='Dịch lời mời sang tiếng Anh',save_decision=False,clef_consent=True,free=True)
   self.assertEqual(r['source'],'local');provider.assert_not_called()
 def test_semantic_engine_retains_its_analysis_not_regex_overwrite(self):
  raw=fixture();clean={'protocol':PROTOCOL,'answers':raw['answers'],'modelRevision':raw['model'],'usage':{}}
  with patch.object(decision_engine,'_dispatch',return_value={'status':'ready','source':'clef','advisory':True,'analysis':clean,'confidence':.9}):
   r=self.decide(engine='clef',clef_consent=True,free=True,goal='Dịch bài về thí nghiệm thống kê',save_decision=False)
   self.assertEqual(r['intelligence']['analysisSource'],'model');self.assertEqual(r['roles'],['atlas','emma'])
   self.assertEqual(r['intelligence']['intent']['primary'],'translation')

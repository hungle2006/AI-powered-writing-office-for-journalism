"""Offline integration with real queue/account policy and injected provider."""
import json
from functools import partial
from pathlib import Path
import sys
import tempfile
import unittest
from services.local_engine.files import FolderGrant, csv_evidence, Denied
from services.local_engine.queue import Queue
from services.local_engine.agent_workflow import AccountGateway
from services.local_engine.multi_agent import start, preview, run_stage, status, decide

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web' / 'vercel-office'))
import account_ai
from services.local_engine.memory import Memory

OWNER='11111111-1111-1111-1111-111111111111'
OTHER='22222222-2222-2222-2222-222222222222'
NOW=1796370000
SLOT={'provider':'Groq','model':'fixture','connection':'one'}

class MultiAgent(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'state.sqlite';self.now=NOW
        self.q=Queue(self.path,clock=lambda:self.now);self.addCleanup(self.q.close)
        source=Path(temp.name)/'source';source.mkdir()
        (source/'data.csv').write_text('score\n1\n2\n', encoding="utf-8")
        with FolderGrant(source) as grant:self.pack=csv_evidence(grant,'data.csv',split='test')
        self.ids=[self.pack['facts'][0]['id']]
        self.owner=OWNER;self.calls=[];self.ledger={};self.bad=False
        env={'OFFICE_AI_ACCOUNT_ENABLED':'1','OFFICE_AI_ACCOUNT_OWNERS':OWNER,
             'OFFICE_AI_KEY_A':'fixture-secret',
             'OFFICE_AI_FREE_CONNECTIONS':json.dumps([{**SLOT,'key_env':'OFFICE_AI_KEY_A','free_confirmed':True,'approved_until':NOW+1000}])}
        self.gateway=AccountGateway(self.bridge,'d'*64,owner_for=account_ai.owner_for,
            dispatch_account=partial(account_ai.dispatch_account,env=env,clock=lambda:self.now,adapter=self.adapter))
        self.job=start(self.q,self.gateway,'pipeline',self.pack,'Kết quả',self.ids,primary=SLOT)['id']
    def bridge(self,action,**kw):
        if action=='status':return {'user':{'id':self.owner}}
        key=kw['request_id']
        if action=='ai_quota_reserve':
            if key in self.ledger:return {'granted':False,'status':self.ledger[key]}
            self.ledger[key]='reserved';return {'granted':True}
        if action=='ai_quota_finish':
            self.ledger[key]=kw['status'];return {'status':kw['status']}
        self.fail('Unexpected action')
    def adapter(self,slot,key,role,task,mode):
        self.calls.append((role,task))
        if self.bad:return 'Unknown [ev-'+'f'*64+']'
        return f'{role} candidate [{self.ids[0]}]'
    def step(self,stage):
        transfer=preview(self.q,self.gateway,self.job,stage)
        return run_stage(self.q,self.gateway,self.job,stage,approved_sha256=transfer['authorization_sha256'])
    def test_three_stage_handoff_and_human_approval(self):
        with self.assertRaises(Denied):preview(self.q,self.gateway,self.job,'02-draft')
        self.assertEqual(self.calls,[])
        self.step('01-research');self.step('02-draft');result=self.step('03-review')
        self.assertEqual([c[0] for c in self.calls],['sofia','mia','eva'])
        self.assertIn('sofia candidate',self.calls[1][1])
        self.assertIn('mia candidate',self.calls[2][1])
        self.assertEqual(result['status'],'waiting_approval')
        self.assertEqual(decide(self.q,self.gateway,self.job,result['review_sha256'],approved=True),'approved')
        self.assertEqual(len(self.calls),3)
        self.assertNotIn(b'fixture-secret',self.path.read_bytes())
    def test_wrong_consent_and_changed_owner_never_dispatch(self):
        with self.assertRaises(PermissionError):run_stage(self.q,self.gateway,self.job,'01-research',approved_sha256='0'*64)
        self.owner=OTHER
        with self.assertRaises(PermissionError):preview(self.q,self.gateway,self.job,'01-research')
        self.assertEqual(self.calls,[])
    def test_invalid_citations_hold_pipeline_and_resume_cannot_replay(self):
        self.bad=True
        result=self.step('01-research')
        self.assertEqual(result['status'],'paused')
        self.q.resume(OWNER,self.job)
        result=self.step('01-research')
        self.assertEqual(result['status'],'paused');self.assertEqual(len(self.calls),1)
        with self.assertRaises(Denied):preview(self.q,self.gateway,self.job,'02-draft')
    def test_restart_and_duplicate_stage_do_not_replay(self):
        transfer=preview(self.q,self.gateway,self.job,'01-research')
        self.step('01-research')
        reopened=Queue(self.path,clock=lambda:self.now);self.addCleanup(reopened.close)
        run_stage(reopened,self.gateway,self.job,'01-research',approved_sha256=transfer['authorization_sha256'])
        self.assertEqual(len(self.calls),1)
        self.assertIn('sofia candidate',preview(reopened,self.gateway,self.job,'02-draft')['payload']['task'])
    def test_crash_holds_expired_external_claim(self):
        transfer=preview(self.q,self.gateway,self.job,'01-research')
        self.q.claim_external(OWNER,self.job,'01-research',transfer['authorization_sha256'],transfer=transfer)
        self.now+=121
        result=run_stage(self.q,self.gateway,self.job,'01-research',approved_sha256=transfer['authorization_sha256'])
        self.assertEqual(result['status'],'paused')
        self.assertEqual(self.calls,[])

    def test_selected_memory_in_preview_and_revocation_blocks_dispatch(self):
        memory=Memory(self.q,self.gateway)
        p=memory.prepare_note('p','sofia','Context','prior note')
        key=memory.save(p,approved_sha256=p['approval_sha256'])
        job=start(self.q,self.gateway,'memory-pipeline',self.pack,'Kết quả',self.ids,primary=SLOT,
                  project='p',memory_ids={'01-research':[key]})['id']
        transfer=preview(self.q,self.gateway,job,'01-research')
        self.assertIn('prior note',transfer['payload']['task'])
        self.assertIn('unverified_prior_memory',transfer['payload']['task'])
        self.assertNotIn('prior note',self.q.task_input(OWNER,job,'01-research').__repr__())
        self.assertTrue(memory.delete('p',key))
        with self.assertRaises(PermissionError):
            run_stage(self.q,self.gateway,job,'01-research',approved_sha256=transfer['authorization_sha256'])
        self.assertEqual(self.calls,[])

    def test_memory_selected_for_one_stage_is_not_automatically_retrieved_by_next(self):
        memory=Memory(self.q,self.gateway)
        p=memory.prepare_note('p','sofia','Context','selected prior note')
        key=memory.save(p,approved_sha256=p['approval_sha256'])
        unrelated=memory.prepare_note('p','shared','Other','unselected private text')
        memory.save(unrelated,approved_sha256=unrelated['approval_sha256'])
        job=start(self.q,self.gateway,'selected-memory-pipeline',self.pack,'Kết quả',self.ids,
                  primary=SLOT,project='p',memory_ids={'01-research':[key]})['id']
        self.assertEqual(self.calls,[])
        transfer=preview(self.q,self.gateway,job,'01-research')
        self.assertIn('selected prior note',transfer['payload']['task'])
        self.assertNotIn('unselected private text',transfer['payload']['task'])
        run_stage(self.q,self.gateway,job,'01-research',approved_sha256=transfer['authorization_sha256'])
        self.assertEqual(len(self.calls),1)
        self.assertIn('selected prior note',self.calls[0][1])
        following=preview(self.q,self.gateway,job,'02-draft')
        self.assertNotIn('unverified_prior_memory',following['payload']['task'])
        self.assertNotIn('selected prior note',following['payload']['task'])
        self.assertIn('sofia candidate',following['payload']['task'])

    def test_research_metadata_remains_separate_from_evidence(self):
        from services.local_engine.research import prepare_search,search
        p=prepare_search('crossref','public subject')
        catalog=search(p,approved_sha256=p['approval_sha256'],fetch=lambda *a:(
            {'message':{'items':[{'DOI':'10.1234/test','title':['Reference title']}]}} ,'a'*64))
        job=start(self.q,self.gateway,'research-pipeline',self.pack,'Kết quả',self.ids,primary=SLOT,
            research_catalog=catalog,research_ids=[catalog['records'][0]['id']])['id']
        transfer=preview(self.q,self.gateway,job,'01-research')
        self.assertIn('bibliographic_metadata_only',transfer['payload']['task'])
        self.assertIn('Reference title',transfer['payload']['task'])
        self.assertEqual(transfer['evidence_ids'],self.ids)
        self.assertEqual(self.calls,[])

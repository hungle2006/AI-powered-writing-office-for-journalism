import tempfile
from pathlib import Path
import unittest
from services.local_engine.queue import Queue
from services.local_engine.memory import Memory

class Gateway:
    owner='owner-a'
    def verified_owner(self):return self.owner
    def execute(self,*args):raise AssertionError('memory must not call provider')

class MemoryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'state.sqlite';self.now=1796370000
        self.q=Queue(self.path,clock=lambda:self.now);self.addCleanup(self.q.close)
        self.g=Gateway();self.m=Memory(self.q,self.g)
    def save(self,project='project-a',scope='shared',text='Kết quả Đà Nẵng',days=30):
        p=self.m.prepare_note(project,scope,'Nghiên cứu',text,days=days)
        return self.m.save(p,approved_sha256=p['approval_sha256'])
    def test_opt_in_and_immutable_exact_content(self):
        p=self.m.prepare_note('p','shared','Title','Content')
        self.assertEqual(self.m.search('p','atlas'),[])
        with self.assertRaises(PermissionError):self.m.save(p,approved_sha256='0'*64)
        key=self.m.save(p,approved_sha256=p['approval_sha256'])
        self.now+=10
        self.assertEqual(self.m.save(p,approved_sha256=p['approval_sha256']),key)
        self.assertEqual(self.m.select('p','atlas',[key])[0]['expires'],1796370000+30*86400)
        p['note']['text']='changed'
        with self.assertRaises(PermissionError):self.m.save(p,approved_sha256=p['approval_sha256'])
    def test_role_owner_project_scope_and_vietnamese(self):
        shared=self.save();private=self.save(scope='sofia',text='Ghi chú riêng')
        self.save(project='other-project')
        self.assertEqual([x['id'] for x in self.m.search('project-a','mia','da nang')],[shared])
        self.assertEqual({x['id'] for x in self.m.search('project-a','sofia')},{shared,private})
        with self.assertRaises(PermissionError):self.m.select('project-a','mia',[private])
        with self.assertRaises(PermissionError):self.m.select('other-project','sofia',[shared])
        self.g.owner='owner-b'
        self.assertEqual(self.m.search('project-a','sofia'),[])
        self.assertFalse(self.m.delete('project-a',shared))
        with self.assertRaises(PermissionError):self.m.select('project-a','sofia',[shared])
    def test_search_terms_titles_order_limit_and_empty_query(self):
        first=self.save(text='Đà Nẵng, báo cáo Straße')
        self.now+=1
        second=self.save(text='Đà Nẵng, báo cáo khác')
        self.now+=1
        expired=self.save(text='Đà Nẵng, báo cáo cũ',days=1)
        private=self.save(scope='sofia',text='Đà Nẵng, báo cáo riêng')
        self.now+=86400
        for query,expected in (
            ('nghien cuu da nang bao cao',[second,first]),
            ('ĐÀ NẴNG strasse',[first]),
            ('da nang bao cao missing',[]),
            ('da nang da nang',[second,first]),
            ('  ',[second,first]),
            ('',[second,first]),
        ):
            with self.subTest(query=query):
                hits=self.m.search('project-a','mia',query)
                self.assertEqual([x['id'] for x in hits],expected)
                self.assertNotIn(expired,[x['id'] for x in hits])
                self.assertNotIn(private,[x['id'] for x in hits])
                self.assertEqual(self.m.search('project-a','mia',query,limit=1),hits[:1])
    def test_expiry_delete_and_restart(self):
        key=self.save(days=1);keep=self.save(text='keep')
        reopened=Queue(self.path,clock=lambda:self.now);self.addCleanup(reopened.close)
        m=Memory(reopened,self.g)
        self.assertEqual(m.select('project-a','leo',[key])[0]['text'],'Kết quả Đà Nẵng')
        self.now+=86400
        with self.assertRaises(PermissionError):m.select('project-a','leo',[key])
        self.assertEqual(m.purge_expired(),1)
        self.assertTrue(m.delete('project-a',keep));self.assertFalse(m.delete('project-a',keep))
    def test_bounds(self):
        with self.assertRaises(ValueError):self.save(days=91)
        with self.assertRaises(ValueError):self.save(text='x'*4001)
        key=self.save(text='x'*3001)
        with self.assertRaises(ValueError):self.m.select('project-a','atlas',[key])
        with self.assertRaises(ValueError):self.m.select('project-a','atlas',[key,key])
    def test_result_requires_approved_job_and_second_consent(self):
        job=self.q.submit('owner-a','result',[{'id':'draft','role':'mia','kind':'code'}])
        claim=self.q.claim('owner-a',job)
        self.q.save('owner-a',job,'draft',claim['lease'],{'status':'candidate','text':'reviewed text'},status='completed')
        with self.assertRaises(PermissionError):self.m.prepare_result('p','shared',job,'draft')
        self.q.decide('owner-a',job,self.q.review_digest('owner-a',job),approved=True)
        p=self.m.prepare_result('p','shared',job,'draft')
        self.assertEqual(self.m.search('p','mia'),[])
        key=self.m.save(p,approved_sha256=p['approval_sha256'])
        result=self.m.select('p','mia',[key])[0]
        self.assertEqual(result['text'],'reviewed text')
        self.assertEqual(result['provenance']['kind'],'approved_candidate')

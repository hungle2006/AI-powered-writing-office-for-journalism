import copy
import unittest
from services.local_engine.research import prepare_search,search,select_catalog,doi,Denied

HASH='a'*64

class ResearchTests(unittest.TestCase):
    def test_crossref_approval_and_metadata_only(self):
        calls=[]
        def fetch(endpoint,params):
            calls.append((endpoint,params))
            return {'message':{'items':[{'DOI':'10.1234/TEST','title':['Title'],'author':[{'given':'A','family':'B'}],
                       'published':{'date-parts':[[2025,2,3]]},'container-title':['Journal'],'URL':'http://127.0.0.1/secret'}]}},HASH
        p=prepare_search('crossref','public query')
        with self.assertRaises(PermissionError):search(p,approved_sha256='0'*64,fetch=fetch)
        self.assertEqual(calls,[])
        result=search(p,approved_sha256=p['approval_sha256'],fetch=fetch)
        r=result['records'][0]
        self.assertEqual(r['doi'],'10.1234/test')
        self.assertEqual(r['published'],'2025-02-03')
        self.assertEqual(r['url'],'https://doi.org/10.1234/test')
        self.assertEqual(r['verification'],'registry_metadata_only')
        self.assertEqual(len(calls),1)
        selected=select_catalog(result,[r['id']])
        self.assertEqual(selected['records'][0],r)
        tampered=copy.deepcopy(result);tampered['records'][0]['title']='fake'
        with self.assertRaises(Denied):select_catalog(tampered,[r['id']])
    def test_pubmed_bounded_two_requests_and_no_fabricated_doi(self):
        calls=[];sleeps=[]
        def fetch(endpoint,params):
            calls.append((endpoint,params))
            if endpoint=='pubmed_search':return {'esearchresult':{'idlist':['123']}},HASH
            return {'result':{'123':{'uid':'123','title':'Article','authors':[{'name':'Author'}],
                'pubdate':'2025','fulljournalname':'Journal','articleids':[]}}},HASH
        p=prepare_search('pubmed','public medicine',limit=1)
        r=search(p,approved_sha256=p['approval_sha256'],fetch=fetch,sleep=sleeps.append)['records'][0]
        self.assertIsNone(r['doi'])
        self.assertEqual(r['url'],'https://pubmed.ncbi.nlm.nih.gov/123/')
        self.assertEqual(sleeps,[0.4])
        self.assertEqual([x[0] for x in calls],['pubmed_search','pubmed_summary'])
    def test_malformed_identifiers_and_query_rejected(self):
        p=prepare_search('pubmed','public query')
        with self.assertRaises(Denied):search(p,approved_sha256=p['approval_sha256'],
            fetch=lambda *a:({'esearchresult':{'idlist':['123&db=private']}},HASH))
        for source in ('https://localhost','openalex','arxiv'):
            with self.assertRaises(Denied):prepare_search(source,'query')
        with self.assertRaises(Denied):prepare_search('crossref','x'*181)
        self.assertIsNone(doi('https://evil.example/10.1234/test'))
        self.assertIsNone(doi('10.1234/test?secret=1'))
    def test_no_retry_on_registry_error(self):
        p=prepare_search('crossref','query');calls=[]
        def fail(*args):
            calls.append(args);raise Denied('rate limit')
        with self.assertRaises(Denied):search(p,approved_sha256=p['approval_sha256'],fetch=fail)
        self.assertEqual(len(calls),1)

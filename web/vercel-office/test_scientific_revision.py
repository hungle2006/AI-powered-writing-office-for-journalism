import json
import unittest
from scientific_runtime import EngineProblem
from scientific_revision import paragraphs, scope, apply, prompt, text_hash
from scientific_review import quality_report

class ScopedRevision(unittest.TestCase):
    def setUp(self):
        self.draft = 'Tiêu đề 🧪\r\n\r\nThe sample contains 25 people [S1].\r\n\r\nKết luận giữ nguyên hoàn toàn.\r\n'
        self.rows = paragraphs(self.draft)
        self.receipt = scope(self.draft, draft_id='draft', draft_version=4, review_id='review', review_version=4,
            review_sha256='a'*64, issues=[{'issue_id':'issue-1','paragraph_id':'p0002'}],
            issue_ids=['issue-1'], paragraph_ids=['p0002'], evidence=[{'evidence_id':'S1','excerpt':'The sample contains 24 people.'}], evidence_ids=['S1'], agent='mia')
    def patch(self, **changes):
        row={'paragraph_id':'p0002','expected_sha256':self.rows[1]['sha256'],'text':'The sample contains 24 people [S1].'}
        row.update(changes)
        return json.dumps({'schema':'office.paragraph-patch.v1','expected_draft_sha256':text_hash(self.draft),'patches':[row]})
    def test_unicode_crlf_and_unselected_bytes_preserved(self):
        output, proof = apply(self.draft, self.receipt, self.patch())
        self.assertEqual(output, self.draft.replace('25 people', '24 people'))
        self.assertTrue(proof['unselected_content_preserved'])
        self.assertIn('Tiêu đề 🧪\r\n\r\n',output)
        self.assertTrue(output.endswith('Kết luận giữ nguyên hoàn toàn.\r\n'))
    def test_wrong_source_hash_and_scope_refused(self):
        for response in (self.patch(paragraph_id='p0001'), self.patch(expected_sha256='0'*64),
                         self.patch(text='two\n\nparagraphs'), self.patch(extra='unapproved'), self.patch(text='')):
            with self.assertRaises(EngineProblem):apply(self.draft,self.receipt,response)
        with self.assertRaises(EngineProblem):apply(self.draft+'changed',self.receipt,self.patch())
        raw=json.loads(self.patch());raw['expected_draft_sha256']='0'*64
        with self.assertRaises(EngineProblem):apply(self.draft,self.receipt,json.dumps(raw))
    def test_duplicate_and_malformed_patch_refused(self):
        raw=json.loads(self.patch());raw['patches']*=2
        for response in (json.dumps(raw),'not json','[]','```json\n'+self.patch()+'\n```'):
            with self.assertRaises(EngineProblem):apply(self.draft,self.receipt,response)
    def test_model_sees_selected_paragraph_and_evidence_only(self):
        text=prompt(self.receipt)
        self.assertIn(self.rows[1]['text'],json.loads(text[text.index('{'):])['paragraphs'][0]['text'])
        self.assertNotIn('Kết luận giữ nguyên',text)
        self.assertNotIn('Tiêu đề 🧪',text)
    def test_issues_must_belong_to_scope_and_known_evidence(self):
        data=dict(draft_id='draft',draft_version=4,review_id='review',review_version=4,review_sha256='a'*64,
                  issues=[{'issue_id':'one','paragraph_id':'p0001'}],issue_ids=['one'],paragraph_ids=['p0002'],
                  evidence=[{'evidence_id':'S1'}],evidence_ids=['S1'],agent='mia')
        with self.assertRaises(EngineProblem):scope(self.draft,**data)
        with self.assertRaises(EngineProblem):scope(self.draft,**{**data,'paragraph_ids':['p0001'],'evidence_ids':['unknown']})
        with self.assertRaises(EngineProblem):scope(self.draft,**{**data,'agent':'atlas'})
    def test_gate_coverage_never_implies_publication_approval(self):
        report={'citation_audit':{'warnings':[],'claim_audit':{'schema':'office.claim-attribution.v1','draft_sha256':text_hash(self.draft),'claims':[]}},'numeric_trace':{'items':[{'line':3,'status':'numeric_context_requires_review','context_warnings':['different_explicit_unit'],'matches':[]}]}}
        out=quality_report(self.draft,report,draft_id='draft',checkpoint_id='review',checkpoint_sha256='a'*64)
        self.assertEqual(len(out['gates']),7)
        self.assertEqual(out['gates'][2]['status'],'FAIL')
        self.assertEqual(out['gates'][3]['status'],'NOT_CHECKED')
        self.assertEqual(out['issues'][0]['assigned_agent'],'eva')
        self.assertFalse(out['publication_approved'])
        self.assertEqual(out['issues'][0]['paragraph_id'],'p0002')
        report['citation_audit']['claim_audit']['draft_sha256']='stale'
        self.assertTrue(quality_report(self.draft,report,draft_id='draft',checkpoint_id='review',checkpoint_sha256='a'*64)['limited'])

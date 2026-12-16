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
        with self.assertRaises(EngineProblem):apply(self.draft,self.receipt,self.patch().replace('"schema":','"schema":"wrong","schema":',1))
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

    def test_repair_learning_replays_exact_patch_and_keeps_semantics_unvalidated(self):
        from scientific_factory import replay_repair
        from harness_citations import review_draft
        from harness_contract import encoded
        receipt={**self.receipt,'issues':[{'issue_id':'issue-1','paragraph_id':'p0002','reason':'same_wording_different_integer','verification_status':'explicit_lexical_check_only'}]}
        def node(r):
            text,proof=apply(self.draft,r,self.patch())
            audit,trace=review_draft(text,frozenset({'[S1]'}),[('S1','Source','The sample contains 24 people.')])
            return {'task_id':'repair','input':{'repair':r},'result':{'text':text,'revision':proof,'scientific':{'citation_audit':audit,'numeric_trace':trace}}}
        source={'task_id':'draft','state':'completed','version':4,'result':{'text':self.draft}}
        workflow={'nodes':[source]};n=node(receipt);proof=replay_repair(workflow,n)
        self.assertTrue(proof['all_selected_lexical_issues_resolved']);self.assertFalse(proof['scientific_truth'])
        pending={**receipt,'issues':[{**receipt['issues'][0],'reason':'semantic_support_not_established','verification_status':'needs_review'}]}
        self.assertFalse(replay_repair(workflow,node(pending))['all_selected_lexical_issues_resolved'])
        n['result']['text']+='outside scope'
        with self.assertRaises(EngineProblem):replay_repair(workflow,n)


class SourceExcerptCoordinates(unittest.TestCase):
    def test_selection_projects_only_known_source_offsets(self):
        from harness_contract import digest
        from scientific_factory import evidence_packet, excerpt_context, excerpt_options

        body = "Phần đầu 🧪.\r\n\r\nĐoạn được chọn: 12 quan sát."
        draft = {"task_id": "draft", "input": {"deps": ["source"]}}
        for locator, expected_origin in (
            ({"start": 0, "end": len(body)}, 0),
            ({"start": 201, "end": 201 + len(body)}, 201),
            ({}, None),
            ({"start": 17, "end": None}, None),
            ({"start": None, "end": len(body)}, None),
            ({"start": 4, "end": 99}, None),
            ({"start": -1, "end": len(body) - 1}, None),
            ({"start": True, "end": 1 + len(body)}, None),
            ({"start": "0", "end": len(body)}, None),
        ):
            with self.subTest(locator=locator):
                hit = {"source_id": "S1", "evidence_id": "ev-fixture", "text": body, "page": 6,
                       "section_title": "Results", "source_sha256": text_hash("source document"), **locator}
                source = {"task_id": "source", "tool": "evidence", "state": "completed",
                          "kind": "tool", "version": 2, "result": {"scientific": {"matches": [hit]}}}
                workflow = {"nodes": [source, draft], "project_id": "project", "workflow_id": "workflow"}
                source_digest = digest(source["result"])
                option = excerpt_options(workflow, draft)["options"][1]
                selection = option["selection"]
                saved = {**draft, "result": {"evidence_selection": [selection]}}
                row, = evidence_packet(workflow, saved)["items"]
                expected = (None, None) if expected_origin is None else (
                    expected_origin + selection["start"], expected_origin + selection["end"])
                self.assertEqual((row["locator"]["start"], row["locator"]["end"]), expected)
                self.assertEqual((row["locator"]["page"], row["locator"]["section"]), (6, "Results"))
                self.assertEqual(row["excerpt"], body[selection["start"]:selection["end"]])
                self.assertEqual(row["excerpt_sha256"], text_hash(row["excerpt"]))
                self.assertEqual(row["selection"], selection)
                self.assertEqual(row["checkpoint_sha256"], source_digest)
                context, _ = excerpt_context(workflow, draft, {}, [source], [selection])
                dependency, = context["dependencies"]
                projected, = dependency["result"]["scientific"]["matches"]
                self.assertEqual((projected["start"], projected["end"]), expected)
                self.assertEqual(projected["text"], row["excerpt"])
                self.assertEqual(dependency["result_sha256"], source_digest)
                self.assertEqual(digest(source["result"]), source_digest)

    def test_evidence_packet_hashes_only_emitting_checkpoints_once_per_projection(self):
        from unittest.mock import patch
        from harness_contract import digest
        from scientific_factory import evidence_packet

        def source(task_id, excerpts):
            return {"task_id": task_id, "tool": "evidence", "state": "completed", "kind": "tool",
                    "version": 2, "result": {"scientific": {"matches": [
                        {"evidence_id": f"{task_id}-{i}", "text": text}
                        for i, text in enumerate(excerpts)]}}}

        first = source("first", ["Mẫu 12 🧪.", "Mẫu 13.", "  "])
        second = source("second", ["Unchanged excerpt."])
        empty = source("empty", ["   "])
        draft = {"task_id": "draft", "input": {"deps": ["first", "second", "empty"]}}
        workflow = {"nodes": [second, first, empty], "project_id": "project", "workflow_id": "workflow"}
        original = digest(first["result"])
        with patch("scientific_factory.digest", wraps=digest) as hashed:
            before = evidence_packet(workflow, draft)["items"]
            self.assertEqual([c.args[0] for c in hashed.call_args_list], [first["result"], second["result"]])
        self.assertEqual([row["checkpoint_sha256"] for row in before],
                         [original, original, digest(second["result"])])
        self.assertEqual(before[0]["excerpt_sha256"], text_hash("Mẫu 12 🧪."))

        first["result"] = {**first["result"], "receipt_revision": 1}
        after = evidence_packet(workflow, draft)["items"]
        self.assertEqual(after[0]["checkpoint_sha256"], digest(first["result"]))
        self.assertNotEqual(after[0]["checkpoint_sha256"], original)
        self.assertEqual(after[0]["excerpt_sha256"], before[0]["excerpt_sha256"])
        self.assertEqual(after[-1], before[-1])

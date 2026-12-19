import json
import unittest
from scientific_runtime import EngineProblem
from scientific_revision import paragraphs, scope, apply, prompt, text_hash
from scientific_review import quality_report, review_with_claims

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
    def test_revision_refuses_characters_that_break_publication(self):
        for char in ('\x01', '\b', '\x0b', '\x0c', '\x1f', '\ufffe', '\uffff'):
            with self.subTest(codepoint=ord(char)):
                proposed = 'The sample contains 24' + char + ' people [S1].'
                with self.assertRaises(EngineProblem) as raised:
                    apply(self.draft, self.receipt, self.patch(text=proposed))
                self.assertEqual(raised.exception.status, 422)

    def test_revision_preserves_supported_whitespace_for_export(self):
        from scientific_formats import export_draft
        proposed = 'The sample contains\t24 people [S1].\r\nGhi chú: đơn vị giữ nguyên. 🧪'
        revised, proof = apply(self.draft, self.receipt, self.patch(text=proposed))
        self.assertEqual(revised, self.draft.replace(self.rows[1]['text'], proposed))
        self.assertEqual(proof['result_draft_sha256'], text_hash(revised))
        self.assertTrue(proof['unselected_content_preserved'])
        for fmt in ('docx', 'latex', 'html'):
            with self.subTest(fmt=fmt):
                self.assertIn('content_base64', export_draft(revised, fmt))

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

    def test_review_issue_selects_exact_paragraph_after_unicode_line_breaks(self):
        for separator in ('\u2028', '\u2029', '\r', '\x85'):
            with self.subTest(separator=repr(separator)):
                keep = separator.join(('Tiêu đề 🧪', 'Ghi chú', 'Không sửa đoạn này.'))
                draft = keep + '\r\n\r\nThe sample contains 25 people [S1].\n\nĐoạn cuối giữ nguyên.'
                evidence = {'evidence_id': 'S1', 'excerpt': 'The sample contains 24 people.'}
                audit, trace = review_with_claims(draft, [('S1', 'Source', evidence['excerpt'])])
                out = quality_report(draft, {'citation_audit': audit, 'numeric_trace': trace},
                                     draft_id='draft', checkpoint_id='review', checkpoint_sha256='a'*64)
                issue, = [row for row in out['issues'] if row['reason'] == 'same_wording_different_integer']
                self.assertEqual(issue['line'], 5)
                self.assertEqual(issue['paragraph_id'], 'p0002')
                receipt = scope(draft, draft_id='draft', draft_version=1, review_id='review',
                                review_version=1, review_sha256='a'*64, issues=out['issues'],
                                issue_ids=[issue['issue_id']], paragraph_ids=['p0002'],
                                evidence=[evidence], evidence_ids=['S1'], agent='mia')
                row, = receipt['paragraphs']
                self.assertEqual(row['text'], 'The sample contains 25 people [S1].')
                patch = json.dumps({'schema': 'office.paragraph-patch.v1',
                                    'expected_draft_sha256': text_hash(draft), 'patches': [
                    {'paragraph_id': row['paragraph_id'], 'expected_sha256': row['sha256'],
                     'text': 'The sample contains 24 people [S1].'},
                ]})
                revised, proof = apply(draft, receipt, patch)
                self.assertEqual(revised, draft.replace('25 people', '24 people'))
                self.assertTrue(proof['unselected_content_preserved'])
                self.assertFalse(out['publication_approved'])

    def test_source_and_number_gates_reference_only_their_saved_issues(self):
        report = {
            'citation_audit': {
                'warnings': [{'line': 3, 'reasons': ['unknown_source_id']}],
                'claim_audit': {'schema': 'office.claim-attribution.v1', 'draft_sha256': text_hash(self.draft),
                                'claims': [{'line': 5, 'verification_status': 'needs_review',
                                            'reasons': ['semantic_support_not_established']}]},
            },
            'numeric_trace': {'items': [{'line': 3, 'status': 'numeric_context_requires_review',
                                        'context_warnings': ['different_explicit_unit'], 'matches': []}]},
        }
        out = quality_report(self.draft, report, draft_id='draft', checkpoint_id='review',
                             checkpoint_sha256='a'*64)
        refs = {row['reason']: row['issue_id'] for row in out['issues']}
        gates = {row['gate']: row for row in out['gates']}
        self.assertEqual(gates[1]['status'], 'INCOMPLETE')
        self.assertEqual(gates[2]['status'], 'FAIL')
        self.assertEqual(gates[3]['status'], 'FAIL')
        self.assertEqual(gates[1]['issue_ids'], [refs['unknown_source_id']])
        self.assertEqual(gates[2]['issue_ids'], [refs['unknown_source_id']])
        self.assertEqual(gates[3]['issue_ids'], [refs['different_explicit_unit']])
        self.assertEqual(gates[4]['issue_ids'], [])
        self.assertEqual(gates[7]['status'], 'HUMAN_REVIEW_REQUIRED')
        self.assertFalse(out['publication_approved'])

    def test_numeric_gate_links_saved_unit_and_date_warnings(self):
        cases = (
            ('The reported rate was 12 [S1].', 'The reported rate was 12%.',
             'missing_explicit_percent_unit'),
            ('In 2023, the count was 42 [S1].',
             'In 2024, the count was 42. A meeting took place in 2023.',
             'different_nearby_explicit_year'),
            ('As of 2025-01-10, the count was 42 [S1].',
             'As of 2025-01-12, the count was 42. 2025-01-10 was a separate meeting date.',
             'different_explicit_as_of_date'),
            ('In 2024, the count was 42 [S1].', 'In 2024, the count was 42.', None),
        )
        for draft, excerpt, reason in cases:
            with self.subTest(reason=reason):
                audit, trace = review_with_claims(draft, [('S1', 'Source', excerpt)])
                report = quality_report(draft, {'citation_audit': audit, 'numeric_trace': trace},
                                        draft_id='draft', checkpoint_id='review', checkpoint_sha256='a'*64)
                gate = report['gates'][2]
                self.assertEqual(gate['status'], 'WARNING' if reason else 'PASS')
                self.assertFalse(report['publication_approved'])
                self.assertEqual(report['gates'][1]['status'], 'PASS')
                if reason:
                    issue, = [row for row in report['issues'] if row['reason'] == reason]
                    self.assertEqual(gate['issue_ids'], [issue['issue_id']])
                    self.assertEqual(issue['evidence_references'], ['S1'])
                    self.assertEqual(issue['assigned_agent'], 'eva')
                    self.assertEqual(issue['verification_status'], 'needs_review')
                else:
                    self.assertEqual(gate['issue_ids'], [])

    def test_line_issue_retains_references_from_all_findings(self):
        code = 'different_explicit_unit'
        findings = [
            {'line':3, 'status':'numeric_context_requires_review',
             'context_warnings':[code], 'matches':[{'source_id':source_id}]}
            for source_id in ('S2', 'S1', 'S2')
        ]
        claims = [
            {'line':3, 'verification_status':'needs_review', 'reasons':[code], 'source_ids':['S3']},
            {'line':3, 'verification_status':'needs_review', 'reasons':[code], 'source_ids':[]},
        ]
        report = {
            'citation_audit': {'warnings': [], 'claim_audit': {
                'schema':'office.claim-attribution.v1', 'draft_sha256':text_hash(self.draft), 'claims':claims,
            }},
            'numeric_trace': {'items':findings},
        }
        def quality():
            return quality_report(self.draft, report, draft_id='draft', checkpoint_id='review',
                                  checkpoint_sha256='a'*64)
        out = quality()
        self.assertEqual(len(out['issues']), 1)
        self.assertEqual(out['issues'][0]['evidence_references'], ['S1', 'S2', 'S3'])
        self.assertEqual(out['gates'][2]['status'], 'FAIL')
        self.assertFalse(out['limited'])
        for collection in (findings, claims):
            collection.reverse()
        self.assertEqual(quality(), out)

        claims[0]['source_ids'] = [f'S{n:02}' for n in range(10, 19)]
        capped = quality()
        self.assertEqual(capped['issues'][0]['issue_id'], out['issues'][0]['issue_id'])
        self.assertEqual(capped['issues'][0]['evidence_references'],
                         ['S1', 'S10', 'S11', 'S12', 'S13', 'S14', 'S15', 'S16'])
        self.assertTrue(capped['limited'])
        self.assertEqual(capped['gates'][6]['status'], 'INCOMPLETE')

    def test_repair_learning_replays_exact_patch_and_keeps_semantics_unvalidated(self):
        from scientific_factory import replay_repair
        from harness_assisted import checkpoint_experience
        from harness_citations import review_draft
        from harness_contract import encoded
        receipt={**self.receipt,'issues':[{'issue_id':'issue-1','paragraph_id':'p0002','reason':'same_wording_different_integer','verification_status':'explicit_lexical_check_only'}]}
        def node(r, replacement='The sample contains 24 people [S1].'):
            text,proof=apply(self.draft,r,self.patch(text=replacement))
            excerpts=[(e['evidence_id'], e.get('title',''), e['excerpt']) for e in r['evidence']]
            audit,trace=review_draft(text,frozenset('['+row[0]+']' for row in excerpts),excerpts)
            return {'task_id':'repair','input':{'repair':r},'result':{'text':text,'revision':proof,'scientific':{'citation_audit':audit,'numeric_trace':trace}}}
        source={'task_id':'draft','state':'completed','version':4,'result':{'text':self.draft}}
        workflow={'nodes':[source]};n=node(receipt);proof=replay_repair(workflow,n)
        self.assertTrue(proof['all_selected_lexical_issues_resolved']);self.assertFalse(proof['scientific_truth'])
        pending={**receipt,'issues':[{**receipt['issues'][0],'reason':'semantic_support_not_established','verification_status':'needs_review'}]}
        self.assertFalse(replay_repair(workflow,node(pending))['all_selected_lexical_issues_resolved'])
        # A different selected excerpt can remove a warning without changing a byte.
        already_supported={**receipt,'evidence':[{'evidence_id':'S1','excerpt':'The sample contains 25 people.'}]}
        cases=[
            node(already_supported,self.rows[1]['text']),
            node(receipt,'The sample contains 24 people.'),
            node(receipt,'The sample contains 24 people [S9].'),
        ]
        for candidate in cases:
            with self.subTest(draft=candidate['result']['text']):
                validation=replay_repair(workflow,candidate)
                self.assertTrue(validation['contract_valid'])
                self.assertEqual(validation['resolved_lexical_issue_ids'],[])
                self.assertFalse(validation['all_selected_lexical_issues_resolved'])
        richer = {**receipt, 'evidence': [{'evidence_id': 'S1',
            'excerpt': 'The sample contains 24 people. The reported rate was 12%. '
                       'In 2024, the count was 42. A meeting took place in 2023.'}]}
        for added in ('The reported rate was 12 [S1].',
                      'In 2023, the count was 42 [S1].'):
            with self.subTest(added=added):
                candidate = node(richer, 'The sample contains 24 people [S1]. ' + added)
                validation = replay_repair(workflow, candidate)
                self.assertTrue(validation['contract_valid'])
                self.assertFalse(validation['all_selected_lexical_issues_resolved'])
                candidate.update(state='completed', kind='model', version=2, role='mia')
                run = {'nodes': [source, candidate], 'workflow_id': 'workflow', 'project_id': 'project'}
                record = checkpoint_experience(run, 'repair', {'id': 'project'}, 0)
                self.assertEqual(record['status'], 'candidate')
                self.assertFalse(record['validation_evidence']['scientific_truth'])

        # A selected failure must also be reproducible on the original with the
        # exact evidence used in this replay, not only in a different review.
        no_comparable_failure = {**receipt, 'evidence': [{'evidence_id': 'S1',
            'excerpt': 'The sample contains 25 people. A meeting took place at noon.'}]}
        candidate = node(no_comparable_failure, 'A meeting took place at noon [S1].')
        self.assertFalse(replay_repair(workflow, candidate)['all_selected_lexical_issues_resolved'])
        n['result']['text']+='outside scope'
        with self.assertRaises(EngineProblem):replay_repair(workflow,n)


class StatisticalGate(unittest.TestCase):
    def setUp(self):
        from scientific_runtime import run

        self.text = 'The mean was four.'
        self.parameters = {'values': [2, 4, 6]}
        self.stats = {'task_id': 'stats', 'kind': 'tool', 'tool': 'statistics', 'state': 'completed',
                      'version': 2, 'input': {'parameters': self.parameters},
                      'result': {'schema': 'office.harness-result.v1', 'provider_outcome': 'completed',
                                 'scientific': run({'revision': 7}, {'operation': 'statistics',
                                                                    'parameters': self.parameters})}}
        self.draft = {'task_id': 'draft', 'kind': 'model', 'state': 'completed', 'version': 2,
                      'input': {'deps': ['stats']}, 'result': {'text': self.text}}
        self.review = {'task_id': 'review', 'kind': 'tool', 'tool': 'review', 'state': 'completed', 'version': 2,
                       'input': {'deps': ['draft']}, 'result': {'scientific': {
                           'citation_audit': {'warnings': [], 'claim_audit': {
                               'schema': 'office.claim-attribution.v1', 'draft_sha256': text_hash(self.text)}},
                           'numeric_trace': {'items': []}}}}
        self.workflow = {'nodes': [self.stats, self.draft, self.review], 'project_revision': 7,
                         'project_id': 'project', 'workflow_id': 'workflow', 'version': 2}

    def gate(self):
        from scientific_factory import review_snapshot
        report = review_snapshot(self.workflow, 'review')['quality']
        self.assertFalse(report['publication_approved'])
        return report['gates'][3]

    def test_matches_offline_but_does_not_certify_draft_or_expose_samples(self):
        from harness_contract import digest
        gate = self.gate()
        self.assertEqual(gate['status'], 'HUMAN_REVIEW_REQUIRED')
        self.assertEqual(gate['calculation_receipt'], {
            'task_id': 'stats', 'checkpoint_version': 2, 'checkpoint_sha256': digest(self.stats['result']),
            'method': 'descriptive', 'matches': True, 'differing_fields': []})
        self.assertTrue(gate['human_review_required'])

    def test_sample_variance_replays_only_when_requested_and_detects_changed_output(self):
        from scientific_runtime import run
        self.assertNotIn('sample_variance', self.stats['result']['scientific'])
        self.assertEqual(self.gate()['status'], 'HUMAN_REVIEW_REQUIRED')
        parameters = self.stats['input']['parameters']
        parameters['include_variance'] = True
        result = run({'revision': 7}, {'operation': 'statistics', 'parameters': parameters})
        self.stats['result']['scientific'] = result
        self.assertIn('sample_variance', result)
        self.assertEqual(self.gate()['status'], 'HUMAN_REVIEW_REQUIRED')
        result['sample_variance'] += 1
        self.assertEqual(self.gate()['calculation_receipt']['differing_fields'], ['sample_variance'])
        self.assertEqual(self.gate()['status'], 'FAIL')

    def manuscript(self, text):
        from scientific_runtime import run
        self.stats['input']['parameters'] = {'method': 'paired_sign',
            'values': [1, 2, 3, 4], 'paired_values': [2, 3, 4, 5]}
        self.stats['result']['scientific'] = run({'revision': 7}, {'operation': 'statistics',
            'parameters': self.stats['input']['parameters']})
        self.assertEqual(self.stats['result']['scientific']['p_value'], .125)
        self.draft['result']['text'] = text
        self.review['result']['scientific']['citation_audit']['claim_audit']['draft_sha256'] = text_hash(text)

    def test_bound_manuscript_p_warning_and_precision_boundary(self):
        for printed, expected in (
            ('0.13', 'MATCHES_REPORTED_PRECISION'), ('1.25e-1', 'MATCHES_REPORTED_PRECISION'),
            ('0.1251', 'WARNING'), ('0.25', 'WARNING'),
        ):
            with self.subTest(printed=printed):
                self.manuscript(f'Statistics\r\n\r\np = {printed} [stats:stats]\r\n')
                gate = self.gate()
                self.assertEqual(gate['manuscript_p_check'], {'status': expected, 'line': 3})
                self.assertEqual(gate['status'], 'WARNING' if expected == 'WARNING' else 'HUMAN_REVIEW_REQUIRED')
                self.assertTrue(gate['human_review_required'])
                self.assertTrue(gate['calculation_receipt']['matches'])

    def test_bound_p_uses_the_same_line_boundaries_as_citation_review(self):
        for separator in ('\n', '\r\n', '\r', '\u0085', '\u2028', '\u2029'):
            with self.subTest(separator=repr(separator)):
                self.manuscript(separator.join((
                    'Statistics', '~~~text', 'p = 0.125 [stats:stats]', '~~~',
                    '> p = 0.125 [stats:stats]', 'p = 0.25 [stats:stats]',
                )))
                gate = self.gate()
                self.assertEqual(gate['manuscript_p_check'], {'status': 'WARNING', 'line': 6})
                self.assertEqual(gate['status'], 'WARNING')
                self.assertTrue(gate['calculation_receipt']['matches'])

    def test_manuscript_does_not_infer_unbound_quoted_or_multiple_values(self):
        for text in ('p = 0.25', 'p = 0.25 [stats:other]', 'p < 0.25 [stats:stats]',
                     'adjusted p = 0.25 [stats:stats]', '> p = 0.25 [stats:stats]',
                     '\n'.join(('~~~text', 'p = 0.25 [stats:stats]', '~~~')),
                     'p = 0.0 [stats:stats]', 'p = 1.1 [stats:stats]',
                     'p = 0.125 [stats:stats]\n\np = 0.25 [stats:stats]'):
            with self.subTest(text=text):
                self.manuscript(text)
                gate = self.gate()
                self.assertEqual(gate['manuscript_p_check']['status'], 'NOT_CHECKED')
                self.assertEqual(gate['status'], 'HUMAN_REVIEW_REQUIRED')

    def test_exact_upper_boundary_is_checked_and_cannot_hide_a_second_declaration(self):
        from scientific_runtime import run

        self.manuscript('p = 1 [stats:stats]')
        self.assertEqual(self.gate()['manuscript_p_check'], {'status': 'WARNING', 'line': 1})
        self.manuscript('p = 0.125 [stats:stats]\n\np = 1 [stats:stats]')
        self.assertEqual(self.gate()['manuscript_p_check'],
                         {'status': 'NOT_CHECKED', 'reason': 'multiple_bound_declarations'})

        self.manuscript('p = 1 [stats:stats]')
        params = self.stats['input']['parameters']
        for paired, p_value, status in (
            ([2, 3, 4, 3], .625, 'WARNING'),
            ([2, 1, 4, 3], 1, 'MATCHES_REPORTED_PRECISION'),
        ):
            with self.subTest(p_value=p_value):
                params['paired_values'] = paired
                self.stats['result']['scientific'] = run({'revision': 7}, {
                    'operation': 'statistics', 'parameters': params,
                })
                self.assertEqual(self.stats['result']['scientific']['p_value'], p_value)
                gate = self.gate()
                self.assertEqual(gate['manuscript_p_check'], {'status': status, 'line': 1})
                self.assertEqual(gate['status'], 'WARNING' if status == 'WARNING' else 'HUMAN_REVIEW_REQUIRED')
                self.assertTrue(gate['human_review_required'])

    def test_manuscript_is_never_checked_against_inconsistent_saved_output(self):
        self.manuscript('p = 0.25 [stats:stats]')
        self.stats['result']['scientific']['p_value'] = .25
        gate = self.gate()
        self.assertEqual(gate['status'], 'FAIL')
        self.assertNotIn('manuscript_p_check', gate)

    def test_differing_output_cannot_pass_and_bool_is_not_numeric(self):
        self.stats['result']['scientific'].update(mean=9, min=True)
        gate = self.gate()
        self.assertEqual(gate['status'], 'FAIL')
        self.assertEqual(gate['calculation_receipt']['differing_fields'], ['mean', 'min'])

    def test_unrelated_checkpoint_is_not_read_as_evidence(self):
        self.draft['input']['deps'] = []
        self.review['input']['deps'].append('stats')
        gate = self.gate()
        self.assertEqual(gate['status'], 'NOT_CHECKED')
        self.assertNotIn('calculation_receipt', gate)

    def test_incomplete_or_incompatible_checkpoints_do_not_certify(self):
        from copy import deepcopy
        for field, value in (('project_revision', 6), ('network_used', True), ('mean', None), ('method', 'legacy')):
            with self.subTest(field=field):
                original = self.stats['result']['scientific']
                self.stats['result']['scientific'] = {**original, field: value}
                gate = self.gate()
                self.assertEqual(gate['status'], 'FAIL' if field == 'mean' else 'INCOMPLETE')
                self.stats['result']['scientific'] = original
        self.parameters['values'] = [True, 4, 6]
        gate = self.gate()
        self.assertEqual(gate['status'], 'INCOMPLETE')
        self.assertNotIn('calculation_receipt', gate)
        another = deepcopy(self.stats)
        another['task_id'] = 'stats2'
        self.workflow['nodes'].append(another)
        self.draft['input']['deps'].append('stats2')
        self.assertEqual(self.gate()['status'], 'INCOMPLETE')


class SourceExcerptCoordinates(unittest.TestCase):
    def test_selection_projects_only_known_source_offsets(self):
        from unittest.mock import patch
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
                with patch("scientific_factory.digest", wraps=digest) as hashed:
                    context, _ = excerpt_context(workflow, draft, {}, [source], [selection])
                self.assertEqual(sum(c.args[0] is source["result"] for c in hashed.call_args_list), 1)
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

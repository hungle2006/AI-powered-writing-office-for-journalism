"""Route editorial quality issues from recorded review receipts."""
from itertools import accumulate
from bisect import bisect_right

# Stable issue contracts are derived from recorded checks, never from a model's
# self-assessment. Scientific semantics and causal validity remain human work.
ISSUE_ROUTES = {
    'unknown_source_id': ('citation_id', 'oliver', 'FAIL'),
    'conflicting_source_identity': ('metadata_conflict', 'oliver', 'FAIL'),
    'source_missing_excerpt': ('missing_excerpt', 'kai', 'INCOMPLETE'),
    'numeric_line_without_source_id': ('missing_source', 'sofia', 'WARNING'),
    'numeric_clause_without_source_id': ('missing_source', 'sofia', 'WARNING'),
    'no_assigned_evidence': ('unsupported_claim', 'sofia', 'WARNING'),
    'no_cited_excerpt': ('missing_excerpt', 'kai', 'INCOMPLETE'),
    'not_found_in_cited_excerpts': ('numerical_mismatch', 'eva', 'WARNING'),
    'same_wording_different_integer': ('numerical_mismatch', 'eva', 'FAIL'),
    'different_explicit_unit': ('unit_mismatch', 'eva', 'FAIL'),
    'missing_explicit_percent_unit': ('unit_mismatch', 'eva', 'WARNING'),
    'different_nearby_explicit_year': ('time_context_mismatch', 'eva', 'WARNING'),
    'different_explicit_as_of_date': ('time_context_mismatch', 'eva', 'WARNING'),
    'different_explicit_population': ('population_mismatch', 'leo', 'WARNING'),
    'different_explicit_sample_size': ('sample_mismatch', 'leo', 'FAIL'),
    'different_explicit_denominator': ('denominator_mismatch', 'leo', 'FAIL'),
    'different_statistical_quantity': ('statistical_quantity', 'leo', 'FAIL'),
    'different_statistical_comparator': ('statistical_comparator', 'leo', 'FAIL'),
    'causal_inference_requires_review': ('causal_support', 'hugo', 'HUMAN_REVIEW_REQUIRED'),
    'semantic_support_not_established': ('semantic_support', 'noah', 'HUMAN_REVIEW_REQUIRED'),
    'other_cited_excerpts_not_matched_verbatim': ('conclusion_support', 'hugo', 'HUMAN_REVIEW_REQUIRED'),
}

def quality_report(draft, report, *, draft_id, checkpoint_id, checkpoint_sha256, statistics_reconciliation=None):
    from scientific_revision import paragraphs, text_hash
    from harness_contract import digest
    parts = paragraphs(draft); sha = text_hash(draft)
    audit, trace = report.get('citation_audit', {}), report.get('numeric_trace', {})
    claims = audit.get('claim_audit', {})
    require_complete = (isinstance(audit.get('warnings'), list) and isinstance(trace.get('items'), list)
                        and claims.get('schema') == 'office.claim-attribution.v1'
                        and claims.get('draft_sha256') == sha)
    limited = not require_complete or any(x.get('truncated') for x in (audit, trace, claims))
    # Audit receipts number splitlines(); revision spans deliberately preserve
    # the original text and Markdown paragraph boundaries. Join on offsets.
    line_offsets = list(accumulate(map(len, draft.splitlines(keepends=True)), initial=0))
    starts = [p["start"] for p in parts]
    issues = {}
    def add_issue(line, code, refs=()):
        nonlocal limited
        if type(line) is not int or not 1 <= line < len(line_offsets):
            limited = True; return
        offset = line_offsets[line - 1]
        i = bisect_right(starts, offset) - 1
        para = parts[i] if i >= 0 and offset < parts[i]['end'] else None
        if para is None:
            limited = True
        category, agent, severity = ISSUE_ROUTES.get(code, ('unclassified_review', 'hugo', 'HUMAN_REVIEW_REQUIRED'))
        key = digest([sha, checkpoint_id, line, code])
        if len(issues) >= 64 and key not in issues:
            limited = True; return
        # One line-level issue may summarize several numeric findings or claims.
        # Keep every available citation up to the receipt budget, not the last one.
        references = set(issues.get(key, {}).get('evidence_references', ()))
        references.update(ref for ref in refs if isinstance(ref, str) and ref)
        if len(references) > 8:
            limited = True
        issues[key] = {'issue_id': 'issue-' + key, 'draft_id': draft_id, 'draft_sha256': sha,
            'source_checkpoint': checkpoint_id, 'source_checkpoint_sha256': checkpoint_sha256,
            'line': line, 'paragraph_id': para['paragraph_id'] if para else None,
            'issue_type': category, 'reason': code, 'severity': severity, 'assigned_agent': agent,
            'evidence_references': sorted(references)[:8], 'verification_status':
            'explicit_lexical_check_only' if severity == 'FAIL' else 'needs_review', 'resolution_status': 'open'}
    for row in audit.get('warnings', [])[:30]:
        for code in row.get('reasons', [])[:16]: add_issue(row.get('line'), code)
    for row in trace.get('items', [])[:24]:
        if row.get('status') != 'literal_match':
            codes = row.get('context_warnings') or [row.get('status', 'unclassified_review')]
            for code in codes[:16]: add_issue(row.get('line'), code, [m.get('source_id') for m in row.get('matches', []) if isinstance(m.get('source_id'), str)])
    for claim in claims.get('claims', [])[:120]:
        if claim.get('verification_status') != 'supported':
            for code in claim.get('reasons', [])[:16]:
                if code != 'verbatim_clause_in_cited_excerpt': add_issue(claim.get('line'), code, claim.get('source_ids', []))
    rows = list(issues.values())
    def gate(number, name, status, scope, unchecked, findings=()):
        ids = [x['issue_id'] for x in findings]
        return {'gate': number, 'name': name, 'status': status, 'checked_scope': scope,
                'not_checked': unchecked, 'issue_ids': ids, 'version': 1, 'human_review_required': bool(unchecked)}
    citations = [x for x in rows if x['assigned_agent'] in ('oliver', 'sofia', 'kai')]
    numbers = [x for x in rows if x['assigned_agent'] in ('eva', 'leo')]
    stats = statistics_reconciliation or {'status': 'NOT_CHECKED', 'scope': 'No direct Statistics checkpoint was checked.'}
    stats_gate = gate(4, 'Statistical Validation', stats['status'], stats['scope'],
                      ['Study design, method assumptions and how the draft uses the results require human review'])
    if 'receipt' in stats:
        stats_gate['calculation_receipt'] = stats['receipt']
    if 'manuscript_p_check' in stats:
        stats_gate['manuscript_p_check'] = stats['manuscript_p_check']
    gates = [
        gate(1, 'Source Integrity', 'INCOMPLETE' if citations or limited else 'HUMAN_REVIEW_REQUIRED',
             'Recorded source IDs and nonempty excerpts only', ['Source credibility, authorship and external metadata beyond recorded checks'], citations),
        gate(2, 'Citation Integrity', 'FAIL' if any(x['severity'] == 'FAIL' for x in citations) else 'INCOMPLETE' if limited else 'WARNING' if citations else 'PASS',
             'Citation labels against the selected saved sources', ['DOI reliability and semantic claim support'], citations),
        gate(3, 'Numerical Consistency', 'FAIL' if any(x['severity'] == 'FAIL' for x in numbers) else 'WARNING' if numbers else 'INCOMPLETE' if limited else 'PASS',
             'Exact literals and explicit nearby unit/date/sample/denominator/comparator cues', ['Implicit units, group equivalence and scientific interpretation'], numbers),
        stats_gate,
        gate(5, 'Claim-Evidence Consistency', 'HUMAN_REVIEW_REQUIRED', 'Verbatim attribution and explicit mismatch heuristics', ['Semantic entailment, causal validity, contradiction and study quality']),
        gate(6, 'Editorial Quality', 'PASS' if draft.strip() else 'FAIL', 'Nonempty text and recorded structural checks', ['Terminology, journal style, tables and specialist editorial review']),
        gate(7, 'Publication Readiness', 'INCOMPLETE' if limited else 'HUMAN_REVIEW_REQUIRED', 'Aggregate current gate coverage', ['Human scientific and publication approval']),
    ]
    return {'schema': 'office.scientific-quality.v1', 'draft_id': draft_id, 'draft_sha256': sha,
            'source_checkpoint': checkpoint_id, 'source_checkpoint_sha256': checkpoint_sha256,
            'gates': gates, 'issues': rows, 'limited': limited, 'publication_approved': False,
            'paragraphs': [{k: p[k] for k in ('paragraph_id', 'start', 'end', 'line', 'sha256')} for p in parts]}

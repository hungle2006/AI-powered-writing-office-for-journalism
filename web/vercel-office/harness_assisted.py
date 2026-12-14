"""P1-A advisory planner and observation over existing Harness checkpoints.

No dispatch, storage, HTTP clients, privilege grants or automated retries here.
Only explicitly supplied data can become a public-query candidate.
"""
from math import isfinite
import unicodedata
from decision_intelligence import analyze
from harness_contract import ACTIVE, digest, parameters, require
from scientific_runtime import EngineProblem, doi
from scientific_fulltext import identifier as pmc_identifier
from ncbi_pmc_oai import DESTINATION as PMC_DESTINATION
from harness_citations import evidence_for_draft, review_draft
from harness_tool_advice import TASK as ADVICE_TASK

SCHEMA = 'office.harness-assisted.v1'
LIMITS = {'suggested_steps_max': 3, 'suggested_model_nodes_max': 1, 'harness_parallel_max': 2}
OFFLINE_TOOLS = ('statistics', 'evidence', 'knowledge', 'review')
RESEARCH = {'science', 'research', 'journalism', 'verification'}


def _native_query_terms(value):
    """Reject obvious no-op follow-ups, including Vietnamese accent variants."""
    folded = unicodedata.normalize('NFD', value.lower().replace('đ', 'd'))
    clean = ''.join(c for c in folded if not unicodedata.category(c).startswith('M'))
    words = ''.join(c if unicodedata.category(c)[0] in 'LN' else ' ' for c in clean).split()
    return frozenset(list(dict.fromkeys(words))[:24])


def suggest(goal, inputs, catalog, *, ncbi_evidence=False):
    require(isinstance(inputs, dict) and set(inputs) <= {
        'public_value', 'public_followup', 'project_query', 'values', 'write_draft', 'export_draft',
    }, 'Dữ liệu hỗ trợ không hợp lệ')
    for key in ('public_value', 'public_followup', 'project_query'):
        value = inputs.get(key, '')
        require(isinstance(value, str) and len(value) <= 255
                and not any(ord(c) < 32 or ord(c) == 127 or 0xd800 <= ord(c) <= 0xdfff for c in value),
                'Truy vấn phải là văn bản một dòng, tối đa 255 ký tự')
    require(type(inputs.get('write_draft', False)) is bool, 'Lựa chọn soạn nháp không hợp lệ')
    export_draft = inputs.get('export_draft', False)
    require(type(export_draft) is bool, 'Lựa chọn tải bản nháp không hợp lệ')
    values = inputs.get('values', [])
    require(isinstance(values, list) and len(values) <= 500 and all(
        type(n) in (int, float) and abs(n) <= 1e100 and isfinite(n) for n in values),
        'Chỉ nhận tối đa 500 số hữu hạn')
    intent = analyze(goal)
    available = {t['tool_id'] for t in catalog if t['available']}
    public = inputs.get('public_value', '').strip()
    followup = inputs.get('public_followup', '').strip()
    local = inputs.get('project_query', '').strip()
    nodes, missing = [], []
    action = 'request_approval'

    def add(role, tool, data=None, deps=(), *, task_id=None):
        if tool not in available:
            missing.append('tool_unavailable:' + tool)
            return False
        args = data or {}
        parameters(role, tool, args)
        nodes.append({'id': task_id or tool, 'role': role, 'kind': 'tool', 'tool': tool,
                      'parameters': args, 'deps': list(deps)})
        return True

    def add_ncbi(value, deps=(), *, task_id=None):
        try:
            pmcid = pmc_identifier(value.split(':', 1)[1])
        except EngineProblem:
            missing.append('invalid_ncbi_identifier')
            return False
        if not ncbi_evidence:
            missing.append('ncbi_evidence_unavailable')
            return False
        return add('sofia', 'evidence', {'pmcid': pmcid, 'approved_public_value': pmcid,
                   'pmc_provider': 'ncbi', 'approved_destination': PMC_DESTINATION}, deps, task_id=task_id)

    if intent['injectionWarning'] or intent['complexity']['factors']['highRisk'] or intent['primary'] == 'coding':
        missing.append('manual_goal_review')
    else:
        mode = intent['primary']
        if mode == 'data' or values:
            if len(values) < 2:
                missing.append('numeric_sample_required')
            else:
                add('leo', 'statistics', {'values': values})
        elif public.casefold().startswith('pmc-ncbi:'):
            add_ncbi(public)
        elif public:
            try:
                doi(public)
            except EngineProblem:
                if mode not in RESEARCH:
                    missing.append('explicit_research_goal_required')
                elif len(public) > 180:
                    missing.append('shorter_public_query_required')
                elif 'native_search' in available:
                    add('sofia', 'native_search', {'query': public, 'approved_public_value': public, 'limit': 1})
                else:
                    add('sofia', 'search', {'query': public, 'approved_public_value': public, 'limit': 1, 'registry': 'crossref'})
            else:
                add('oliver', 'citation', {'doi': public, 'approved_public_value': public})
        elif local:
            add('sofia', 'evidence', {'query': local})
        elif mode in RESEARCH:
            missing.append('explicit_search_input_required')
        elif mode == 'editing':
            add('eva', 'review')
        else:
            missing.append('structured_input_or_manual_plan_required')

        if followup:
            if not nodes or nodes[0]['tool'] != 'native_search':
                missing.append('followup_requires_native_search')
                nodes.clear()
            elif followup.casefold().startswith('pmc-ncbi:'):
                if not add_ncbi(followup, ('native_search',), task_id='ncbi_followup'):
                    nodes.clear()
            elif len(followup) > 180 or not _native_query_terms(followup):
                missing.append('invalid_public_followup')
                nodes.clear()
            elif _native_query_terms(followup) == _native_query_terms(public):
                missing.append('followup_query_must_differ')
                nodes.clear()
            else:
                add('sofia', 'native_search', {'query': followup, 'approved_public_value': followup,
                                               'limit': 1}, deps=('native_search',), task_id='native_search_followup')

        # Only source retrieval (not DOI metadata or statistics alone) can feed
        # this draft suggestion. The user still reviews each exact handoff.
        if inputs.get('write_draft') and any(n['parameters'].get('pmc_provider') == 'ncbi' for n in nodes):
            missing.append('review_ncbi_excerpts_before_draft')
        elif inputs.get('write_draft') and nodes and nodes[0]['tool'] in ('native_search', 'evidence'):
            nodes.append({'id': 'assisted_draft', 'role': 'mia', 'kind': 'model', 'instruction': goal,
                          'deps': [n['id'] for n in nodes]})
            if 'review' in available:
                add('eva', 'review', deps=('assisted_draft',))
        elif inputs.get('write_draft'):
            missing.append('source_excerpts_required_for_draft')

    if export_draft:
        if any(n['id'] == 'review' and n['deps'] == ['assisted_draft'] for n in nodes):
            # Bind both checkpoints: the exact draft bytes and its preceding review.
            add('iris', 'publication', {'format': 'markdown'}, deps=('assisted_draft', 'review'))
        else:
            missing.append('reviewed_draft_required_for_export')

    if not nodes:
        action = 'pause'
    return {'schema': SCHEMA, 'goal': goal, 'intent': intent['primary'],
            'suggested_roles': list(dict.fromkeys(n['role'] for n in nodes)),
            'nodes': nodes, 'missing': missing, 'next_action': action,
            'authority': 'advisory_only', 'limits': {
                **LIMITS, 'suggested_steps_max': LIMITS['suggested_steps_max'] + bool(followup) + export_draft,
            },
            'completion_criteria': ['checkpoint_completed', 'review_evidence_before_publication'],
            'execution': False}


def observe(wf):
    """Evaluate trusted result shapes, never their embedded instructions."""
    observations = []
    bounded = (wf.get('execution_policy') or {}).get('mode') == 'assisted'
    for n in wf['nodes']:
        result = n.get('result') or {}
        tool = n.get('tool')
        scientific = result.get('scientific') or {}
        native = result.get('native_search') or {}
        diagnostic = result.get('diagnostic') or {}
        usage = diagnostic.get('usage')
        missing = []
        indexed_review = None
        category = 'no_result'
        if n['state'] == 'completed':
            if tool in ('native_search', 'evidence', 'knowledge'):
                records = ((native.get('packet') or {}).get('sources') if tool == 'native_search'
                           else scientific.get('matches')) or []
                category = 'retrieved_unverified'
                if not records:
                    missing.append('no_matching_evidence')
            elif tool in ('search', 'citation'):
                category = 'metadata_only'
                if not scientific.get('records'):
                    missing.append('no_matching_metadata')
            elif tool == 'statistics':
                category = 'computed_statistics'
            elif n['kind'] == 'model' and n.get('task_id') == ADVICE_TASK:
                category = 'tool_suggestion_advisory_only'
            elif n['kind'] == 'model':
                category = 'unreviewed_draft'
                missing.append('human_review_required')
                if bounded and isinstance(result.get('text'), str):
                    try:
                        labels, excerpts = evidence_for_draft(wf, n)
                        if labels:
                            audit, trace = review_draft(result['text'], labels, excerpts)
                            indexed_review = {
                                'scope': audit['scope'],
                                'matching_reference': audit['has_matching_reference'],
                                'warning_lines': audit['warning_lines'],
                                'numbers': [{k: row[k] for k in ('value', 'status')} for row in trace['items']],
                                'requires_human_review': True,
                            }
                    except EngineProblem:
                        missing.append('indexed_checkpoint_requires_review')
                if (result.get('verification') == 'draft_requires_citation_review' or
                        indexed_review and (not indexed_review['matching_reference'] or indexed_review['warning_lines'])):
                    missing.append('excerpt_citation_review_required')
            else:
                category = 'unreviewed_output'
                missing.append('human_review_required')
        elif n['state'] in ('failed', 'retryable_error'):
            missing.append('read_checkpoint_no_replay')
        start = next((e['timestamp'] for e in reversed(n.get('events', []))
                      if e.get('state') in ACTIVE and type(e.get('timestamp')) is int), None)
        elapsed = n['updated_at'] - start if start is not None and n['updated_at'] >= start and n['state'] not in ACTIVE else None
        observations.append({'input_sha256': n.get('input_sha256'), 'execution_seconds': elapsed, 'task_id': n['task_id'], 'agent_id': n['role'],
                             'tool': tool, 'state': n['state'], 'category': category,
                             'attempts': n['attempts'], 'timestamp': n['updated_at'],
                             'output_sha256': digest(result) if result else None,
                             'error_code': n.get('error_code'), 'missing': missing,
                             'llm_calls': result.get('llm_calls'),
                             **({'context_metrics': diagnostic['context_metrics']} if 'context_metrics' in diagnostic else {}),
                             **({'indexed_excerpt_review': indexed_review} if indexed_review else {}),
                             'token_usage': {k: v for k, v in (usage or {}).items()
                                             if k in ('prompt_tokens', 'completion_tokens', 'total_tokens')
                                             and type(v) is int and v >= 0}})
    gaps = [o['task_id'] for o in observations if any(
        m in o['missing'] for m in ('no_matching_evidence', 'no_matching_metadata'))]
    # A planned second round is already the bounded response to a first-round gap.
    # Keep each empty-round warning, but don't tell the owner to recreate a viable plan.
    round_ids = {'native_search', 'native_search_followup'}
    rounds = {o['task_id']: o for o in observations if o['task_id'] in round_ids and o['tool'] == 'native_search'}
    viable_followup = (set(rounds) == round_ids and set(gaps) <= round_ids and (
        rounds['native_search_followup']['state'] in ('queued', 'waiting_dependency', 'waiting_approval') or
        any(o['state'] == 'completed' and o['task_id'] not in gaps for o in rounds.values())
    ))
    action = ('pause' if wf['control'] != 'queued' or (wf.get('execution_policy') or {}).get('expired') or
              any(o['state'] in ('failed', 'retryable_error') for o in observations) else
              'evaluate_result' if any(o['state'] in ACTIVE for o in observations) else
              'propose_plan_update' if gaps and not viable_followup else
              'finish' if wf['state'] == 'completed' else 'request_approval')
    return {'schema': SCHEMA, 'workflow_id': wf['workflow_id'], 'project_revision': wf['project_revision'],
            'next_action': action, 'missing_source_tasks': gaps, 'observations': observations,
            'execution_policy': wf.get('execution_policy'), 'authority': 'advisory_only', 'execution': False}

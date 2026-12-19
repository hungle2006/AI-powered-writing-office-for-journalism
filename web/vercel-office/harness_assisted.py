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
from harness_native import saved_excerpt_keys
from harness_tool_advice import TASK as ADVICE_TASK

SCHEMA = 'office.harness-assisted.v1'
LIMITS = {'suggested_steps_max': 3, 'suggested_model_nodes_max': 1, 'harness_parallel_max': 2}
OFFLINE_TOOLS = ('statistics', 'evidence', 'knowledge', 'review')
RESEARCH = {'science', 'research', 'journalism', 'verification'}


def checkpoint_experience(workflow, task_id, project, now):
    """Distill a bounded operational observation; never infer a scientific truth.

    A successful descriptive calculation must reproduce its entire saved result.
    Other outcomes are candidates with unknown cause, not verified lessons.
    No external calls, source retention, model summaries or automatic retries.
    """
    node = next((n for n in workflow['nodes'] if n['task_id'] == task_id), None)
    require(node is not None, 'Checkpoint unavailable', 404)
    result = node.get('result')
    require(node['state'] in ('completed', 'failed', 'retryable_error') and isinstance(result, dict),
            'Only a settled checkpoint can propose experience', 409)
    require(workflow['project_id'] == project['id'], 'Checkpoint project mismatch', 403)
    spec = node['input']
    status = 'candidate'
    cause = None
    validation = {'method': 'recorded_outcome_only', 'scientific_truth': False}
    strategy = 'Review the saved checkpoint and its evidence before choosing another action.'
    category = 'unclassified'
    task_type = node.get('tool') or 'model'
    error = node.get('error_code') or result.get('error')
    if node['state'] == 'completed':
        category = 'recorded_completion'
        if node['kind']=='model' and spec.get('repair'):
            from scientific_factory import replay_repair
            validation = replay_repair(workflow,node)
            task_type='paragraph_revision'
            if validation['all_selected_lexical_issues_resolved']:
                status='replay_validated';category='reproducible_scoped_repair'
                strategy='Use approved paragraph hashes and recorded excerpts; reject stale or out-of-scope patches, preserve untouched text and rerun the full review. Scientific meaning remains unverified.'
        if node['kind'] == 'tool' and node['tool'] == 'statistics' and spec['parameters'].get('method', 'descriptive') == 'descriptive':
            from scientific_runtime import run
            from harness_contract import parameters
            parameters(node['role'], 'statistics', spec['parameters'])
            # Replay only the offline algorithm; no model/network dispatch.
            replay = run({'revision': workflow['project_revision']},
                         {'operation': 'statistics', 'parameters': spec['parameters']})
            saved = result.get('scientific')
            # JS/D1 JSON normalizes 4.0 to 4. Compare numeric values exactly,
            # while rejecting boolean substitutions and missing/extra fields.
            require(isinstance(saved, dict) and saved == replay and all(
                type(saved[key]) is not bool for key, value in replay.items()
                if type(value) in (int, float)), 'Calculation checkpoint failed replay', 409)
            status = 'replay_validated'
            validation = {'method': 'descriptive_statistics_replay', 'result_sha256': digest(saved),
                          'scientific_truth': False, 'ai_calls': 0, 'network_calls': 0}
            strategy = 'Use the bounded statistics tool on explicitly supplied numeric data; preserve units and report its limitations.'
            category = 'reproducible_calculation'
    elif error == 'outcome_unknown':
        category = 'unknown_outcome'
        strategy = 'Hold this request; reconcile its existing ledger. Do not automatically resend it.'
    else:
        diagnostic = result.get('diagnostic') or {}
        code = diagnostic.get('code') if isinstance(diagnostic, dict) else None
        # Observed codes classify symptoms; they do not establish root causes.
        category = {'rate_limit': 'provider_rate_limit', 'quota_exhausted': 'quota',
                    'provider_unavailable': 'provider_unavailable', 'token_limit': 'output_limit'}.get(code, 'unclassified_failure')
    source = {'workflow_id': workflow['workflow_id'], 'task_id': task_id,
              'task_version': node['version'], 'checkpoint_sha256': digest(result)}
    return {'schema': 'office.experience.v1', 'version': 1, 'agent_id': node['role'],
            'project_id': workflow['project_id'], 'task_type': task_type,
            'outcome': node['state'], 'failure_category': category, 'verified_cause': cause,
            'problem': 'Recorded workflow outcome; no root cause inferred.', 'strategy': strategy,
            'preconditions': ['Same task type and existing tool permissions', 'Explicit approved inputs'],
            'validation_evidence': validation, 'source': source, 'status': status,
            'retention_seconds': 7 * 86400,
            'limitation': 'Operational observation only; not an approved skill or independently verified scientific evidence.'}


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
    # Do not replace a plan while its explicitly linked follow-up can still
    # fill a gap. Keep each empty-round warning, even after another round succeeds.
    first_id = 'native_search'
    by_id = {o['task_id']: o for o in observations}
    first = by_id.get(first_id)
    linked_followups = []
    if first and first['tool'] == 'native_search':
        for n in wf['nodes']:
            spec = n.get('input') or {}
            params = spec.get('parameters') or {}
            if n['kind'] != 'tool' or spec.get('deps') != [first_id]:
                continue
            followup_id = n['task_id']
            if ((followup_id, n['tool']) == ('native_search_followup', 'native_search')
                    or ((followup_id, n['tool']) == ('ncbi_followup', 'evidence')
                        and params.get('pmc_provider') == 'ncbi'
                        and params.get('approved_destination') == PMC_DESTINATION)):
                linked_followups.append(by_id[followup_id])
    provenance_conflict = False
    if bounded:
        saved_nodes = {node['task_id']:node for node in wf['nodes']}
        for followup in linked_followups:
            if followup['tool'] != 'native_search' or followup['state'] != 'completed':
                continue
            original = saved_excerpt_keys(saved_nodes[first_id])
            later = saved_excerpt_keys(saved_nodes[followup['task_id']])
            if original and later:
                if any(ident in original and original[ident] != value for ident, value in later.items()):
                    followup['missing'].append('conflicting_indexed_excerpt')
                    provenance_conflict = True
                elif later.keys() <= original.keys():
                    followup['missing'].append('repeated_indexed_excerpt')
    viable_followup = any(
        set(gaps) <= {first_id, followup['task_id']} and (
            followup['state'] in ('queued', 'waiting_dependency', 'waiting_approval') or
            any(o['state'] == 'completed' and o['task_id'] not in gaps for o in (first, followup))
        ) for followup in linked_followups)
    action = ('pause' if provenance_conflict or wf['control'] != 'queued' or (wf.get('execution_policy') or {}).get('expired') or
              any(o['state'] in ('failed', 'retryable_error') for o in observations) else
              'evaluate_result' if any(o['state'] in ACTIVE for o in observations) else
              'propose_plan_update' if gaps and not viable_followup else
              'finish' if wf['state'] == 'completed' else 'request_approval')
    return {'schema': SCHEMA, 'workflow_id': wf['workflow_id'], 'project_revision': wf['project_revision'],
            'next_action': action, 'missing_source_tasks': gaps, 'observations': observations,
            'execution_policy': wf.get('execution_policy'), 'authority': 'advisory_only', 'execution': False}

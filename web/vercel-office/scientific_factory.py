"""Read-only provenance and quality projection of existing Harness checkpoints."""
import re
from collections import Counter
from decimal import Decimal

from harness_contract import require, digest, encoded
from scientific_revision import paragraphs, text_hash, scope
from scientific_review import quality_report
from scientific_runtime import EngineProblem, run as run_scientific

def evidence_packet(workflow, draft, *, raw=False):
    nodes = {n['task_id']: n for n in workflow['nodes']}
    ids = set(draft['input']['deps'])
    # A revision inherits explicitly selected evidence tasks, not neighbouring work.
    rows = []
    for key in sorted(ids):
        n = nodes.get(key)
        if not n or n['kind'] != 'tool' or n['state'] != 'completed' or not isinstance(n.get('result'), dict): continue
        result = n['result']; science = result.get('scientific', {}); doc = science.get('document', {})
        native = result.get('native_search', {}).get('packet', {})
        items = native.get('sources', []) if n['tool'] == 'native_search' else science.get('matches', [])
        checkpoint_sha256 = None
        for item in items:
            excerpt = item.get('excerpt', item.get('text'))
            identity = item.get('evidence_id', item.get('source_id'))
            if not isinstance(excerpt, str) or not excerpt.strip() or not isinstance(identity, str): continue
            if checkpoint_sha256 is None:
                checkpoint_sha256 = digest(result)
            rows.append({'evidence_id': identity, 'source_id': item.get('source_id', item.get('id')),
                'title': item.get('title', doc.get('title')), 'doi': item.get('doi'),
                'authors': item.get('authors', doc.get('authors')), 'year': item.get('year'),
                'url': item.get('url', doc.get('url')), 'source_type': 'public_web_excerpt' if native else 'recorded_scientific_excerpt',
                'excerpt': excerpt, 'excerpt_sha256': text_hash(excerpt),
                'locator': {'page': item.get('page', doc.get('page')), 'section': item.get('section_title'),
                            'start': item.get('start'), 'end': item.get('end')},
                'source_sha256': item.get('source_sha256', item.get('body_sha256', doc.get('document_sha256'))),
                'source_task_id': key, 'source_version': n['version'], 'checkpoint_sha256': checkpoint_sha256,
                'retrieved_at': item.get('retrieved_at', doc.get('retrieved_at', native.get('retrieved_at'))),
                'verification': {'retrieved': True, 'provenance': 'saved_dependency_checkpoint',
                                 'exact_excerpt_hash': True, 'semantic_support': 'NOT_CHECKED', 'human_approved': False},
                'limits': ['Metadata absent from the checkpoint remains unknown.', 'An exact excerpt is not semantic claim verification.']})
    require(len(rows) <= 64 and len(encoded(rows).encode()) <= 55000,
            'Evidence packet exceeds budget; choose fewer recorded source blocks', 413)
    require(len({r['evidence_id'] for r in rows}) == len(rows), 'Ambiguous evidence IDs; choose one provenance per excerpt', 409)
    if not raw and draft['input'].get('repair'):rows=draft['input']['repair']['evidence']
    selection=(draft.get('result') or {}).get('evidence_selection') if not raw else None
    if selection:rows=select_excerpts(rows,selection)
    return {'schema': 'office.structured-evidence.v1', 'project_id': workflow['project_id'],
            'workflow_id': workflow['workflow_id'], 'draft_id': draft['task_id'], 'items': rows,
            'corpus_stored': False, 'semantic_verification': 'NOT_CHECKED'}

def select_excerpts(rows, selection):
    require(isinstance(selection,list) and 1<=len(selection)<=4,'Select 1..4 exact source paragraphs')
    result=[]
    for s in selection:
        require(isinstance(s,dict) and set(s)=={'source_task_id','parent_evidence_id','start','end','source_excerpt_sha256'},'Invalid excerpt selection')
        source=next((e for e in rows if e['source_task_id']==s['source_task_id'] and e['evidence_id']==s['parent_evidence_id']),None)
        require(source and source['source_type']=='recorded_scientific_excerpt' and source['excerpt_sha256']==s['source_excerpt_sha256'],'Source paragraph changed',409)
        part=next((p for p in paragraphs(source['excerpt']) if p['start']==s['start'] and p['end']==s['end']),None)
        require(part is not None and type(s['start']) is int and type(s['end']) is int,'Select an entire exact source paragraph',409)
        identity='ev-'+digest([source['checkpoint_sha256'],source['evidence_id'],s['start'],s['end']])
        require(not any(e['evidence_id']==identity for e in result),'Duplicate source paragraph')
        locator = source['locator']
        start, end = locator['start'], locator['end']
        # The selection proves offsets within the saved excerpt, not its
        # position in the original source. Only translate a consistent span.
        has_source_span = type(start) is int and type(end) is int and start >= 0 and end-start == len(source['excerpt'])
        result.append({**source,'evidence_id':identity,'parent_evidence_id':source['evidence_id'],
                       'excerpt':part['text'],'excerpt_sha256':part['sha256'],'selection':s,
                       'locator':{**locator,'start':start+part['start'] if has_source_span else None,
                                  'end':start+part['end'] if has_source_span else None}})
    return result

def excerpt_options(workflow, draft):
    rows=evidence_packet(workflow,draft,raw=True)['items'];options=[]
    for source in rows:
        if source['source_type']!='recorded_scientific_excerpt':continue
        for p in paragraphs(source['excerpt']):
            options.append({'selection':{'source_task_id':source['source_task_id'],'parent_evidence_id':source['evidence_id'],
                'start':p['start'],'end':p['end'],'source_excerpt_sha256':source['excerpt_sha256']},
                'text':p['text'],'title':source['title'],'sha256':p['sha256']})
    require(len(options)<=200,'Too many source paragraphs; choose fewer evidence dependencies',413)
    return {'task_id':draft['task_id'],'options':options,'offset_unit':'unicode_codepoints','source_checkpoint_unchanged':True}

def excerpt_context(workflow, draft, context, deps, selection):
    rows = select_excerpts(evidence_packet(workflow, draft, raw=True)['items'], selection)
    projected, dependencies = [], []
    require(all(n['kind']=='tool' and n['tool']=='evidence' for n in deps),'Select only evidence dependencies for this excerpt context',409)
    for n in deps:
        chosen=[e for e in rows if e['source_task_id']==n['task_id']]
        require(chosen,'Explicitly select paragraphs from each declared evidence dependency',409)
        science={**n['result']['scientific'],'matches':[{'source_id':e['source_id'],'evidence_id':e['evidence_id'],
            'title':e['title'],'text':e['excerpt'],'start':e['locator']['start'],'end':e['locator']['end'],
            'source_sha256':e['source_sha256']} for e in chosen]}
        result={**n['result'],'scientific':science}
        projected.append({**n,'result':result})
        # The receipt binds the original checkpoint, not the filtered result.
        dependencies.append({'task_id':n['task_id'],'result_sha256':chosen[0]['checkpoint_sha256'],'result':result})
    return {**context,'dependencies':dependencies},projected

def same_statistic(recorded, replayed):
    if type(replayed) in (int, float):
        # The Worker JSON round trip can render 4.0 as 4, but a boolean
        # must never be accepted as the numeric value 0 or 1.
        return type(recorded) in (int, float) and recorded == replayed
    if isinstance(replayed, list):
        return isinstance(recorded, list) and len(recorded) == len(replayed) and all(
            same_statistic(a, b) for a, b in zip(recorded, replayed))
    return type(recorded) is type(replayed) and recorded == replayed


_MANUSCRIPT_P = re.compile(
    r" {0,3}p[ 	]*=[ 	]*((?:[01]\.[0-9]{1,12}|\.[0-9]{1,12}|[1-9](?:\.[0-9]{1,12})?(?=[eE])|1)"
    r"(?:[eE][+-]?[0-9]{1,3})?)[ 	]+\[stats:([a-zA-Z0-9_-]{1,40})\][ 	]*"
)
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")


def check_manuscript_p(draft, task_id, value):
    """Check only standalone declarations explicitly bound to this checkpoint."""
    if type(value) not in (int, float) or not 0 < value <= 1:
        return None
    expected = Decimal(str(value))
    text = draft['result']['text']
    fence = None
    declared = []
    for line, raw in enumerate(text.split('\n'), 1):
        raw = raw.rstrip('\r')
        marker = _FENCE.fullmatch(raw)
        if marker:
            run, tail = marker.groups()
            if fence is None:
                fence = run
            elif run[0] == fence[0] and len(run) >= len(fence) and not tail.strip():
                fence = None
            continue
        if fence is not None or len(raw) > 120:
            continue
        match = _MANUSCRIPT_P.fullmatch(raw)
        if not match or match[2] != task_id:
            continue
        stated = Decimal(match[1])
        if not 0 < stated <= 1 or not -324 <= stated.as_tuple().exponent <= 0:
            continue
        # The bare upper endpoint is an exact claim, not half a p-unit.
        half_last_place = Decimal(0) if match[1] == '1' else Decimal('0.5').scaleb(stated.as_tuple().exponent)
        # Allow the half-unit implied by the printed precision, not a fixed tolerance.
        declared.append((line, abs(expected - stated) > half_last_place))
        if len(declared) > 1:
            return {'status': 'NOT_CHECKED', 'reason': 'multiple_bound_declarations'}
    if not declared:
        return {'status': 'NOT_CHECKED', 'reason': 'no_bound_declaration'}
    line, differs = declared[0]
    return {'status': 'WARNING' if differs else 'MATCHES_REPORTED_PRECISION', 'line': line}


def reconcile_statistics(workflow, draft):
    """Compare one declared, completed, same-revision Statistics checkpoint offline."""
    dependencies = set(draft['input']['deps'])
    candidates = [n for n in workflow['nodes'] if n['task_id'] in dependencies
                  and n['kind'] == 'tool' and n['tool'] == 'statistics']
    if not candidates:
        return None
    if len(candidates) != 1:
        return {'status': 'INCOMPLETE', 'scope': 'Offline replay checks at most one direct Statistics dependency.'}
    node = candidates[0]
    result = node.get('result')
    science = result.get('scientific') if isinstance(result, dict) else None
    parameters = node['input'].get('parameters')
    revision = workflow.get('project_revision')
    if (node['state'] != 'completed' or not isinstance(science, dict)
            or result.get('schema') != 'office.harness-result.v1'
            or result.get('provider_outcome') != 'completed' or type(node.get('version')) is not int
            or science.get('schema') != 'office.scientific.v1'
            or science.get('operation') != 'statistics' or science.get('network_used') is not False
            or type(revision) is not int or not same_statistic(science.get('project_revision'), revision)
            or not isinstance(parameters, dict)):
        return {'status': 'INCOMPLETE', 'scope': 'No eligible completed offline Statistics checkpoint for this revision.'}
    method = parameters.get('method', 'descriptive')
    try:
        replay = run_scientific({'revision': revision}, {'operation': 'statistics', 'parameters': parameters})
    except EngineProblem:
        return {'status': 'INCOMPLETE', 'scope': 'The saved Statistics inputs fail the current method or resource checks.'}
    # Presentation text can change independently of calculation. An old
    # result shape or method name is not enough to assert a numerical error.
    ignored = {'limitation'}
    if science.keys() - ignored != replay.keys() - ignored or science.get('method') != replay.get('method'):
        return {'status': 'INCOMPLETE', 'scope': 'The saved Statistics result shape or method differs from the current engine.'}
    fields = sorted(key for key in replay.keys() - ignored if not same_statistic(science[key], replay[key]))
    manuscript = None if fields else check_manuscript_p(draft, node['task_id'], replay.get('p_value'))
    if manuscript is None:
        draft_scope = 'This does not verify the manuscript’s claims.'
    elif manuscript['status'] == 'WARNING':
        draft_scope = f"Line {manuscript['line']}: the explicitly linked p-value differs at its stated precision."
    elif manuscript['status'] == 'MATCHES_REPORTED_PRECISION':
        draft_scope = f"Line {manuscript['line']}: the explicitly linked p-value agrees at its stated precision only."
    else:
        draft_scope = f"Draft p-value not checked; use one standalone p = <value> [stats:{node['task_id']}] declaration."
    return {'status': ('FAIL' if fields else 'WARNING' if manuscript and manuscript['status'] == 'WARNING'
                       else 'HUMAN_REVIEW_REQUIRED'),
            **({'manuscript_p_check': manuscript} if manuscript else {}),
            'scope': ('Saved Statistics output differs from offline replay.' if fields else
                      'Saved Statistics output matches offline replay. ' + draft_scope),
            'receipt': {'task_id': node['task_id'], 'checkpoint_version': node['version'],
                        'checkpoint_sha256': digest(result), 'method': method, 'matches': not fields,
                        'differing_fields': fields}}


def review_snapshot(workflow, review_id):
    review = next((n for n in workflow['nodes'] if n['task_id'] == review_id), None)
    saved = review.get('result') if review else None
    unavailable = 'Select a saved completed scientific review'
    require(review and review['state'] == 'completed' and isinstance(saved, dict), unavailable, 409)
    revised = bool(saved.get('revision'))
    require(review['tool'] == 'review' or revised, unavailable, 409)
    drafts = [review] if revised else [
        n for n in workflow['nodes'] if n['task_id'] in review['input']['deps'] and n['kind'] == 'model'
        and n['state'] == 'completed' and isinstance(n.get('result'), dict)
        and isinstance(n['result'].get('text'), str)]
    require(len(drafts) == 1, 'Review must bind exactly one completed model draft', 409)
    draft = drafts[0]
    text, science = draft['result'].get('text'), saved.get('scientific')
    citation = science.get('citation_audit') if isinstance(science, dict) else None
    claims = citation.get('claim_audit') if isinstance(citation, dict) else None
    require(isinstance(text, str) and isinstance(claims, dict) and claims.get('draft_sha256') == text_hash(text),
            'Saved review does not match this exact draft; run a new review', 409)
    quality = quality_report(text, science, draft_id=draft['task_id'], checkpoint_id=review_id,
                             checkpoint_sha256=digest(saved), statistics_reconciliation=reconcile_statistics(workflow, draft))
    return {'workflow_version': workflow['version'], 'draft_id': draft['task_id'], 'draft_version': draft['version'],
            'review_id': review_id, 'review_version': review['version'], 'quality': quality,
            'paragraphs': paragraphs(text), 'evidence_packet': evidence_packet(workflow, draft)}

def revision_scope(workflow, data):
    snapshot = review_snapshot(workflow, data.get('review_id'))
    draft = next(n for n in workflow['nodes'] if n['task_id'] == snapshot['draft_id'])
    return scope(draft['result']['text'], draft_id=draft['task_id'], draft_version=draft['version'],
        review_id=snapshot['review_id'], review_version=snapshot['review_version'],
        review_sha256=snapshot['quality']['source_checkpoint_sha256'], issues=snapshot['quality']['issues'],
        issue_ids=data.get('issue_ids'), paragraph_ids=data.get('paragraph_ids'),
        evidence=snapshot['evidence_packet']['items'], evidence_ids=data.get('evidence_ids'), agent=data.get('agent_id'))

def replay_repair(workflow, node):
    """Verify one operational repair, never learn a paper's claim as a fact."""
    from scientific_revision import apply, PATCH
    from harness_citations import review_draft
    result=node['result'];receipt=node['input'].get('repair')
    require(isinstance(receipt,dict) and result.get('revision'), 'No recorded paragraph revision',409)
    source=next((n for n in workflow['nodes'] if n['task_id']==receipt['draft_id']),None)
    require(source and source['state']=='completed' and source['version']==receipt['draft_version'], 'Revision source changed',409)
    revised={p['paragraph_id']:p for p in paragraphs(result['text'])}
    changes=[]
    for proof in result['revision']['patches']:
        p=revised.get(proof['paragraph_id']);require(p and p['sha256']==proof['result_sha256'],'Patched paragraph changed',409)
        changes.append({'paragraph_id':p['paragraph_id'],'expected_sha256':proof['expected_sha256'],'text':p['text']})
    text,proof=apply(source['result']['text'],receipt,encoded({'schema':PATCH,'expected_draft_sha256':receipt['expected_draft_sha256'],'patches':changes}))
    require(text==result['text'] and proof==result['revision'],'Repair scope replay failed',409)
    labels=frozenset('['+e['evidence_id']+']' for e in receipt['evidence'])
    excerpts=[(e['evidence_id'],e.get('title') or '',e['excerpt']) for e in receipt['evidence']]
    audit,trace=review_draft(text,labels,excerpts)
    require(result.get('scientific')=={'citation_audit':audit,'numeric_trace':trace},'Full recheck is missing or differs from replay',409)
    changed={p['paragraph_id'] for p in proof['patches'] if p['expected_sha256'] != p['result_sha256']}
    after=quality_report(text,result['scientific'],draft_id=node['task_id'],checkpoint_id=node['task_id'],checkpoint_sha256=digest(result))
    # Reproduce the original failure against exactly the same selected evidence;
    # changing the evidence set alone is not proof the paragraph repair worked.
    original = source['result']['text']
    old_audit, old_trace = review_draft(original, labels, excerpts)
    old_science = {'citation_audit': old_audit, 'numeric_trace': old_trace}
    before = quality_report(original, old_science, draft_id=source['task_id'],
                            checkpoint_id=source['task_id'], checkpoint_sha256=digest(source['result']))
    def issue_key(issue):
        return issue['paragraph_id'], issue['reason']

    original_failures = {issue_key(i) for i in before['issues']
                         if i['verification_status'] == 'explicit_lexical_check_only'}
    outstanding = {issue_key(i) for i in after['issues']}
    missing_support={i['paragraph_id'] for i in after['issues']
                     if i['issue_type'] in {'citation_id','metadata_conflict','missing_source',
                                            'missing_excerpt','unsupported_claim'}
                     or i['reason'] == 'not_found_in_cited_excerpts'}
    selected=receipt['issues']
    resolved=[i['issue_id'] for i in selected if i['verification_status']=='explicit_lexical_check_only'
              and i['paragraph_id'] in changed and i['paragraph_id'] not in missing_support
              and issue_key(i) in original_failures and issue_key(i) not in outstanding]

    def changed_findings(report):
        # Paragraph identity is stable even when a patch changes line numbers.
        return Counter((issue_key(i), tuple(i['evidence_references'])) for i in report['issues']
                       if i['paragraph_id'] in changed)

    regressions = changed_findings(after) - changed_findings(before)
    validated = (bool(selected) and len(resolved) == len(selected) and not regressions
                 and not before['limited'] and not after['limited'])
    return {'method':'exact_paragraph_and_lexical_repair_replay','contract_valid':True,
            'selected_issues':len(selected),'resolved_lexical_issue_ids':resolved,'all_selected_lexical_issues_resolved':validated,
            'scientific_truth':False,'ai_calls':0,'network_calls':0,'recheck_sha256':digest(result['scientific']),
            'semantic_verification':'HUMAN_REVIEW_REQUIRED'}

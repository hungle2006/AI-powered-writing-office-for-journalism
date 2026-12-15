"""Read-only provenance and quality projection of existing Harness checkpoints."""
from harness_contract import require, digest, encoded
from scientific_revision import paragraphs, text_hash, scope
from scientific_review import quality_report

def evidence_packet(workflow, draft):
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
        for item in items:
            excerpt = item.get('excerpt', item.get('text'))
            identity = item.get('evidence_id', item.get('source_id'))
            if not isinstance(excerpt, str) or not excerpt.strip() or not isinstance(identity, str): continue
            rows.append({'evidence_id': identity, 'source_id': item.get('source_id', item.get('id')),
                'title': item.get('title', doc.get('title')), 'doi': item.get('doi'),
                'authors': item.get('authors', doc.get('authors')), 'year': item.get('year'),
                'url': item.get('url', doc.get('url')), 'source_type': 'public_web_excerpt' if native else 'recorded_scientific_excerpt',
                'excerpt': excerpt, 'excerpt_sha256': text_hash(excerpt),
                'locator': {'page': item.get('page', doc.get('page')), 'section': item.get('section_title'),
                            'start': item.get('start'), 'end': item.get('end')},
                'source_sha256': item.get('source_sha256', item.get('body_sha256', doc.get('document_sha256'))),
                'source_task_id': key, 'source_version': n['version'], 'checkpoint_sha256': digest(result),
                'retrieved_at': item.get('retrieved_at', doc.get('retrieved_at', native.get('retrieved_at'))),
                'verification': {'retrieved': True, 'provenance': 'saved_dependency_checkpoint',
                                 'exact_excerpt_hash': True, 'semantic_support': 'NOT_CHECKED', 'human_approved': False},
                'limits': ['Metadata absent from the checkpoint remains unknown.', 'An exact excerpt is not semantic claim verification.']})
    require(len(rows) <= 64 and len(encoded(rows).encode()) <= 55000,
            'Evidence packet exceeds budget; choose fewer recorded source blocks', 413)
    require(len({r['evidence_id'] for r in rows}) == len(rows), 'Ambiguous evidence IDs; choose one provenance per excerpt', 409)
    return {'schema': 'office.structured-evidence.v1', 'project_id': workflow['project_id'],
            'workflow_id': workflow['workflow_id'], 'draft_id': draft['task_id'], 'items': rows,
            'corpus_stored': False, 'semantic_verification': 'NOT_CHECKED'}

def review_snapshot(workflow, review_id):
    review = next((n for n in workflow['nodes'] if n['task_id'] == review_id), None)
    require(review and (review['tool'] == 'review' or review.get('result', {}).get('revision')) and review['state'] == 'completed'
            and isinstance(review.get('result'), dict), 'Select a saved completed scientific review', 409)
    drafts = [review] if review.get('result', {}).get('revision') else [n for n in workflow['nodes'] if n['task_id'] in review['input']['deps'] and n['kind'] == 'model'
              and n['state'] == 'completed' and isinstance(n.get('result', {}).get('text'), str)]
    require(len(drafts) == 1, 'Review must bind exactly one completed model draft', 409)
    draft = drafts[0]; text = draft['result']['text']; science = review['result'].get('scientific', {})
    require(science.get('citation_audit', {}).get('claim_audit', {}).get('draft_sha256') == text_hash(text),
            'Saved review does not match this exact draft; run a new review', 409)
    quality = quality_report(text, science, draft_id=draft['task_id'], checkpoint_id=review_id,
                             checkpoint_sha256=digest(review['result']))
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

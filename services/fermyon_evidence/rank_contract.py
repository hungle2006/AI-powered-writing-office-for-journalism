"""Bounded private evidence retrieval using the canonical Office algorithm."""
import json
from scientific_knowledge import POLICY, retrieve_passages

MAX_BODY = 96_000
SCHEMA = 'office.evidence.worker.v1'


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate field')
        result[key] = value
    return result


def rank_payload(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_BODY:
        raise ValueError('Invalid body')
    data = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique)
    if type(data) is not dict or set(data) != {'schema', 'query', 'sources'} or data['schema'] != SCHEMA:
        raise ValueError('Invalid schema')
    query, sources = data['query'], data['sources']
    if type(query) is not str or not 1 <= len(query.strip()) <= 180 or type(sources) is not list or not 1 <= len(sources) <= 20:
        raise ValueError('Invalid query or sources')
    clean, seen = [], set()
    for source in sources:
        if type(source) is not dict or set(source) != {'source_id', 'title', 'text'}:
            raise ValueError('Invalid source')
        sid, title, body = source['source_id'], source['title'], source['text']
        if not all(type(v) is str for v in (sid, title, body)) or not 1 <= len(sid) <= 128 or len(title) > 256 or not 1 <= len(body) <= 20_000 or sid in seen:
            raise ValueError('Invalid source')
        seen.add(sid)
        clean.append((sid, title, body))
    hits = retrieve_passages(clean, query)
    result = {'schema': SCHEMA, 'policy': POLICY, 'hits': hits or [], 'llm_calls': 0, 'ai_tokens': 0}
    return json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')

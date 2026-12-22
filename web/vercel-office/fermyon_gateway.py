"""Owner-only optional remote receipt validation; default retrieval stays local."""
import hashlib
import http.client
import json
import os
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler

from scientific_runtime import EngineProblem, run

ENDPOINT = 'https://office-evidence-ranking-o2j5iqcm.fermyon.app/rank-receipts'
SCHEMA = 'office.evidence.rank-receipts.v1'
ACTIONS = frozenset(('scientific_receipt_rank_preview', 'scientific_receipt_rank_execute'))


def available(owner, env=os.environ):
    key = env.get('OFFICE_FERMYON_RANKING_KEY', '')
    return (env.get('VERCEL_ENV') == 'production' and env.get('OFFICE_SCIENTIFIC_ENABLED') == '1'
            and bool(owner) and owner == env.get('OFFICE_INTELLIGENCE_OWNER_ID')
            and env.get('OFFICE_FERMYON_RANKING_ENDPOINT') == ENDPOINT
            and isinstance(key, str) and bool(re.fullmatch(r'[A-Za-z0-9_-]{64}', key)))


def _body(payload):
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def prepare(project, params):
    if not isinstance(params, dict) or set(params) - {'query', 'source_ids'}:
        raise EngineProblem(400, 'Invalid receipt verification parameters')
    local = run(project, {'operation': 'knowledge', 'parameters': params})
    # source_id S1..S12 is revision-local; never send titles, queries or original excerpts.
    rows = []
    for hit in local['matches']:
        source_id = hit['source_id']
        if not re.fullmatch(r'S(?:[1-9]|1[0-2])', source_id):
            raise EngineProblem(502, 'Unexpected local source identity')
        rows.append({**{k: hit[k] for k in ('source_id', 'source_sha256', 'start', 'end', 'evidence_id', 'relevance')},
                     'source_index': int(source_id[1:])-1})
    return {'schema': SCHEMA, 'candidates': rows}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _send(payload, key):
    request = Request(ENDPOINT, data=_body(payload), headers={
        'Content-Type':'application/json', 'Authorization':'Bearer '+key, 'Accept':'application/json',
        'Cache-Control':'no-store'}, method='POST')
    try:
        with build_opener(_NoRedirect()).open(request, timeout=15) as response:
            if response.status != 200:
                raise EngineProblem(503, 'Fermyon receipt verification unavailable; no retry')
            body = response.read(64001)
        if len(body)>64000:
            raise EngineProblem(502, 'Invalid Fermyon receipt')
        return json.loads(body)
    except (OSError, ValueError, TypeError, http.client.HTTPException, RecursionError):
        raise EngineProblem(503, 'Fermyon receipt verification unavailable; no retry') from None


def dispatch(project, request, owner, env=os.environ, *, send=_send):
    if not available(owner, env):
        raise EngineProblem(503, 'Fermyon is not configured for this owner')
    action = request.get('action')
    common = {'action','id','revision','parameters'}
    allowed = common | ({'approved_sha256','consent','destination'} if action == 'scientific_receipt_rank_execute' else set())
    if action not in ACTIONS or set(request)-allowed:
        raise EngineProblem(400, 'Invalid receipt verification request')
    payload = prepare(project, request.get('parameters', {}))
    # Bind the precise metadata, provider destination, owner, project and revision.
    grant = {'destination': ENDPOINT,'owner':owner,'project_id':request.get('id'),'revision':project.get('revision'),'payload':payload}
    digest = hashlib.sha256(_body(grant)).hexdigest()
    if action == 'scientific_receipt_rank_preview':
        return {'destination':ENDPOINT,'payload':payload,'approved_sha256':digest,'network_used':False,
                'limitation':'Receipt metadata only; no source text, query, or semantic evidence validation.'}
    if request.get('consent') is not True or request.get('approved_sha256') != digest or request.get('destination') != ENDPOINT:
        raise EngineProblem(400, 'Approve exact Fermyon receipt metadata and destination before sending')
    expected = [{'evidence_id':r['evidence_id'],'relevance':r['relevance']} for r in sorted(payload['candidates'], key=lambda x:(-x['relevance'],x['source_index'],x['start']))[:10]]
    if not expected:
        return {'schema':SCHEMA,'verification':'no_candidates','ranked':[],'network_used':False,'llm_calls':0,'ai_tokens':0}
    result = send(payload, env['OFFICE_FERMYON_RANKING_KEY'])
    if not isinstance(result,dict) or result != {'schema':SCHEMA,'verification':'identity_and_order_only','ranked':expected,'llm_calls':0,'ai_tokens':0}:
        raise EngineProblem(502, 'Fermyon receipt mismatch; local ranking unchanged')
    return {**result,'network_used':True,'project_revision':project.get('revision')}

"""Optional owner-approved Appwrite statistics comparison; never replaces local results."""
import hashlib
import http.client
import json
import math
import os
from urllib.request import Request, build_opener, HTTPRedirectHandler

from scientific_runtime import EngineProblem, run

ENDPOINT = 'https://sgp.cloud.appwrite.io/v1/functions/office-statistics-pilot/executions'
PROJECT = '6b254925000221972cef'
SCHEMA = 'office.statistics.worker.v1'
ACTIONS = frozenset(('scientific_appwrite_preview', 'scientific_appwrite_execute'))
FIELDS = ('n', 'mean', 'median', 'sample_sd', 'min', 'max', 'sample_variance')


def available(owner, env=os.environ):
    key = env.get('OFFICE_APPWRITE_STATS_KEY', '')
    return (env.get('VERCEL_ENV') == 'production' and env.get('OFFICE_SCIENTIFIC_ENABLED') == '1'
            and bool(owner) and owner == env.get('OFFICE_INTELLIGENCE_OWNER_ID')
            and env.get('OFFICE_APPWRITE_STATS_ENDPOINT') == ENDPOINT
            and isinstance(key, str) and 32 <= len(key) <= 1024 and key.isascii()
            and all(33 <= ord(c) <= 126 for c in key))


def _body(payload):
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def _prepare(project, params):
    if not isinstance(params, dict) or set(params) != {'method', 'values', 'include_variance'} or (
            params['method'] != 'descriptive' or params['include_variance'] is not True):
        raise EngineProblem(400, 'Only descriptive statistics with variance is supported')
    values = params['values']
    if type(values) is not list or not 2 <= len(values) <= 10000 or not all(
            type(v) in (int, float) and abs(v) <= 1e100 and math.isfinite(v) for v in values):
        raise EngineProblem(400, 'Invalid numeric sample')
    payload = {'schema': SCHEMA, **params}
    if len(_body(payload)) > 20000:
        raise EngineProblem(400, 'Numeric sample exceeds Appwrite size limit')
    expected = run(project, {'operation': 'statistics', 'parameters': params})
    return payload, {k: expected[k] for k in FIELDS}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _send(payload, key):
    data = {'body': _body(payload).decode('ascii'), 'async': False, 'path': '/', 'method': 'POST',
            'headers': {'Content-Type': 'application/json'}}
    req = Request(ENDPOINT, data=_body(data), method='POST', headers={
        'Content-Type': 'application/json', 'Accept': 'application/json',
        'X-Appwrite-Project': PROJECT, 'X-Appwrite-Key': key, 'Cache-Control': 'no-store'})
    try:
        with build_opener(_NoRedirect()).open(req, timeout=15) as response:
            if response.status not in (200, 201):
                raise EngineProblem(503, 'Appwrite execution unavailable; no retry')
            raw = response.read(64001)
        if len(raw) > 64000:
            raise EngineProblem(502, 'Invalid Appwrite execution')
        execution = json.loads(raw)
        if not isinstance(execution, dict) or execution.get('status') != 'completed' or execution.get('responseStatusCode') != 200:
            raise EngineProblem(502, 'Appwrite execution not completed; no retry')
        return json.loads(execution['responseBody'])
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException, RecursionError):
        raise EngineProblem(503, 'Appwrite execution unavailable; no retry') from None


def dispatch(project, request, owner, env=os.environ, *, send=_send):
    if not available(owner, env):
        raise EngineProblem(503, 'Appwrite is not configured for this owner')
    action = request.get('action')
    common = {'action', 'id', 'revision', 'parameters'}
    allowed = common | ({'approved_sha256', 'consent', 'destination'} if action == 'scientific_appwrite_execute' else set())
    if action not in ACTIONS or set(request) - allowed:
        raise EngineProblem(400, 'Invalid Appwrite statistics request')
    payload, expected = _prepare(project, request.get('parameters'))
    grant = {'destination': ENDPOINT, 'owner': owner, 'project_id': request.get('id'),
             'revision': project.get('revision'), 'payload': payload}
    digest = hashlib.sha256(_body(grant)).hexdigest()
    if action == 'scientific_appwrite_preview':
        return {'destination': ENDPOINT, 'payload': payload, 'approved_sha256': digest, 'network_used': False}
    if request.get('consent') is not True or request.get('approved_sha256') != digest or request.get('destination') != ENDPOINT:
        raise EngineProblem(400, 'Approve exact numeric sample and destination before sending')
    result = send(payload, env['OFFICE_APPWRITE_STATS_KEY'])
    metadata = {'schema': SCHEMA, 'method': 'descriptive', 'llm_calls': 0, 'ai_tokens': 0,
                'limitation': 'Descriptive statistics only; no hypothesis test or causal conclusion.'}
    if (not isinstance(result, dict) or set(result) != set(metadata) | set(expected)
            or any(result.get(k) != v or type(result.get(k)) is not type(v) for k, v in metadata.items())
            or any(type(result[k]) not in (int, float) or result[k] != v for k, v in expected.items())):
        raise EngineProblem(502, 'Appwrite statistics mismatch; local results unchanged')
    return {**metadata, **expected, 'network_used': True, 'project_revision': project.get('revision'),
            'verification': 'exact_local_match'}

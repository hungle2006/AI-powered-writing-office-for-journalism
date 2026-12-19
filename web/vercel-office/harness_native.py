"""Harness adapter for the existing owner-scoped, read-only Search gateway.

Only reviewed public query text leaves the application. Project context, memory,
model credentials and session identifiers stay behind the established gateway.
"""
import uuid
import search_gateway
from harness_contract import require


def destination(owner, env):
    require(env.get('OFFICE_SEARCH_ENABLED') == '1', 'Native Search is disabled', 503)
    try:
        owners = {str(uuid.UUID(v.strip())) for v in env.get('OFFICE_SEARCH_OWNERS', '').split(',') if v.strip()}
    except ValueError:
        require(False, 'Native Search authorization is not configured', 503)
    require(owner in owners, 'Account is not approved for Native Search', 403)
    try:
        url, _ = search_gateway.configuration(env)
    except search_gateway.Problem as error:
        require(False, str(error), error.status)
    return url


def configured(owner, env):
    try:
        destination(owner, env)
        return True
    except Exception:
        return False


def disclosure(owner, parameters, env):
    return {'destination': destination(owner, env), 'action': 'search_research',
            'query': parameters['query'].strip(), 'limit': parameters.get('limit', 1),
            'data_sent': 'public_query_only', 'mode': 'read_existing_index_no_crawl'}


def execute(owner, parameters, token, bridge, account, env):
    reviewed = disclosure(owner, parameters, env)
    request = {'action': 'search_research', 'expected_owner': owner, 'consent': True,
               'query': reviewed['query'], 'limit': reviewed['limit']}
    try:
        response = search_gateway.dispatch(request, token, bridge, account.owner_for, env, transport=search_gateway.upstream)
    except search_gateway.Problem as error:
        require(False, str(error), error.status)
    return {'schema': 'office.harness-native.v1', 'operation': 'native_search',
            'packet': response['packet'], 'sha256': response['sha256'],
            'scope': 'approved indexed public snapshots only; not a whole-web search',
            'verification': 'retrieved_not_fact_verified', 'llm_calls': 0, 'ai_tokens': 0}


def saved_excerpt_keys(node):
    """Validated saved identities only; never read an index or external URL."""
    if node.get('state') != 'completed' or node.get('kind') != 'tool' or node.get('tool') != 'native_search':
        return None
    params = (node.get('input') or {}).get('parameters') or {}
    result = (node.get('result') or {}).get('native_search')
    if not isinstance(result, dict) or result.get('schema') != 'office.harness-native.v1':
        return None
    query, limit = params.get('query'), params.get('limit', 1)
    if not isinstance(query, str) or type(limit) is not int or not 1 <= limit <= 3:
        return None
    try:
        validated = search_gateway.validate('search_research',
            {key:result[key] for key in ('packet','sha256')}, {'query':query.strip(),'limit':limit})
    except (KeyError, ValueError, TypeError, RecursionError):
        return None
    keys = {}
    for row in validated['packet']['sources']:
        evidence_id = row['evidence_id']
        value = tuple(row[key] for key in ('id','body_sha256','offset','excerpt','url','title'))
        if not row['excerpt'].strip() or (evidence_id in keys and keys[evidence_id] != value):
            return None
        keys[evidence_id] = value
    return keys

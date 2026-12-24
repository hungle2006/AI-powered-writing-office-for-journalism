"""Private, bounded descriptive-statistics worker; no storage, network or AI."""
import json
import math
import statistics

MAX_BODY = 20000
SCHEMA = 'office.statistics.worker.v1'


def calculate(data):
    if type(data) is not dict or set(data) - {'schema', 'method', 'values', 'include_variance'}:
        raise ValueError('Invalid parameters')
    if data.get('schema') != SCHEMA or data.get('method') != 'descriptive':
        raise ValueError('Unsupported method')
    variance = data.get('include_variance', False)
    if type(variance) is not bool:
        raise ValueError('include_variance must be boolean')
    values = data.get('values')
    if not isinstance(values, list) or not 2 <= len(values) <= 10000 or not all(
            type(v) in (int, float) and math.isfinite(v) and (v == 0 or 1e-100 <= abs(v) <= 1e100) for v in values):
        raise ValueError('Invalid numeric sample')
    var = statistics.variance(values)
    return {'schema': SCHEMA, 'method': 'descriptive', 'n': len(values),
            'mean': statistics.mean(values), 'median': statistics.median(values),
            'sample_sd': math.sqrt(var), 'min': min(values), 'max': max(values),
            **({'sample_variance': var} if variance else {}),
            'llm_calls': 0, 'ai_tokens': 0,
            'limitation': 'Descriptive statistics only; no hypothesis test or causal conclusion.'}


def _unique(pairs):
    x = {}
    for k, v in pairs:
        if k in x:
            raise ValueError('Duplicate field')
        x[k] = v
    return x


def main(context):
    if context.req.method != 'POST' or context.req.path != '/':
        return context.res.json({'error': 'Unsupported request'}, 405)
    try:
        raw = context.req.body_text
        if not isinstance(raw, str) or len(raw.encode('utf-8')) > MAX_BODY:
            raise ValueError('Body too large')
        payload = json.loads(raw, object_pairs_hook=_unique)
        result = calculate(payload)
        json.dumps(result, allow_nan=False)
        return context.res.json(result, 200)
    except (TypeError, ValueError, ArithmeticError, RecursionError):
        return context.res.json({'error': 'Invalid statistics request'}, 400)

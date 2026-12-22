"""Compare the pre-change double analysis and scoped review on synthetic drafts.

Run from the repository: python scripts/benchmarks/benchmark_scoped_review.py
No provider, network, private content, persisted task, or Production timing.
"""
import json
import statistics
import time

from _web_root import add_web_root

add_web_root()

from harness_citations import review_checkpoint
from scientific_runtime import run


def fixture(size):
    ident = 'web-' + 'a' * 24 + '-0'
    label = '[' + ident + ']'
    clauses = [f'Measured {i+10} people in 2024.' for i in range(size)]
    # Draft id scope and legacy project labels intentionally differ.
    draft = '# Results\n' + '\n'.join(c[:-1] + f' [S1, {ident}].' for c in clauses)
    body = ' '.join(clauses)
    project = {'revision': 1, 'draft': draft, 'sources': [{'title':'Unselected', 'text':body}]}
    excerpts = [(ident, 'Saved fixture', body)]
    return project, excerpts, {label}


def compare(size, pairs=60):
    project, excerpts, labels = fixture(size)
    req = {'operation':'review', 'parameters':{}}
    reviewer = lambda text: review_checkpoint(text, labels, excerpts)
    def old():
        result = run(project, req, env={})
        audit, trace, references = reviewer(project['draft'])
        return {**result, 'citation_audit':audit, 'numeric_trace':trace,
                'checks':{**result['checks'], **references}}

    def current():
        return run(project, req, env={}, scoped_review=reviewer)

    # Canonical JSON comparison includes full offsets, digests, warnings and
    # limitations, not just the number of reported claims.
    canonical = lambda result: json.dumps(result, sort_keys=True, ensure_ascii=False)
    assert canonical(old()) == canonical(current())
    expected = canonical(current())
    timings = [[], []]
    functions = (old, current)
    for i in range(pairs):
        for ix in ((0, 1) if i % 2 == 0 else (1, 0)):
            start = time.perf_counter_ns()
            value = functions[ix]()
            timings[ix].append((time.perf_counter_ns() - start) / 1e6)
            assert canonical(value) == expected

    def summarize(values):
        return {'p50_ms': round(statistics.median(values), 3),
                'p95_ms': round(sorted(values)[(95*len(values)+99)//100-1], 3)}
    return {'lines':size, 'pairs':pairs, 'identical_result_pairs':pairs, 'result_bytes':len(expected.encode()),
            'before':summarize(timings[0]), 'after':summarize(timings[1])}


if __name__ == '__main__':
    print(json.dumps({'scope':'local synthetic scientific tool only',
                      'zero_model_calls':True, 'fixtures':[compare(n) for n in (12, 24, 48)]}, indent=2))

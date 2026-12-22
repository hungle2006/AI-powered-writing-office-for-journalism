"""Timing of bounded statistics only: no provider, transport, or production claims."""
import json
from math import ceil
from time import perf_counter_ns

from _web_root import add_web_root

add_web_root()

from harness_performance import StatisticsCache
from scientific_runtime import run

samples = 400
project = {"id": "fixture-project", "revision": 1}
request = {"operation": "statistics", "parameters": {"values":[i/13 for i in range(500)]}}
cache = StatisticsCache()
before, after = [], []
expected = run(project, request)
assert cache.run("fixture-owner", "fixture-snapshot", project, request, run) == expected
for _ in range(samples):
    start = perf_counter_ns()
    left = run(project, request)
    before.append(perf_counter_ns() - start)
    start = perf_counter_ns()
    right = cache.run("fixture-owner", "fixture-snapshot", project, request, run)
    after.append(perf_counter_ns() - start)
    assert left == right == expected

def info(data):
    ordered = sorted(data)
    return {f"p{p}_ms": round(ordered[ceil(len(data)*p/100)-1]/1e6, 6) for p in (50, 95)}

print(json.dumps({"fixture_samples": samples, "baseline_algorithm_only": info(before),
                  "warm_cache_only": info(after), "identical_results": True, "model_calls": 0}))

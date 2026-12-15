"""Measured spans and a warm-instance cache for pure statistics only.

Neither path changes the prompt, workflow graph, exact-input fingerprint,
provider selection, claims, or persisted checkpoint shape.
"""
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
import json
import time

from harness_contract import digest

SPAN_NAMES = frozenset(("request", "bridge", "plan", "decision_roundtrip", "compile", "model_roundtrip", "provider_adapter", "quota_reserve", "provider_ledger", "algorithm", "checkpoint"))
_ACTIVE = ContextVar("harness_performance_recorder", default=None)


class Recorder:
    def __init__(self, clock=time.monotonic_ns):
        self._clock = clock
        self._totals = {}
        self._lock = Lock()

    @contextmanager
    def span(self, name):
        if name not in SPAN_NAMES:
            raise ValueError("Unsupported metric")
        start = self._clock()
        try:
            yield
        finally:
            elapsed = max(0, self._clock() - start)
            with self._lock:
                self._totals[name] = self._totals.get(name, 0) + elapsed

    def upstream_first_text(self, elapsed_seconds):
        elapsed = max(0,min(300_000_000_000,int(elapsed_seconds*1e9)))
        with self._lock:
            previous = self._totals.get("upstream_ttft_min", elapsed)
            self._totals["upstream_ttft_min"] = min(previous, elapsed)

    def header(self):
        with self._lock:
            return ", ".join(f"h_{name};dur={elapsed/1e6:.3f}" for name, elapsed in sorted(self._totals.items()))


@contextmanager
def record_request():
    recorder = Recorder()
    token = _ACTIVE.set(recorder)
    try:
        with recorder.span("request"):
            yield recorder
    finally:
        _ACTIVE.reset(token)


@contextmanager
def span(name):
    recorder = _ACTIVE.get()
    if recorder is None:
        yield
    else:
        with recorder.span(name):
            yield


def upstream_first_text(elapsed_seconds):
    recorder = _ACTIVE.get()
    if recorder is not None:
        recorder.upstream_first_text(elapsed_seconds)


class StatisticsCache:
    """Owner + project + authenticated snapshot + exact input; no model results."""
    def __init__(self, *, clock=time.monotonic, seconds=120, capacity=64):
        self._cache = OrderedDict()
        self._clock = clock
        self._seconds = seconds
        self._capacity = capacity
        self._lock = Lock()

    def run(self, owner, snapshot, project, spec, evaluate):
        # Restrict caching to audited descriptive statistics and sign test. Any
        # other scientific operation, OCR, retrieval or inference is uncached.
        if spec.get("operation") != "statistics":
            return evaluate(project, spec)
        key = digest(["office.harness.stats.v1", owner, snapshot,
                      project["id"], project["revision"], spec])
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] > self._clock():
                self._cache.move_to_end(key)
                return json.loads(hit[1])
            if hit:
                self._cache.pop(key, None)
        result = evaluate(project, spec)
        serialized = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        with self._lock:
            self._cache[key] = (self._clock()+self._seconds, serialized)
            self._cache.move_to_end(key)
            while len(self._cache) > self._capacity:
                self._cache.popitem(last=False)
        return result


STATISTICS_CACHE = StatisticsCache()

import concurrent.futures
import contextvars
import unittest

import harness_performance as perf
from scientific_runtime import run


class HarnessPerformance(unittest.TestCase):
    def test_timing_is_scoped_to_one_request_and_allowlisted(self):
        called = iter([0, 2_000_000])
        recorder = perf.Recorder(clock=lambda: next(called))
        with recorder.span("compile"):
            pass
        self.assertEqual(recorder.header(), "h_compile;dur=2.000")
        with self.assertRaises(ValueError):
            with recorder.span("query;secret=foo"):
                pass
        with perf.record_request() as outer:
            with perf.record_request() as inner:
                with perf.span("bridge"):
                    pass
            self.assertIn("h_bridge", inner.header())
            self.assertNotIn("h_bridge", outer.header())
        self.assertIn("h_request", outer.header())

    def test_parallel_spans_are_separate_from_wall_clock(self):
        with perf.record_request() as rec:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                def work():
                    with perf.span("bridge"):
                        return 42
                futures = [pool.submit(contextvars.copy_context().run, work) for _ in range(4)]
                self.assertEqual([f.result() for f in futures], [42]*4)
        self.assertIn("h_bridge;dur=", rec.header())
        self.assertIn("h_request;dur=", rec.header())

    def test_statistics_cache_scope_immutability_expiry_and_exact_equivalence(self):
        t = [1]
        cache = perf.StatisticsCache(clock=lambda: t[0], seconds=5)
        project = {"id": "one", "revision": 2}
        request = {"operation": "statistics", "parameters": {"values": [2, 4, 6]}}
        expected = run(project, request)
        seen = []
        def evaluate(p, s):
            seen.append(p["id"])
            return run(p, s)
        def get(owner="owner", snap="same", p=project, s=request):
            return cache.run(owner, snap, p, s, evaluate)
        first = get()
        self.assertEqual(first, expected)
        first["mean"] = 500
        self.assertEqual(get(), expected)
        self.assertEqual(list(get()), list(expected))
        self.assertEqual(seen, ["one"])
        get(owner="different")
        get(snap="changed")
        get(p={"id": "two", "revision": 2})
        get(p={"id": "one", "revision": 3})
        self.assertEqual(len(seen), 5)
        t[0] += 6
        self.assertEqual(get(), expected)
        self.assertEqual(len(seen),6)

    def test_no_nonstats_cache_no_error_cache(self):
        cache = perf.StatisticsCache()
        project = {"id": "one", "revision": 1}
        calls = []
        def billable_untyped(p,s):
            calls.append(s)
            return {"example":True}
        for _ in range(2):
            cache.run("owner","sha",project,{"operation":"model"},billable_untyped)
        self.assertEqual(len(calls),2)
        invalid={"operation":"statistics","parameters":{"values":[]}}
        for _ in range(2):
            with self.assertRaises(ValueError):
                cache.run("owner","sha",project,invalid,lambda p,s: (_ for _ in ()).throw(ValueError("failed")))
        self.assertEqual(len(cache._cache),0)

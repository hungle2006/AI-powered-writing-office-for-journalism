import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.local_engine.queue import Queue
from services.search_engine.engine import Engine
from services.search_engine.research_orchestrator import (
    LEGACY_PLAN, PLAN, _coverage, advance, cancel, digest, prepare, reopen, start,
)


class Gateway:
    owner = "test-owner"
    def verified_owner(self):
        return self.owner

    def execute(self, *_):
        raise AssertionError("No AI dispatch in the deterministic pilot")


class ResearchOrchestratorTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        state = Path(work.name)
        self.engine = Engine(state/"public.sqlite")
        self.queue = Queue(state/"research.sqlite")
        self.addCleanup(self.engine.close)
        self.addCleanup(self.queue.close)
        self.gateway = Gateway()
        for target in ("https://example.org/", "https://example.net/"):
            self.engine.enqueue(target)
        def public_fixture(url):
            if url.endswith("/robots.txt"):
                return 404, "text/plain", b""
            text = (b"<title>Fixture Uno</title><p>Population alpha.</p>" if "example.org" in url
                    else b"<title>Fixture Dos</title><p>Methods beta.</p>")
            return 200, "text/html", text
        self.assertEqual(self.engine.crawl(2, 0, transport=public_fixture, sleep=lambda _:None)["indexed"],2)

    def submit(self, key="run", min_origins=2, queries=("population alpha","methods beta")):
        preview = prepare(queries, min_origins=min_origins)
        return start(self.queue,self.gateway,key,preview,preview["approval_sha256"])

    def run_to_end(self, key="run"):
        for _ in range(5):
            response = advance(self.queue,self.gateway,self.engine,key)
            if response["status"] in ("paused","waiting_approval","cancelled"):
                return response
        self.fail("Budget did not end research")

    def test_plan_requires_exact_approval_and_deduplicates_job(self):
        preview = prepare(["population alpha"])
        with self.assertRaises(PermissionError):
            start(self.queue,self.gateway,"denied",preview,"0"*64)
        with self.assertRaises(PermissionError):
            self.queue.find_request(self.gateway.owner,"denied")
        with self.assertRaises(ValueError):
            prepare(["same", "SAME"])
        self.assertEqual(self.submit(),self.submit())
        with self.assertRaises(ValueError):
            self.submit(queries=("other query",))

    def test_checkpointed_rounds_find_sources_and_preserve_exact_offsets(self):
        self.submit()
        first = advance(self.queue,self.gateway,self.engine,"run")
        self.assertEqual(first["tasks"][0]["status"],"completed")
        self.assertEqual(first["tasks"][1]["status"],"queued")
        result = self.run_to_end()
        self.assertEqual(result["status"],"waiting_approval")
        report = result["tasks"][-1]["checkpoint"]
        self.assertEqual(report["rounds_searched"],2)
        self.assertEqual(report["origin_count"],2)
        self.assertEqual(report["verification"]["verification"],"trusted_snapshot_offsets_checked")
        self.assertEqual(report["claim_review"],"required")
        self.assertEqual(report["ai_calls"],0)
        for source in report["sources"]:
            snap = self.engine.read(source["id"],source["offset"],len(source["excerpt"]))
            self.assertEqual(source["excerpt"],snap["excerpt"])
            self.assertIn(f"[{source['evidence_id']}]",report["text"])
        with patch.object(self.engine,"search",side_effect=AssertionError("replay")):
            self.assertEqual(reopen(self.queue,self.gateway,"run"),result)
            self.assertEqual(advance(self.queue,self.gateway,self.engine,"run"),result)
        self.gateway.owner="other"
        with self.assertRaises(PermissionError):
            reopen(self.queue,self.gateway,"run")

    def test_early_stop_and_incomplete_budget_are_explicit(self):
        self.submit(min_origins=1)
        report = self.run_to_end()["tasks"][-1]["checkpoint"]
        self.assertEqual(report["rounds_searched"],1)
        self.assertEqual(report["stop_reason"],"origin_target_met")
        self.submit(key="missing",queries=("not indexed",))
        report = self.run_to_end("missing")["tasks"][-1]["checkpoint"]
        self.assertEqual(report["stop_reason"],"query_budget_exhausted")
        self.assertTrue(report["gap_requires_review"])
        self.assertEqual(report["sources"],[])

    def index_population_mirror(self):
        self.engine.enqueue("https://example.com/")
        def fixture(url):
            if url.endswith("/robots.txt"):
                return 404, "text/plain", b""
            return 200, "text/html", b"<title>Fixture Uno</title><p>Population alpha.</p>"
        self.assertEqual(self.engine.crawl(1, 0, transport=fixture, sleep=lambda _:None)["indexed"], 1)

    def test_mirrors_keep_provenance_and_do_not_skip_approved_gap_round(self):
        self.index_population_mirror()
        self.submit()
        report = self.run_to_end()["tasks"][-1]["checkpoint"]
        self.assertEqual(report["rounds_searched"], 2)
        self.assertEqual(report["origin_count"], 3)
        self.assertEqual(report["coverage_count"], 2)
        self.assertEqual(report["stop_reason"], "origin_target_met")
        self.assertEqual(len({s["evidence_id"] for s in report["sources"]}), 3)

        self.submit(key="mirrors-only", queries=("population alpha", "not indexed"))
        report = self.run_to_end("mirrors-only")["tasks"][-1]["checkpoint"]
        self.assertEqual(report["rounds_searched"], 2)
        self.assertEqual(report["origin_count"], 2)
        self.assertEqual(report["coverage_count"], 1)
        self.assertEqual(report["stop_reason"], "query_budget_exhausted")
        self.assertTrue(report["gap_requires_review"])

    def test_legacy_approved_plan_retains_exact_host_only_behavior(self):
        self.index_population_mirror()
        preview = prepare(["population alpha", "methods beta"])
        plan = {**preview["plan"], "schema":LEGACY_PLAN}
        legacy = {"plan":plan, "approval_sha256":digest(plan)}
        with self.assertRaises(PermissionError):
            start(self.queue, self.gateway, "denied", legacy, preview["approval_sha256"])
        start(self.queue, self.gateway, "legacy", legacy, legacy["approval_sha256"])
        advance(self.queue, self.gateway, self.engine, "legacy")
        with patch.object(self.engine, "search", side_effect=AssertionError("legacy plan changed")):
            result = self.run_to_end("legacy")
        report = result["tasks"][-1]["checkpoint"]
        self.assertEqual(report["rounds_searched"], 1)
        self.assertEqual(report["origin_count"], 2)
        self.assertNotIn("coverage_count", report)

    def test_coverage_matches_distinct_hosts_and_bodies_without_greedy_loss(self):
        sources = [
            {"url":"https://a.example/1", "body_sha256":"a"},
            {"url":"https://a.example/2", "body_sha256":"b"},
            {"url":"https://b.example/1", "body_sha256":"a"},
            {"url":"https://c.example/1", "body_sha256":"a"},
        ]
        self.assertEqual(_coverage(sources, PLAN), (3, 2))
        self.assertEqual(_coverage(sources[::-1], PLAN), (3, 2))

    def test_cancel_invalidates_an_active_lease_without_replay(self):
        job = self.submit()
        claim = self.queue.claim(self.gateway.owner,job)
        self.assertEqual(cancel(self.queue,self.gateway,"run"),"cancelled")
        with self.assertRaises(PermissionError):
            self.queue.save(self.gateway.owner,job,claim["id"],claim["lease"],{},status="completed")
        with patch.object(self.engine,"search",side_effect=AssertionError("cancelled job dispatched")):
            self.assertEqual(advance(self.queue,self.gateway,self.engine,"run")["status"],"cancelled")

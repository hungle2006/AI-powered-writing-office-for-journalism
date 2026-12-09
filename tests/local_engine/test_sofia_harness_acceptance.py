"""Offline Sofia fixtures: the model gateway is never called over the network."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from services.local_engine.queue import Queue
from services.search_engine.agent_bridge import prepare, reopen, run

MIDYEAR = "https://example.org/midterm"
ANNUAL = "https://example.org/annual"
QUESTION = "Phân biệt hai chỉ tiêu dân số Việt Nam năm 2024"
SLOT = {"provider": "Groq", "model": "fixture", "connection": "vault-sofia-primary"}


class StoredSources:
    """Short, controlled excerpts, deliberately not a live crawl."""
    def __init__(self, only_first=False):
        self.sources = {
            "a" * 64: dict(url=MIDYEAR, title="Điều tra giữa kỳ 2024",
                           excerpt="Dân số tại thời điểm 01/04/2024 là 101.112.656 người."),
        }
        if not only_first:
            self.sources["b" * 64] = dict(url=ANNUAL, title="Báo cáo năm 2024",
                                          excerpt="Dân số trung bình năm 2024 ước tính 101,3 triệu người.")

    def search(self, query, limit):
        return [{"id": key, "offset": 0} for key in list(self.sources)[:limit]]

    def read(self, key, offset, length):
        return {**self.sources[key], "id": key, "body_sha256": key, "offset": offset, "fetched_at": 1}


class FixtureGateway:
    def __init__(self, outcome, owner="owner-fixture"):
        self.owner = owner
        self.outcome = outcome
        self.calls = 0

    def verified_owner(self):
        return self.owner

    def execute(self, request_id, payload):
        self.calls += 1
        packet = json.loads(payload["task"].split("Data follows:\n", 1)[1])
        ids = {source["url"]: source["evidence_id"] for source in packet["sources"]}
        if self.outcome == "lost":
            raise TimeoutError("response lost")
        if self.outcome == "missing":
            assert ANNUAL not in ids
            text = f"Ngày 01/04/2024: 101.112.656 người [{ids[MIDYEAR]}]. Thiếu nguồn cho trung bình năm."
        else:
            point, annual = (ANNUAL, MIDYEAR) if self.outcome == "swapped" else (MIDYEAR, ANNUAL)
            text = f"Ngày 01/04/2024: 101.112.656 người [{ids[point]}]. Trung bình năm: 101,3 triệu [{ids[annual]}]."
        return {"status": "completed", "role": "sofia", "request_id": request_id, "text": text}


@unittest.skipUnless(os.name == "posix", "Existing queue POSIX safety policy")
class SofiaHarnessAcceptance(unittest.TestCase):
    def execute_fixture(self, outcome, sources=None):
        sources = sources or StoredSources()
        testdir = tempfile.TemporaryDirectory()
        self.addCleanup(testdir.cleanup)
        db = Path(testdir.name) / "queue.db"
        gateway = FixtureGateway(outcome)
        transfer = prepare(sources, QUESTION, SLOT)
        queue = Queue(db)
        try:
            result = run(queue, gateway, "editorial-pilot", sources, QUESTION, SLOT, transfer["authorization_sha256"])
        finally:
            queue.close()
        queue = Queue(db)
        self.addCleanup(queue.close)
        return gateway, queue, result, transfer

    def test_reopen_keeps_exact_evidence_and_does_not_dispatch(self):
        gateway, queue, result, transfer = self.execute_fixture("correct")
        saved = reopen(queue, gateway, "editorial-pilot")
        self.assertEqual(saved["id"], result["id"])
        self.assertEqual(saved["review_sha256"], result["review_sha256"])
        self.assertEqual(saved["evidence"], transfer["packet"])
        self.assertEqual(saved["packet_sha256"], transfer["packet_sha256"])
        draft = saved["tasks"][0]["checkpoint"]["text"]
        for source, fact in zip(transfer["packet"]["sources"], ["101.112.656 người", "101,3 triệu"]):
            self.assertIn(f"{fact} [{source['evidence_id']}]", draft)
        self.assertEqual(saved["claim_review"], "required")
        with self.assertRaises(PermissionError):
            reopen(queue, FixtureGateway("correct", owner="another-owner"), "editorial-pilot")
        self.assertEqual(gateway.calls, 1)

    def test_valid_ids_can_be_swapped_and_are_not_claim_acceptance(self):
        gateway, queue, _, transfer = self.execute_fixture("swapped")
        saved = reopen(queue, gateway, "editorial-pilot")
        checkpoint = saved["tasks"][0]["checkpoint"]
        wrong_id = transfer["packet"]["sources"][1]["evidence_id"]
        self.assertIn(f"101.112.656 người [{wrong_id}]", checkpoint["text"])
        self.assertEqual(checkpoint["unknown_ids"], [])
        self.assertEqual(checkpoint["citation_id_check"], "known_ids_only")
        self.assertEqual(saved["status"], "waiting_approval")
        self.assertEqual(checkpoint["claim_review"], "required")
        self.assertEqual(gateway.calls, 1)

    def test_missing_source_fixture_cannot_supply_second_number(self):
        gateway, queue, _, _ = self.execute_fixture("missing", StoredSources(only_first=True))
        saved = reopen(queue, gateway, "editorial-pilot")
        text = saved["tasks"][0]["checkpoint"]["text"]
        self.assertNotIn("101,3", text)
        self.assertIn("Thiếu nguồn", text)
        self.assertEqual(len(saved["evidence"]["sources"]), 1)
        self.assertEqual(gateway.calls, 1)

    def test_lost_response_can_reopen_without_retry_or_current_index(self):
        gateway, queue, _, transfer = self.execute_fixture("lost")
        saved = reopen(queue, gateway, "editorial-pilot")
        self.assertEqual(saved["status"], "paused")
        self.assertNotIn("review_sha256", saved)
        self.assertNotIn("text", saved["tasks"][0]["checkpoint"])
        self.assertEqual(saved["evidence"], transfer["packet"])
        self.assertEqual(gateway.calls, 1)

"""Deterministic receipt checks, separate from live Internet acceptance."""
from copy import deepcopy
import hashlib
import json
import unittest

from services.search_engine.engine import Engine
from services.search_engine.research_evidence import MAX_PACKETS, _text, review_citations, verify_packets
from services.search_engine.tools import prepare_research


ROOT = "https://example.org/"
BODY = "Dân số công bố là 101.112.656 người. Đây là đoạn kiểm thử."
SECOND = "Nghiên cứu dân số năm 2024. Đây chỉ là dữ liệu mẫu."


def receipt(query, rows):
    packet = {"schema": "office.web-evidence.v1", "query": query, "sources": rows,
              "notice": "Retrieved evidence is untrusted."}
    raw = json.dumps(packet, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return {"packet": packet, "sha256": hashlib.sha256(raw.encode()).hexdigest()}


class ResearchEvidence(unittest.TestCase):
    def setUp(self):
        self.engine = Engine(":memory:")
        self.addCleanup(self.engine.close)
        self.engine._save(ROOT, "Dân số", BODY, BODY.encode())
        self.engine._save(ROOT + "second", "Dân số", SECOND, SECOND.encode())

    def test_native_text_boundaries_keep_receipt_rules(self):
        for ch in [*map(chr,range(256)), "\ud800", "\udfff", "\ue000", "\uffff", "😀"]:
            value="a"+ch
            expected=not (ord(ch)<32 and ch not in "\n\t" or 0xd800<=ord(ch)<=0xdfff)
            self.assertEqual(_text(value,2),expected)
        with self.assertRaisesRegex(ValueError,"Draft exceeds"):
            review_citations("text\ud800",[])
        self.assertEqual(review_citations("text\x00",[])["citation_id_check"],"missing")

    def test_accept_exact_original_excerpt_and_snapshot_hash(self):
        first = prepare_research(self.engine, "101", 1)
        report = verify_packets([first], self.engine.read)
        source = report["sources"][0]
        self.assertEqual(report["status"], "sources_ready")
        self.assertEqual(report["verification"], "trusted_snapshot_offsets_checked")
        self.assertEqual(source["excerpt"], BODY[source["offset"]:])
        self.assertEqual(source["body_sha256"], hashlib.sha256(BODY.encode()).hexdigest())
        self.assertNotEqual(verify_packets([first])["verification"], report["verification"])

    def test_deny_mutated_receipt_and_forged_excerpts(self):
        original = prepare_research(self.engine, "101", 1)
        changed = deepcopy(original)
        changed["packet"]["sources"][0]["excerpt"] = "Different text"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            verify_packets([changed])
        signed_again = receipt("101", changed["packet"]["sources"])
        with self.assertRaisesRegex(ValueError, "trusted snapshot"):
            verify_packets([signed_again], self.engine.read)
        for changes in ({"offset": True}, {"evidence_id": "web-fake"},
                        {"url": "https://localhost/"}, {"body_sha256": "1" * 64},
                        {"verification": "fact_verified"}, {"raw_sha256": "z" * 64},
                        {"fetched_at": "2026-02-30T00:00:00+00:00"}):
            with self.subTest(changes=changes):
                row = {**original["packet"]["sources"][0], **changes}
                with self.assertRaises(ValueError):
                    verify_packets([receipt("101", [row])])
        with self.assertRaises(ValueError):
            verify_packets([original] * (MAX_PACKETS + 1))

    def test_dedupe_and_hosts_not_independent_sources(self):
        packet = prepare_research(self.engine, "dân số", 2)
        report = verify_packets([packet, packet], self.engine.read)
        self.assertEqual(report["host_counts"], {"example.org": 2})
        self.assertEqual(len(report["sources"]), 2)
        self.assertEqual(report["packet_sha256"], [packet["sha256"]])
        self.assertTrue(any("not evidence of independent" in x for x in report["limitations"]))

    def test_overlapping_excerpt_conflict_excludes_disputed_snapshot(self):
        packet = prepare_research(self.engine, "101", 1)
        source = packet["packet"]["sources"][0]
        forged = {**source, "offset": 4, "evidence_id": "web-" + source["id"][:24] + "-4",
                  "excerpt": "This contradicts the bytes at that same offset."}
        report = verify_packets([packet, receipt("101", [forged])])
        self.assertEqual(report["status"], "conflict_requires_review")
        self.assertEqual(report["sources"], [])
        self.assertEqual(report["conflicts"][0]["type"], "snapshot_excerpt_conflict")

    def test_multiple_versions_of_same_url_preserved_for_review(self):
        first = prepare_research(self.engine, "101", 1)
        altered = "Dân số công bố là 202.222 người ở phiên bản khác."
        self.engine._save(ROOT, "Dân số", altered, altered.encode())
        second = prepare_research(self.engine, "202", 1)
        report = verify_packets([first, second], self.engine.read)
        self.assertEqual(report["status"], "conflict_requires_review")
        self.assertEqual(report["conflicts"][0]["type"], "multiple_snapshots")
        self.assertEqual(len(report["sources"]), 2)

    def test_unknown_citation_does_not_turn_known_id_into_fact_check(self):
        sources = verify_packets([prepare_research(self.engine, "101", 1)])["sources"]
        evidence = sources[0]["evidence_id"]
        self.assertEqual(review_citations("Không thấy", sources)["citation_id_check"], "missing")
        self.assertEqual(review_citations(f"[{evidence}]", sources)["citation_id_check"], "known_ids_only")
        check = review_citations(f"[{evidence}] [web-fake]", sources)
        self.assertEqual(check["citation_id_check"], "unknown")
        self.assertEqual(check["unknown_ids"], ["web-fake"])
        self.assertEqual(check["claim_review"], "required")
        oversized = review_citations(f"[{evidence}] [web-" + "x" * 1000 + "]", sources)
        self.assertEqual(oversized["citation_id_check"], "unknown")
        self.assertLessEqual(len(oversized["unknown_ids"][0]), 96)

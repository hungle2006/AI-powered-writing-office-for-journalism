"""Regression tests for the bounded search excerpt and its evidence receipt."""
import re
import unicodedata
import unittest
from unittest.mock import patch

from services.search_engine.engine import Engine, normalize, sha, terms


class ExcerptSearchTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine(":memory:")
        self.addCleanup(self.engine.close)
        self.bodies = [
            "Trí tuệ và ĐIỆN.\n\nTri\u0301 tue\u0323 và điện.\n",
            "x" * 799 + " " + "ĐIỆN Trí tuệ\nTri tue Dien\n",
            "prefix\n\n\nTrí\n\rĐIỆN\n",
            "",
            "\n\n",
            "nothing to match\n",
            "ĐIỆN  Trí  tuệ\nother words\n",
        ]
        for i, body in enumerate(self.bodies):
            self.engine._save(
                f"https://example.org/{i}", "Trí tuệ ĐIỆN", body,
                ("raw synthetic article\n" + body).encode(),
            )

    def legacy_search(self, query, limit):
        """Original excerpt selection against the same index and receipt fields."""
        ts = terms(query)
        if not ts:
            return []
        match = " OR ".join('"' + term + '"' for term in ts)
        rows = self.engine.db.execute(
            """SELECT s.*,bm25(pages_fts,0,0,4,1) AS score
               FROM pages_fts JOIN snapshots s ON s.id=pages_fts.snapshot_id
               WHERE pages_fts MATCH ? ORDER BY score,s.url LIMIT ?""",
            (match, limit),
        ).fetchall()
        result = []
        for row in rows:
            chunks = [(m.start(), m.group()) for m in
                      re.finditer(r"[^\n]{1,800}", row["body"])]
            offset, excerpt = max(
                chunks, key=lambda pair: sum(t in normalize(pair[1]) for t in ts),
                default=(0, ""),
            )
            result.append({
                **{key: row[key] for key in (
                    "id", "url", "title", "body_sha256", "raw_sha256", "fetched_at")},
                "excerpt": excerpt, "offset": offset,
                "verification": "retrieved_not_fact_verified",
            })
        return result

    def test_normalize_ascii_and_unicode_reference(self):
        for text in ["", "".join(map(chr,range(128))), "ABC xyz", "ĐIỆN Trí tuệ", "A\u0301 😀", "ßİ\ud800"]:
            expected="".join(c for c in unicodedata.normalize("NFD",text.lower().replace("đ","d")) if not unicodedata.combining(c))
            self.assertEqual(normalize(text),expected)

    def test_full_receipt_parity(self):
        for query in (
            "TRÍ tuệ ĐIỆN", "TRI\u0301 tuệ điện", "Không có", "!? _",
            "điện", "Tri tri tuệ ĐIỆN absent", " ".join(
                ["trí"] + [f"absent{i}" for i in range(25)]),
        ):
            for limit in (1, 3, 20):
                with self.subTest(query=query, limit=limit):
                    hits = self.engine.search(query, limit)
                    self.assertEqual(hits, self.legacy_search(query, limit))
                    for hit in hits:
                        body = self.bodies[int(hit["url"].rsplit("/", 1)[-1])]
                        self.assertEqual(hit["body_sha256"], sha(body.encode()))
                        self.assertEqual(hit["raw_sha256"], sha(
                            ("raw synthetic article\n" + body).encode()))
                        start = hit["offset"]
                        self.assertEqual(body[start:start + len(hit["excerpt"])],
                                         hit["excerpt"])

    def test_ties_boundaries_empty_and_title_only(self):
        hits = {hit["url"]: hit for hit in self.engine.search("trí tuệ điện", 20)}
        expected = [
            (0, "Trí tuệ và ĐIỆN."),
            (800, "ĐIỆN Trí tuệ"),
            (9, "Trí"),
            (0, ""),
            (0, ""),
            (0, "nothing to match"),
            (0, "ĐIỆN  Trí  tuệ"),
        ]
        for i, (offset, excerpt) in enumerate(expected):
            hit = hits[f"https://example.org/{i}"]
            self.assertEqual((hit["offset"], hit["excerpt"]), (offset, excerpt))

    def test_normalization_called_once_per_chunk_and_query(self):
        expected_chunks = sum(
            len(re.findall(r"[^\n]{1,800}", body)) for body in self.bodies)
        with patch("services.search_engine.engine.normalize", wraps=normalize) as norm:
            self.assertEqual(len(self.engine.search("trí tuệ điện absent", 20)), 7)
        self.assertEqual(norm.call_count, 1 + expected_chunks)

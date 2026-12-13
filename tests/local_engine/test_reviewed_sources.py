import json
import unittest
from contextlib import closing
from unittest.mock import patch

from services.search_engine.engine import Engine
from services.search_engine.reviewed_sources import API_URLS, VGP, collect_vgp, indicator_source, vgp_source


class ReviewedSourcesTest(unittest.TestCase):
    def setUp(self):
        self.url = next(iter(API_URLS))
        self.stamp = "2026-12-11T09:00:00+00:00"
        self.observation = {"countryiso3code": "VNM", "date": "2024", "value": 100_000_000,
                            "indicator": {"id":"SP.POP.TOTL", "value":"Population, total"}}

    def raw(self):
        return json.dumps([{"sourceid":"2"}, [self.observation]]).encode()

    def test_checked_observation_is_rendered_with_provenance(self):
        result = indicator_source(self.url, self.raw(), self.stamp)
        self.assertIn("100000000 người", result["body"])
        self.assertIn("CC BY 4.0", result["body"])
        self.assertIn("không phải trích dẫn nguyên văn", result["body"])
        self.assertEqual(indicator_source(self.url, self.raw(), "later")["id"], result["id"])

    def test_incorrect_or_missing_data_never_creates_evidence(self):
        for key, value in [("date", "2023"), ("countryiso3code", "USA"), ("value", None),
                           ("value", float("nan")), ("value", True), ("value", -1)]:
            with self.subTest(key=key, value=value):
                before = self.observation[key]
                self.observation[key] = value
                with self.assertRaises(ValueError):
                    indicator_source(self.url, self.raw(), self.stamp)
                self.observation[key] = before


class VgpTest(unittest.TestCase):
    lede = ("VGP - As of April 1, 2024, Viet Nam’s population reached "
            "101,112,656 people, the General Statistics Office reported.")
    stamp = "2026-12-13T05:46:00+00:00"

    def raw(self, *, lede=None, meta="", extra=""):
        return (f"<title>Viet Nam’s population ranks third in Southeast Asia</title>{meta}"
                f"<p>{lede or self.lede}</p>{extra}").encode()

    def test_vgp_extracts_only_the_dated_public_fact_and_attribution(self):
        raw = self.raw(extra="<p>Unrelated full article text.</p>")
        item = vgp_source(raw, self.stamp)
        self.assertEqual((item["url"],item["fetched_at"]),(VGP,self.stamp))
        self.assertIn("1/4/2024: 101112656 người",item["body"])
        self.assertIn("Tổng cục Thống kê (GSO)",item["body"])
        self.assertIn("không đánh đồng",item["body"])
        self.assertNotIn("Unrelated full article",item["body"])

    def test_vgp_fails_closed_on_ambiguous_date_value_or_indexing_directive(self):
        for raw in [self.raw(lede=self.lede.replace("2024","2023")),
                    self.raw(lede=self.lede.replace("101,112,656","101.112.656")),
                    self.raw(extra=f"<p>{self.lede}</p>"),
                    self.raw(meta='<meta name="robots" content="noindex">')]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                vgp_source(raw, self.stamp)

    def test_robots_bom_preserves_deny_and_503_does_not_make_snapshot(self):
        robots = "https://en.baochinhphu.vn/robots.txt"
        for policy, response, expected in [
            ("Disallow: /", (200, "text/html", self.raw(), "", None), [robots]),
            ("Allow: /", (503, "text/html", b"", "", None), [robots,VGP]),
            ("Allow: /", (200, "text/html", self.raw(), "noindex", None), [robots,VGP]),
        ]:
            seen = []
            def transport(url):
                seen.append(url)
                return (200,"text/plain",("\ufeffUser-agent: *\n"+policy).encode(),"",None) if url==robots else response
            with closing(Engine(":memory:")) as engine, patch.object(engine, "_pace"), self.assertRaises(ValueError):
                collect_vgp(engine, transport)
            self.assertEqual(seen,expected)

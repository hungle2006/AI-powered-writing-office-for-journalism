import json
import unittest

from services.search_engine.reviewed_sources import API_URLS, indicator_source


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

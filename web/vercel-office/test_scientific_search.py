import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from scientific_runtime import run, registry, EngineProblem, REGISTRY_ENDPOINTS
from scientific_search import EUROPEPMC_ENDPOINT, europepmc_path, europepmc_items


class EuropePmcDiscoveryTests(unittest.TestCase):
    project = {"revision": 1, "sources": [], "draft": "private draft never sent"}
    query = "machine learning education"

    def request(self, **extra):
        return {"operation": "search", "parameters": {"registry": "europepmc", "limit": 3,
                "query": self.query, "approved_public_value": self.query, **extra}}

    def test_exact_approved_query_reaches_only_fixed_metadata_endpoint(self):
        response = {"hitCount": 20, "resultList": {"result": [
            {"doi": "10.1234/ONE", "title": "A study", "pubYear": "2025",
             "authorString": "First Author, Second Author", "journalTitle": "Public Journal",
             "fullTextUrl": "https://127.0.0.1/private"},
            {"doi": "https://doi.org/10.1234/one", "title": "A duplicate", "pubYear": "2025"},
            {"title": "No DOI", "id": "123"}]},
            "nextPageUrl": "https://127.0.0.1/never-follow"}
        with patch("scientific_runtime.registry", return_value=(response, "a"*64)) as network:
            result = run(self.project, self.request())
        path = network.call_args.args[0]
        self.assertEqual(network.call_args.kwargs, {"service": "europepmc"})
        self.assertEqual(parse_qs(urlsplit(path).query), {
            "query": [self.query], "format": ["json"], "resultType": ["lite"], "pageSize": ["3"]})
        network.assert_called_once()
        self.assertEqual(REGISTRY_ENDPOINTS["europepmc"], EUROPEPMC_ENDPOINT)
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(result["records"][0]["doi"], "10.1234/one")
        self.assertEqual(result["records"][0]["verification"], "registry_metadata_only")
        self.assertEqual(result["response_sha256"], "a"*64)
        self.assertEqual(result["llm_calls"], result["ai_tokens"], 0)
        self.assertTrue(result["network_used"])
        self.assertIn("without a usable DOI are omitted", result["limitation"])
        self.assertNotIn("private draft", str(network.call_args))
        self.assertNotIn("127.0.0.1", str(result))

    def test_no_request_for_missing_or_mismatched_public_approval(self):
        with patch("scientific_runtime.registry") as network:
            for consent in (None, "different public query", self.query + " "):
                with self.assertRaises(EngineProblem):
                    run(self.project, self.request(approved_public_value=consent))
            for query in ("a\nb", "a\tb", "a\x7fb", "a\ud800b"):
                with self.assertRaises(EngineProblem):
                    run(self.project, self.request(query=query, approved_public_value=query))
        network.assert_not_called()

    def test_registry_failure_is_returned_without_fallback_or_retry(self):
        for status in (429, 503):
            with self.subTest(status=status), patch("scientific_runtime.registry", side_effect=EngineProblem(status,"limited")) as network:
                with self.assertRaises(EngineProblem) as error:
                    run(self.project, self.request())
                self.assertEqual(error.exception.status, status)
                network.assert_called_once()

    def test_upstream_failure_exposes_status_without_request_or_response_data(self):
        for upstream, status in ((301, 502), (403, 502), (429, 429), (503, 503), (504, 503)):
            with self.subTest(upstream=upstream), patch("scientific_runtime.build_opener") as opener:
                opener.return_value.open.side_effect = HTTPError(
                    EUROPEPMC_ENDPOINT + "?query=private-marker", upstream, "private detail", {}, None)
                with self.assertLogs("scientific_runtime", "WARNING") as logs, self.assertRaises(EngineProblem) as error:
                    registry("?query=private-marker", service="europepmc")
                self.assertEqual(error.exception.status, status)
                self.assertIn(f"HTTP {upstream}", str(error.exception))
                self.assertNotIn("private", str(error.exception) + str(logs.output))
                opener.return_value.open.assert_called_once()
                from research_wait import research_wait
                self.assertEqual(opener.return_value.open.call_args.kwargs['timeout'],research_wait())

    def test_malformed_or_oversized_result_is_not_a_successful_empty_search(self):
        for response in ({}, {"error":"bad query"}, {"hitCount":0,"resultList":{"result":[{}]}},
                         {"hitCount":4,"resultList":{"result":[{}, {}, {}, {}]}},
                         {"hitCount":True,"resultList":{"result":[]}},
                         {"hitCount":1,"resultList":{"result":["untrusted"]}}):
            with self.subTest(response=response), patch("scientific_runtime.registry", return_value=(response,"a"*64)):
                with self.assertRaises(EngineProblem) as error:
                    run(self.project, self.request())
                self.assertEqual(error.exception.status, 502)

    def test_zero_results_and_plain_unicode_query_are_valid(self):
        self.assertEqual(europepmc_items({"hitCount":0,"resultList":{"result":[]}},3), [])
        query = "trí tuệ nhân tạo & giáo dục / 2025"
        path = europepmc_path(query,2)
        self.assertEqual(parse_qs(urlsplit(path).query)["query"], [query])
        self.assertNotIn("https://", path)
        for limit in (True, 0, 11):
            with self.assertRaises(ValueError):
                europepmc_path(query,limit)


if __name__ == "__main__":
    unittest.main()

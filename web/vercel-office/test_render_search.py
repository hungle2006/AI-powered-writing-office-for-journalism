"""Deterministic checks for the opted-in Render/arXiv discovery path."""
import json
import unittest
from unittest.mock import patch

import live_search as search
import search_gateway


OWNER = "11111111-1111-1111-1111-111111111111"
ENV = {"OFFICE_SEARCH_OWNERS": OWNER, "OFFICE_LIVE_SEARCH_ENABLED": "1",
       "OFFICE_LIVE_RENDER_SEARCH_ENABLED": "1", "OFFICE_LIVE_RENDER_SEARCH_TOKEN": "a" * 64}
NORMAL = ["crossref", "europepmc", "wikipedia"]
RENDER = search.RENDER_PROVIDER
VERIFICATION = "discovery_only_not_evidence"
RECEIPT = {"schema": "office.render-searxng-pilot.v1", "engine": "arxiv",
           "verification": VERIFICATION,
           "results": [{"url": "https://arxiv.org/abs/2210.13202v1", "title": "Article"}]}


def direct(url, _headers):
    if "crossref.org" in url:
        return {"message": {"items": []}}
    if "ebi.ac.uk" in url:
        return {"hitCount": 0, "resultList": {"result": []}}
    return {"query": {"search": []}}


class RenderSearchTest(unittest.TestCase):
    def test_explicit_enable_and_secret_required(self):
        self.assertEqual(search.configured(ENV), NORMAL + [RENDER])
        for change in ({"OFFICE_LIVE_RENDER_SEARCH_ENABLED": "0"},
                       {"OFFICE_LIVE_RENDER_SEARCH_TOKEN": "invalid"}):
            self.assertEqual(search.configured(ENV | change), NORMAL)

    def test_existing_queries_do_not_send_to_render(self):
        with patch.object(search, "get_render_results") as render:
            result = search.search("arxiv abstract", NORMAL, 3, ENV, direct)
            render.assert_not_called()
        self.assertEqual([row["provider"] for row in result["providers"]], NORMAL)

    def test_gateway_requires_second_opt_in_and_owner(self):
        request = {"action": "search_live", "expected_owner": OWNER, "consent": True,
                   "query": "arxiv abstract", "providers": NORMAL + [RENDER], "limit": 3}
        with patch.object(search, "search") as run:
            for bad, owner in ((request, OWNER), (request | {"render_consent": "yes"}, OWNER),
                               (request | {"render_consent": True}, "other"),
                               (request | {"render_consent": True, "providers": NORMAL}, OWNER)):
                with self.assertRaises(search_gateway.Problem):
                    search_gateway.dispatch_live("search_live", bad, owner, ENV)
            run.assert_not_called()
            search_gateway.dispatch_live("search_live", request | {"render_consent": True}, OWNER, ENV)
            run.assert_called_once_with("arxiv abstract", NORMAL + [RENDER], 3, ENV)

    def test_fixed_destination_exact_public_payload_only(self):
        with patch.object(search, "get_raw", side_effect=[(b'{"ready":true}',None),(json.dumps(RECEIPT).encode(), None)]) as raw:
            result = search.search("truy xuất", NORMAL + [RENDER], 3, ENV, direct)
        self.assertEqual(raw.call_count,2)
        pre=raw.call_args_list[0]
        self.assertEqual(pre.args[0],search.RENDER_HEALTH)
        self.assertNotIn("Authorization",pre.args[1]);self.assertNotIn("render_body",pre.kwargs)
        args, kwargs = raw.call_args
        self.assertEqual(args[0], search.RENDER_DISCOVERY)
        self.assertEqual(json.loads(kwargs["render_body"]), {"query": "truy xuất"})
        self.assertEqual(args[1]["Authorization"], "Bearer " + ENV["OFFICE_LIVE_RENDER_SEARCH_TOKEN"])
        self.assertEqual(kwargs["limit"], 12_000)
        self.assertEqual(result["results"], [{**RECEIPT["results"][0], "providers": [RENDER],
                                              "verification": VERIFICATION}])
        self.assertNotIn(ENV["OFFICE_LIVE_RENDER_SEARCH_TOKEN"], repr(result))
        with self.assertRaises(ValueError):
            search.get_raw("https://example.org/", {}, render_body=b'{"query":"x"}')

    def test_partial_failure_no_retry(self):
        with patch.object(search, "get_raw", side_effect=search.Unavailable("http_503")) as raw:
            result = search.search("arxiv abstract", NORMAL + [RENDER], 3, ENV, direct)
            raw.assert_called_once()
        self.assertEqual([row["status"] for row in result["providers"]], ["ok"] * 3 + ["render_not_ready"])

    def test_health_nonready_and_failed_query_never_retry(self):
        for body in (b'{"ready":false}',b'{"ready":1}',b'{"ready":true,"extra":0}',b'not json'):
            with patch.object(search,"get_raw",return_value=(body,None)) as raw:
                with self.assertRaises(search.Unavailable) as error:search.get_render_results("public",ENV)
                self.assertEqual(error.exception.code,"render_not_ready")
                raw.assert_called_once()
        with patch.object(search,"get_raw",side_effect=[(b'{"ready":true}',None),search.Unavailable("http_502")]) as raw:
            with self.assertRaises(search.Unavailable) as error:search.get_render_results("public",ENV)
            self.assertEqual(error.exception.code,"http_502")
            self.assertEqual(raw.call_count,2)

    def test_receipt_and_arxiv_url_contract(self):
        for invalid in (RECEIPT | {"verification": "verified"}, RECEIPT | {"engine": "other"},
                        RECEIPT | {"results": RECEIPT["results"] * 6}):
            with self.assertRaises(ValueError):
                search.candidates(RENDER, invalid, 3)
        self.assertEqual(search.candidates(RENDER, RECEIPT | {"results": [
            {"title": "bad", "url": "https://arxiv.org.example.org/abs/2210.13202v1"},
            {"title": "bad", "url": "https://arxiv.org/abs/2210.13202v1?x=y"},
        ]}, 5), [])

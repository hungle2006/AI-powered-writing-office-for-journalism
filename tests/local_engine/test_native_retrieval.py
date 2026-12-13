import json
import unittest
from contextlib import closing
from unittest.mock import patch
from services.search_engine.engine import Engine
from services.search_engine.retrieval import prepare, execute, registry_url
from services.search_engine.reviewed_sources import EXPANDED_API_URLS, ADDITIONAL_SERIES, indicator_source, REVIEWED_CORPORA, SCHEMA_V4

class NativeRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.engine=Engine(":memory:")
        self.addCleanup(self.engine.close)
        self.calls=[]
        self.addCleanup(patch.stopall)
        patch.object(self.engine,"_pace").start()
        self.url="https://example.org/article"
        self.robots="https://example.org/robots.txt"

    def run_targets(self,targets,transport):
        p=prepare(targets)
        return execute(self.engine,p,p["approval_sha256"],transport=transport)["targets"]

    def test_exact_approval_and_no_private_url(self):
        p=prepare([{"method":"read","url":self.url}])
        with self.assertRaises(PermissionError):
            execute(self.engine,p,"bad",transport=lambda u:self.fail("network before approval"))
        for url in ("https://127.0.0.1/","http://example.org/","https://user@example.org/"):
            with self.assertRaises(ValueError):prepare([{"method":"read","url":url}])
        with self.assertRaises(ValueError):prepare([{"method":"index","url":self.url}])

    def test_discovery_never_fetches_links_and_filters_origin(self):
        def transport(url):
            self.calls.append(url)
            if url==self.robots:return 200,"text/plain",b"User-agent: *\nAllow: /\nSitemap: https://example.org/other.xml","",None
            return 200,"application/xml",b"<urlset><url><loc>https://example.org/next</loc></url><url><loc>https://other.org/</loc></url></urlset>","",None
        result=self.run_targets([{"method":"discover","url":self.url}],transport)[0]
        self.assertEqual(result["candidates"],["https://example.org/next"])
        self.assertEqual(self.calls,[self.robots,self.url])
        self.assertEqual(self.engine.status()["pages"],0)
        self.assertEqual(self.engine.status()["frontier"],{})

    def test_read_index_and_challenge(self):
        def transport(url):
            if url==self.robots:return 200,"text/plain",b"User-agent: *\nAllow: /","",None
            if url.endswith("challenge"):return 200,"text/html",b"<title>Just a moment</title><p>Verify you are human</p>","",None
            return 200,"text/html",b"<title>Research</title><p>"+b"Vietnam data verified source candidate. "*5+b"</p>","",None
        result=self.run_targets([{"method":"read","url":self.url},{"method":"index","url":self.url,"reuse_confirmed":True},{"method":"read","url":"https://example.org/challenge"}],transport)
        self.assertEqual([x["status"] for x in result],["retrieved","indexed","manual_review"])
        self.assertEqual(result[2]["reason"],"access_challenge")
        self.assertEqual(len(self.engine.search("Vietnam")),1)

    def test_429_pauses_same_host_and_denied_robots_no_page_fetch(self):
        def transport(url):
            self.calls.append(url)
            if url==self.robots:return 200,"text/plain",b"User-agent: *\nAllow: /","",None
            return 429,"text/plain",b"","",None
        result=self.run_targets([{"method":"read","url":self.url},{"method":"read","url":"https://example.org/another"}],transport)
        self.assertEqual([x["reason"] for x in result],["http_429","host_paused"])
        self.assertEqual(self.calls,[self.robots,self.url])
        self.calls.clear()
        def denied(url):
            self.calls.append(url)
            return 200,"text/plain",b"User-agent: *\nDisallow: /","",None
        self.assertEqual(self.run_targets([{"method":"read","url":self.url}],denied)[0]["reason"],"robots_denied")
        self.assertEqual(self.calls,[self.robots])

    def test_registry_is_metadata_only(self):
        url=registry_url("wind energy",2)
        def transport(u):
            self.calls.append(u)
            if u.endswith("/robots.txt"):return 200,"text/plain",b"User-agent: *\nAllow: /","",None
            self.assertEqual(u,url)
            return 200,"application/json",json.dumps({"hitCount":1,"resultList":{"result":[{"title":"Test","pmcid":"PMC123","doi":"10.1234/test","isOpenAccess":"Y","url":"https://never.example.org/"}]}}).encode(),"",None
        result=self.run_targets([{"method":"registry","query":"wind energy","limit":2}],transport)[0]
        self.assertEqual(result["candidates"][0]["verification"],"metadata_only_not_evidence")
        self.assertEqual(self.engine.status()["pages"],0)
        self.assertEqual(len(self.calls),2)

    def test_v4_indicators_and_negative_growth(self):
        self.assertEqual(len(REVIEWED_CORPORA[SCHEMA_V4]),8)
        for url,key in EXPANDED_API_URLS.items():
            value=-2 if key=="NY.GDP.MKTP.KD.ZG" else 50
            raw=json.dumps([{"sourceid":"2"},[{"countryiso3code":"VNM","date":"2024","value":value,
                       "indicator":{"id":key,"value":ADDITIONAL_SERIES[key][1]}}]]).encode()
            result=indicator_source(url,raw,"2026-12-13T00:00:00+00:00")
            self.assertEqual(result["url"],url)
            self.assertIn(str(value),result["body"])

    def test_bad_xml_returns_review_instead_of_aborting_remaining_targets(self):
        def transport(url):
            if url==self.robots:return 200,"text/plain",b"User-agent: *\nAllow: /","",None
            return 200,"application/xml",b"<urlset>","",None
        results=self.run_targets([{"method":"discover","url":self.url},{"method":"discover","url":"https://example.org/second"}],transport)
        self.assertEqual([r["status"] for r in results],["manual_review","manual_review"])

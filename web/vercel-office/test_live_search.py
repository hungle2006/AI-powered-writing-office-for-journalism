import http.client
import socket
import ssl
import unittest
from unittest.mock import patch
import live_search
import search_gateway

ENV={"OFFICE_LIVE_SEARCH_ENABLED":"1","OFFICE_SEARCH_OWNERS":"11111111-1111-1111-1111-111111111111"}
OWNER=ENV["OFFICE_SEARCH_OWNERS"]
class LiveSearchTest(unittest.TestCase):
    def test_provider_fusion_partial_failure_no_storage(self):
        calls=[]
        def transport(url,headers):
            calls.append(url)
            if "crossref" in url:return {"message":{"items":[{"DOI":"10.1234/Example","title":["Article"]}]}}
            if "ebi.ac.uk" in url:return {"hitCount":1,"resultList":{"result":[{"doi":"10.1234/example","title":"Article"}]}}
            raise live_search.Unavailable("http_429")
        r=live_search.search("wind energy",live_search.configured(ENV),3,ENV,transport)
        self.assertEqual(len(calls),3)
        self.assertEqual(r["storage"],"none")
        self.assertEqual(r["ai_calls"],0)
        self.assertEqual(len(r["results"]),1)
        self.assertEqual(r["results"][0]["providers"],["crossref","europepmc"])
        self.assertEqual(r["providers"][-1]["status"],"http_429")
    def test_duplicate_doi_does_not_push_down_later_provider_results(self):
        def run(duplicate):
            calls = []
            def transport(url, _headers):
                calls.append(url)
                if "crossref" in url:
                    items = [{"DOI": "10.1234/shared", "title": ["Shared"]}]
                    if duplicate:
                        items.append({"DOI": "10.1234/SHARED", "title": ["Duplicate"]})
                    items.append({"DOI": "10.1234/alpha", "title": ["Alpha"]})
                    return {"message": {"items": items}}
                if "ebi.ac.uk" in url:
                    return {"hitCount": 2, "resultList": {"result": [
                        {"doi": "10.1234/shared", "title": "Shared", "pmcid": "PMC123"},
                        {"doi": "10.1234/zeta", "title": "Zeta"},
                    ]}}
                return {"query": {"search": []}}

            result = live_search.search("fixture", live_search.configured(ENV), 3, ENV, transport)
            self.assertEqual(len(calls), 3)
            self.assertEqual(result["ai_calls"], 0)
            self.assertEqual(result["storage"], "none")
            return result["results"]

        ordinary = run(False)
        self.assertEqual([item["url"] for item in ordinary], [
            "https://doi.org/10.1234/shared",
            "https://doi.org/10.1234/alpha",
            "https://doi.org/10.1234/zeta",
        ])
        self.assertEqual(ordinary[0]["read_target"], "pmc:PMC123")
        self.assertEqual(run(True), ordinary)

    def test_discovery_preserves_direct_read_targets_after_url_fusion(self):
        env={**ENV,"OFFICE_LIVE_SEARXNG_FREE_CONFIRMED":"1",
             "OFFICE_LIVE_SEARXNG_ORIGIN":"https://search.example.org"}
        doi="https://doi.org/10.1234/example"
        wiki="https://vi.wikipedia.org/?curid=123"
        calls=[]
        def transport(url,_headers):
            calls.append(url)
            if "api.crossref.org" in url:
                return {"message":{"items":[{"DOI":"10.1234/Example","title":["Article"]}]}}
            if "ebi.ac.uk" in url:
                return {"hitCount":1,"resultList":{"result":[{"doi":"10.1234/example","title":"Article","pmcid":"PMC123"}]}}
            if "wikipedia.org" in url:
                return {"query":{"search":[{"pageid":123,"title":"Wiki"}]}}
            return {"results":[{"url":doi,"title":"Article"},{"url":wiki,"title":"Wiki"},
                               {"url":"https://example.org/page","title":"Web"}]}
        result=live_search.search("fixture query",live_search.configured(env),3,env,transport)
        rows={row["url"]:row for row in result["results"]}
        self.assertEqual(rows[doi]["read_target"],"pmc:PMC123")
        self.assertEqual(rows[wiki]["read_target"],"wiki:123")
        self.assertEqual(rows["https://example.org/page"]["read_target"],"web:https://example.org/page")
        self.assertEqual(rows[doi]["providers"],["crossref","europepmc","searxng"])
        self.assertEqual(len(calls),4)

    def test_europepmc_pmid_keeps_title_without_exposing_a_fulltext_target(self):
        calls = []
        def transport(url, _headers):
            calls.append(url)
            if "ebi.ac.uk" in url:
                return {"hitCount": 1, "resultList": {"result": [
                    {"source": "MED", "id": "12345678", "pmid": "12345678",
                     "title": "  Metadata-only bibliographic fixture  "},
                ]}}
            if "crossref" in url:
                return {"message": {"items": []}}
            return {"query": {"search": []}}
        result = live_search.search("metadata fixture", live_search.configured(ENV), 3, ENV, transport)
        self.assertEqual(len(calls), 3)
        self.assertTrue(all("pubmed.ncbi.nlm.nih.gov" not in url for url in calls))
        self.assertEqual(result["providers"][1], {"provider": "europepmc", "status": "ok", "count": 1})
        self.assertEqual(result["results"], [{
            "title": "Metadata-only bibliographic fixture", "url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
            "providers": ["europepmc"], "verification": "discovery_only_not_evidence",
        }])
        self.assertEqual(result["ai_calls"], 0)
        self.assertEqual(result["storage"], "none")

    def test_europepmc_strict_pmid_metadata_and_unchanged_doi_pmc_precedence(self):
        def candidates(*rows):
            return live_search.candidates("europepmc", {"hitCount": len(rows), "resultList": {"result": list(rows)}}, 5)
        good = {"source": "MED", "id": "123", "pmid": "123", "title": "Fixture"}
        for invalid in ({"source": "PPR"}, {"id": "124"}, {"id": "PMC123"},
                        {"pmid": "１２３", "id": "１２３"}, {"pmid": "0", "id": "0"},
                        {"pmid": "123/path", "id": "123/path"}, {"pmid": 123}, {"title": " "}):
            with self.subTest(invalid=invalid):
                self.assertEqual(candidates({**good, **invalid}), [])
        a, b = candidates({**good, "doi": "10.1234/Test", "pmcid": "PMC123"},
                          {**good, "pmcid": "PMC123"})
        self.assertEqual([a["url"], b["url"]], [
            "https://doi.org/10.1234/test", "https://europepmc.org/articles/PMC123",
        ])
        self.assertEqual([a["read_target"], b["read_target"]], ["pmc:PMC123", "pmc:PMC123"])

    def test_europepmc_distinguishes_empty_pages_from_invalid_responses(self):
        article = {"doi": "10.1234/example", "title": "Fixture"}
        fixtures = (
            ({"hitCount": 0, "resultList": {"result": []}}, "ok"),
            ({"resultList": {"result": []}}, "invalid_response"),
            ({"hitCount": True, "resultList": {"result": []}}, "invalid_response"),
            ({"hitCount": 0, "resultList": {"result": [article]}}, "invalid_response"),
            ({"hitCount": 4, "resultList": {"result": [article]*4}}, "invalid_response"),
            ({"hitCount": 2, "resultList": {"result": [article, None]}}, "invalid_response"),
        )
        for page, status in fixtures:
            with self.subTest(page=page):
                calls = []
                def transport(url, _headers):
                    calls.append(url)
                    if "ebi.ac.uk" in url:
                        return page
                    if "crossref" in url:
                        return {"message": {"items": [{"DOI": "10.1234/other", "title": ["Other result"]}]}}
                    return {"query": {"search": []}}
                report = live_search.search("fixture", live_search.configured(ENV), 3, ENV, transport)
                self.assertEqual(report["providers"][1], {"provider":"europepmc", "status":status, "count":0})
                self.assertEqual([r["title"] for r in report["results"]], ["Other result"])
                self.assertEqual(sum("ebi.ac.uk" in url for url in calls), 1)

    def test_discovery_conflicting_pmcids_hold_read_choice_without_dropping_title(self):
        env={**ENV,"OFFICE_LIVE_SEARXNG_FREE_CONFIRMED":"1",
             "OFFICE_LIVE_SEARXNG_ORIGIN":"https://search.example.org"}
        doi="https://doi.org/10.1234/example"
        for pmcids in (["PMC123","PMC456"],["PMC456","PMC123"],["PMC123","PMC123"]):
            with self.subTest(pmcids=pmcids):
                def transport(url,_headers):
                    if "api.crossref.org" in url:
                        return {"message":{"items":[{"DOI":"10.1234/Example","title":["Article"]}]}}
                    if "ebi.ac.uk" in url:
                        return {"hitCount":len(pmcids),"resultList":{"result":[{"doi":"10.1234/example","title":"Article","pmcid":p} for p in pmcids]}}
                    if "wikipedia.org" in url:return {"query":{"search":[]}}
                    return {"results":[{"url":doi,"title":"Article"}]}
                result=live_search.search("fixture query",live_search.configured(env),3,env,transport)
                row,=result["results"]
                self.assertEqual(row["url"],doi)
                self.assertEqual(row["title"],"Article")
                self.assertEqual(row["providers"],["crossref","europepmc","searxng"])
                self.assertEqual(row["verification"],"discovery_only_not_evidence")
                if len(set(pmcids))==1:
                    self.assertEqual(row.get("read_target"),"pmc:PMC123")
                    self.assertNotIn("read_target_status",row)
                else:
                    self.assertNotIn("read_target",row)
                    self.assertEqual(row.get("read_target_status"),"conflicting_read_targets")

    def test_transport_failures_report_only_fixed_codes_without_retry(self):
        failures = (
            (socket.gaierror, "dns_unavailable"),
            (TimeoutError, "network_timeout"),
            (ssl.SSLError, "tls_failed"),
            (http.client.BadStatusLine, "invalid_response"),
            (ValueError, "invalid_response"),
            (OSError, "network_unavailable"),
        )
        for error, status in failures:
            with self.subTest(error=error):
                with patch("live_search.request_for", wraps=live_search.request_for) as requests:
                    def transport(url, _headers):
                        if "ebi.ac.uk" in url:
                            raise error("private diagnostic")
                        if "crossref" in url:
                            return {"message": {"items": []}}
                        return {"query": {"search": []}}
                    result = live_search.search("wind energy", live_search.configured(ENV), 3, ENV, transport)
                    self.assertEqual(requests.call_count, 3)
                self.assertEqual(result["providers"][1], {"provider": "europepmc", "status": status, "count": 0})
                self.assertEqual([p["status"] for p in result["providers"][::2]], ["ok", "ok"])
                self.assertNotIn("private diagnostic", repr(result))

    def test_disabled_owner_and_consent_do_not_dispatch(self):
        with patch("live_search.search") as run:
            self.assertEqual(search_gateway.dispatch_live("search_live_status",{"action":"search_live_status"},OWNER,{}),{"enabled":False})
            with self.assertRaises(search_gateway.Problem):search_gateway.dispatch_live("search_live_status",{"action":"search_live_status"},"other",ENV)
            with self.assertRaises(search_gateway.Problem):search_gateway.dispatch_live("search_live",{"action":"search_live"},OWNER,ENV)
            run.assert_not_called()
    def test_optional_provider_exact_config_and_invalid_urls(self):
        env={**ENV,"OFFICE_LIVE_SEARXNG_FREE_CONFIRMED":"1","OFFICE_LIVE_SEARXNG_ORIGIN":"http://localhost"}
        self.assertNotIn("searxng",live_search.configured(env))
        env["OFFICE_LIVE_SEARXNG_ORIGIN"]="https://search.example.org"
        self.assertIn("searxng",live_search.configured(env))
        with self.assertRaises(ValueError):live_search.search("x",["crossref"],3,ENV,lambda *a:self.fail("network"))
        for url in ("https://127.0.0.1/","https://user@example.org","javascript:alert(1)","https://example.org:444/"):
            self.assertIsNone(live_search.safe_url(url))
    def test_searxng_normalizes_only_canonical_arxiv_atom_ids(self):
        urls=("http://arxiv.org/abs/1706.03762v7","http://arxiv.org/abs/hep-ph/9901234",
              "http://example.org/abs/1706.03762","http://arxiv.org.example.org/abs/1706.03762",
              "http://arxiv.org/abs/1706.03762?redirect=a")
        data={"results":[{"url":url,"title":"Candidate"} for url in urls]}
        rows=live_search.candidates("searxng",data,5)
        self.assertEqual([row["url"] for row in rows],["https://arxiv.org/abs/1706.03762v7",
                                                        "https://arxiv.org/abs/hep-ph/9901234"])
        self.assertTrue(all(row["verification"]=="discovery_only_not_evidence" for row in rows))
        self.assertEqual(live_search.candidates("marginalia",data,5),[])

    def test_searxng_and_marginalia_candidates_not_evidence(self):
        for p in ("searxng","marginalia"):
            rows=live_search.candidates(p,{"results":[{"title":"Page","url":"https://example.org/"},{"title":"Bad","url":"http://localhost/"}]},3)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["verification"],"discovery_only_not_evidence")

    def test_openalex_keyless_optional_and_doi_merge(self):
        env={**ENV,"OFFICE_LIVE_OPENALEX_KEYLESS":"1"}
        self.assertIn("openalex",live_search.configured(env))
        url,headers=live_search.request_for("openalex","wind energy",3,env)
        self.assertIn("api.openalex.org/works?",url)
        self.assertNotIn("api_key",url)
        rows=live_search.candidates("openalex",{"results":[{"display_name":"Test","doi":"https://doi.org/10.1234/ABC"}]},3)
        self.assertEqual(rows[0]["url"],"https://doi.org/10.1234/abc")

    def test_wiki_read_no_store_and_owner_gate(self):
        def transport(url,headers):
            self.assertIn("pageids=123",url)
            return {"query":{"pages":[{"pageid":123,"title":"Test","extract":"Actual fixture excerpt"}]}}
        r=live_search.read_public("wiki:123",ENV,transport)
        self.assertEqual(r["storage"],"none")
        self.assertEqual(r["receipt"]["excerpt"],"Actual fixture excerpt")
        with self.assertRaises(ValueError):live_search.read_public("https://example.org",ENV,transport)
        with self.assertRaises(live_search.Unavailable):live_search.read_public("pmc:PMC123",ENV)
        with patch("live_search.read_public") as run:
            with self.assertRaises(search_gateway.Problem):search_gateway.dispatch_live("search_live_read",{"action":"search_live_read","target":"wiki:123"},OWNER,ENV)
            run.assert_not_called()

    def test_additional_read_targets(self):
        from live_retrieval import web_read, archive_lookup, unpaywall
        self.assertEqual(live_search.read_target("archive:https://example.org/"),("archive","https://example.org/"))
        for value in ("web:http://example.org/","web:https://127.0.0.1/","archive:https://example.org/*"):
            with self.assertRaises(ValueError):live_search.read_target(value)
        def transport(url,headers,**kwargs):
            if url.endswith("robots.txt"):return b"User-agent: *\nAllow: /","text/plain","",None
            return b"<title>Public example</title><p>"+b"Public source text. "*10+b"</p>","text/html","",None
        row=web_read("https://example.org/",transport,lambda _:None)
        self.assertEqual(row["verification"],"retrieved_not_fact_verified")
        self.assertEqual(row["offset"],0)
        with self.assertRaises(live_search.Unavailable):unpaywall("10.1234/example",{})
        with self.assertRaises(live_search.Unavailable):
            web_read("https://example.org/",lambda *a,**k:(b"User-agent: *\nDisallow: /","text/plain","",None),lambda _:None)

    def test_static_read_respects_most_specific_rule_and_merged_groups(self):
        from live_retrieval import web_read
        rules=(b"User-agent: *\nDisallow: /\n"
               b"User-agent: aiwritingoffice\nAllow: /reference\nCrawl-delay: 2\n"
               b"User-agent: AIWritingOffice\nDisallow: /reference/withheld\nRequest-rate: 1/3\n")
        requests=[]
        pauses=[]
        def transport(url,headers,**kwargs):
            requests.append(url)
            if url.endswith("/robots.txt"):return rules,"text/plain","",None
            return b"Allowed test content. "*10,"text/plain","",None
        with self.assertRaises(live_search.Unavailable) as refusal:
            web_read("https://example.org/reference/withheld",transport,pauses.append)
        self.assertEqual(refusal.exception.code,"robots_denied")
        self.assertEqual(requests,["https://example.org/robots.txt"])
        self.assertEqual(pauses,[])
        row=web_read("https://example.org/reference/open",transport,pauses.append)
        self.assertEqual(row["method"],"public_static_http")
        self.assertEqual(requests[-2:],["https://example.org/robots.txt","https://example.org/reference/open"])
        self.assertEqual(pauses,[3])

    def test_static_policy_tie_empty_rules_and_unsupported_syntax(self):
        from live_retrieval import literal_robots_delay as delay
        self.assertEqual(delay(b"User-agent: *\nDisallow: /a\nAllow: /a\n", "/a"),1)
        self.assertEqual(delay(b"User-agent: *\nDisallow: \n", "/elsewhere"),1)
        for policy,path,status in (
            (b"User-agent: *\nAllow: /\nDisallow: /a?private=\n", "/a?private=yes","robots_denied"),
            (b"User-agent: *\nAllow: /\nUser-agent: *\nDisallow: /a\n", "/a","robots_denied"),
            (b"User-agent: *\nDisallow: /*.pdf$", "/article.pdf","robots_requires_review"),
            (b"User-agent: *\nDisallow: /a%20b", "/ok","robots_requires_review"),
            (b"User-agent: *\nAllow: /", "/article%20one","robots_requires_review"),
            (b"User-agent: *\nAllow: /", "/folder/../article","robots_requires_review"),
            (b"User-agent: *\nAllow: /\nCrawl-delay: 5.1", "/article","crawl_delay_requires_review"),
            (b"User-agent: *\nDisallow: /\xff", "/article","robots_requires_review"),
        ):
            with self.subTest(path=path,policy=policy),self.assertRaises(live_search.Unavailable) as exc:
                delay(policy,path)
            self.assertEqual(exc.exception.code,status)

    def test_robots_skips_only_provably_unrelated_patterns(self):
        from live_retrieval import literal_robots_delay as delay
        rules=b"User-agent: *\nDisallow: /search?*\nDisallow: /private\nAllow: /doc$\nCrawl-delay: 2"
        self.assertEqual(delay(rules,"/get-started"),2)
        for path,status in (
            ("/search?q=x","robots_requires_review"),
            ("/doc","robots_requires_review"),
            ("/doc-extra","robots_requires_review"),
            ("/private/article","robots_denied"),
            ("/%73earch?q=x","robots_requires_review"),
            ("//search?q=x","robots_requires_review"),
            ("/search;route=x?q=x","robots_requires_review"),
            ("/public/../search","robots_requires_review"),
            ("/public?x=%2Fsearch","robots_requires_review"),
        ):
            with self.subTest(path=path),self.assertRaises(live_search.Unavailable) as exc:
                delay(rules,path)
            self.assertEqual(exc.exception.code,status)

    def test_robots_unavailable_or_rate_limited_never_fetches_document(self):
        from live_retrieval import web_read
        for code in ("http_401","http_403","http_429","http_503","http_301"):
            requests=[]
            def transport(url,*args,**kwargs):
                requests.append(url)
                raise live_search.Unavailable(code)
            with self.assertRaises(live_search.Unavailable) as exc:
                web_read("https://example.org/article",transport,lambda _:self.fail("must not wait"))
            self.assertEqual(exc.exception.code,code)
            self.assertEqual(requests,["https://example.org/robots.txt"])

    def test_optional_doaj_discovery_uses_exact_provider_approval_and_shared_doi_rules(self):
        from urllib.parse import parse_qs, unquote, urlsplit
        env={**ENV,"OFFICE_LIVE_DOAJ_ENABLED":"1"}
        providers=live_search.configured(env)
        self.assertNotIn("doaj",live_search.configured(ENV))
        self.assertEqual(providers,["crossref","europepmc","wikipedia","doaj"])
        with self.assertRaises(ValueError):
            live_search.search("solar energy",providers[:-1],3,env,lambda *a:self.fail("network"))
        def doc(title,*ids):
            return {"bibjson":{"title":title,"identifier":[{"type":"doi","id":ident} for ident in ids]}}
        def transport(url,headers):
            parts=urlsplit(url)
            if parts.hostname=="doaj.org":
                self.assertEqual(unquote(parts.path),'/api/v4/search/articles/bibjson.title:"solar energy"')
                self.assertEqual(parse_qs(parts.query),{"pageSize":["3"]})
                self.assertNotIn("Authorization",headers)
                return {"results":[doc("Peer-reviewed article","10.1234/Example"),
                                   doc("Ambiguous DOI","10.1234/a","10.1234/b"),doc("No DOI")]}
            if parts.hostname=="api.crossref.org":
                return {"message":{"items":[{"DOI":"10.1234/example","title":["Peer-reviewed article"]}]}}
            if parts.hostname=="vi.wikipedia.org":return {"query":{"search":[]}}
            return {"hitCount":0,"resultList":{"result":[]}}
        result=live_search.search("solar energy",providers,3,env,transport)
        self.assertEqual(result["providers"][-1],{"provider":"doaj","status":"ok","count":1})
        self.assertEqual(result["storage"],"none")
        self.assertEqual(result["ai_calls"],0)
        self.assertEqual(result["results"],[{"title":"Peer-reviewed article","url":"https://doi.org/10.1234/example",
            "providers":["crossref","doaj"],"verification":"discovery_only_not_evidence"}])

    def test_wait_budgets_are_scoped_to_exact_discovery_routes(self):
        for setting,expected in (("20",20),("900",60),("0",15),("forever",45)):
            self.assertEqual(live_search.doaj_idle_timeout({"OFFICE_DOAJ_READ_IDLE_SECONDS":setting}),expected)
        for url,expected in (
            ("https://doaj.org/api/v4/search/articles/public",45),
            ("https://www.ebi.ac.uk/europepmc/webservices/rest/search",15),
            ("https://www.ebi.ac.uk/europepmc/webservices/rest/PMC9992853/fullTextXML",5),
            ("https://example.org/europepmc/webservices/rest/search",5),
            ("https://doaj.org/other",5),
        ):
            with self.subTest(url=url), patch.dict("live_search.os.environ",{"OFFICE_DOAJ_READ_IDLE_SECONDS":"45"}), \
                 patch("live_search.socket.getaddrinfo",return_value=[(0,0,0,"",("8.8.8.8",443))]), \
                 patch.object(http.client.HTTPSConnection,"request",autospec=True,side_effect=TimeoutError("internal")) as send:
                with self.assertRaises(live_search.Unavailable if expected!=5 else TimeoutError) as err:
                    live_search.get_raw(url,{})
                if expected!=5:self.assertEqual(err.exception.timeout_phase,"request_write")
                self.assertEqual(send.call_args.args[0].timeout,expected)
                self.assertEqual(send.call_count,1)

    def test_provider_timeout_phase_is_reported_without_retries_or_raw_error(self):
        env={**ENV,"OFFICE_LIVE_DOAJ_ENABLED":"1"}
        def transport(url,headers):
            if "crossref" in url:
                return {"message":{"items":[]}}
            raise live_search.Unavailable("network_timeout","response_headers")
        with patch("live_search.request_for",wraps=live_search.request_for) as dispatch:
            result=live_search.search("wind energy",live_search.configured(env),3,env,transport)
        self.assertEqual(dispatch.call_count,4)
        self.assertEqual(result["providers"][1],{"provider":"europepmc","status":"network_timeout","count":0,"timeout_phase":"response_headers"})
        self.assertEqual(result["providers"][-1],{"provider":"doaj","status":"network_timeout","count":0,"timeout_phase":"response_headers"})
        self.assertIsNone(live_search.Unavailable("network_timeout","raw error").timeout_phase)

    def test_doaj_refuses_query_syntax_without_changing_other_providers(self):
        env={**ENV,"OFFICE_LIVE_DOAJ_ENABLED":"1"}
        def transport(url,_headers):
            self.assertNotIn("doaj.org",url)
            return {"message":{"items":[]},"query":{"search":[]},"hitCount":0,"resultList":{"result":[]}}
        result=live_search.search('public "term"',live_search.configured(env),3,env,transport)
        self.assertEqual(result["providers"][-1],{"provider":"doaj","status":"query_not_supported","count":0})
        self.assertTrue(all(p["status"]=="ok" for p in result["providers"][:-1]))

    def test_unpaywall_oas_location_is_a_separately_approved_html_candidate(self):
        from live_retrieval import unpaywall
        from urllib.parse import parse_qs,unquote,urlsplit
        env={"OFFICE_LIVE_UNPAYWALL_CONTACT":"contact@example.org"}
        calls=[]
        def transport(url,headers):
            calls.append(url)
            parts=urlsplit(url)
            self.assertEqual(parts.hostname,"api.unpaywall.org")
            self.assertEqual(unquote(parts.path),"/v2/10.1234/paper")
            self.assertEqual(parse_qs(parts.query),{"email":["contact@example.org"]})
            self.assertNotIn("Authorization",headers)
            return {"doi":"10.1234/PAPER","title":"Test paper","is_oa":True,
                    "best_oa_location":{"url":"https://example.org/file.pdf",
                                        "url_for_landing_page":"https://example.org/paper#section",
                                        "license":"cc-by","version":"acceptedVersion"}}
        result=unpaywall("10.1234/paper",env,transport)
        self.assertEqual(result["url"],"https://doi.org/10.1234/paper")
        self.assertEqual(result["verification"],"lookup_only_not_evidence")
        candidate=result["open_access"]["candidate"]
        self.assertEqual(candidate,{"url":"https://example.org/paper","read_target":"web:https://example.org/paper",
                                    "reported_license":"cc-by","version":"acceptedVersion"})
        self.assertEqual(live_search.read_target(candidate["read_target"]),("web","https://example.org/paper"))
        self.assertIn("chưa xác nhận giấy phép",result["excerpt"])
        self.assertNotIn("file.pdf",repr(result))
        self.assertNotIn("contact@",repr(result))
        self.assertEqual(len(calls),1)

    def test_unpaywall_rejects_mismatch_and_does_not_promote_closed_or_pdf_only_locations(self):
        from live_retrieval import unpaywall
        env={"OFFICE_LIVE_UNPAYWALL_CONTACT":"contact@example.org"}
        for value in ("10.1234/has?query","https://doi.org/10.1234/paper"):
            with self.assertRaises(ValueError):
                unpaywall(value,env,lambda *a:self.fail("No network"))
        for wrong in ({"doi":"10.1234/wrong","is_oa":True},{"doi":"10.1234/paper","is_oa":"yes"}):
            with self.assertRaises(ValueError):unpaywall("10.1234/paper",env,lambda *a:wrong)
        for is_oa, location in (
            (False,{"url_for_landing_page":"https://example.org/paper"}),
            (True,{"url":"https://example.org/file.pdf"}),
            (True,{"url_for_landing_page":"https://example.org/file.PDF"}),
            (True,{"url_for_landing_page":"https://example.org/download","url_for_pdf":"https://example.org/download"}),
            (True,{"url_for_landing_page":"http://example.org/insecure"}),
            (True,{"url_for_landing_page":"https://127.0.0.1/private"}),
        ):
            result=unpaywall("10.1234/paper",env,lambda *a:
                            {"doi":"10.1234/paper","is_oa":is_oa,"best_oa_location":location})
            self.assertEqual(result["open_access"],{"reported":is_oa,"candidate":None})
            self.assertNotIn("web:",result["excerpt"])
        result=unpaywall("10.1234/paper",env,lambda *a:{"doi":"10.1234/paper","is_oa":True,
            "best_oa_location":{"url_for_landing_page":"https://example.org/paper","license":"unknown text",
                                "version":["invalid"]}})
        self.assertIsNone(result["open_access"]["candidate"]["reported_license"])
        self.assertIsNone(result["open_access"]["candidate"]["version"])

    def test_common_crawl_selects_exact_unambiguous_bounded_capture_without_warc_fetch(self):
        import json
        from live_retrieval import archive_lookup
        from urllib.parse import parse_qs, urlsplit
        url="https://example.org/public"
        collection="CC-MAIN-2025-43"
        path=f"crawl-data/{collection}/segments/1759648219201.41/warc/CC-MAIN-20251016192109-20251016222109-00998.warc.gz"
        record={"url":url,"status":"200","timestamp":"20251016192109","mime":"text/html",
                "filename":path,"digest":"A"*32,"length":"1024","offset":"12345"}
        rows=[{**record,"timestamp":"20251019190000","filename":"https://example.org/untrusted.warc.gz"},
              {**record,"timestamp":"20251018190000","offset":"1234"},
              {**record,"timestamp":"20251018190000","offset":"1235"},
              {**record,"timestamp":"20251017190000","mime-detected":"application/pdf"},
              {**record,"timestamp":"20251016193000","length":"512001"},
              {**record,"timestamp":"20250230123000"},record,record,
              {**record,"url":url+"/other","timestamp":"20251020190000"}]
        calls=[]
        def collections(endpoint,headers):
            calls.append(endpoint)
            self.assertEqual(endpoint,"https://index.commoncrawl.org/collinfo.json")
            return [{"id":collection,"cdx-api":"https://example.org/ignored"}]
        def records(endpoint,headers,**kwargs):
            calls.append(endpoint)
            parsed=urlsplit(endpoint)
            self.assertEqual(parsed.hostname,"index.commoncrawl.org")
            self.assertEqual(parse_qs(parsed.query)["url"],[url])
            self.assertEqual(parse_qs(parsed.query)["matchType"],["exact"])
            self.assertNotIn("Range",headers)
            self.assertEqual(kwargs["limit"],256_000)
            return "\n".join(map(json.dumps,rows)).encode(),"text/plain","",None
        r=archive_lookup(url,collections,records)
        self.assertEqual(r["archive"],{"collection":collection,"exact_capture_count":5,
                                       "latest_candidate_utc":"20251016192109"})
        self.assertEqual(r["verification"],"lookup_only_not_evidence")
        self.assertNotIn(path,repr(r))
        self.assertNotIn("read_target",r)
        self.assertEqual(len(calls),2)

    def test_common_crawl_distinguishes_no_match_from_invalid_index_or_rate_limit(self):
        from live_retrieval import archive_lookup
        url="https://example.org/public"
        for bad in ([1],[{"id":"CC-MAIN-2025-99"}],[{"id":"CC-MAIN-2025-43/other"}]):
            with self.assertRaises(ValueError):
                archive_lookup(url,lambda *a:bad,lambda *a,**k:self.fail("Invalid collection reached network"))
        valid=lambda *a:[{"id":"CC-MAIN-2025-43"}]
        def unavailable(code):
            def fetch(*args,**kwargs):raise live_search.Unavailable(code)
            return fetch
        r=archive_lookup(url,valid,unavailable("http_404"))
        self.assertEqual(r["archive"]["exact_capture_count"],0)
        self.assertIsNone(r["archive"]["latest_candidate_utc"])
        with self.assertRaises(live_search.Unavailable) as limited:
            archive_lookup(url,valid,unavailable("http_429"))
        self.assertEqual(limited.exception.code,"http_429")
        with self.assertRaises(ValueError):
            archive_lookup(url,valid,lambda *a,**k:(b"[]","text/plain","",None))

    def test_static_excerpt_preserves_table_cell_boundaries(self):
        import hashlib
        from live_retrieval import static_excerpt

        url = "https://example.org/public"
        paragraph = "Các giá trị trong bảng sau là số đo riêng, không phải tổng hoặc kết quả gộp."
        cells = (
            "<tr><th>Nhóm</th><th>Giá trị</th><th>Đơn vị</th></tr>",
            "<tr><td>1</td><td><strong>23</strong></td><td>kg</td></tr>",
            "<tr><td>2</td><td>4<em>.25</em></td><td>m²</td></tr>",
        )
        expected = paragraph + "\nNhóm Giá trị Đơn vị\n1 23 kg\n2 4.25 m²"
        for archived in (False, True):
            for pretty in (False, True):
                with self.subTest(archived=archived, pretty=pretty):
                    rows = "".join(cells)
                    if pretty:
                        for cell in ("th", "td"):
                            rows = rows.replace(f"</{cell}><{cell}>", f"</{cell}> \t<{cell}>")
                    raw = f"<p>{paragraph}</p><table>{rows}</table>".encode()
                    result = static_excerpt(url, raw, "text/html", "", "utf-8", archive_access_check=archived)
                    self.assertEqual(result["excerpt"], expected)
                    self.assertEqual(result["excerpt_sha256"], hashlib.sha256(expected.encode()).hexdigest())
                    self.assertEqual(result["raw_sha256"], hashlib.sha256(raw).hexdigest())
                    self.assertEqual(result["verification"], "retrieved_not_fact_verified")

    def test_static_read_publication_metadata_is_declared_and_kept_outside_excerpt(self):
        from live_retrieval import web_read
        import hashlib
        markup='<head><title>Test article</title><meta name="author" content="Nguyễn An" />'
        markup+='<meta name="citation_author" content="Nguyễn An" /><meta name="citation_author" content="Trần Bình" />'
        markup+='<meta property="article:author" content="https://example.org/person" />'
        markup+='<meta property="article:published_time" content="2026-12-10T14:30:00+07:00" />'
        markup+='<meta name="citation_publication_date" content="2026-12-10" />'
        markup+='<meta name="citation_publication_date" content="2026-02-31" /></head>'
        markup+='<body><meta name="author" content="Ignored" /><p>'+('Public body text. '*10)+'</p></body>'
        def read(source):
            def transport(url,headers,**kwargs):
                if url.endswith('/robots.txt'):return b'User-agent: *\nAllow: /','text/plain','',None
                return source.encode(),'text/html','','utf-8'
            return web_read('https://example.org/public',transport,lambda _:None)
        actual=read(markup)
        self.assertEqual(actual["publication_metadata"],{"authors":["Nguyễn An","Trần Bình"],
            "published_date":"2026-12-10","published_date_conflict":False,"verification":"page_declared_not_verified"})
        self.assertEqual(actual["verification"],"retrieved_not_fact_verified")
        self.assertNotIn("Nguyễn",actual["excerpt"])
        self.assertEqual(actual["excerpt_sha256"],hashlib.sha256(actual["excerpt"].encode()).hexdigest())
        without=read(markup.split('<head>',1)[0]+'<head><title>Test article</title></head>'+markup.split('</head>',1)[1])
        self.assertNotIn("publication_metadata",without)
        self.assertEqual(actual["excerpt_sha256"],without["excerpt_sha256"])
        conflict=read(markup.replace('content="2026-02-31"','content="2026-12-09"'))
        self.assertIsNone(conflict["publication_metadata"]["published_date"])
        self.assertTrue(conflict["publication_metadata"]["published_date_conflict"])

    def test_warc_response_parser_confirms_single_capture_before_exposing_body(self):
        import base64
        import gzip
        import hashlib
        from archive_record import ArchiveRecordError, MAX_DECOMPRESSED_BYTES, decode_response
        body=b"Public fixture document. "*10
        target="https://example.org/public"
        digest=base64.b32encode(hashlib.sha1(body).digest()).decode()
        record_id="<urn:uuid:a7d2560a-da6b-46ae-8db8-2632a5a661c6>"
        def record(http_extra="", status="200 OK", warc_extra=""):
            http=(f"HTTP/1.1 {status}\r\nContent-Type: text/html; charset=utf-8\r\n"
                  f"Content-Length: {len(body)}\r\n{http_extra}\r\n").encode()+body
            return (f"WARC/1.0\r\nWARC-Type: response\r\nWARC-Date: 2025-10-16T19:21:09Z\r\n"
                    f"WARC-Record-ID: {record_id}\r\nWARC-Target-URI: {target}\r\n"
                    f"Content-Length: {len(http)}\r\nContent-Type: application/http; msgtype=response\r\n"
                    f"WARC-Payload-Digest: sha1:{digest}\r\n{warc_extra}\r\n").encode()+http+b"\r\n\r\n"
        exact={"target":target,"timestamp":"20251016192109","cdx_digest":digest}
        member=gzip.compress(record())
        result=decode_response(member,**exact)
        self.assertEqual((result.body,result.record_id,result.charset),(body,record_id,"utf-8"))
        self.assertEqual(result.body_sha256,hashlib.sha256(body).hexdigest())
        for wrong in ({"target":target+"/other"},{"timestamp":"20251016192110"},{"cdx_digest":"A"*32}):
            with self.assertRaises(ArchiveRecordError):decode_response(member,**{**exact,**wrong})
        for invalid in (member+member,member[:-1],gzip.compress(b"x"*(MAX_DECOMPRESSED_BYTES+1)),
                        gzip.compress(record(status="403 Forbidden")),
                        gzip.compress(record(http_extra="X-Robots-Tag: noarchive\r\n")),
                        gzip.compress(record(http_extra="Content-Encoding: gzip\r\n")),
                        gzip.compress(record(http_extra="Content-Length: 1\r\n")),
                        gzip.compress(record(warc_extra="WARC-Truncated: length\r\n")),
                        gzip.compress(record().replace(body,b"X"*len(body)))):
            with self.assertRaises(ArchiveRecordError):decode_response(invalid,**exact)

    def test_warc_range_transport_requires_exact_partial_response_before_read(self):
        from email.message import Message
        from unittest.mock import MagicMock
        url=("https://data.commoncrawl.org/crawl-data/CC-MAIN-2025-43/segments/1759648664410.92/"
             "warc/CC-MAIN-20251016192109-20251016205923-00549.warc.gz")
        for status, content_range, content_length, content, expected in (
            (206,"bytes 100-103/1000","4",b"data",None),
            (200,"bytes 100-103/1000","4",b"data","http_200"),
            (206,"bytes 0-3/1000","4",b"data","invalid_archive_range"),
            (206,"bytes 100-103/*","4",b"data","invalid_archive_range"),
            (206,"bytes 100-103/103","4",b"data","invalid_archive_range"),
            (206,"bytes 100-103/1000","5",b"data","invalid_archive_range"),
            (206,"bytes 100-103/1000","4",b"dat","truncated_archive_range"),
        ):
            response=MagicMock(status=status)
            response.headers=Message()
            response.headers["Content-Type"]="application/octet-stream"
            response.headers["Content-Range"]=content_range
            response.headers["Content-Length"]=content_length
            response.getheader.side_effect=lambda key,default="":response.headers.get(key,default)
            response.read.return_value=content
            with patch("live_search.socket.getaddrinfo",return_value=[(0,0,0,"",("8.8.8.8",443))]), \
                 patch.object(http.client.HTTPSConnection,"request") as send, \
                 patch.object(http.client.HTTPSConnection,"getresponse",return_value=response):
                kwargs={"limit":4,"archive_range":(100,4),"media_types":("application/octet-stream",)}
                if expected is None:
                    self.assertEqual(live_search.get_raw(url,{},**kwargs)[0],content)
                else:
                    with self.assertRaises(live_search.Unavailable) as err:
                        live_search.get_raw(url,{},**kwargs)
                    self.assertEqual(err.exception.code,expected)
                    if expected!="truncated_archive_range":response.read.assert_not_called()
                self.assertEqual(send.call_count,1)
                self.assertEqual(send.call_args.kwargs["headers"]["Range"],"bytes=100-103")
        with patch("live_search.socket.getaddrinfo") as dns:
            for invalid in (url.replace("data.commoncrawl.org","example.org"),url+"?query=unexpected"):
                with self.assertRaises(ValueError):
                    live_search.get_raw(invalid,{},limit=4,archive_range=(100,4))
            dns.assert_not_called()

    def test_approved_warc_requires_current_access_and_exact_capture_before_range(self):
        import base64
        import gzip
        import hashlib
        import json
        from live_retrieval import archive_read
        from urllib.parse import parse_qs,urlsplit
        url="https://example.org/public"
        stamp="20251016192109"
        index="CC-MAIN-2025-43"
        ident=f"{index}:{stamp}:{url}"
        target="warc:"+ident
        allowed={**ENV,"OFFICE_LIVE_WEB_READ_ENABLED":"1","OFFICE_LIVE_WARC_ENABLED":"1",
                 "OFFICE_LIVE_WARC_REVIEWED_URLS":url}
        self.assertEqual(live_search.read_target(target),("warc",ident))
        self.assertTrue(search_gateway.dispatch_live("search_live_status",{"action":"search_live_status"},OWNER,allowed)["archive_read"])
        for env in (ENV,{**allowed,"OFFICE_LIVE_WARC_REVIEWED_URLS":"https://example.org/*"},
                    {**allowed,"OFFICE_LIVE_WARC_REVIEWED_URLS":url+"/somewhere"}):
            with self.assertRaises(live_search.Unavailable):
                archive_read(ident,env,lambda *a,**k:self.fail("Unapproved archive called network"))
        with patch("live_search.read_public") as read:
            with self.assertRaises(search_gateway.Problem):
                search_gateway.dispatch_live("search_live_read",{"action":"search_live_read","expected_owner":OWNER,
                                            "target":target,"consent":False},OWNER,allowed)
            read.assert_not_called()
        for value in (target+"?private=value",target.replace("20251016","20250231"),target+"#part"):
            with self.assertRaises(ValueError):live_search.read_target(value)

        body=b"Public historical fixture. "*8
        current=b"Current public fixture. "*9
        payload=b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\n"+body
        digest=base64.b32encode(hashlib.sha1(body).digest()).decode()
        record=(f"WARC/1.0\r\nWARC-Type: response\r\nWARC-Date: 2025-10-16T19:21:09Z\r\n"
                f"WARC-Record-ID: <urn:uuid:a7d2560a-da6b-46ae-8db8-2632a5a661c6>\r\n"
                f"WARC-Target-URI: {url}\r\nContent-Length: {len(payload)}\r\n"
                f"Content-Type: application/http; msgtype=response\r\nWARC-Payload-Digest: sha1:{digest}\r\n\r\n").encode()
        compressed=gzip.compress(record+payload+b"\r\n\r\n")
        filename=(f"crawl-data/{index}/segments/1759648664410.92/"
                  "warc/CC-MAIN-20251016175923-20251016205923-00549.warc.gz")
        cdx={"url":url,"status":"200","timestamp":stamp,"mime":"text/plain","filename":filename,
             "digest":digest,"length":str(len(compressed)),"offset":"100"}
        for case in ("allowed","denied","paywall","archived_policy","wrong_capture","ambiguous"):
            sent=[]
            def fetch(request,headers,**kwargs):
                sent.append(request)
                if request.endswith("/robots.txt"):
                    return (b"User-agent: *\nDisallow: /" if case=="denied" else b"User-agent: *\nAllow: /"),"text/plain","",None
                if request==url:
                    text=current+b' {"isAccessibleForFree": false}' if case=="paywall" else current
                    return text,"text/plain","",None
                if request.startswith("https://index.commoncrawl.org/"):
                    args=parse_qs(urlsplit(request).query)
                    self.assertEqual((args["url"],args["from"],args["to"]),([url],[stamp],[stamp]))
                    row={**cdx,"timestamp":"20251016192110"} if case=="wrong_capture" else cdx
                    rows=[row,{**row,"offset":"101"}] if case=="ambiguous" else [row]
                    return "\n".join(map(json.dumps,rows)).encode(),"text/plain","",None
                self.assertEqual(request,"https://data.commoncrawl.org/"+filename)
                self.assertEqual(kwargs["archive_range"],(100,len(compressed)))
                if case=="archived_policy":
                    return b"malformed","application/octet-stream","",None
                return compressed,"application/octet-stream","",None
            if case=="allowed":
                result=archive_read(ident,allowed,fetch,lambda _:None)
                self.assertEqual(result["verification"],"archived_excerpt_not_fact_verified")
                self.assertEqual(result["archive"]["capture_utc"],stamp)
                self.assertEqual(result["excerpt_sha256"],hashlib.sha256(body).hexdigest())
                self.assertNotIn(filename,repr(result))
                self.assertNotIn(current.decode(),repr(result))
            else:
                with self.assertRaises(live_search.Unavailable):archive_read(ident,allowed,fetch,lambda _:None)
            expected={"allowed":4,"denied":1,"paywall":2,"archived_policy":4,"wrong_capture":3,"ambiguous":3}
            self.assertEqual(len(sent),expected[case])

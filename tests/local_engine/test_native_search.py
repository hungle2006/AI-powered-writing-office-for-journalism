import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from services.search_engine.engine import Engine
from services.search_engine.fetch import canonical, fetch, resolve_public, FetchError
from services.search_engine.tools import execute, prepare_research

class NativeSearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"index.sqlite"
        self.engine=Engine(self.path)
        self.calls=[]
    def tearDown(self):
        self.engine.close()
        self.tmp.cleanup()
    def fetch(self,url):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return 200,"text/plain",b"User-agent: *\nDisallow: /private\n"
        if url.endswith("/"):
            return 200,"text/html",'<title>Giáo dục</title><p>Trí tuệ nhân tạo hỗ trợ giáo dục.</p><script>secretjunk</script><a href="/paper">paper</a><a href="/private">private</a><a href="https://other.org/">external</a>'.encode()
        if url.endswith("/paper"):
            return 200,"text/html",'<title>AI paper</title><p>Nghiên cứu về giáo dục.</p>'.encode()
        raise AssertionError(url)
    def crawl(self):
        self.engine.enqueue("https://example.org/")
        return self.engine.crawl(10,2,transport=self.fetch,sleep=lambda _:None)
    def test_crawl_search_and_restart(self):
        stats=self.crawl()
        self.assertEqual(stats["indexed"],2)
        self.assertNotIn("https://example.org/private",self.calls)
        self.assertNotIn("https://other.org/",self.calls)
        self.engine.close()
        self.engine=Engine(self.path)
        self.assertEqual(len(self.engine.search("giao duc")),2)
        self.assertEqual(self.engine.search("secretjunk"),[])
        hit=self.engine.search("tri tue")[0]
        self.assertIn("Trí tuệ",hit["excerpt"])
        self.assertEqual(execute(self.engine,"web_read",{"id":hit["id"],"offset":hit["offset"]})["body_sha256"],hit["body_sha256"])
        self.assertEqual(prepare_research(self.engine,"giao duc"),prepare_research(self.engine,"giao duc"))
    def test_bad_urls_and_dns(self):
        for url in ("http://example.org","https://127.0.0.1","https://localhost","https://user@example.org","https://example.org:444","https://example.org/%0a","https://example.org\\@other.org"):
            with self.assertRaises(FetchError):canonical(url)
        with patch("services.search_engine.fetch.socket.getaddrinfo",return_value=[(2,1,6,"",("169.254.169.254",443))]):
            with self.assertRaises(FetchError):resolve_public("example.org")
    def test_noindex_and_refresh(self):
        self.crawl()
        self.engine.refresh("https://example.org/")
        def f(url):
            if url.endswith("robots.txt"):return 404,"text/plain",b""
            return 200,"text/html",b'<meta name="robots" content="noindex"><p>hidden</p>'
        self.engine.crawl(1,2,transport=f,sleep=lambda _:None)
        self.assertEqual(self.engine.search("tri tue"),[])
    def test_robots_denies_on_failure(self):
        self.engine.enqueue("https://example.org/")
        self.engine.crawl(2,2,transport=lambda u:(503,"text/plain",b""),sleep=lambda _:None)
        self.assertEqual(self.engine.status()["pages"],0)
    def test_wall_deadline_covers_resolver_and_io(self):
        with patch("services.search_engine.fetch.subprocess.run",side_effect=subprocess.TimeoutExpired("worker",20)) as runner:
            with self.assertRaises(FetchError) as rejected:
                fetch("https://example.org/")
            self.assertEqual(rejected.exception.code,"request_deadline")
            self.assertEqual(runner.call_args.kwargs["timeout"],20)
    def test_second_crawler_does_not_send_requests_and_lock_is_released(self):
        self.engine.enqueue("https://example.org/")
        other=Engine(self.path)
        try:
            with self.engine._crawl_lock():
                with self.assertRaisesRegex(ValueError,"Another crawler"):
                    other.crawl(1,0,transport=self.fetch,sleep=lambda _:None)
                self.assertEqual(self.calls,[])
            self.assertEqual(other.crawl(1,0,transport=self.fetch,sleep=lambda _:None)["indexed"],1)
        finally:
            other.close()
    def test_error_categories_and_explicit_recovery(self):
        self.engine.enqueue("https://example.org/")
        def unavailable(_):
            raise FetchError("untrusted details not kept","dns_failure")
        failed=self.engine.crawl(1,0,transport=unavailable,sleep=lambda _:None)
        self.assertEqual(failed["error_reasons"],{"dns_failure":1})
        self.engine.close()
        self.engine=Engine(self.path)
        self.assertEqual(self.engine.crawl(1,0,transport=self.fetch,sleep=lambda _:None)["attempted"],0)
        self.assertTrue(self.engine.refresh("https://example.org/"))
        self.assertEqual(self.engine.crawl(1,0,transport=self.fetch,sleep=lambda _:None)["indexed"],1)
    def test_invalid_tool(self):
        with self.assertRaises(ValueError):execute(self.engine,"shell",{})
        with self.assertRaises(ValueError):execute(self.engine,"web_search",{"query":"abc","limit":1000})
        self.assertEqual(self.engine.search('" OR *'),[])

if __name__=="__main__":
    unittest.main()

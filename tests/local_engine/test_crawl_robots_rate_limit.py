import tempfile
import unittest
from pathlib import Path
from services.search_engine.engine import Engine


class CrawlRobotsRateLimitTests(unittest.TestCase):
    """A 429 on robots.txt pauses that host for the rest of the crawl, as a page 429 does."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = Engine(Path(self.tmp.name) / "index.sqlite")
        self.calls = []

    def tearDown(self):
        self.engine.close()
        self.tmp.cleanup()

    def transport(self, url):
        self.calls.append(url)
        if url == "https://example.org/robots.txt":
            return 429, "text/plain", b""
        if url == "https://other.org/robots.txt":
            return 404, "text/plain", b""
        return 200, "text/html", "<title>Tin</title><p>Dữ liệu công khai.</p>".encode()

    def test_robots_429_pauses_host_without_further_requests(self):
        for url in ("https://example.org/a", "https://example.org/b", "https://example.org/c", "https://other.org/x"):
            self.engine.enqueue(url)
        stats = self.engine.crawl(10, 0, transport=self.transport, sleep=lambda _: None)
        self.assertEqual(self.calls.count("https://example.org/robots.txt"), 1)
        self.assertEqual([c for c in self.calls if c.startswith("https://example.org/") and not c.endswith("robots.txt")], [])
        self.assertEqual(stats["error_reasons"], {"robots_http_429": 1, "host_paused": 2})
        self.assertEqual(stats["indexed"], 1)
        # Paused URLs stay recorded as errors and are retried only after an explicit refresh.
        self.assertEqual(self.engine.status()["frontier"], {"done": 1, "error": 3})


if __name__ == "__main__":
    unittest.main()

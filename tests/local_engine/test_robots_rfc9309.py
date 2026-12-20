import tempfile
import unittest
from pathlib import Path
from services.search_engine.engine import Engine
from services.search_engine.retrieval import prepare, execute

# RFC 9309: the crawler's product token selects its group by exact, case-insensitive
# match (else "*"), all matching groups are merged, and the longest matching rule wins.
# The standard-library parser (notably Python 3.12, the container runtime) can allow URLs
# these rules disallow; the crawler must never fetch them.
CASES = {
    "allow_root_before_disallow": ("User-agent: *\nAllow: /\nDisallow: /private\n", "/private/a"),
    "second_star_group": ("User-agent: *\nDisallow: /a\n\nUser-agent: *\nDisallow: /private\n", "/private/a"),
    "substring_agent_group": ("User-agent: bot\nAllow: /\n\nUser-agent: *\nDisallow: /\n", "/private/a"),
    "two_groups_for_this_crawler": ("User-agent: OfficeResearchBot\nDisallow: /a\n\nUser-agent: officeresearchbot\nDisallow: /private\n", "/private/a"),
}


class RobotsRfc9309Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = Engine(Path(self.tmp.name) / "index.sqlite")

    def tearDown(self):
        self.engine.close()
        self.tmp.cleanup()

    def transport(self, robots, calls):
        def fetch(url):
            calls.append(url)
            if url.endswith("/robots.txt"):
                return 200, "text/plain", robots.encode()
            return 200, "text/html", "<title>Riêng tư</title><p>Nội dung không được phép thu thập.</p>".encode()
        return fetch

    def test_crawler_never_fetches_rfc_disallowed_paths(self):
        for name, (robots, path) in CASES.items():
            with self.subTest(name):
                url = "https://" + name.replace("_", "-") + ".example.org" + path
                calls = []
                self.engine.enqueue(url)
                stats = self.engine.crawl(1, 0, transport=self.transport(robots, calls), sleep=lambda _: None)
                self.assertNotIn(url, calls)
                self.assertEqual((stats["indexed"], stats["denied"]), (0, 1))

    def test_retrieval_reuses_the_same_robots_decision(self):
        robots, path = CASES["substring_agent_group"]
        url = "https://retrieval.example.org" + path
        preview = prepare([{"method": "read", "url": url}])
        calls = []
        result = execute(self.engine, preview, preview["approval_sha256"],
                         transport=self.transport(robots, calls), sleep=lambda _: None)
        self.assertNotIn(url, calls)
        self.assertEqual(result["targets"][0]["reason"], "robots_denied")

    def test_crawl_delay_comes_from_the_rfc_group(self):
        calls, waits = [], []
        url = "https://delay.example.org/page"
        self.engine.enqueue(url)
        stats = self.engine.crawl(1, 0, transport=self.transport("User-agent: bot\nAllow: /\n\nUser-agent: *\nCrawl-delay: 7\n", calls),
                                  sleep=waits.append, clock=lambda: 1000.0)
        self.assertEqual(stats["indexed"], 1)
        self.assertIn(7, waits)

    def test_fractional_crawl_delay_is_honoured(self):
        for robots, expected in (("User-agent: *\nCrawl-delay: 2.5\n", 2.5), ("User-agent: OfficeResearchBot\nCrawl-delay: 4.25\n", 4.25)):
            with self.subTest(robots):
                calls, waits = [], []
                url = "https://fraction-" + str(expected).replace(".", "-") + ".example.org/page"
                self.engine.enqueue(url)
                stats = self.engine.crawl(1, 0, transport=self.transport(robots, calls), sleep=waits.append, clock=lambda: 1000.0)
                self.assertEqual(stats["indexed"], 1)
                self.assertEqual(waits, [expected])

    def test_unusable_crawl_delay_values_keep_the_default(self):
        for value in ("nan", "inf", "-3", "soon"):
            with self.subTest(value):
                calls, waits = [], []
                url = "https://bad-delay-" + value.strip("-") + ".example.org/page"
                self.engine.enqueue(url)
                stats = self.engine.crawl(1, 0, transport=self.transport("User-agent: *\nCrawl-delay: " + value + "\n", calls), sleep=waits.append, clock=lambda: 1000.0)
                self.assertEqual(stats["indexed"], 1)
                self.assertEqual(waits, [1])

    def test_rfc_allowed_paths_are_still_crawled(self):
        calls = []
        url = "https://allowed.example.org/public/a"
        self.engine.enqueue(url)
        stats = self.engine.crawl(1, 0, transport=self.transport("User-agent: *\nDisallow: /private\n\nUser-agent: other\nDisallow: /\n", calls), sleep=lambda _: None)
        self.assertIn(url, calls)
        self.assertEqual(stats["indexed"], 1)


if __name__ == "__main__":
    unittest.main()

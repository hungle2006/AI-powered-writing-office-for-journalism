import json
from http.client import HTTPConnection
import threading
import unittest

from pilot import BoundedServer, clean_candidates, make_handler


class PilotTest(unittest.TestCase):
    def setUp(self):
        self.secret = "a" * 64
        self.calls = []
        self.ready = True
        self.time = 0.0

        def search(query):
            self.calls.append(query)
            return [{"url": "https://arxiv.org/abs/1234.5678", "title": "Fixture"}]

        self.server = BoundedServer(("127.0.0.1", 0), make_handler(
            self.secret, lambda: self.ready, search, clock=lambda: self.time))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, body=None, auth=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers = {"Content-Type": "application/json"}
        if auth is not None:
            headers["Authorization"] = "Bearer " + auth
        try:
            conn.request(method, path, body=body, headers=headers)
            r = conn.getresponse()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.status, json.loads(r.read())
        finally:
            conn.close()

    def test_status_is_read_only_and_original_search_routes_unavailable(self):
        self.assertEqual(self.request("GET", "/healthz"), (200, {"ready": True}))
        self.assertEqual(self.request("GET", "/search?q=do-not-send")[0], 404)
        self.assertEqual(self.request("POST", "/v1/discovery?query=do-not-send")[0], 404)
        self.assertEqual(self.calls, [])

    def test_exact_payload_and_auth_then_rate_limit(self):
        endpoint = "/v1/discovery"
        body = '{"query":"public fixture"}'
        self.assertEqual(self.request("POST", endpoint, body)[0], 401)
        self.assertEqual(self.request("POST", endpoint, body, "b" * 64)[0], 401)
        for invalid in ('{"query":"x","url":"https://elsewhere.invalid"}', '{"query":" x "}',
                        json.dumps({"query": "x" * 181}), '{"query":"a\\nb"}'):
            self.assertEqual(self.request("POST", endpoint, invalid, self.secret)[0], 400)
        self.assertEqual(self.calls, [])
        self.ready = False
        self.assertEqual(self.request("POST", endpoint, body, self.secret)[0], 503)
        self.ready = True
        status, result = self.request("POST", endpoint, body, self.secret)
        self.assertEqual(status, 200)
        self.assertEqual(result["verification"], "discovery_only_not_evidence")
        self.assertEqual(self.request("POST", endpoint, body, self.secret)[0], 429)
        self.time = 15
        self.assertEqual(self.request("POST", endpoint, body, self.secret)[0], 200)
        self.assertEqual(self.calls, ["public fixture", "public fixture"])

    def test_discovery_links_are_only_canonical_arxiv_article_ids(self):
        row = lambda url: {"url": url, "title": " An example  title "}
        self.assertEqual(clean_candidates([
            row("http://arxiv.org/abs/1234.5678#ignored"),
            row("https://www.arxiv.org/abs/1234.5678?ignored=1"),
            row("https://arxiv.org.evil.invalid/abs/1234.5678"),
            row("https://arxiv.org/search?q=fixture"), row("https://arxiv.org:443/abs/1234.5678"),
        ]), [{"url": "https://arxiv.org/abs/1234.5678", "title": "An example title"}])


if __name__ == "__main__":
    unittest.main()

"""HTTP contract regression for fixture endpoints without external calls."""
import importlib.util
import io
import json
from email.message import Message
from pathlib import Path
import unittest
from unittest.mock import patch

import fixture_http

ROOT = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "api" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.handler


class FixtureHTTP(unittest.TestCase):
    def request(self, name, body, origin="https://example.test",
                mime="application/json", length=None, error=None):
        h = object.__new__(load(name))
        h.headers = Message()
        h.headers["Host"] = "example.test"
        if origin is not None:
            h.headers["Origin"] = origin
        h.headers["Content-Type"] = mime
        h.headers["Content-Length"] = str(len(body) if length is None else length)
        h.rfile, h.wfile = io.BytesIO(body), io.BytesIO()
        headers = {}
        h.send_response = lambda code: setattr(h, "status", code)
        h.send_header = lambda key, value: headers.update({key: value})
        h.end_headers = lambda: None
        with patch.object(fixture_http, "execute", return_value={"draft": "Việt"}, side_effect=error) as execute:
            h.do_POST()
        raw = h.wfile.getvalue()
        self.assertEqual(headers, {"Content-Type": "application/json",
                                   "Cache-Control": "no-store",
                                   "Content-Length": str(len(raw))})
        return h.status, json.loads(raw), execute.call_args_list

    def test_valid_requests(self):
        from unittest.mock import call
        for name, body, args in [
            ("run", b"{}", call()),
            ("approval", b'{"approved":true}', call(True)),
            ("approval", b'{"approved":false}', call(False)),
        ]:
            with self.subTest(name=name, body=body):
                self.assertEqual(self.request(name, body), (200, {"draft": "Việt"}, [args]))
        self.assertEqual(self.request("run", b"{}", origin=None)[0], 200)

    def test_invalid_requests_never_execute(self):
        cases = [
            ("run", b'{"approved":true}', {}),
            ("run", b"[]", {}),
            ("run", b"{", {}),
            ("run", b"", {}),
            ("run", b"{}", {"length": 1025}),
            ("run", b"{}", {"length": "bad"}),
            ("run", b"{}", {"mime": "text/plain"}),
            ("run", b"{}", {"origin": "http://example.test"}),
            ("run", b"{}", {"origin": "https://other.test"}),
            ("approval", b"{}", {}),
            ("approval", b'{"approved":1}', {}),
            ("approval", b'{"approved":true,"extra":1}', {}),
        ]
        for name, body, options in cases:
            with self.subTest(name=name, body=body, options=options):
                self.assertEqual(self.request(name, body, **options),
                                 (400, {"error": "Invalid demo request"}, []))

    def test_execution_errors_preserve_contract(self):
        for name, body in [("run", b"{}"), ("approval", b'{"approved":true}')]:
            self.assertEqual(self.request(name, body, error=RuntimeError("private"))[:2],
                             (500, {"error": "Fixture workflow failed"}))
            self.assertEqual(self.request(name, body, error=ValueError("private"))[:2],
                             (400, {"error": "Invalid demo request"}))


class EditorialPerformance(unittest.TestCase):
    def test_reuses_topology_without_reusing_private_state(self):
        from concurrent.futures import ThreadPoolExecutor
        import editorial
        editorial.compiled_graph.cache_clear()
        def run(i):
            topic = "Isolated topic " + str(i)
            source = "Unique source marker " + str(i) + " with sufficient text."
            result = editorial.execute({"topic": topic, "sources": [{"title": topic, "text": source}]})
            self.assertIn(topic, result["draft"])
            self.assertEqual(result["evidence"], [{"source": "S1", "quote": source}])
            self.assertEqual(len(result["notes"]), 12)
            return result
        try:
            first = run(0)
            graph = editorial.compiled_graph()
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(run, range(1, 9)))
            self.assertIs(editorial.compiled_graph(), graph)
            self.assertEqual(editorial.compiled_graph.cache_info().misses, 1)
            self.assertEqual(first, run(0))
            self.assertEqual(len({r["draft"] for r in results}), 8)
            with self.assertRaises(ValueError):
                editorial.execute({})
        finally:
            editorial.compiled_graph.cache_clear()


if __name__ == "__main__":
    unittest.main()

import contextlib
import io
import json
import unittest

from services.local_engine.research import search
from services.local_engine.research_cli import main, MAX_INPUT


class ResearchCLI(unittest.TestCase):
    def run_cli(self, args, payload=b"", **kwargs):
        out = io.StringIO()
        main(args, stdin=io.BytesIO(payload), stdout=out, **kwargs)
        return json.loads(out.getvalue())

    def test_prepare_review_search_and_select(self):
        calls = []
        def fetch(endpoint, params):
            calls.append((endpoint, params))
            return {"message": {"items": [{
                "title": ["Registry title"], "DOI": "10.1234/sample",
                "issued": {"date-parts": [[2024]]},
            }]}}, "b" * 64
        def retrieve(plan, **kwargs):
            return search(plan, fetch=fetch, **kwargs)
        plan = self.run_cli(["prepare", "crossref", "library", "--limit", "1"], retrieve=retrieve)
        self.assertEqual(calls, [])
        encoded = json.dumps(plan).encode()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_cli(["search", "--approve", "a" * 64], encoded, retrieve=retrieve)
        self.assertEqual(calls, [])
        catalog = self.run_cli(["search", "--approve", plan["approval_sha256"]], encoded, retrieve=retrieve)
        self.assertEqual(calls[0][1]["query.bibliographic"], "library")
        record = catalog["records"][0]
        self.assertEqual(record["published"], "2024")
        self.assertEqual(record["verification"], "registry_metadata_only")
        chosen = self.run_cli(["select", record["id"]], json.dumps(catalog).encode(), retrieve=retrieve)
        self.assertEqual(chosen["records"], [record])
        self.assertEqual(len(calls), 1)

    def test_reject_invalid_or_oversize_before_search(self):
        for payload in (b"[" * 1200, b" " * (MAX_INPUT + 1), b'{"key": NaN}', b'{"key":1,"key":2}', b"\xff"):
            with self.subTest(bytes=len(payload)), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.run_cli(["search", "--approve", "a" * 64], payload,
                             retrieve=lambda *_a, **_k: self.fail("Retrieved before validation"))

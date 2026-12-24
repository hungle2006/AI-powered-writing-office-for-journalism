import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import smoke_zero_corpus as smoke


class ProviderSummary(unittest.TestCase):
    def test_counts_availability_and_display_separately_without_new_calls(self):
        provider = lambda name, status, count=0, **kw: {"provider": name, "status": status, "count": count, **kw}
        def search(query, providers, limit, env):
            i = smoke.TOPICS.index(query)
            return {
                "schema": "office.live-discovery.v1", "query": query, "ai_calls": 0, "storage": "none",
                "providers": [provider("crossref", "ok", 1),
                              provider("europepmc", "network_timeout", timeout_phase="response_headers") if i < 2
                              else provider("europepmc", "ok"),
                              provider("wikipedia", "http_503")],
                "results": [{"title": "Public fixture", "url": "https://doi.org/10.1234/example",
                             "providers": ["crossref"], "verification": "discovery_only_not_evidence"}],
            }
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / "summary.md"
            with patch.dict(smoke.os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}), \
                    patch.object(smoke.live_search, "search", side_effect=search) as calls, \
                    patch.object(smoke.live_search, "read_public") as read, contextlib.redirect_stdout(io.StringIO()):
                smoke.main()
            self.assertEqual([c.args[0] for c in calls.call_args_list], list(smoke.TOPICS))
            read.assert_not_called()
            report = summary.read_text(encoding="utf-8")
        self.assertIn("| crossref | 3/3 | 3/3 | None |", report)
        self.assertIn("| europepmc | 1/3 | 0/3 | `network_timeout / response_headers` × 2 |", report)
        self.assertIn("| wikipedia | 0/3 | 0/3 | `http_503` × 3 |", report)
        self.assertNotIn("10.1234", report)

    def test_title_and_safe_link_required_for_display_and_summary_failure_is_optional(self):
        records = [{"title": " ", "url": "https://example.org/1", "providers": ["bad"]},
                   {"title": "Bad link", "url": "http://example.org/2", "providers": ["bad"]},
                   {"title": "Merged", "url": "https://example.org/3", "providers": ["one", "two"]}]
        self.assertEqual(smoke.displayed_providers(records), {"one", "two"})
        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(smoke.os.environ, {"GITHUB_STEP_SUMMARY": tmp}), contextlib.redirect_stdout(io.StringIO()) as log:
            smoke.report_summary("fixture", [], [])
        self.assertIn("optional provider summary", log.getvalue())

    def test_no_federated_result_still_fails(self):
        def search(query, providers, limit, env):
            return {
                "schema": "office.live-discovery.v1", "query": query, "ai_calls": 0, "storage": "none",
                "providers": [{"provider": p, "status": "ok", "count": 0} for p in providers], "results": [],
            }
        with patch.object(smoke.live_search, "search", side_effect=search), \
                patch.object(smoke, "report_summary") as report, contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(SystemExit, "No live candidates"):
                smoke.main()
        report.assert_called_once()

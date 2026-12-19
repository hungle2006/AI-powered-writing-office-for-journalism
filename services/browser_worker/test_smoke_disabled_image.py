"""Regression for both pre/post HTTP checks around the shared smoke fixture."""

from contextlib import nullcontext
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from browser_fixture import render_inline_fixture
import smoke_disabled_image as smoke


class IsolatedSmokeWiring(unittest.TestCase):
    def test_shared_fixture_runs_between_http_checks(self):
        self.assertIs(smoke.render_inline_fixture, render_inline_fixture)
        calls = []
        chromium = SimpleNamespace(executable_path=sys.executable)
        with (
            patch("builtins.print"),
            patch.object(smoke.os, "geteuid", return_value=1000),
            patch.object(smoke.socket, "if_nameindex", return_value=[(1, "lo")]),
            patch.object(smoke, "sync_playwright", return_value=nullcontext(SimpleNamespace(chromium=chromium))),
            patch.object(smoke, "check_disabled_http", side_effect=lambda: calls.append("disabled")),
            patch.object(smoke, "render_inline_fixture", side_effect=lambda backend: calls.append(backend)),
        ):
            smoke.main()
        self.assertEqual(calls, ["disabled", chromium, "disabled"])

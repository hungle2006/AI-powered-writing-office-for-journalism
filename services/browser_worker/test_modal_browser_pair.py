"""Tests import the real pinned SDK but perform no provider calls."""

import os
import unittest
from unittest.mock import patch

import modal_browser_pair as pair


class ModalBrowserPair(unittest.TestCase):
    def test_distinct_private_apps_use_same_bounded_cpu_profile(self):
        self.assertEqual((pair.app_01.name, pair.app_02.name), ("office-browser-01", "office-browser-02"))
        self.assertIs(pair.probe_01.app, pair.app_01)
        self.assertIs(pair.probe_02.app, pair.app_02)
        self.assertEqual((pair.probe_01.name, pair.probe_02.name), ("probe", "probe"))
        self.assertEqual(
            {key: value for key, value in pair.WORKER_LIMITS.items() if key != "image"},
            dict(cpu=1.0, memory=1024, gpu=None, min_containers=0, max_containers=1,
                 buffer_containers=0, scaledown_window=2, retries=0, timeout=30,
                 startup_timeout=30, block_network=True, restrict_modal_access=True,
                 allow_pickle=False, single_use_containers=True),
        )
        with patch.object(pair, "_probe", side_effect=lambda node_id: node_id):
            for call, expected in [(pair.probe_01, "modal-01"), (pair.probe_02, "modal-02")]:
                self.assertEqual(call.local(), expected)
                with self.assertRaises(TypeError):
                    call.local("https://example.invalid")

    @unittest.skipUnless(os.getenv("OFFICE_TEST_CHROMIUM") == "1", "requires installed Chromium")
    def test_each_exact_app_runs_the_shared_fixed_fixture(self):
        for call, expected in [(pair.probe_01, "modal-01"), (pair.probe_02, "modal-02")]:
            with self.subTest(worker=expected):
                self.assertEqual(call.local(), {
                    "schema": "office.modal-browser-receipt.v1",
                    "node_id": expected,
                    "scope": "fixed_inline_fixture",
                    "rendered": True,
                    "fresh_context": True,
                    "browser_closed": True,
                })

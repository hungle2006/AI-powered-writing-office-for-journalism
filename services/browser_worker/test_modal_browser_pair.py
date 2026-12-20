"""Tests import the real pinned SDK but perform no provider calls."""

import os
import subprocess
import unittest
from unittest.mock import patch

from modal._functions import convert_fn_config_to_resources_config

import modal_browser_pair as pair


class ModalBrowserPair(unittest.TestCase):
    def test_build_commands_have_a_finite_budget_and_do_not_repeat_after_failure(self):
        with patch("subprocess.run") as proc:
            pair._install_chromium(pair.PLAYWRIGHT_VERSION)
        checks=[call.kwargs for call in proc.call_args_list]
        self.assertEqual([opts["timeout"] for opts in checks],[75,155])
        self.assertLess(sum(opts["timeout"] for opts in checks),pair.BUILD_STEP_TIMEOUT_S)
        self.assertTrue(all(opts["check"] and opts["stdin"]==subprocess.DEVNULL for opts in checks))
        self.assertIn("playwright==1.52.0",proc.call_args_list[0].args[0])
        self.assertEqual(proc.call_args_list[1].args[0][-3:],["install","--with-deps","chromium"])
        for error in (subprocess.TimeoutExpired(["fixture"],75),subprocess.CalledProcessError(1,["fixture"])):
            with patch("subprocess.run",side_effect=error) as failure:
                with self.assertRaises(type(error)):
                    pair._install_chromium(pair.PLAYWRIGHT_VERSION)
                self.assertEqual(failure.call_count,1)

    def test_distinct_private_apps_use_same_bounded_cpu_profile(self):
        self.assertEqual((pair.app_01.name, pair.app_02.name), ("office-browser-01", "office-browser-02"))
        self.assertIs(pair.probe_01.app, pair.app_01)
        self.assertIs(pair.probe_02.app, pair.app_02)
        self.assertEqual((pair.probe_01.name, pair.probe_02.name), ("probe", "probe"))
        self.assertEqual(
            {key: value for key, value in pair.WORKER_LIMITS.items() if key != "image"},
            dict(cpu=(1.0, 1.0), memory=(1024, 1024), gpu=None, min_containers=0, max_containers=1,
                 buffer_containers=0, scaledown_window=2, retries=0, timeout=30,
                 startup_timeout=30, block_network=True, restrict_modal_access=True,
                 allow_pickle=False, single_use_containers=True),
        )
        with patch.object(pair, "_probe", side_effect=lambda node_id: node_id):
            for call, expected in [(pair.probe_01, "modal-01"), (pair.probe_02, "modal-02")]:
                self.assertEqual(call.local(), expected)
                with self.assertRaises(TypeError):
                    call.local("https://example.invalid")

    def test_pinned_sdk_serializes_caps_not_only_requests(self):
        args = {key: pair.WORKER_LIMITS[key] for key in ("cpu", "memory", "gpu")}
        limits = convert_fn_config_to_resources_config(**args)
        self.assertEqual((limits.milli_cpu, limits.milli_cpu_max), (1000, 1000))
        self.assertEqual((limits.memory_mb, limits.memory_mb_max), (1024, 1024))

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

"""Pinned SDK declaration and fixture-launch contracts. No provider operations."""

import os
import subprocess
import unittest
from unittest.mock import MagicMock, patch

import modal

from modal_prebuilt_probe import make_prebuilt_probe

PIN = {"nodeId": "modal-02", "imageId": "im-Fixture1234", "imageMode": "prebuilt",
       "workspaceId": "ws-fixture", "environment": "main", "appName": "office-browser-02",
       "artifactSha256": "a" * 64}
GATE = {"status": "preflight_only", "nodeId": PIN["nodeId"], "imageId": PIN["imageId"],
        "environment": PIN["environment"], "artifactSha256": PIN["artifactSha256"],
        "poolId": "modal-workspace-ws-fixture", "crossWorkspaceFallback": False, "validUntilS": 200}
RECEIPT = b'{"browser_closed":true,"fresh_context":true,"rendered":true}\n'


class PrebuiltProbe(unittest.TestCase):
    def test_declares_one_app_with_exact_reference_and_no_builder(self):
        with patch.object(modal.Image, "from_id", wraps=modal.Image.from_id) as lookup:
            app, probe = make_prebuilt_probe(pin=PIN, gate=GATE, now_s=100, sdk=modal)
            lookup.assert_called_once_with(PIN["imageId"])
        self.assertEqual((app.name, probe.name), (PIN["appName"], "probe"))
        self.assertIs(probe.app, app)
        with self.assertRaises(TypeError):
            probe.local("https://example.invalid")

    def test_mismatch_and_expiry_never_touch_sdk(self):
        for update in ({"imageId": "repo/browser:latest"}, {"artifactSha256": "b"*64},
                       {"poolId": "modal-workspace-other"}, {"environment": "qa"},
                       {"crossWorkspaceFallback": True}, {"validUntilS": 100}, {"nodeId": "modal-01"}):
            with self.subTest(update=update):
                sdk = MagicMock()
                with self.assertRaisesRegex(ValueError, "prebuilt_image_unverified"):
                    make_prebuilt_probe(pin=PIN, gate=dict(GATE, **update), now_s=100, sdk=sdk)
                self.assertEqual(sdk.mock_calls, [])

    def test_exact_sdk_probe_runs_baked_entrypoint_with_no_credentials_and_drops_root(self):
        with patch.object(modal.Image, "from_id", return_value=modal.Image.debian_slim()), \
             patch("os.getuid", return_value=0), patch("os.geteuid", return_value=0), \
             patch("subprocess.Popen") as proc, patch.dict(os.environ, {"MODAL_TOKEN_SECRET": "fixture"}):
            _, probe = make_prebuilt_probe(pin=PIN, gate=GATE, now_s=100, sdk=modal)
            child = proc.return_value.__enter__.return_value
            child.communicate.return_value = RECEIPT, None
            child.returncode = 0
            self.assertEqual(probe.local()["node_id"], PIN["nodeId"])
            args, kwargs = proc.call_args
            self.assertEqual(args[0][-2:], ["-s", "/opt/office-fixture/fixture_image_main.py"])
            self.assertEqual((kwargs["user"], kwargs["group"], kwargs["extra_groups"]), (10001, 10001, ()))
            self.assertNotIn("MODAL_TOKEN_SECRET", kwargs["env"])
            self.assertTrue(kwargs["start_new_session"])
            child.communicate.assert_called_once_with(timeout=20)
            child.communicate.return_value = b'{"rendered":true}\n', None
            with self.assertRaisesRegex(RuntimeError, "fixture_receipt_unverified"):
                probe.local()

    def test_timeout_kills_process_group_once(self):
        with patch.object(modal.Image, "from_id", return_value=modal.Image.debian_slim()), \
             patch("os.getuid", return_value=0), patch("os.geteuid", return_value=0), \
             patch("subprocess.Popen") as proc, patch("os.killpg") as kill:
            _, probe = make_prebuilt_probe(pin=PIN, gate=GATE, now_s=100, sdk=modal)
            child = proc.return_value.__enter__.return_value
            child.pid = 12345
            child.communicate.side_effect = [subprocess.TimeoutExpired(["fixture"], 20), (b"", None)]
            with self.assertRaisesRegex(RuntimeError, "fixture_timeout"):
                probe.local()
            kill.assert_called_once()
            self.assertEqual(kill.call_args.args[0], 12345)
            self.assertEqual(proc.call_count, 1)

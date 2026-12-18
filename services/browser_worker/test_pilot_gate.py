"""Exercise the HTTP gate without starting Chromium or contacting a website."""

import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient


KEY = "k" * 32
AUTH = {"Authorization": f"Bearer {KEY}"}
URL = {"url": "https://example.com/"}


class PilotGateTests(unittest.TestCase):
    def open_worker(self, env):
        spec = importlib.util.spec_from_file_location("browser_worker_test", Path(__file__).with_name("main.py"))
        worker = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, env, clear=True):
            spec.loader.exec_module(worker)
        # Stop any unexpected browser launch before it can contact the network.
        guard = patch.object(worker, "async_playwright", side_effect=AssertionError("browser must not start"))
        launch = guard.start()
        self.addCleanup(guard.stop)
        client = TestClient(worker.app)
        self.addCleanup(client.close)
        self.addCleanup(launch.assert_not_called)
        return client

    def test_key_alone_does_not_enable_browser(self):
        client = self.open_worker({"BROWSER_API_KEY": KEY, "BROWSER_ALLOWED_HOSTS": "example.com"})
        self.assertFalse(client.get("/health").json()["ready"])
        self.assertEqual(client.post("/browse", json=URL, headers=AUTH).status_code, 503)

    def test_explicit_pilot_needs_key_and_hosts(self):
        for env in ({"BROWSER_API_KEY": KEY}, {"BROWSER_ALLOWED_HOSTS": "example.com"},
                    {"BROWSER_API_KEY": "short", "BROWSER_ALLOWED_HOSTS": "example.com"},
                    {"BROWSER_API_KEY": KEY, "BROWSER_ALLOWED_HOSTS": " , "}):
            with self.subTest(env=env):
                client = self.open_worker({"BROWSER_PILOT_ENABLED": "1", **env})
                self.assertFalse(client.get("/health").json()["ready"])
                self.assertEqual(client.post("/browse", json=URL, headers=AUTH).status_code, 503)

    def test_configured_pilot_still_requires_authorization(self):
        client = self.open_worker({"BROWSER_PILOT_ENABLED": "1", "BROWSER_API_KEY": KEY,
                                   "BROWSER_ALLOWED_HOSTS": " example.com "})
        self.assertTrue(client.get("/health").json()["ready"])
        self.assertEqual(client.post("/browse", json=URL).status_code, 401)
        self.assertEqual(client.post("/browse", json=URL, headers=[(b"authorization", b"Bearer \xff")]).status_code, 401)

    def test_bad_url_fails_cleanly_before_browser_start(self):
        client = self.open_worker({"BROWSER_PILOT_ENABLED": "1", "BROWSER_API_KEY": KEY,
                                   "BROWSER_ALLOWED_HOSTS": "example.com"})
        response = client.post("/browse", json={"url": "https://example.com:invalid/"}, headers=AUTH)
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()

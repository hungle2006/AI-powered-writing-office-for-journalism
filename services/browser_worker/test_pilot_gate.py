"""Exercise the HTTP gate without starting Chromium or contacting a website."""

import importlib.util
import ipaddress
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


    def test_rejects_ip_literals_and_loopback_hosts(self):
        worker = self.load_module({"BROWSER_PILOT_ENABLED": "1", "BROWSER_API_KEY": KEY,
                                   "BROWSER_ALLOWED_HOSTS": "127.0.0.1"})
        self.assertFalse(worker.pilot_configured)
        for host in ("localhost", "127.0.0.1", "10.0.0.1", "::1", "example.com:443", "*.example.com"):
            with self.subTest(host=host):
                self.assertFalse(worker.valid_host(host))

    def test_dns_pinning_rejects_private_answers(self):
        worker = self.load_module({"BROWSER_ALLOWED_HOSTS": "example.com"})
        with patch.object(worker.socket, "getaddrinfo", return_value=[
            (2, 1, 6, "", ("93.184.216.34", 443)),
            (2, 1, 6, "", ("127.0.0.1", 443)),
        ]):
            self.assertIsNone(worker.public_ipv4("example.com"))
            self.assertIsNone(worker.pinned_hosts())
        with patch.object(worker.socket, "getaddrinfo", return_value=[
            (2, 1, 6, "", ("8.8.8.8", 443)),
            (2, 1, 6, "", ("1.1.1.1", 443)),
        ]):
            self.assertEqual(worker.pinned_hosts(), {"example.com": "1.1.1.1"})
            self.assertEqual(worker.resolver_rules({"example.com": "1.1.1.1"}), "MAP example.com 1.1.1.1,MAP * ~NOTFOUND")

    def load_module(self, env):
        spec = importlib.util.spec_from_file_location("browser_worker_dns_test", Path(__file__).with_name("main.py"))
        module = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, env, clear=True):
            spec.loader.exec_module(module)
        return module


if __name__ == "__main__":
    unittest.main()

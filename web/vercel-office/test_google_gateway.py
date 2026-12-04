"""Recovered Google owner login and pre-dispatch authentication regression tests.

All Google and Worker requests are controlled fixtures; no credentials are used.
"""
from email.message import Message
import hashlib
import hmac
import importlib.util
import io
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

spec = importlib.util.spec_from_file_location(
    "google_owner_gateway", Path(__file__).parent / "api/cloud.py")
cloud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloud)


class Response:
    def __init__(self, payload, content_type="application/json"):
        self.data = json.dumps(payload).encode()
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self, limit):
        return self.data[:limit]


class Handler:
    def __init__(self, cookie="", host="ai-writing-office.vercel.app", path="/api/cloud"):
        self.headers = Message()
        self.headers["Host"] = host
        if cookie:
            self.headers["Cookie"] = cookie
        self.path = path
        self.cookies = []
        self.sent_headers = []
        self.wfile = io.BytesIO()

    def send_response(self, status):
        self.status = status

    def send_header(self, name, value):
        self.sent_headers.append((name, value))

    def end_headers(self):
        pass

    def set_session(self, value):
        cloud.handler.set_session(self, value)

    def clear_session(self):
        cloud.handler.clear_session(self)

    def header(self, name):
        return [value for key, value in self.sent_headers if key.lower() == name.lower()]


class GoogleOwnerLogin(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "GOOGLE_CLIENT_ID": "fixture.apps.googleusercontent.com",
            "GOOGLE_CLIENT_SECRET": "fixture-only-secret",
        }, clear=True)
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def callback_handler(self):
        return Handler(cloud.OAUTH_COOKIE + "=state.verifier.nonce")

    def test_start_pins_scope_redirect_and_pkce_to_production(self):
        handler = Handler()
        with patch.object(cloud.secrets, "token_urlsafe", side_effect=["state", "verifier", "nonce"]):
            cloud.oauth_start(handler)
        location = urlsplit(handler.header("Location")[0])
        query = parse_qs(location.query)
        self.assertEqual(handler.status, 303)
        self.assertEqual((location.scheme, location.netloc, location.path),
                         ("https", "accounts.google.com", "/o/oauth2/v2/auth"))
        self.assertEqual(query["scope"], ["openid email"])
        self.assertEqual(query["redirect_uri"], [cloud.PUBLIC_ORIGIN + "/api/cloud"])
        self.assertEqual(query["state"], ["state"])
        self.assertEqual(query["nonce"], ["nonce"])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["code_challenge"],
                         [cloud.b64url(hashlib.sha256(b"verifier").digest())])
        self.assertEqual(query["login_hint"], [cloud.ALLOWED_EMAIL])
        cookie = handler.header("Set-Cookie")[0]
        self.assertIn("Path=/api/cloud; Max-Age=600; Secure; HttpOnly; SameSite=Lax", cookie)
        self.assertEqual(handler.header("Cache-Control"), ["no-store"])
        self.assertEqual(handler.header("Referrer-Policy"), ["no-referrer"])

    def test_invalid_state_is_rejected_before_google_exchange(self):
        invalid = [
            ("", {"state": ["state"], "code": ["code"]}),
            ("state.verifier.nonce", {"state": ["other"], "code": ["code"]}),
            ("state..nonce", {"state": ["state"], "code": ["code"]}),
            ("state.verifier.", {"state": ["state"], "code": ["code"]}),
            ("state.verifier.nonce", {"state": ["state"]}),
            ("state.verifier.nonce", {"state": ["state"], "code": ["x" * 4097]}),
            ("state.verifier.nonce", {"state": ["state"], "code": ["code"], "error": ["denied"]}),
        ]
        for cookie, params in invalid:
            with self.subTest(cookie=cookie, params=list(params)):
                handler = Handler(cloud.OAUTH_COOKIE + "=" + cookie)
                with patch.object(cloud.opener, "open") as transport, patch.object(cloud, "bridge") as bridge:
                    with self.assertRaises(cloud.Problem) as error:
                        cloud.oauth_callback(handler, params)
                    self.assertEqual(error.exception.status, 403)
                    transport.assert_not_called()
                    bridge.assert_not_called()

    def test_callback_verifies_audience_nonce_and_creates_hashed_session(self):
        handler = self.callback_handler()
        claims = {"email": cloud.ALLOWED_EMAIL, "email_verified": True,
                  "nonce": "nonce", "sub": "google-fixture-subject"}
        with patch.object(cloud.opener, "open", return_value=Response({"id_token": "fixture-id-token"})) as transport, \
                patch("google.oauth2.id_token.verify_oauth2_token", return_value=claims) as verify, \
                patch("google.auth.transport.requests.Request", return_value="fixture-google-request"), \
                patch.object(cloud.secrets, "token_urlsafe", return_value="s" * 43), \
                patch.object(cloud, "bridge", return_value={}) as bridge:
            cloud.oauth_callback(handler, {"state": ["state"], "code": ["authorization-code"]})
        request = transport.call_args.args[0]
        self.assertEqual(request.full_url, "https://oauth2.googleapis.com/token")
        form = parse_qs(request.data.decode())
        self.assertEqual(form["redirect_uri"], [cloud.REDIRECT_URI])
        self.assertEqual(form["code_verifier"], ["verifier"])
        self.assertEqual(form["grant_type"], ["authorization_code"])
        verify.assert_called_once_with("fixture-id-token", "fixture-google-request",
                                      "fixture.apps.googleusercontent.com")
        bridge.assert_called_once_with("google_login", email=cloud.ALLOWED_EMAIL,
                                       sub="google-fixture-subject",
                                       token_hash=hashlib.sha256(("s" * 43).encode()).hexdigest())
        self.assertEqual(handler.status, 303)
        self.assertEqual(handler.header("Location"), ["/cloud.html"])
        cookies = handler.header("Set-Cookie")
        self.assertTrue(any(cloud.OAUTH_COOKIE + "=;" in value and "Max-Age=0" in value for value in cookies))
        self.assertTrue(any(cloud.COOKIE + "=" in value and
                            "Path=/api/cloud; Max-Age=604800; Secure; HttpOnly; SameSite=Strict" in value
                            for value in cookies))
        self.assertNotIn("fixture-id-token", " ".join(cookies))

    def test_unapproved_email_unverified_nonce_or_subject_cannot_issue_session(self):
        base = {"email": cloud.ALLOWED_EMAIL, "email_verified": True,
                "nonce": "nonce", "sub": "google-subject"}
        for change in ({"email": "other@example.test"}, {"email_verified": False},
                       {"email_verified": "true"}, {"nonce": "wrong"}, {"sub": 123}):
            with self.subTest(change=change), \
                    patch.object(cloud.opener, "open", return_value=Response({"id_token": "fixture"})), \
                    patch("google.oauth2.id_token.verify_oauth2_token", return_value={**base, **change}), \
                    patch("google.auth.transport.requests.Request"), \
                    patch.object(cloud, "bridge") as bridge:
                handler = self.callback_handler()
                with self.assertRaises(cloud.Problem) as error:
                    cloud.oauth_callback(handler, {"state": ["state"], "code": ["code"]})
                self.assertEqual(error.exception.status, 403)
                self.assertEqual(handler.cookies, [])
                bridge.assert_not_called()

    def test_duplicate_callback_parameters_rejected(self):
        for params in ({"state":["state","other"],"code":["code"]},{"state":["state"],"code":["code","other"]}):
            with patch.object(cloud.opener,"open") as transport, self.assertRaises(cloud.Problem):
                cloud.oauth_callback(self.callback_handler(),params)
            transport.assert_not_called()

    def test_strict_json_rejects_ambiguous_or_invalid_inputs(self):
        for body in (b'{"action":"status","action":"logout"}',b'{"action":"status","v":NaN}',b'{"action":[]}',b'{"action":"status","v":{"x":1,"x":2}}',b'{"action":"status","v":"\\ud800"}',b'{"action":"status","v":"\xff"}',b'[]'):
            with self.subTest(body=body),self.assertRaises((ValueError,UnicodeError)):
                cloud.strict_json(body)
        self.assertEqual(cloud.strict_json(b'{"action":"status"}'),{"action":"status"})

    def test_google_signature_verification_failure_does_not_create_session(self):
        with patch.object(cloud.opener, "open", return_value=Response({"id_token": "fixture"})), \
                patch("google.oauth2.id_token.verify_oauth2_token", side_effect=ValueError("invalid signature")), \
                patch("google.auth.transport.requests.Request"), patch.object(cloud, "bridge") as bridge:
            handler = self.callback_handler()
            with self.assertRaises(ValueError):
                cloud.oauth_callback(handler, {"state": ["state"], "code": ["code"]})
            self.assertEqual(handler.cookies, [])
            bridge.assert_not_called()

    def test_nonproduction_oauth_host_is_rejected_before_redirect_or_exchange(self):
        for path in ("/api/cloud?google=start", "/api/cloud?state=state&code=code"):
            with self.subTest(path=path), patch.object(cloud, "oauth_start") as start, \
                    patch.object(cloud, "oauth_callback") as callback:
                handler = Handler(host="preview.example.test", path=path)
                cloud.handler.do_GET(handler)
                self.assertEqual(handler.status, 400)
                start.assert_not_called()
                callback.assert_not_called()
                self.assertEqual(handler.header("Location"), [])

    def test_failed_callback_clears_oauth_cookie_and_only_redirects_locally(self):
        handler = Handler(path="/api/cloud?state=wrong&code=code&next=https://attacker.example")
        with patch.object(cloud.opener, "open") as transport:
            cloud.handler.do_GET(handler)
        self.assertEqual(handler.status, 303)
        self.assertEqual(handler.header("Location"), ["/cloud.html?auth_error=denied"])
        self.assertIn("Max-Age=0", handler.header("Set-Cookie")[0])
        transport.assert_not_called()

    def test_cross_origin_post_is_rejected_before_dispatch(self):
        for origin in ("", "https://attacker.example", "http://ai-writing-office.vercel.app"):
            with self.subTest(origin=origin), patch.object(cloud, "dispatch") as dispatch:
                handler = Handler()
                handler.headers["Origin"] = origin
                handler.headers["Content-Type"] = "application/json"
                handler.headers["Content-Length"] = "19"
                handler.rfile = io.BytesIO(b'{"action":"logout"}')
                cloud.handler.do_POST(handler)
                self.assertEqual(handler.status, 403)
                dispatch.assert_not_called()


class ServiceFallback(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "OFFICE_WORKER_URL": "https://office-preview.example.workers.dev",
            "OFFICE_HMAC_KEY_V1": "ab" * 32,
        }, clear=True)
        self.env.start()
        self.identity = cloud.identity.set("fixture-oidc")

    def tearDown(self):
        cloud.identity.reset(self.identity)
        self.env.stop()

    def rejected(self, stage, code=403):
        headers = Message()
        headers["Content-Type"] = "application/json"
        body = json.dumps({"error": "Forbidden", "verification": stage}).encode()
        return HTTPError("https://office-preview.example.workers.dev/internal", code,
                         "Forbidden", headers, io.BytesIO(body))

    def test_only_known_predispatch_verifier_failures_allow_one_hmac_fallback(self):
        for stage in ("jwks_fetch_error", "jwks_http"):
            with self.subTest(stage=stage), patch.object(cloud.opener, "open", side_effect=[
                    self.rejected(stage), Response({"ok": True})]) as transport:
                self.assertEqual(cloud.bridge("save", revision=4), {"ok": True})
                self.assertEqual(transport.call_count, 2)
                first, second = (call.args[0] for call in transport.call_args_list)
                self.assertEqual(first.data, second.data)
                self.assertEqual(first.get_header("Authorization"), "Bearer fixture-oidc")
                self.assertEqual(second.get_header("X-office-auth"), "hmac-v1")
                self.assertIsNone(second.get_header("Authorization"))

    def test_scope_signature_and_nonverifier_rejections_never_fallback(self):
        for stage in ("subject", "environment", "project", "owner", "issuer", "audience",
                      "signature", "expired", "key", "jwks_parse_error", "unknown"):
            with self.subTest(stage=stage), \
                    patch.object(cloud.opener, "open", side_effect=self.rejected(stage)) as transport:
                with self.assertRaises(cloud.Problem) as error:
                    cloud.bridge("save", revision=4)
                self.assertEqual(error.exception.status, 502)
                self.assertEqual(transport.call_count, 1)

    def test_transport_timeouts_and_ambiguous_server_errors_never_replay(self):
        errors = (URLError("timeout"), TimeoutError(),
                  self.rejected("jwks_fetch_error", 500), self.rejected("jwks_http", 503))
        for failure in errors:
            with self.subTest(failure=type(failure).__name__), \
                    patch.object(cloud.opener, "open", side_effect=failure) as transport:
                with self.assertRaises(cloud.Problem):
                    cloud.bridge("save", revision=4)
                self.assertEqual(transport.call_count, 1)

    def test_missing_hmac_key_stops_after_initial_verifier_rejection(self):
        os.environ.pop("OFFICE_HMAC_KEY_V1")
        with patch.object(cloud.opener, "open", side_effect=self.rejected("jwks_fetch_error")) as transport:
            with self.assertRaises(cloud.Problem) as error:
                cloud.bridge("save", revision=4)
            self.assertEqual(error.exception.status, 503)
            self.assertEqual(transport.call_count, 1)

    def test_fallback_rejection_cannot_trigger_further_attempts(self):
        with patch.object(cloud.opener, "open", side_effect=[
                self.rejected("jwks_fetch_error"), self.rejected("jwks_fetch_error")]) as transport:
            with self.assertRaises(cloud.Problem):
                cloud.bridge("save", revision=4)
            self.assertEqual(transport.call_count, 2)

    def test_hmac_signature_is_bound_to_body_method_path_scope_time_and_nonce(self):
        body = b'{"action":"save","revision":4}'
        with patch.object(cloud.time, "time", return_value=1796310000), \
                patch.object(cloud.secrets, "token_hex", return_value="cd" * 16):
            headers = cloud.signed_headers(body)
        message = "\n".join(("ai-writing-office:production:v1", "POST", "/internal",
                              "1796310000", "cd" * 16, hashlib.sha256(body).hexdigest()))
        expected = hmac.new(bytes.fromhex("ab" * 32), message.encode(), hashlib.sha256).hexdigest()
        self.assertEqual(headers, {"X-Office-Auth": "hmac-v1", "X-Office-Timestamp": "1796310000",
                                   "X-Office-Nonce": "cd" * 16, "X-Office-Signature": expected})
        for invalid in ("", "ab" * 31, "AB" * 32, "not-a-key"):
            with self.subTest(key_length=len(invalid)), patch.dict(os.environ, {"OFFICE_HMAC_KEY_V1": invalid}):
                self.assertIsNone(cloud.signed_headers(body))


if __name__ == "__main__":
    unittest.main()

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
from unittest.mock import patch, Mock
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

    def background_wake(self):
        return cloud.handler.background_wake(self)

    def set_session(self, value):
        cloud.handler.set_session(self, value)

    def clear_session(self):
        cloud.handler.clear_session(self)

    def header(self, name):
        return [value for key, value in self.sent_headers if key.lower() == name.lower()]


class GitHubLoginRoute(unittest.TestCase):
    def test_endpoint_sets_same_cloud_cookie_only_for_verified_identity(self):
        spec=importlib.util.spec_from_file_location("github_login_handler",Path(__file__).parent/"api/github-login.py")
        endpoint=importlib.util.module_from_spec(spec);spec.loader.exec_module(endpoint)
        h=Handler(path="/api/github-login?state=fixture&code=fixture")
        h.flow_redirect=lambda path:endpoint.handler.flow_redirect(h,path)
        settings=("fixtureClientID","fixtureSecret","123")
        with patch.object(endpoint,"config",return_value=settings),patch.object(endpoint,"finish",return_value="123"),patch.object(endpoint.cloud,"bridge",return_value={"user":{"id":"existing-cloud-owner"}}) as worker:
            endpoint.handler.do_GET(h)
        self.assertEqual(h.status,303)
        self.assertEqual(h.header("Location"),["/cloud.html"])
        self.assertTrue(any(item.startswith(cloud.COOKIE+"=") and "SameSite=Strict" in item for item in h.header("Set-Cookie")))
        self.assertTrue(any(item.startswith("__Host-office_github_oauth_v1=;") for item in h.header("Set-Cookie")))
        self.assertEqual(worker.call_args.args,("github_login",))
        self.assertEqual(worker.call_args.kwargs["github_id"],"123")
        failed=Handler(path=h.path)
        failed.flow_redirect=lambda path:endpoint.handler.flow_redirect(failed,path)
        with patch.object(endpoint,"config",return_value=settings),patch.object(endpoint,"finish",side_effect=ValueError),patch.object(endpoint.cloud,"bridge") as worker:
            endpoint.handler.do_GET(failed)
        worker.assert_not_called()
        self.assertEqual(failed.header("Location"),["/cloud.html?github_auth=denied"])
        self.assertFalse(any(item.startswith(cloud.COOKIE+"=") for item in failed.header("Set-Cookie")))


class GitHubRepositoryGate(unittest.TestCase):
    def test_private_github_config_only_on_canonical_production_for_pinned_owner(self):
        owner="77777777-7777-4777-8777-777777777777"
        with patch.dict(os.environ,{"VERCEL_ENV":"production","OFFICE_GITHUB_REPO_CLOUD_OWNER_ID":owner},clear=True):
            self.assertIs(cloud.github_repository_environment(Handler(),owner),os.environ)
            self.assertEqual(cloud.github_repository_environment(Handler(),"other-owner"),{})
            self.assertEqual(cloud.github_repository_environment(Handler(host="preview.example"),owner),{})
        with patch.dict(os.environ,{"VERCEL_ENV":"preview","OFFICE_GITHUB_REPO_CLOUD_OWNER_ID":owner},clear=True):
            self.assertEqual(cloud.github_repository_environment(Handler(),owner),{})

    def test_repository_browser_requires_verified_cloud_owner(self):
        data = {"action":"github_repository_read","repository":"hungle2006/example"}
        cookie = cloud.COOKIE + "=" + "a"*43
        with patch("github_repository.inspect") as upstream, patch.object(cloud, "bridge", return_value={"user":None}):
            with self.assertRaises(cloud.Problem) as unsigned:
                cloud.dispatch(Handler(),data)
            self.assertEqual(unsigned.exception.status,401)
            with self.assertRaises(cloud.Problem) as expired:
                cloud.dispatch(Handler(cookie),data)
            self.assertEqual(expired.exception.status,401)
            upstream.assert_not_called()
        owner={"user":{"id":"77777777-7777-4777-8777-777777777777"}}
        with patch("github_repository.inspect",return_value={"kind":"directory","items":[]}) as upstream, patch.object(cloud,"bridge",return_value=owner):
            self.assertEqual(cloud.dispatch(Handler(cookie),data)["kind"],"directory")
            upstream.assert_called_once()


class GoogleOwnerLogin(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "GOOGLE_CLIENT_ID": "fixture.apps.googleusercontent.com",
            "GOOGLE_CLIENT_SECRET": "fixture-only-secret",
        }, clear=True)
        self.env.start()
        self.owner_email = patch.object(cloud, "ALLOWED_EMAIL", "owner@example.invalid")
        self.owner_email.start()

    def tearDown(self):
        self.owner_email.stop()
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

    def test_anonymous_status_offers_google_start_on_exact_production_deployment_only(self):
        host = "ai-writing-office-d1o8si33v-hope-1091.vercel.app"
        for environment, request_host, secret, expected in (
            ("production", host, "fixture-only-secret", True),
            ("production", host, "", False),
            ("production", "ai-writing-office-aaaaaaaaa-hope-1091.vercel.app", "fixture-only-secret", False),
            ("production", "other.test", "fixture-only-secret", False),
            ("preview", host, "fixture-only-secret", False),
            ("production", cloud.PUBLIC_HOST, "fixture-only-secret", True),
        ):
            with self.subTest(environment=environment, host=request_host, expected=expected), patch.dict(
                    os.environ, {"VERCEL_ENV":environment,"VERCEL_URL":host,"GOOGLE_CLIENT_SECRET":secret}), patch.object(cloud, "bridge") as bridge:
                h = Handler(host=request_host)
                h.headers["X-Forwarded-Host"] = host
                result = cloud.dispatch(h, {"action":"status"})
                self.assertEqual(result, {"configured":expected,"user":None,"auth":"google"})
                if request_host == host:
                    self.assertIsNone(cloud.oauth_target(h))
                    self.assertFalse(cloud.google_ready(h))
                bridge.assert_not_called()

    def test_signed_in_status_reports_both_choices_without_replacing_session(self):
        owner = {"id":"fixture-owner","email":"owner@example.invalid"}
        env = {"VERCEL_ENV":"production","OFFICE_GITHUB_LOGIN_ENABLED":"1",
               "OFFICE_GITHUB_OAUTH_CLIENT_ID":"fixtureClientID","OFFICE_GITHUB_OAUTH_CLIENT_SECRET":"fixture_secret_not_real_123456",
               "OFFICE_GITHUB_LOGIN_USER_ID":"123456"}
        for ready in (True, False):
            h = Handler(cloud.COOKIE + "=" + "a"*43)
            with patch.dict(os.environ,env), patch.object(cloud,"bridge",side_effect=[
                    {"configured":True},{"user":owner},{"ready":ready}]) as bridge:
                result = cloud.dispatch(h,{"action":"status"})
            self.assertEqual(result["user"],owner)
            self.assertTrue(result["googleLoginEnabled"])
            self.assertIs(result.get("githubLoginEnabled",False),ready)
            self.assertEqual([c.args[0] for c in bridge.call_args_list],["health","status","github_login_ready"])
            self.assertEqual(h.cookies,[])

    def test_production_deployment_start_redirects_to_canonical_without_credentials(self):
        host = "ai-writing-office-d1o8si33v-hope-1091.vercel.app"
        with patch.dict(os.environ, {"VERCEL_ENV":"production","VERCEL_URL":host}), \
                patch.object(cloud,"oauth_start") as start, patch.object(cloud,"oauth_callback") as callback:
            h = Handler(host=host,path="/api/cloud?google=start",cookie="fixture=private")
            cloud.handler.do_GET(h)
            self.assertEqual(h.status,303)
            self.assertEqual(h.header("Location"),[cloud.REDIRECT_URI+"?google=start"])
            self.assertEqual(h.header("Set-Cookie"),[])
            self.assertEqual(h.header("Referrer-Policy"),["no-referrer"])
            start.assert_not_called()
            callback.assert_not_called()

    def test_deployment_never_forwards_callback_or_untrusted_start(self):
        host = "ai-writing-office-d1o8si33v-hope-1091.vercel.app"
        for environment, request_host, path in (
            ("production",host,"/api/cloud?code=private&state=private"),
            ("production",host,"/api/cloud?google=start&code=private"),
            ("production",host,"/api/cloud?google=start&next=https://other.test"),
            ("production","ai-writing-office-aaaaaaaaa-hope-1091.vercel.app","/api/cloud?google=start"),
            ("production","other.test","/api/cloud?google=start"),
            ("preview",host,"/api/cloud?google=start")):
            with self.subTest(environment=environment,host=request_host,path=path), patch.dict(os.environ, {"VERCEL_ENV":environment,"VERCEL_URL":host}), \
                    patch.object(cloud,"oauth_start") as start, patch.object(cloud,"oauth_callback") as callback:
                h=Handler(host=request_host,path=path)
                h.headers["X-Forwarded-Host"]=host
                cloud.handler.do_GET(h)
                self.assertEqual(h.status,400)
                self.assertEqual(h.header("Location"),[])
                self.assertEqual(h.header("Set-Cookie"),[])
                start.assert_not_called()
                callback.assert_not_called()

    preview_host = "ai-writing-office-git-work-workflow-readiness-cf06be-hope-1091.vercel.app"

    def preview_env(self):
        return patch.dict(os.environ, {"VERCEL_ENV": "preview",
            "OFFICE_GOOGLE_PREVIEW_HOST": self.preview_host,
            "OFFICE_GOOGLE_PREVIEW_EMAILS": "first@example.test,second@example.test"})

    def test_preview_pins_redirect_and_ignores_forwarded_host(self):
        with self.preview_env():
            handler = Handler(host=self.preview_host, path="/api/cloud?google=start")
            handler.headers["X-Forwarded-Host"] = "other.example.test"
            cloud.handler.do_GET(handler)
            query = parse_qs(urlsplit(handler.header("Location")[0]).query)
            self.assertEqual(query["redirect_uri"], ["https://" + self.preview_host + "/api/cloud"])
            self.assertNotIn("login_hint", query)
            self.assertTrue(cloud.dispatch(handler, {"action": "status"})["configured"])

    def test_preview_callbacks_use_the_same_redirect_and_only_allow_test_accounts(self):
        for email, accepted in (("second@example.test", True), (cloud.ALLOWED_EMAIL, False)):
            with self.subTest(email=email), self.preview_env(), \
                    patch.object(cloud.opener, "open", return_value=Response({"id_token": "fixture"})) as transport, \
                    patch("google.oauth2.id_token.verify_oauth2_token", return_value={
                        "email": email, "email_verified": True, "nonce": "nonce", "sub": "preview-subject"}), \
                    patch("google.auth.transport.requests.Request"), patch.object(cloud, "bridge") as bridge:
                handler = Handler(cloud.OAUTH_COOKIE + "=state.verifier.nonce",
                                  host=self.preview_host, path="/api/cloud?state=state&code=code")
                cloud.handler.do_GET(handler)
                self.assertEqual(parse_qs(transport.call_args.args[0].data.decode())["redirect_uri"],
                                 ["https://" + self.preview_host + "/api/cloud"])
                if accepted:
                    self.assertEqual(handler.header("Location"), ["/cloud.html"])
                    self.assertEqual(bridge.call_args.kwargs["email"], email)
                else:
                    self.assertEqual(handler.header("Location"), ["/cloud.html?auth_error=denied"])
                    bridge.assert_not_called()

    def test_preview_env_and_exact_alias_fail_closed(self):
        scenarios = [
            ("preview", cloud.PUBLIC_HOST, self.preview_host, "a@example.test"),
            ("production", self.preview_host, self.preview_host, "a@example.test"),
            ("preview", self.preview_host + ".other.test", self.preview_host, "a@example.test"),
            ("preview", "unrelated.vercel.app", "unrelated.vercel.app", "a@example.test"),
            ("preview", self.preview_host, self.preview_host, ""),
            ("preview", self.preview_host, self.preview_host, "a@example.test,a@example.test"),
        ]
        for env, host, configured, emails in scenarios:
            with self.subTest(env=env, host=host, emails=emails), patch.dict(os.environ, {
                    "VERCEL_ENV": env, "OFFICE_GOOGLE_PREVIEW_HOST": configured,
                    "OFFICE_GOOGLE_PREVIEW_EMAILS": emails}), patch.object(cloud.opener, "open") as transport:
                handler = Handler(host=host, path="/api/cloud?google=start")
                handler.headers["X-Forwarded-Host"] = self.preview_host
                cloud.handler.do_GET(handler)
                self.assertEqual(handler.status, 400)
                self.assertEqual(handler.header("Location"), [])
                self.assertFalse(cloud.dispatch(handler, {"action": "status"})["configured"])
                transport.assert_not_called()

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


    def test_background_gateway_preserves_cross_origin_and_cookie_boundary(self):
        import hashlib
        import hmac
        from harness_wake import PROTOCOL
        payload = json.dumps({"action": PROTOCOL, "owner_id": "fixture", "candidates": []}).encode()
        stamp = "1796860000"
        key = "a" * 64
        message = (PROTOCOL + "\n" + stamp + "\n" + hashlib.sha256(payload).hexdigest()).encode()
        sig = hmac.new(bytes.fromhex(key), message, hashlib.sha256).hexdigest()
        with patch.dict(os.environ, {"OFFICE_HARNESS_BACKGROUND_ENABLED": "1",
                                     "OFFICE_HARNESS_WAKE_KEY": key, "VERCEL_ENV": "production"}), \
             patch.object(cloud.time, "time", return_value=int(stamp)), \
             patch("harness_wake.run", return_value={"results": []}) as scoped:
            for host, cookie, origin, signature, expected in (
                ("preview.example.test", "", "", sig, 403),
                ("ai-writing-office.vercel.app", "session=fixture", "", sig, 403),
                ("ai-writing-office.vercel.app", "", "https://ai-writing-office.vercel.app", sig, 403),
                ("ai-writing-office.vercel.app", "", "", "0" * 64, 403),
                ("ai-writing-office.vercel.app", "", "", sig, 200),
            ):
                handler = Handler(cookie=cookie, host=host)
                if origin:
                    handler.headers["Origin"] = origin
                handler.headers["X-Office-Wake-Time"] = stamp
                handler.headers["X-Office-Wake-Signature"] = signature
                handler.headers["Content-Type"] = "application/json"
                handler.headers["Content-Length"] = str(len(payload))
                handler.rfile = io.BytesIO(payload)
                cloud.handler.do_POST(handler)
                self.assertEqual(handler.status, expected)
                self.assertEqual(handler.header("Set-Cookie"), [])
            scoped.assert_called_once()
            from account_ai import Problem as AccountProblem
            scoped_bridge = scoped.call_args.args[1]
            with patch.object(cloud,"bridge",side_effect=cloud.Problem(503,"Fixture")) as upstream:
                with self.assertRaises(AccountProblem) as error:
                    scoped_bridge("harness_background_scope",operation="get")
                self.assertEqual(error.exception.status,503)
                upstream.assert_called_once_with("harness_background_scope",operation="get")


class ServiceFallback(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "OFFICE_WORKER_URL": "https://office-preview.example.workers.dev",
            "OFFICE_HMAC_KEY_V1": "ab" * 32,
            "OFFICE_WORKER_KEEPALIVE_ENABLED": "0",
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

    def test_opt_in_pool_shares_auth_policy_and_never_replays_ambiguous_post(self):
        from worker_transport import WorkerResponse, WorkerUnavailable

        def rejected(stage):
            return WorkerResponse(403, "application/json",
                                  json.dumps({"error":"denied", "verification":stage}).encode())

        with patch.dict(os.environ, {"OFFICE_WORKER_KEEPALIVE_ENABLED":"1"}):
            with patch.object(cloud.WORKER_POOL, "post", side_effect=[
                    rejected("jwks_fetch_error"), WorkerResponse(200,"application/json",b'{"ok":true}')]) as pooled:
                self.assertEqual(cloud.bridge("save", revision=4), {"ok":True})
                first, second = (call.args for call in pooled.call_args_list)
                self.assertEqual(first[0:2], second[0:2])
                self.assertEqual(first[2]["Authorization"], "Bearer fixture-oidc")
                self.assertNotIn("Authorization", second[2])
                self.assertEqual(second[2]["X-Office-Auth"], "hmac-v1")
            for failure, expected in ((WorkerUnavailable(),503),(rejected("subject"),502)):
                with patch.object(cloud.WORKER_POOL,"post",side_effect=failure
                                  if isinstance(failure,Exception) else None, return_value=failure) as pooled:
                    with self.assertRaises(cloud.Problem) as caught:
                        cloud.bridge("save", revision=4)
                    self.assertEqual(caught.exception.status,expected)
                    self.assertEqual(pooled.call_count,1)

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

    def test_preview_hmac_uses_separate_signature_context(self):
        body = b'{"action":"health"}'
        with patch.dict(os.environ, {"VERCEL_ENV":"preview"}), \
                patch.object(cloud.time, "time", return_value=1796310000), \
                patch.object(cloud.secrets, "token_hex", return_value="cd" * 16):
            headers = cloud.signed_headers(body)
        msg = "\n".join(("ai-writing-office:preview:v1", "POST", "/internal",
                         "1796310000", "cd" * 16, hashlib.sha256(body).hexdigest()))
        self.assertEqual(headers["X-Office-Signature"],
                         hmac.new(bytes.fromhex("ab" * 32), msg.encode(), hashlib.sha256).hexdigest())
        with patch.dict(os.environ, {"VERCEL_ENV":"development"}):
            self.assertIsNone(cloud.signed_headers(body))


if __name__ == "__main__":
    unittest.main()


class RequestLogging(unittest.TestCase):
    def test_oauth_and_other_query_values_never_enter_access_log(self):
        target=Mock(command='GET',request_version='HTTP/1.1')
        target.path='/api/cloud?code=NEVER_LOG&state=PRIVATE_STATE'
        cloud.handler.log_request(target,303)
        self.assertEqual(target.log_message.call_args.args, ('"%s %s %s" %s %s','GET','/api/cloud','HTTP/1.1','303','-'))

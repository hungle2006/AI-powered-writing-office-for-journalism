"""Optional identity-only GitHub OAuth. This token is not a repository credential."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.error import URLError

HOST = "ai-writing-office.vercel.app"
CALLBACK = "https://" + HOST + "/api/github-login"
INTENT = "__Host-office_github_oauth_v1"
TTL = 600
TOKEN = re.compile(r"[A-Za-z0-9_-]{20,512}")
PROVIDER_ERRORS = {
    "incorrect_client_credentials": "github_client_rejected",
    "redirect_uri_mismatch": "github_redirect_rejected",
    "bad_verification_code": "github_code_rejected",
    "unverified_user_email": "github_account_unverified",
}
FAILURE_CODES = frozenset((
    "github_callback_invalid", "github_callback_missing", "github_callback_duplicate",
    "github_provider_denied", "github_state_invalid",
    "github_response_failed", "github_grant_invalid", "github_identity_denied",
    "github_bridge_unavailable", "github_owner_session_rejected", "github_query_invalid",
    "github_exchange_failed", "github_profile_failed", *PROVIDER_ERRORS.values(),
))

class IdentityProblem(Exception):
    pass

class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener = build_opener(RejectRedirect())

def config(env, host):
    if env.get("VERCEL_ENV") != "production" or host != HOST or env.get("OFFICE_GITHUB_LOGIN_ENABLED") != "1":
        return None
    client, secret, github_id = (env.get(key, "") for key in
                                 ("OFFICE_GITHUB_OAUTH_CLIENT_ID", "OFFICE_GITHUB_OAUTH_CLIENT_SECRET", "OFFICE_GITHUB_LOGIN_USER_ID"))
    if not re.fullmatch(r"[A-Za-z0-9]{12,100}", client) or not TOKEN.fullmatch(secret) or not re.fullmatch(r"[1-9][0-9]{0,17}", github_id):
        return None
    return client, secret, github_id

def begin(client, now=None):
    stamp = str(int(time.time() if now is None else now))
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    url = "https://github.com/login/oauth/authorize?" + urlencode({
        "client_id": client, "redirect_uri": CALLBACK, "scope": "", "state": state,
        "code_challenge_method": "S256", "code_challenge": challenge, "allow_signup": "false",
    })
    return url, stamp + "." + state + "." + verifier

def _json(url, *, form=None, credential=None):
    headers = {"Accept":"application/json", "User-Agent":"AI-Writing-Office"}
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if credential:
        headers["Authorization"] = "Bearer " + credential
    try:
        request = Request(url, data=urlencode(form).encode() if form is not None else None, headers=headers)
        with opener.open(request, timeout=8) as response:
            raw = response.read(64_001)
        if len(raw) > 64_000:
            raise ValueError()
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError()
        return result
    except (URLError, TimeoutError, ValueError) as exc:
        raise IdentityProblem("github_response_failed") from None

def failure_code(exc):
    # Never log provider descriptions, callback queries, cookies or tokens.
    code = exc.args[0] if isinstance(exc, IdentityProblem) and len(exc.args) == 1 else None
    return code if isinstance(code, str) and code in FAILURE_CODES else "github_login_failed"

def oauth_stage_error(exc, fallback):
    # Keep known transport failures distinct without propagating provider data.
    if isinstance(exc, IdentityProblem) and failure_code(exc) != "github_login_failed":
        return IdentityProblem(failure_code(exc))
    return IdentityProblem(fallback)

def finish(settings, params, intent, *, now=None, request=_json):
    client, secret, expected_id = settings
    if "error" in params:
        raise IdentityProblem("github_provider_denied")
    # Only code and state are security inputs. Routing/provider metadata must
    # never influence the exchange, but may accompany the actual callback.
    core = tuple(params.get(key, []) for key in ("code", "state"))
    if any(len(values) > 1 for values in core):
        raise IdentityProblem("github_callback_duplicate")
    if any(not values or not values[0] for values in core):
        raise IdentityProblem("github_callback_missing")
    parts = intent.split(".")
    if len(parts) != 3:
        raise IdentityProblem("github_state_invalid")
    stamp, state, verifier = parts
    current = int(time.time() if now is None else now)
    if (not re.fullmatch(r"[0-9]{10}",stamp) or not 0 <= current - int(stamp) <= TTL or
        not re.fullmatch(r"[A-Za-z0-9_-]{43}",state) or not re.fullmatch(r"[A-Za-z0-9_-]{64}",verifier)
        or not re.fullmatch(r"[A-Za-z0-9_-]{43}",params["state"][0]) or
        not hmac.compare_digest(state,params["state"][0]) or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}",params["code"][0])):
        raise IdentityProblem("github_state_invalid")
    try:
        exchanged = request("https://github.com/login/oauth/access_token", form={
            "client_id":client,"client_secret":secret,"redirect_uri":CALLBACK,"code":params["code"][0],"code_verifier":verifier,
        })
    except Exception as exc:
        raise oauth_stage_error(exc, "github_exchange_failed") from None
    if "error" in exchanged:
        provider_error = exchanged["error"]
        raise IdentityProblem(PROVIDER_ERRORS.get(provider_error, "github_grant_invalid")
                              if isinstance(provider_error, str) else "github_grant_invalid")
    access = exchanged.get("access_token")
    if not isinstance(access,str) or not TOKEN.fullmatch(access) or exchanged.get("scope") != "" or str(exchanged.get("token_type","")).lower() != "bearer":
        raise IdentityProblem("github_grant_invalid")
    try:
        profile = request("https://api.github.com/user",credential=access)
    except Exception as exc:
        raise oauth_stage_error(exc, "github_profile_failed") from None
    user_id = profile.get("id")
    if type(user_id) is not int or str(user_id)!=expected_id:
        raise IdentityProblem("github_identity_denied")
    return expected_id

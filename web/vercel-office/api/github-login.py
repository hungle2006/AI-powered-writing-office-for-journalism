"""Canonical owner-only GitHub OAuth endpoint; existing Google credentials are untouched."""
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import os
import secrets
import sys
from urllib.parse import parse_qs,urlsplit

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from api import cloud
from github_identity import INTENT,TTL,IdentityProblem,begin,config,failure_code,finish

# Exact static labels only. Never log callback URLs, headers, exception text,
# provider payloads, cookie values, scopes, account IDs, or Python stacks.
def exception_kind(exc):
    kinds = (NameError, AttributeError, TypeError, ValueError, OSError, RuntimeError)
    return next((kind.__name__ for kind in kinds if isinstance(exc, kind)), "other")

class handler(BaseHTTPRequestHandler):
    log_request=cloud.handler.log_request
    set_session=cloud.handler.set_session

    def flow_redirect(self, target):
        cloud.oauth_redirect(self,target)

    def do_GET(self):
        self.cookies=[]
        settings=config(os.environ,self.headers.get("Host",""))
        if not settings:
            self.send_response(404); self.send_header("Cache-Control","no-store"); self.end_headers()
            return
        cloud.identity.set(self.headers.get("x-vercel-oidc-token","") or os.getenv("VERCEL_OIDC_TOKEN",""))
        stage="query"
        try:
            raw_query=urlsplit(self.path).query
            if len(raw_query)>4096:
                raise IdentityProblem("github_callback_invalid")
            try:
                params=parse_qs(raw_query,keep_blank_values=True,max_num_fields=16)
            except ValueError:
                raise IdentityProblem("github_query_invalid") from None
            if params == {"start":["1"]}:
                stage="readiness"
                if cloud.bridge("github_login_ready").get("ready") is not True:
                    return self.flow_redirect("/cloud.html?github_auth=unavailable")
                url,intent=begin(settings[0])
                self.cookies.append(f"{INTENT}={intent}; Path=/; Max-Age={TTL}; Secure; HttpOnly; SameSite=Lax")
                return self.flow_redirect(url)
            self.cookies.append(f"{INTENT}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax")
            stage="intent"
            intent=cloud.cookie_value(self,INTENT)
            stage="identity"
            github_id=finish(settings,params,intent)
            stage="worker"
            raw=secrets.token_urlsafe(32)
            try:
                issued=cloud.bridge("github_login",github_id=github_id,token_hash=cloud.digest(raw))
            except cloud.Problem:
                raise IdentityProblem("github_bridge_unavailable") from None
            if not isinstance(issued.get("user"),dict) or not issued["user"].get("id"):
                raise IdentityProblem("github_owner_session_rejected")
            stage="session"
            self.set_session(raw)
            return self.flow_redirect("/cloud.html")
        except Exception as exc:
            print("office GitHub sign-in denied",failure_code(exc),stage,exception_kind(exc),flush=True)
            return self.flow_redirect("/cloud.html?github_auth=denied")

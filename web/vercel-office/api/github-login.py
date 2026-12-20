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
        try:
            raw_query=urlsplit(self.path).query
            if len(raw_query)>4096:
                raise IdentityProblem("github_callback_invalid")
            params=parse_qs(raw_query,keep_blank_values=True,max_num_fields=16)
            if params == {"start":["1"]}:
                if cloud.bridge("github_login_ready").get("ready") is not True:
                    return self.flow_redirect("/cloud.html?github_auth=unavailable")
                url,intent=begin(settings[0])
                self.cookies.append(f"{INTENT}={intent}; Path=/; Max-Age={TTL}; Secure; HttpOnly; SameSite=Lax")
                return self.flow_redirect(url)
            self.cookies.append(f"{INTENT}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax")
            github_id=finish(settings,params,cloud.cookie_value(self,INTENT))
            raw=secrets.token_urlsafe(32)
            try:
                issued=cloud.bridge("github_login",github_id=github_id,token_hash=cloud.digest(raw))
            except cloud.Problem:
                raise IdentityProblem("github_bridge_unavailable") from None
            if not isinstance(issued.get("user"),dict) or not issued["user"].get("id"):
                raise IdentityProblem("github_owner_session_rejected")
            self.set_session(raw)
            return self.flow_redirect("/cloud.html")
        except Exception as exc:
            print("office GitHub sign-in denied", failure_code(exc),flush=True)
            return self.flow_redirect("/cloud.html?github_auth=denied")

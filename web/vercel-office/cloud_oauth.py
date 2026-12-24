"""Google OAuth configuration and exchange for the existing Cloud route."""
from base64 import urlsafe_b64encode
from http.cookies import SimpleCookie
from urllib.parse import urlencode
from urllib.request import Request
import hashlib,hmac,json,os,re,secrets

from cloud_request import Problem

PUBLIC_ORIGIN="https://ai-writing-office.vercel.app"
REDIRECT_URI=PUBLIC_ORIGIN+"/api/cloud"
PUBLIC_HOST="ai-writing-office.vercel.app"
PREVIEW_HOST=re.compile(r"ai-writing-office-git-[a-z0-9-]{1,46}-hope-1091\.vercel\.app")
OAUTH_COOKIE="office_google_oauth_v1"

def oauth_target(h,allowed_email):
 host=h.headers.get("Host","")
 environment=os.getenv("VERCEL_ENV","production")
 if not allowed_email:raise Problem(503,"OFFICE_ALLOWED_EMAIL chưa được cấu hình")
 if environment=="production" and host==PUBLIC_HOST:return REDIRECT_URI,(allowed_email,)
 if environment!="preview":return None
 # The stable branch alias must be explicitly registered in the separate Google client.
 # Never construct a credential-bearing callback from an untrusted forwarded host.
 configured=os.getenv("OFFICE_GOOGLE_PREVIEW_HOST","")
 if host!=configured or not PREVIEW_HOST.fullmatch(configured):return None
 emails=tuple(x.strip() for x in os.getenv("OFFICE_GOOGLE_PREVIEW_EMAILS","").split(",") if x.strip())
 if not 1<=len(emails)<=20 or len(set(emails))!=len(emails) or not all(
     len(x)<=254 and re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+",x) for x in emails):return None
 return "https://"+configured+"/api/cloud",emails
def production_deployment_host(h):
 host=h.headers.get("Host","")
 return bool(os.getenv("VERCEL_ENV")=="production" and host==os.getenv("VERCEL_URL","") and re.fullmatch(r"ai-writing-office-[a-z0-9]{9}-hope-1091\.vercel\.app",host))
def google_client_ready():
 return bool(os.getenv("GOOGLE_CLIENT_ID","").endswith(".apps.googleusercontent.com") and os.getenv("GOOGLE_CLIENT_SECRET",""))
def oauth_start_available(h,allowed_email):
 # A verified deployment host can offer a fresh start, but cannot process callbacks.
 return bool((oauth_target(h,allowed_email) or production_deployment_host(h)) and google_client_ready())
def google_ready(h,allowed_email):
 return bool(oauth_target(h,allowed_email) and google_client_ready())
def google_config(h,allowed_email):
 if not google_ready(h,allowed_email):raise Problem(503,"Chưa cấu hình đăng nhập Google")
 redirect,emails=oauth_target(h,allowed_email)
 return os.environ["GOOGLE_CLIENT_ID"],os.environ["GOOGLE_CLIENT_SECRET"],redirect,emails
def b64url(v):return urlsafe_b64encode(v).decode().rstrip("=")
def cookie_value(h,name):
 raw=h.headers.get("Cookie","") or ""
 for part in raw.split(";"):
  if "=" not in part:continue
  k,v=part.split("=",1)
  if k.strip()==name:
   val=v.strip()
   return val[1:-1] if len(val)>=2 and val[0]==val[-1]=='"' else val
 return ""
def oauth_redirect(h,target,clear=False):
 h.send_response(303);h.send_header("Location",target);h.send_header("Cache-Control","no-store");h.send_header("Referrer-Policy","no-referrer")
 if clear:h.send_header("Set-Cookie",OAUTH_COOKIE+"=; Path=/api/cloud; Max-Age=0; Secure; HttpOnly; SameSite=Lax")
 for c in h.cookies:h.send_header("Set-Cookie",c)
 h.end_headers()
def oauth_start(h,allowed_email):
 client,_,redirect,emails=google_config(h,allowed_email)
 state=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(48);nonce=secrets.token_urlsafe(32)
 h.cookies.append(OAUTH_COOKIE+"="+state+"."+verifier+"."+nonce+"; Path=/api/cloud; Max-Age=600; Secure; HttpOnly; SameSite=Lax")
 url="https://accounts.google.com/o/oauth2/v2/auth?"+urlencode({"client_id":client,"redirect_uri":redirect,"response_type":"code","scope":"openid email","state":state,"nonce":nonce,"code_challenge":b64url(hashlib.sha256(verifier.encode()).digest()),"code_challenge_method":"S256",**({"login_hint":emails[0]} if len(emails)==1 else {}),"prompt":"select_account"})
 oauth_redirect(h,url)
def oauth_callback(h,params,allowed_email,*,opener,bridge,digest,token):
 client,secret,redirect,emails=google_config(h,allowed_email)
 state,verifier,nonce=(cookie_value(h,OAUTH_COOKIE).split(".")+["","",""])[:3]
 if len(params.get("state",[]))!=1 or len(params.get("code",[]))!=1:raise Problem(403,"Phiên đăng nhập không hợp lệ")
 received=params["state"][0];code=params["code"][0]
 if not state or not verifier or not nonce or not hmac.compare_digest(state,received) or not code or len(code)>4096 or "error" in params:raise Problem(403,"Phiên đăng nhập không hợp lệ")
 form=urlencode({"client_id":client,"client_secret":secret,"redirect_uri":redirect,"code":code,"grant_type":"authorization_code","code_verifier":verifier}).encode()
 with opener.open(Request("https://oauth2.googleapis.com/token",data=form,headers={"Content-Type":"application/x-www-form-urlencoded","Accept":"application/json"},method="POST"),timeout=15) as response:
  tokens=json.loads(response.read(100000))
 from google.oauth2 import id_token
 from google.auth.transport import requests as google_requests
 claims=id_token.verify_oauth2_token(tokens["id_token"],google_requests.Request(),client)
 email=claims.get("email")
 if email not in emails or claims.get("email_verified") is not True or claims.get("nonce")!=nonce or not isinstance(claims.get("sub"),str) or not 1<=len(claims["sub"])<=255:raise Problem(403,"Tài khoản Google không được phép")
 raw=secrets.token_urlsafe(32)
 bridge("google_login",email=email,sub=claims["sub"],token_hash=digest(raw))
 old=token(h)
 if old:
  try:bridge("logout",token_hash=old)
  except Problem:pass
 h.set_session(raw)
 oauth_redirect(h,"/cloud.html",clear=True)

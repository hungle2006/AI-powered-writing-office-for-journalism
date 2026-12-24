"""Vercel same-origin gateway. Cloudflare Worker is the sole D1 accessor."""
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import sys,os,json,re,uuid,hashlib,hmac,secrets,time
from contextvars import ContextVar
from urllib.parse import urlsplit,parse_qs
from urllib.request import build_opener,HTTPRedirectHandler
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):return None
opener=build_opener(NoRedirect())
identity=ContextVar('office_identity',default='')
USER_AGENT='AI-Writing-Office/0.21.3 (+https://ai-writing-office.vercel.app/)'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cloud_oauth
from cloud_oauth import (PUBLIC_ORIGIN,REDIRECT_URI,PUBLIC_HOST,PREVIEW_HOST,OAUTH_COOKIE,
    production_deployment_host,google_client_ready,b64url,cookie_value,oauth_redirect)
from cloud_request import Problem,strict_json,read_json_post
from office_diagnostics import log_failure,request_diagnostics
from editorial import execute
from worker_transport import WORKER_POOL, WorkerUnavailable, legacy_post
from account_ai import dispatch_account, owner_for, Problem as AccountProblem
import search_gateway
from device_gateway import dispatch_device, OWNER_ACTIONS, DEVICE_ACTIONS, Problem as DeviceProblem
from downloads import dispatch_downloads, Problem as DownloadProblem
COOKIE="office_google_session_v1"
ALLOWED_EMAIL=os.getenv("OFFICE_ALLOWED_EMAIL","").strip()
def settings():
 u=os.getenv("OFFICE_WORKER_URL","").rstrip("/");k=identity.get()
 if not re.fullmatch(r"https://[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev",u) or not k or len(k)>12000:raise Problem(503,"Cloud chưa được cấu hình")
 return u,k
class OidcUnavailable(Exception):pass
# Only these verifier errors occur before Worker dispatch. Never retry a mutation after a transport timeout.
RETRY_STAGES=frozenset(("jwks_fetch_error","jwks_http"))
def signed_headers(body):
 secret=os.getenv("OFFICE_HMAC_KEY_V1","")
 if not re.fullmatch(r"[a-f0-9]{64}",secret):return None
 stamp=str(int(time.time()));nonce=secrets.token_hex(16)
 environment=os.getenv("VERCEL_ENV","production")
 if environment not in ("production","preview"):return None
 message="\n".join(("ai-writing-office:"+environment+":v1","POST","/internal",stamp,nonce,hashlib.sha256(body).hexdigest()))
 signature=hmac.new(bytes.fromhex(secret),message.encode(),hashlib.sha256).hexdigest()
 return {"X-Office-Auth":"hmac-v1","X-Office-Timestamp":stamp,"X-Office-Nonce":nonce,"X-Office-Signature":signature}
def bridge_request(u,body,auth,allow_fallback=False):
 headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":USER_AGENT,**auth}
 try:
  reply=(WORKER_POOL.post(u,body,headers) if os.getenv("OFFICE_WORKER_KEEPALIVE_ENABLED","1")!="0"
         else legacy_post(opener,u,body,headers))
 except WorkerUnavailable:
  raise Problem(503,"Không kết nối được Cloudflare") from None
 ctype=(reply.content_type or "").split(";",1)[0].strip().lower()
 if 200<=reply.status<300:
  if len(reply.body)>2_000_000 or ctype!="application/json":raise Problem(502,"Phản hồi cloud không hợp lệ")
  try:return json.loads(reply.body)
  except (ValueError,UnicodeDecodeError,RecursionError):raise Problem(502,"Phản hồi cloud không hợp lệ") from None
 if ctype!="application/json":raise Problem(502,"Cloudflare edge từ chối hoặc trả phản hồi không hợp lệ")
 try:
  payload=json.loads(reply.body)
  if not isinstance(payload,dict):payload={}
 except (ValueError,UnicodeDecodeError,RecursionError):payload={}
 if reply.status==403:
  stage=payload.get("verification","unknown")
  known=isinstance(stage,str) and stage in RETRY_STAGES
  print("office service authentication rejected",stage if known else "other",flush=True)
  if allow_fallback and known:raise OidcUnavailable()
  raise Problem(502,"Worker từ chối danh tính dịch vụ")
 raise Problem(reply.status if reply.status in (400,401,404,409,429,503) else 502,payload.get("error","Cloud lỗi"))
def bridge(action,**data):
 u,k=settings()
 body=json.dumps({"action":action,**data},ensure_ascii=False).encode()
 try:return bridge_request(u,body,{"Authorization":"Bearer "+k},allow_fallback=True)
 except OidcUnavailable:
  auth=signed_headers(body)
  if not auth:raise Problem(503,"Xác thực Cloud tạm gián đoạn; chưa cấu hình dự phòng")
  result=bridge_request(u,body,auth)
  print("office HMAC fallback accepted",flush=True)
  return result
def digest(v):return hashlib.sha256(v.encode()).hexdigest()
def token(h):
 v=cookie_value(h,COOKIE)
 return digest(v) if re.fullmatch(r"[A-Za-z0-9_-]{43}",v) else None
def uid(value):
 try:return str(uuid.UUID(str(value)))
 except (ValueError,TypeError):raise Problem(400,"ID không hợp lệ")
def revision(value):
 if type(value) is not int or value<1:raise Problem(400,"Phiên bản không hợp lệ")
 return value
def editable(d):
 if not isinstance(d,dict):raise Problem(400,"Dữ liệu không hợp lệ")
 topic=d.get("topic","");kind=d.get("kind","journalism");draft=d.get("draft","");sources=d.get("sources",[])
 if not isinstance(topic,str) or len(topic)>180 or kind not in ("journalism","academic","brief") or not isinstance(draft,str) or len(draft.encode())>220000 or not isinstance(sources,list) or len(sources)>12:raise Problem(400,"Dữ liệu dự án không hợp lệ")
 clean=[]
 for s in sources:
  if not isinstance(s,dict):raise Problem(400,"Nguồn không hợp lệ")
  x={k:s.get(k,"") for k in ("title","url","text")}
  if not all(isinstance(v,str) for v in x.values()) or len(x["title"])>180 or len(x["url"])>1500 or len(x["text"])>10000:raise Problem(400,"Nguồn quá dài")
  clean.append(x)
 if len(json.dumps(clean,ensure_ascii=False).encode())>220000:raise Problem(400,"Nguồn quá lớn")
 return {"topic":topic,"kind":kind,"draft":draft,"sources":clean,"notes":[],"checks":[],"status":"draft"}
def github_repository_environment(h,owner):
 # Private installation credentials are strictly canonical Production + pinned Cloud owner.
 if (owner and os.getenv("VERCEL_ENV")=="production" and h.headers.get("Host")==PUBLIC_HOST
     and owner==os.getenv("OFFICE_GITHUB_REPO_CLOUD_OWNER_ID")):
  return os.environ
 return {}

def github_login_available(h):
 from github_identity import config
 if not config(os.environ,h.headers.get("Host","")):return False
 try:return bridge("github_login_ready").get("ready") is True
 except Exception:return False

def dispatch(h,d):
 action=d.get("action");t=token(h)
 if action in OWNER_ACTIONS or action in DEVICE_ACTIONS:
  try:return dispatch_device(d,t,bridge)
  except DeviceProblem as e:raise Problem(e.status,str(e)) from None
 if action=="status":
  if not t:return {"configured":oauth_start_available(h),"user":None,"auth":"google",**({"githubLoginEnabled":True} if github_login_available(h) else {})}
  health=bridge("health")
  try:
   from scientific_runtime import doaj_enabled
   from fermyon_gateway import available as fermyon_ready
   from appwrite_gateway import available as appwrite_ready
   from scientific_fulltext import enabled as fulltext_enabled
   from ncbi_pmc_oai import FLAG as ncbi_flag
   state=bridge("status",token_hash=t)
   owner=state.get("user")
   reader={}
   if isinstance(owner,dict) and owner.get("id"):
    from github_repository import describe as github_description
    reader={"githubRepository":github_description(github_repository_environment(h,owner["id"]))}
   return {**health,**state,**reader,"googleLoginEnabled":oauth_start_available(h),**({"githubLoginEnabled":True} if github_login_available(h) else {}),"fermyonReceiptRankEnabled":fermyon_ready(owner.get("id") if isinstance(owner,dict) else None),"appwriteStatsEnabled":appwrite_ready(owner.get("id") if isinstance(owner,dict) else None),"scientificDoajEnabled":bool(state.get("user")) and os.getenv("OFFICE_SCIENTIFIC_ENABLED")=="1" and doaj_enabled(),"scientificOaFulltextEnabled":bool(state.get("user")) and os.getenv("OFFICE_SCIENTIFIC_ENABLED")=="1" and fulltext_enabled(),"scientificNcbiFulltextEnabled":bool(state.get("user")) and os.getenv("OFFICE_SCIENTIFIC_ENABLED")=="1" and os.getenv(ncbi_flag)=="1"}
  except Problem as e:
   if e.status==401:h.clear_session();return {**health,"configured":oauth_start_available(h),"user":None,**({"githubLoginEnabled":True} if github_login_available(h) else {})}
   raise
 if action in ("login","signup","google_login"):
  raise Problem(403,"Chỉ đăng nhập bằng Google")
 if action=="logout":
  if t:bridge("logout",token_hash=t)
  h.clear_session()
  from modal_async import COOKIE as modal_cookie
  if cookie_value(h,modal_cookie):h.cookies.append(f"{modal_cookie}=; Path=/api/cloud; Max-Age=0; Secure; HttpOnly; SameSite=Strict")
  return {"ok":True}
 if not t:raise Problem(401,"Cần đăng nhập")
 if action in ("ai_account_status","ai_account_get","ai_account_run","ai_account_history","ai_account_task","ai_account_decide","ai_account_overview","ai_account_vault_list","ai_account_vault_save","ai_account_workflow_list","ai_account_workflow_create","ai_account_workflow_get","ai_account_workflow_preview","ai_account_workflow_step"):
  try:return dispatch_account(d,t,bridge)
  except AccountProblem as e:raise Problem(e.status,str(e)) from None
 if action in ("ai_account_decision_status","ai_account_decision","ai_account_decision_poll","ai_account_decision_history","ai_account_decision_get","ai_account_decision_delete"):
  from modal_async import COOKIE as modal_cookie,TTL as modal_ttl,MAX_TICKET
  # Never accept a receipt from the JSON body or disclose it to browser JS.
  clean={**d,"_modal_ticket":cookie_value(h,modal_cookie)}
  try:result=dispatch_account(clean,t,bridge)
  except AccountProblem as e:raise Problem(e.status,str(e)) from None
  if "_modal_ticket" in result:
   ticket=result.pop("_modal_ticket")
   if not isinstance(ticket,str) or len(ticket)>MAX_TICKET or not re.fullmatch(r"[A-Za-z0-9_-]*",ticket):raise Problem(502,"Biên nhận Jeeves không hợp lệ")
   h.cookies.append(f"{modal_cookie}={ticket}; Path=/api/cloud; Max-Age={modal_ttl if ticket else 0}; Secure; HttpOnly; SameSite=Strict")
  return result
 if isinstance(action,str) and action.startswith("ai_account_harness_"):
  try:return dispatch_account(d,t,bridge)
  except AccountProblem as e:raise Problem(e.status,str(e)) from None
 if action=="github_repository_read":
  try:owner=owner_for(bridge,t)
  except AccountProblem as e:raise Problem(e.status,str(e)) from None
  from github_repository import inspect as github_read, GitHubProblem
  try:return github_read(d,github_repository_environment(h,owner))
  except GitHubProblem as e:return {"githubError":str(e),"githubStatus":e.status}
 if action in ("scientific_receipt_rank_preview","scientific_receipt_rank_execute","scientific_appwrite_preview","scientific_appwrite_execute"):
  if action.startswith("scientific_appwrite_"):
   from appwrite_gateway import dispatch as receipt_rank
  else:
   from fermyon_gateway import dispatch as receipt_rank
  from scientific_runtime import EngineProblem
  try:
   owner=owner_for(bridge,t)
   pid=uid(d.get("id"));ver=revision(d.get("revision"))
   p=bridge("get",token_hash=t,id=pid)["project"]
   if p["revision"]!=ver:raise Problem(409,"Phiên bản đã thay đổi")
   clean={**d,"id":pid,"revision":ver}
   return receipt_rank(p,clean,owner)
  except (EngineProblem,AccountProblem) as e:raise Problem(e.status,str(e)) from None
 if action in ("scientific_run","scientific_record_delete"):
  if os.getenv("OFFICE_SCIENTIFIC_ENABLED")!="1":raise Problem(503,"Scientific Runtime chưa bật")
  from scientific_runtime import run as scientific_run,EngineProblem,doaj_enabled
  import scientific_records as records
  params=d.get("parameters")
  if (action=="scientific_run" and d.get("operation")=="search" and isinstance(params,dict)
      and params.get("registry")=="doaj" and not doaj_enabled()):
   raise Problem(503,"DOAJ chưa bật; chưa gửi truy vấn")
  pid=uid(d.get("id"));ver=revision(d.get("revision"))
  p=bridge("get",token_hash=t,id=pid)["project"]
  if p["revision"]!=ver:raise Problem(409,"Phiên bản đã thay đổi")
  try:
   if action=="scientific_record_delete":
    if d.get("consent") is not True:raise Problem(400,"Cần xác nhận xóa kết quả")
    saved=bridge("save",token_hash=t,id=pid,revision=ver,project=records.payload(p,records.remove(p,d.get("record_id"))))
    return {"project":saved["project"]}
   records.before_run(p,d)
   if d.get("operation")=="evidence" and isinstance(params,dict) and params.get("pmc_provider")=="ncbi":
    owner=owner_for(bridge,t)
    if d.get("expected_owner")!=owner:raise Problem(409,"Cần xác nhận đúng tài khoản cho NCBI")
    result=scientific_run(p,d,ncbi_permit=lambda:search_gateway.ncbi_lease(bridge,t,owner))
   else:
    result=scientific_run(p,d)
   if d.get("retain") is True:
    rows,record=records.append(p,d,result)
    saved=bridge("save",token_hash=t,id=pid,revision=ver,project=records.payload(p,rows))
    return {**result,"retained":True,"record_id":record["record_id"],"saved_project_revision":saved["project"]["revision"]}
   return result
  except (EngineProblem,AccountProblem,search_gateway.Problem) as e:raise Problem(e.status,str(e)) from None
 if action in search_gateway.ACTIONS:
  def search_bridge(name,**fields):
   if not name.startswith("research_runner_checkpoint_"):return bridge(name,**fields)
   try:return bridge(name,**fields)
   except Problem as exc:raise search_gateway.Problem(exc.status,"Không xác minh được checkpoint runner") from None
   except (ValueError,RecursionError):raise search_gateway.Problem(502,"Biên nhận checkpoint không hợp lệ") from None
  try:return search_gateway.dispatch(d,t,search_bridge,owner_for)
  except (search_gateway.Problem,AccountProblem) as e:raise Problem(e.status,str(e)) from None
 if action=="graphify_snapshot":
  from graphify_gateway import dispatch as graphify_dispatch,Problem as GraphifyProblem
  try:return graphify_dispatch(d,t,bridge,ALLOWED_EMAIL)
  except GraphifyProblem as e:raise Problem(e.status,str(e)) from None
 if action=="downloads_list":
  try:return dispatch_downloads(d,t,bridge)
  except DownloadProblem as e:raise Problem(e.status,str(e)) from None
 if action in ("agent_status","agent_list","list"):return bridge(action,token_hash=t)
 if action=="agent_get":return bridge(action,token_hash=t,id=uid(d.get("id")))
 if action=="agent_create":
  raise Problem(403,"Luồng Agent cũ chỉ cho xem lịch sử. Giao nhiệm vụ qua AI theo tài khoản đã duyệt.")
 if action=="create":return bridge("create",token_hash=t,project=editable(d.get("project",{})))
 pid=uid(d.get("id"));args={"token_hash":t,"id":pid}
 if action in ("get","history"):return bridge(action,**args)
 ver=revision(d.get("revision"));args["revision"]=ver
 if action in ("version","delete","approve","reject"):return bridge(action,**args)
 if action=="save":
  from scientific_records import preserve
  from scientific_runtime import EngineProblem
  data=editable(d.get("project",{}))
  p=bridge("get",token_hash=t,id=pid)["project"]
  if p["revision"]!=ver:raise Problem(409,"Phiên bản đã thay đổi")
  try:data=preserve(p,data)
  except EngineProblem as e:raise Problem(e.status,str(e)) from None
  return bridge("save",**args,project=data)
 if action=="run":
  p=bridge("get",token_hash=t,id=pid)["project"]
  if p["revision"]!=ver:raise Problem(409,"Phiên bản đã thay đổi")
  try:r=execute({"topic":p["topic"],"kind":p["kind"],"sources":p["sources"]})
  except ValueError as e:raise Problem(400,str(e))
  data={k:p[k] for k in ("topic","kind","sources")}
  data.update({k:r[k] for k in ("draft","notes","checks","status")})
  from scientific_records import preserve
  from scientific_runtime import EngineProblem
  try:data=preserve(p,data)
  except EngineProblem as e:raise Problem(e.status,str(e)) from None
  return bridge("run_result",**args,project=data)
 raise Problem(400,"Thao tác không hợp lệ")

def oauth_target(h):return cloud_oauth.oauth_target(h,ALLOWED_EMAIL)
def oauth_start_available(h):return cloud_oauth.oauth_start_available(h,ALLOWED_EMAIL)
def google_ready(h):return cloud_oauth.google_ready(h,ALLOWED_EMAIL)
def google_config(h):return cloud_oauth.google_config(h,ALLOWED_EMAIL)
def oauth_start(h):return cloud_oauth.oauth_start(h,ALLOWED_EMAIL)
def oauth_callback(h,params):
 return cloud_oauth.oauth_callback(h,params,ALLOWED_EMAIL,opener=opener,bridge=bridge,digest=digest,token=token)

class handler(BaseHTTPRequestHandler):
 def log_request(self,code="-",size="-"):
  # OAuth callback query strings contain single-use credentials. Never log them.
  self.log_message('"%s %s %s" %s %s',self.command,self.path.split('?',1)[0],self.request_version,str(code),str(size))
 def set_session(self,v):self.cookies.append(f"{COOKIE}={v}; Path=/api/cloud; Max-Age=604800; Secure; HttpOnly; SameSite=Strict")
 def clear_session(self):self.cookies.append(f"{COOKIE}=; Path=/api/cloud; Max-Age=0; Secure; HttpOnly; SameSite=Strict")
 @request_diagnostics
 def do_GET(self):
  identity.set(self.headers.get('x-vercel-oidc-token','') or os.getenv('VERCEL_OIDC_TOKEN',''))
  self.cookies=[]
  params=parse_qs(urlsplit(self.path).query)
  if params.get("google",[""])[0]=="start" or any(k in params for k in ("code","state","error")):
   if not oauth_target(self):
    # Only a fresh start on this deployment's exact platform-assigned host may
    # move to the canonical origin. Never forward OAuth codes, state or cookies.
    if production_deployment_host(self) and params=={"google":["start"]}:
     oauth_redirect(self,REDIRECT_URI+"?google=start");return
    self.send_response(400);self.send_header("Cache-Control","no-store");self.end_headers();return
   try:
    if params.get("google",[""])[0]=="start":oauth_start(self)
    else:oauth_callback(self,params)
   except Problem as e:
    oauth_redirect(self,"/cloud.html?auth_error="+("denied" if e.status==403 else "unavailable"),clear=True)
   except Exception:
    log_failure("cloud_oauth_unavailable")
    oauth_redirect(self,"/cloud.html?auth_error=unavailable",clear=True)
   return
  try:
   r=bridge("health");r={**r,"vaultEnabled":os.getenv("OFFICE_AI_VAULT_ENABLED")=="1"};status=200
  except Problem as e:r={"configured":False,"error":e.message};status=e.status
  raw=json.dumps(r).encode();self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(len(raw)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(raw)
 @request_diagnostics
 def do_POST(self):
  if self.headers.get_all("X-Office-Wake-Signature") or self.headers.get_all("X-Office-Wake-Time"):
   return self.background_wake()

  identity.set(self.headers.get('x-vercel-oidc-token','') or os.getenv('VERCEL_OIDC_TOKEN',''))
  self.cookies=[];status=200;timing=None
  try:
   host=self.headers.get("Host","");origin=self.headers.get("Origin","")
   if not host or origin!="https://"+host:raise Problem(403,"Nguồn yêu cầu không hợp lệ")
   d=read_json_post(self,token)
   action=d.get('action')
   if isinstance(action,str) and action.startswith('ai_account_harness_'):
    from harness_performance import record_request
    with record_request() as timing:
     result=dispatch(self,d)
   else:result=dispatch(self,d)
  except Problem as e:status=e.status;result={"error":e.message}
  except (ValueError,TypeError,RecursionError):status=400;result={"error":"Dữ liệu không hợp lệ"}
  except Exception:
   log_failure("cloud_post_failed")
   status=500;result={"error":"Không hoàn tất thao tác"}
  raw=json.dumps(result,ensure_ascii=False).encode()
  self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
  if status==200 and timing is not None:self.send_header("Server-Timing",timing.header())
  for c in self.cookies:self.send_header("Set-Cookie",c)
  self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)

 def background_wake(self):
  from harness_wake import MAX_BODY,verify,run
  from scientific_runtime import EngineProblem
  import account_ai
  identity.set(self.headers.get('x-vercel-oidc-token','') or os.getenv('VERCEL_OIDC_TOKEN',''))
  status=200
  try:
   stamps=self.headers.get_all("X-Office-Wake-Time",[])
   signatures=self.headers.get_all("X-Office-Wake-Signature",[])
   lengths=self.headers.get_all("Content-Length",[])
   if (self.path!="/api/cloud" or self.headers.get("Host")!=PUBLIC_HOST or
       self.headers.get("Origin") or self.headers.get("Cookie") or self.headers.get("Transfer-Encoding") or
       self.headers.get_content_type()!="application/json" or
       len(stamps)!=1 or len(signatures)!=1 or len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,4}",lengths[0])):
    raise Problem(403,"Background wake rejected")
   n=int(lengths[0])
   if not 0<n<=MAX_BODY:raise Problem(413,"Background wake rejected")
   raw=self.rfile.read(n)
   if len(raw)!=n:raise Problem(400,"Background wake rejected")
   verify(raw,stamps[0],signatures[0],os.environ,int(time.time()))
   def wake_bridge(action,**fields):
    try:return bridge(action,**fields)
    except Problem as e:raise account_ai.Problem(e.status,e.message) from None
   outcome=run(strict_json(raw),wake_bridge,os.environ,time.time,account_ai)
  except (Problem,EngineProblem,account_ai.Problem) as e:
   status=e.status;outcome={"error":"Background wake held"}
  except (ValueError,TypeError,RecursionError):
   status=400;outcome={"error":"Background wake rejected"}
  except Exception:
   log_failure("cloud_wake_unconfirmed")
   status=503;outcome={"error":"Background wake not confirmed"}
  raw=json.dumps(outcome).encode("utf-8")
  self.send_response(status);self.send_header("Content-Type","application/json")
  self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
  self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)

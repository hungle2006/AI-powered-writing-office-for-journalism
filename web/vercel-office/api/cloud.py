"""Vercel same-origin gateway. Cloudflare Worker is the sole D1 accessor."""
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import sys,os,json,re,uuid,hashlib,hmac,secrets
from contextvars import ContextVar
identity=ContextVar('office_identity',default='')
from http.cookies import SimpleCookie
from urllib.request import Request,build_opener,HTTPRedirectHandler
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):return None
opener=build_opener(NoRedirect())
USER_AGENT='AI-Writing-Office/0.21.3 (+https://ai-writing-office.vercel.app/)'
from urllib.error import HTTPError,URLError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from editorial import execute
from account_ai import dispatch_account, Problem as AccountProblem
from device_gateway import dispatch_device, OWNER_ACTIONS, DEVICE_ACTIONS, Problem as DeviceProblem
COOKIE="office_d1_session"
class Problem(Exception):
 def __init__(self,status,message):self.status=status;self.message=message
def settings():
 u=os.getenv("OFFICE_WORKER_URL","").rstrip("/");k=identity.get()
 if not re.fullmatch(r"https://[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev",u) or not k or len(k)>12000:raise Problem(503,"Cloud chưa được cấu hình")
 return u,k
def bridge(action,**data):
 u,k=settings()
 try:
  with opener.open(Request(u+"/internal",data=json.dumps({"action":action,**data},ensure_ascii=False).encode(),headers={"Authorization":"Bearer "+k,"Content-Type":"application/json","Accept":"application/json","User-Agent":USER_AGENT},method="POST"),timeout=20) as r:
   raw=r.read(2_000_001)
   if len(raw)>2_000_000 or r.headers.get_content_type()!="application/json":raise Problem(502,"Phản hồi cloud không hợp lệ")
   return json.loads(raw)
 except HTTPError as e:
  print("office upstream HTTP",e.code,"content-type",e.headers.get_content_type(),flush=True)
  raw=e.read(16000)
  if e.headers.get_content_type()!="application/json":
   print("office upstream edge rejected",e.code,"cf1010",b"1010" in raw,flush=True)
   raise Problem(502,"Cloudflare edge từ chối hoặc trả phản hồi không hợp lệ")
  try:msg=json.loads(raw).get("error","Cloud lỗi")
  except Exception:msg="Cloud lỗi"
  if e.code==403:
   try:stage=json.loads(raw).get("verification","unknown")
   except Exception:stage="unknown"
   if stage not in ("missing","format","issuer","algorithm","audience","subject","owner","project","environment","lifetime","lifetime_format","expired","not_yet_valid","lifetime_span","jwks_http","jwks_format","key","signature","verification_error","parse_error","jwks_fetch_error","jwks_parse_error","key_lookup_error","key_import_error","signature_verify_error"):stage="unknown"
   print("office OIDC verification stage",stage,flush=True)
   raise Problem(502,"Worker từ chối danh tính dịch vụ OIDC")
  raise Problem(e.code if e.code in (400,401,404,409,429) else 502,msg)
 except (URLError,TimeoutError) as e:
  print("office upstream transport",type(e).__name__,flush=True)
  raise Problem(503,"Không kết nối được Cloudflare")
def digest(v):return hashlib.sha256(v.encode()).hexdigest()
def password_hash(password,salt):
 return salt.hex()+":"+hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=3,dklen=32,maxmem=64*1024*1024).hex()
def token(h):
 try:
  c=SimpleCookie();c.load(h.headers.get("Cookie",""));v=c[COOKIE].value
  return digest(v) if re.fullmatch(r"[A-Za-z0-9_-]{43}",v) else None
 except Exception:return None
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
def dispatch(h,d):
 action=d.get("action");t=token(h)
 if action in OWNER_ACTIONS or action in DEVICE_ACTIONS:
  try:return dispatch_device(d,t,bridge)
  except DeviceProblem as e:raise Problem(e.status,str(e)) from None
 if action=="status":
  health=bridge("health")
  if not t:return {**health,"user":None}
  try:return {**health,**bridge("status",token_hash=t)}
  except Problem as e:
   if e.status==401:h.clear_session();return {**health,"user":None}
   raise
 if action in ("login","signup"):
  email=d.get("email","");pw=d.get("password","")
  if not isinstance(email,str) or not isinstance(pw,str):raise Problem(400,"Tài khoản không hợp lệ")
  email=email.strip().lower()
  if not re.fullmatch(r"[^@\s]{1,100}@[^@\s]{1,150}",email) or not 12<=len(pw)<=128 or len(pw.encode())>512:raise Problem(400,"Email và mật khẩu từ 12 ký tự là bắt buộc")
  ip=h.headers.get("x-vercel-forwarded-for","unknown").split(",")[0].strip()[:64]
  bridge("rate",keys=[digest("account:"+email),digest("ip:"+ip)])
  if action=="signup":
   u=bridge("register",id=str(uuid.uuid4()),email=email,password_hash=password_hash(pw,secrets.token_bytes(16)))["user"]
  else:
   u=bridge("lookup",email=email)["user"];stored=u["password_hash"] if u else "00"*16+":"+"00"*32
   candidate=password_hash(pw,bytes.fromhex(stored.split(":")[0]))
   if not hmac.compare_digest(candidate,stored) or not u:raise Problem(401,"Email hoặc mật khẩu không đúng")
  if t:bridge("logout",token_hash=t)
  raw=secrets.token_urlsafe(32);bridge("issue",user_id=u["id"],token_hash=digest(raw));h.set_session(raw)
  return {"user":{"id":u["id"],"email":u["email"]},"email_verified":False}
 if action=="logout":
  if t:bridge("logout",token_hash=t)
  h.clear_session();return {"ok":True}
 if not t:raise Problem(401,"Cần đăng nhập")
 if action in ("ai_account_status","ai_account_get","ai_account_run"):
  try:return dispatch_account(d,t,bridge)
  except AccountProblem as e:raise Problem(e.status,str(e)) from None
 if action=="list":return bridge("list",token_hash=t)
 if action=="create":return bridge("create",token_hash=t,project=editable(d.get("project",{})))
 pid=uid(d.get("id"));args={"token_hash":t,"id":pid}
 if action in ("get","history"):return bridge(action,**args)
 ver=revision(d.get("revision"));args["revision"]=ver
 if action in ("version","delete","approve","reject"):return bridge(action,**args)
 if action=="save":return bridge("save",**args,project=editable(d.get("project",{})))
 if action=="run":
  p=bridge("get",token_hash=t,id=pid)["project"]
  if p["revision"]!=ver:raise Problem(409,"Phiên bản đã thay đổi")
  try:r=execute({"topic":p["topic"],"kind":p["kind"],"sources":p["sources"]})
  except ValueError as e:raise Problem(400,str(e))
  data={k:p[k] for k in ("topic","kind","sources")}
  data.update({k:r[k] for k in ("draft","notes","checks","status")})
  return bridge("run_result",**args,project=data)
 raise Problem(400,"Thao tác không hợp lệ")
class handler(BaseHTTPRequestHandler):
 def set_session(self,v):self.cookies.append(f"{COOKIE}={v}; Path=/api/cloud; Max-Age=604800; Secure; HttpOnly; SameSite=Strict")
 def clear_session(self):self.cookies.append(f"{COOKIE}=; Path=/api/cloud; Max-Age=0; Secure; HttpOnly; SameSite=Strict")
 def do_GET(self):
  identity.set(self.headers.get('x-vercel-oidc-token','') or os.getenv('VERCEL_OIDC_TOKEN',''))
  try:
   r=bridge("health");status=200
  except Problem as e:r={"configured":False,"error":e.message};status=e.status
  raw=json.dumps(r).encode();self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(raw)
 def do_POST(self):
  identity.set(self.headers.get('x-vercel-oidc-token','') or os.getenv('VERCEL_OIDC_TOKEN',''))
  self.cookies=[];status=200
  try:
   host=self.headers.get("Host","");origin=self.headers.get("Origin","")
   if not host or origin!="https://"+host:raise Problem(403,"Nguồn yêu cầu không hợp lệ")
   if self.headers.get_content_type()!="application/json":raise Problem(415,"Cần JSON")
   n=int(self.headers.get("Content-Length","0"))
   if not 0<n<=500000:raise Problem(413,"Dữ liệu quá lớn")
   d=json.loads(self.rfile.read(n))
   if not isinstance(d,dict):raise Problem(400,"JSON không hợp lệ")
   result=dispatch(self,d)
  except Problem as e:status=e.status;result={"error":e.message}
  except (ValueError,TypeError):status=400;result={"error":"Dữ liệu không hợp lệ"}
  except Exception:status=500;result={"error":"Không hoàn tất thao tác"}
  raw=json.dumps(result,ensure_ascii=False).encode()
  self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
  for c in self.cookies:self.send_header("Set-Cookie",c)
  self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)

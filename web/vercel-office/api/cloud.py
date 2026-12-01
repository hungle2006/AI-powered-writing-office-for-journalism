"""Same-origin authenticated cloud workspace. No service-role key used."""
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import sys,os,json,re,uuid
from http.cookies import SimpleCookie
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode,urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from editorial import execute
ACCESS="office_access"; REFRESH="office_refresh"
class Problem(Exception):
 def __init__(self,status,message):self.status=status;self.message=message
def settings():
 u=os.getenv("OFFICE_SUPABASE_URL","").rstrip("/");k=os.getenv("OFFICE_SUPABASE_PUBLISHABLE_KEY","")
 if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co",u) or not k.startswith("sb_publishable_"):raise Problem(503,"Cloud chưa được cấu hình")
 return u,k
def call(path,method="GET",data=None,token=None,prefer=None):
 u,k=settings();headers={"apikey":k,"Accept":"application/json"}
 if token:headers["Authorization"]="Bearer "+token
 if data is not None:headers["Content-Type"]="application/json"
 if prefer:headers["Prefer"]=prefer
 try:
  with urlopen(Request(u+path,data=None if data is None else json.dumps(data,ensure_ascii=False).encode(),headers=headers,method=method),timeout=20) as response:
   raw=response.read(2_000_001)
   if len(raw)>2_000_000:raise Problem(502,"Phản hồi quá lớn")
   return json.loads(raw) if raw else None
 except HTTPError as e:
  raise Problem(e.code if e.code in (400,401,403,404,409,422,429) else 502,"Yêu cầu cloud không thành công")
 except (URLError,TimeoutError):raise Problem(503,"Không kết nối được cloud")
def uid(value):
 try:return str(uuid.UUID(str(value)))
 except (ValueError,TypeError):raise Problem(400,"ID không hợp lệ")
def revision(value):
 if type(value) is not int or value<1:raise Problem(400,"Phiên bản không hợp lệ")
 return value
def path(table,**params):return "/rest/v1/"+table+"?"+urlencode(params)
def cookie_value(headers,name):
 try:
  c=SimpleCookie();c.load(headers.get("Cookie",""));return c[name].value if name in c else None
 except Exception:return None
def session(h):
 a=cookie_value(h.headers,ACCESS);r=cookie_value(h.headers,REFRESH)
 if a:
  try:return a,call("/auth/v1/user",token=a)
  except Problem as e:
   if e.status!=401:raise
 if not r:raise Problem(401,"Cần đăng nhập")
 t=call("/auth/v1/token?grant_type=refresh_token","POST",{"refresh_token":r})
 h.set_session(t);return t["access_token"],t["user"]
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
 action=d.get("action")
 if action=="status":
  settings()
  try:_,u=session(h);return {"configured":True,"user":{"id":u["id"],"email":u.get("email")}}
  except Problem as e:
   if e.status==401:return {"configured":True,"user":None}
   raise
 if action in ("login","signup"):
  email=d.get("email","");password=d.get("password","")
  if not isinstance(email,str) or not isinstance(password,str) or len(email)>254 or "@" not in email or not 8<=len(password)<=128:raise Problem(400,"Email hoặc mật khẩu không hợp lệ")
  endpoint="/auth/v1/token?grant_type=password" if action=="login" else "/auth/v1/signup"
  t=call(endpoint,"POST",{"email":email,"password":password})
  if t.get("access_token"):h.set_session(t);return {"user":{"id":t["user"]["id"],"email":t["user"].get("email")}}
  return {"confirmation_required":True}
 if action=="logout":
  a=cookie_value(h.headers,ACCESS)
  try:
   if a:call("/auth/v1/logout?scope=local","POST",token=a)
  finally:h.clear_session()
  return {"ok":True}
 token,user=session(h)
 if action=="list":
  return {"projects":call(path("office_projects",select="id,topic,kind,status,revision,updated_at",order="updated_at.desc",limit="100"),token=token)}
 if action=="create":
  return {"project":call("/rest/v1/office_projects","POST",editable(d.get("project",{})),token,"return=representation")[0]}
 pid=uid(d.get("id"));query=path("office_projects",id="eq."+pid)
 if action=="get":
  rows=call(query,token=token)
  if not rows:raise Problem(404,"Không tìm thấy dự án")
  return {"project":rows[0]}
 if action=="history":
  return {"revisions":call(path("office_revisions",project_id="eq."+pid,select="revision,created_at",order="revision.desc",limit="100"),token=token)}
 if action=="version":
  rows=call(path("office_revisions",project_id="eq."+pid,revision="eq."+str(revision(d.get("revision")))),token=token)
  if not rows:raise Problem(404,"Không tìm thấy phiên bản")
  return {"snapshot":rows[0]["snapshot"]}
 ver=revision(d.get("revision"));conditional=path("office_projects",id="eq."+pid,revision="eq."+str(ver))
 if action=="delete":
  rows=call(conditional,"DELETE",token=token,prefer="return=representation")
  if not rows:raise Problem(409,"Dự án đã thay đổi hoặc không tồn tại")
  return {"ok":True}
 if action=="save":payload=editable(d.get("project",{}))
 elif action in ("run","approve","reject"):
  rows=call(conditional,token=token)
  if not rows:raise Problem(409,"Dự án đã thay đổi; tải lại trước khi tiếp tục")
  p=rows[0]
  if action=="run":
   try:r=execute({"topic":p["topic"],"kind":p["kind"],"sources":p["sources"]})
   except ValueError as e:raise Problem(400,str(e))
   payload={k:r[k] for k in ("draft","notes","checks","status")}
  else:
   if p["status"]!="awaiting_approval":raise Problem(409,"Bản thảo chưa sẵn sàng để duyệt")
   payload={"status":"approved" if action=="approve" else "rejected"}
 else:raise Problem(400,"Thao tác không hợp lệ")
 rows=call(conditional,"PATCH",payload,token,"return=representation")
 if not rows:raise Problem(409,"Phiên bản đã thay đổi; không ghi đè")
 return {"project":rows[0]}
class handler(BaseHTTPRequestHandler):
 def set_session(self,t):
  for name,val,age in ((ACCESS,t["access_token"],min(int(t.get("expires_in",3600)),3600)),(REFRESH,t["refresh_token"],604800)):
   self.cookies.append(f"{name}={val}; Path=/api/cloud; Max-Age={age}; Secure; HttpOnly; SameSite=Strict")
 def clear_session(self):
  for n in (ACCESS,REFRESH):self.cookies.append(f"{n}=; Path=/api/cloud; Max-Age=0; Secure; HttpOnly; SameSite=Strict")
 def do_POST(self):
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

"""One explicitly approved Windows installer; never enumerate CI artifacts."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from threading import Lock
import time
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPOSITORY="hungle2006/AI-powered-writing-office-for-journalism"
WEB="https://github.com/"+REPOSITORY
API="https://api.github.com/repos/"+REPOSITORY
CACHE_SECONDS=300
MAX_PAGE=1

class Problem(Exception):
 def __init__(self,status,message):super().__init__(message);self.status=status

class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def _text(value,limit=180):
 return value if isinstance(value,str) and len(value)<=limit and not any(ord(c)<32 for c in value) else None

def _number(value):
 return value if type(value) is int and 0<=value<=2**63-1 else None

def _id(value):
 return value if type(value) is int and 0<value<=2**63-1 else None

def _sha(value):
 return value if isinstance(value,str) and re.fullmatch(r"[a-fA-F0-9]{40}",value) else None

def _date(value):
 if not isinstance(value,str) or len(value)>40:return None
 try:
  parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
  if parsed.tzinfo is None:return None
  return parsed.astimezone(timezone.utc).isoformat().replace("+00:00","Z")
 except (ValueError,OverflowError):return None

def _epoch(value):
 parsed=_date(value)
 return datetime.fromisoformat(parsed.replace("Z","+00:00")).timestamp() if parsed else None

def _stamp(now):return datetime.fromtimestamp(now,timezone.utc).isoformat().replace("+00:00","Z")

def _release_url(value,tag,name):
 if not isinstance(value,str) or len(value)>2000 or not value.startswith("https://github.com/") or any(c.isspace() for c in value) or not tag or not name:return None
 try:
  parsed=urlsplit(value)
  if (parsed.scheme!="https" or parsed.netloc!="github.com" or parsed.query or parsed.fragment
      or parsed.username or parsed.password):return None
  prefix="/"+REPOSITORY+"/releases/download/"
  if not parsed.path.startswith(prefix):return None
  segments=parsed.path[len(prefix):].split("/")
  if len(segments)!=2:return None
  decoded=[unquote(segment) for segment in segments]
  if decoded!=[tag,name] or any(segment in (".","..") or "/" in segment or "\\" in segment for segment in decoded):return None
  return value
 except ValueError:return None


PIN=json.loads((Path(__file__).resolve().parent/"desktop-release.json").read_text(encoding="utf-8"))

def fetch_metadata():
 """One fixed public release endpoint; do not follow redirects or accept user URLs."""
 request=Request(API+"/releases/tags/"+PIN["tag"],headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"AI-Writing-Office-Desktop/2.0"},method="GET")
 try:
  with build_opener(NoRedirect()).open(request,timeout=5) as response:
   if response.headers.get_content_type()!="application/json":raise Problem(502,"GitHub trả dữ liệu không hợp lệ")
   raw=response.read(2_000_001)
   if len(raw)>2_000_000:raise Problem(502,"Phản hồi GitHub vượt giới hạn")
   return json.loads(raw)
 except HTTPError as error:
  code=error.code;error.close()
  raise Problem(503 if code in (403,429) else 502,"Chưa xác minh được bộ cài Desktop trên GitHub") from None
 except (URLError,TimeoutError,OSError):raise Problem(503,"Tạm thời không kết nối được GitHub") from None
 except (ValueError,TypeError):raise Problem(502,"GitHub trả dữ liệu không hợp lệ") from None

def selected_installer(release):
 p=PIN
 if not isinstance(release,dict) or release.get("id")!=p["release_id"] or release.get("tag_name")!=p["tag"] or release.get("target_commitish")!=p["commit"] or release.get("draft") is not False:
  raise Problem(503,"Bản Desktop được duyệt chưa xác minh được")
 assets=release.get("assets")
 if not isinstance(assets,list) or len(assets)>100:raise Problem(502,"Metadata bộ cài không hợp lệ")
 matches=[a for a in assets if isinstance(a,dict) and a.get("id")==p["asset_id"]]
 if len(matches)!=1:raise Problem(503,"Không tìm thấy bộ cài Desktop được duyệt")
 a=matches[0]
 url=_release_url(a.get("browser_download_url"),p["tag"],p["name"])
 if (a.get("name")!=p["name"] or a.get("state")!="uploaded" or a.get("size")!=p["size_bytes"] or a.get("digest")!="sha256:"+p["sha256"] or url!=p["download_url"] or not p["name"].endswith("_x64-setup.exe")):
  raise Problem(503,"Bộ cài không khớp bản được duyệt; đã khóa tải")
 return {"id":"release-"+str(p["asset_id"]),"source":"release","status":"available","name":p["name"],"version":p["version"],"platform":p["platform"],"commit":p["commit"],"run_id":p["run_id"],"created_at":_date(release.get("published_at")),"size_bytes":p["size_bytes"],"digest":"sha256:"+p["sha256"],"download_url":url,"requires_github_login":False,"signed":p["signed"],"clean_machine_verified":p["clean_machine_verified"]}

class Catalog:
 def __init__(self,fetcher=fetch_metadata,clock=time.time):
  self.fetcher=fetcher;self.clock=clock;self.lock=Lock();self.entry=None;self.until=0
 def list(self,page=1):
  if type(page) is not int or page!=1:raise Problem(400,"Chỉ có một bản Desktop hiện hành")
  with self.lock:
   now=self.clock()
   if now<self.until:
    if self.entry is None:raise Problem(503,"Chưa xác minh được bộ cài Desktop")
    return deepcopy(self.entry)
   self.entry=None;self.until=now+60
   try:item=selected_installer(self.fetcher())
   except Problem:raise
   except Exception:raise Problem(503,"Chưa xác minh được bộ cài Desktop") from None
   self.entry={"schema":"office.downloads.v2","repository":REPOSITORY,"checked_at":_stamp(now),"items":[item],"warnings":[],"page":1,"has_more":False}
   self.until=now+CACHE_SECONDS
   return deepcopy(self.entry)

_catalog=Catalog()

def dispatch_downloads(data,session,bridge,*,catalog=None):
 if not isinstance(data,dict) or data.get("action")!="downloads_list":raise Problem(400,"Thao tác tải xuống không hợp lệ")
 if not isinstance(session,str) or not session or len(session)>512:raise Problem(401,"Cần đăng nhập")
 identity=bridge("status",token_hash=session)
 user=identity.get("user") if isinstance(identity,dict) else None
 if not isinstance(user,dict) or not _text(user.get("id"),128):raise Problem(401,"Cần đăng nhập")
 page=data.get("page",1)
 if type(page) is not int or page!=1:raise Problem(400,"Chỉ có một bản Desktop hiện hành")
 return (catalog or _catalog).list(page)

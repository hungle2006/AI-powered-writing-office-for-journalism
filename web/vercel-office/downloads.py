"""Authenticated catalog of public build metadata; never proxies or executes binaries."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import json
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
MAX_PAGE=10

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

def fetch_metadata(section,page):
 """Only these fixed GitHub metadata endpoints are reachable; no credential forwarded."""
 paths={"releases":"releases?per_page=30","artifacts":"actions/artifacts?per_page=100","runs":"actions/runs?per_page=100"}
 if section not in paths or type(page) is not int or not 1<=page<=MAX_PAGE:raise Problem(400,"Trang tải xuống không hợp lệ")
 request=Request(API+"/"+paths[section]+"&page="+str(page),headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"AI-Writing-Office-Downloads/1.0"},method="GET")
 try:
  with build_opener(NoRedirect()).open(request,timeout=5) as response:
   if response.headers.get_content_type()!="application/json":raise Problem(502,"GitHub trả dữ liệu không hợp lệ")
   raw=response.read(2_000_001)
   if len(raw)>2_000_000:raise Problem(502,"Danh mục GitHub vượt giới hạn")
   return json.loads(raw)
 except HTTPError as error:
  code=error.code;error.close()
  if code in (403,429):raise Problem(503,"GitHub từ chối hoặc đang giới hạn truy cập; hãy thử lại sau") from None
  raise Problem(502,"Chưa đọc được danh mục GitHub") from None
 except (URLError,TimeoutError,OSError):raise Problem(503,"Tạm thời không kết nối được GitHub") from None
 except (ValueError,TypeError):raise Problem(502,"GitHub trả dữ liệu không hợp lệ") from None

def _list(response,key,limit):
 values=response if key is None else response.get(key) if isinstance(response,dict) else None
 if not isinstance(values,list) or len(values)>limit or any(not isinstance(item,dict) for item in values):raise Problem(502,"Danh mục GitHub không đúng định dạng")
 return values

def normalize(releases,artifacts,runs,now,page):
 items=[];run_rows=[];by_run={};warnings=[]
 for run in runs:
  run_id=_id(run.get("id"))
  if not run_id:continue
  row={"id":run_id,"name":_text(run.get("name")),"commit":_sha(run.get("head_sha")),"branch":_text(run.get("head_branch")),"created_at":_date(run.get("created_at")),"status":_text(run.get("status"),40) or "unknown","conclusion":_text(run.get("conclusion"),40),"details_url":WEB+"/actions/runs/"+str(run_id)}
  by_run[run_id]=row;run_rows.append(row)
 for release in releases:
  if release.get("draft") is not False:continue
  release_id=_id(release.get("id"));tag=_text(release.get("tag_name"));assets=release.get("assets")
  if not release_id or not tag or not isinstance(assets,list) or len(assets)>100:
   warnings.append("Một bản phát hành có metadata thiếu hoặc vượt giới hạn.");continue
  for asset in assets:
   if not isinstance(asset,dict):continue
   asset_id=_id(asset.get("id"));name=_text(asset.get("name"))
   if not asset_id or not name:continue
   url=_release_url(asset.get("browser_download_url"),tag,name)
   available=asset.get("state")=="uploaded" and url is not None
   items.append({"id":"release-"+str(asset_id),"source":"release","name":name,"version":tag,"commit":_sha(release.get("target_commitish")),"commit_ref":_text(release.get("target_commitish")),"branch":None,"created_at":_date(release.get("published_at")) or _date(asset.get("created_at")),"expires_at":None,"status":"available" if available else "unavailable","download_url":url if available else None,"details_url":WEB+"/releases","size_bytes":_number(asset.get("size")),"requires_github_login":False,"prerelease":release.get("prerelease") is True,"digest":asset.get("digest") if isinstance(asset.get("digest"),str) and re.fullmatch(r"sha256:[a-fA-F0-9]{64}",asset["digest"]) else None,"run_status":None,"run_conclusion":None})
 for artifact in artifacts:
  artifact_id=_id(artifact.get("id"));name=_text(artifact.get("name"));workflow=artifact.get("workflow_run")
  if not artifact_id or not name or not isinstance(workflow,dict):continue
  run_id=_id(workflow.get("id"));run=by_run.get(run_id,{})
  expires=_date(artifact.get("expires_at"));expiration=_epoch(expires)
  expired=artifact.get("expired") is True or expiration is not None and expiration<=now
  available=artifact.get("expired") is False and expiration is not None and expiration>now and run_id is not None
  details=WEB+"/actions/runs/"+str(run_id) if run_id else WEB+"/actions"
  items.append({"id":"artifact-"+str(artifact_id),"source":"artifact","name":name,"version":None,"commit":_sha(workflow.get("head_sha")) or run.get("commit"),"commit_ref":None,"branch":_text(workflow.get("head_branch")) or run.get("branch"),"created_at":_date(artifact.get("created_at")),"expires_at":expires,"status":"expired" if expired else "available" if available else "unavailable","download_url":details+"/artifacts/"+str(artifact_id) if available else None,"details_url":details,"size_bytes":_number(artifact.get("size_in_bytes")),"requires_github_login":True,"prerelease":True,"digest":artifact.get("digest") if isinstance(artifact.get("digest"),str) and re.fullmatch(r"sha256:[a-fA-F0-9]{64}",artifact["digest"]) else None,"run_status":run.get("status","unknown"),"run_conclusion":run.get("conclusion")})
 # Public releases are the preferred download source; preserve all artifact states.
 items.sort(key=lambda item:(item["source"]!="release",item["status"]!="available",-( _epoch(item["created_at"]) or 0)))
 return {"schema":"office.downloads.v1","repository":REPOSITORY,"checked_at":_stamp(now),"cache_seconds":CACHE_SECONDS,"page":page,"items":items,"runs":run_rows,"warnings":warnings,"limited":False,"has_more":False,"stale":False}

class Catalog:
 """Bounded public-only cache. Authentication occurs before every read, including hits."""
 def __init__(self,fetcher=fetch_metadata,clock=time.time):
  self.fetcher=fetcher;self.clock=clock;self.cache=OrderedDict();self.lock=Lock()
 def list(self,page):
  with self.lock:
   now=self.clock();entry=self.cache.get(page)
   if entry and now<entry["retry_at"]:
    if entry.get("data") is None:raise Problem(503,"Danh mục GitHub tạm thời chưa sẵn sàng")
    return self._view(entry["data"],now)
   sources={};errors=[]
   with ThreadPoolExecutor(max_workers=3) as workers:
    futures={source:workers.submit(self.fetcher,source,page) for source in ("releases","artifacts","runs")}
    for source,future in futures.items():
     try:
      raw=future.result();values=_list(raw,None if source=="releases" else "artifacts" if source=="artifacts" else "workflow_runs",30 if source=="releases" else 100)
      total=None if source=="releases" else _number(raw.get("total_count"))
      sources[source]=(values,total)
     except Exception:
      errors.append(source)
   if len(errors)==3:
    if entry and entry.get("data") is not None and now-entry["stored_at"]<=3600:
     data=deepcopy(entry["data"]);data["stale"]=True;data["warnings"]=["GitHub tạm thời chưa sẵn sàng; đang hiển thị danh mục đã kiểm tra trước đó."]
     self._store(page,{"data":data,"retry_at":now+60,"stored_at":entry["stored_at"]})
     return self._view(data,now)
    self._store(page,{"data":None,"retry_at":now+60,"stored_at":now})
    raise Problem(503,"Danh mục GitHub tạm thời chưa sẵn sàng")
   data=normalize(*(sources.get(source,([],None))[0] for source in ("releases","artifacts","runs")),now,page)
   data["warnings"].extend("Chưa đọc được danh mục "+source+" từ GitHub." for source in errors)
   more=any(len(values)==(30 if source=="releases" else 100) if total is None else total>page*100 for source,(values,total) in sources.items())
   data["has_more"]=more and page<MAX_PAGE;data["limited"]=bool(errors) or more
   if more:data["warnings"].append("Danh mục còn trang tiếp theo." if page<MAX_PAGE else "Đã đạt giới hạn tra cứu; xem lịch sử đầy đủ trên GitHub.")
   self._store(page,{"data":data,"retry_at":now+(60 if errors else CACHE_SECONDS),"stored_at":now})
   return self._view(data,now)
 def _store(self,page,entry):
  self.cache[page]=entry;self.cache.move_to_end(page)
  while len(self.cache)>5:self.cache.popitem(last=False)
 def _view(self,data,now):
  result=deepcopy(data)
  for item in result["items"]:
   if item["source"]=="artifact" and (_epoch(item.get("expires_at")) or float("inf"))<=now:
    item["status"]="expired";item["download_url"]=None
  return result

_catalog=Catalog()

def dispatch_downloads(data,session,bridge,*,catalog=None):
 if not isinstance(data,dict) or data.get("action")!="downloads_list":raise Problem(400,"Thao tác tải xuống không hợp lệ")
 if not isinstance(session,str) or not session or len(session)>512:raise Problem(401,"Cần đăng nhập")
 identity=bridge("status",token_hash=session)
 user=identity.get("user") if isinstance(identity,dict) else None
 if not isinstance(user,dict) or not _text(user.get("id"),128):raise Problem(401,"Cần đăng nhập")
 page=data.get("page",1)
 if type(page) is not int or not 1<=page<=MAX_PAGE:raise Problem(400,"Trang tải xuống cần từ 1 đến 10")
 return (catalog or _catalog).list(page)

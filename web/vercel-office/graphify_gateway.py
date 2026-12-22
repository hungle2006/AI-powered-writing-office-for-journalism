"""Owner-only read of the fixed public, generated Graphify metadata branch."""
import json
import os
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError

URL="https://raw.githubusercontent.com/hungle2006/AI-powered-writing-office-for-journalism/graphify-data/website.json"
MAX=2_500_000
class Problem(Exception):
    def __init__(self,status,message):super().__init__(message);self.status=status
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):return None
_CONTROL_TEXT = re.compile(r'[\x00-\x1f\x7f]')
def valid_text(v,n):
    return isinstance(v,str) and 0<len(v)<=n and not _CONTROL_TEXT.search(v)
def valid_path(v):
    return valid_text(v,240) and (not v.startswith(("/", ".")) or v.startswith(".github/"))
def safe_path(v):
    return valid_path(v) and "\\" not in v and ":" not in v and all(x not in ("",".","..") for x in v.split("/"))
def validate(g):
    if not isinstance(g,dict) or set(g)!={"schema","commit","created_at","graphify_version","total_nodes","total_edges","nodes","edges","changed"} or g.get("schema")!="office.graphify.web.v1" or not re.fullmatch(r"[a-f0-9]{40}",g.get("commit","")):
        raise Problem(502,"Bản đồ Graphify không hợp lệ")
    n,e,c=g["nodes"],g["edges"],g["changed"]
    if not valid_text(g["created_at"],50) or not valid_text(g["graphify_version"],30) or not isinstance(n,list) or not 1<=len(n)<=20000 or not isinstance(e,list) or not 1<=len(e)<=60000 or not isinstance(c,list) or len(c)>100:
        raise Problem(502,"Bản đồ Graphify vượt giới hạn")
    for k,minimum in (("total_nodes",len(n)),("total_edges",len(e))):
        if type(g[k]) is not int or not minimum<=g[k]<=500000:raise Problem(502,"Thống kê Graphify không hợp lệ")
    for row in n:
        if not isinstance(row,list) or len(row)!=4 or not valid_text(row[0],180) or not safe_path(row[1]) or type(row[2]) is not int or not 0<=row[2]<=100000000 or type(row[3]) is not int or not -1<=row[3]<100000:
            raise Problem(502,"Nút Graphify không hợp lệ")
    for row in e:
        if not isinstance(row,list) or len(row)!=4 or type(row[0]) is not int or type(row[1]) is not int or not 0<=row[0]<len(n) or not 0<=row[1]<len(n) or row[0]==row[1] or row[2] not in ("EXTRACTED","INFERRED") or not valid_text(row[3],40):
            raise Problem(502,"Liên kết Graphify không hợp lệ")
    if not all(safe_path(p) for p in c):raise Problem(502,"Đường dẫn Graphify không hợp lệ")
    return g
def fetch_snapshot():
    try:
        req=Request(URL,headers={"User-Agent":"AI-Writing-Office/Graphify","Accept":"application/json,text/plain","Accept-Encoding":"identity"})
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=12) as r:
            raw=r.read(MAX+1)
        if len(raw)>MAX:raise Problem(502,"Bản đồ Graphify vượt giới hạn")
        return validate(json.loads(raw))
    except HTTPError as err:
        err.close()
        raise Problem(503,"GitHub chưa công bố bản đồ Graphify hoặc đang gián đoạn") from None
    except (URLError,OSError,TimeoutError):
        raise Problem(503,"Không kết nối được kho bản đồ GitHub") from None
    except (ValueError,TypeError,RecursionError):
        raise Problem(502,"Dữ liệu Graphify không hợp lệ") from None
def dispatch(data,session,bridge,owner_email,*,fetcher=None,env=None):
    if data!={"action":"graphify_snapshot"}:raise Problem(400,"Thao tác Graphify không hợp lệ")
    if not session:raise Problem(401,"Cần đăng nhập")
    state=bridge("status",token_hash=session)
    user=state.get("user") if isinstance(state,dict) else None
    if not isinstance(user,dict) or user.get("email")!=owner_email or not user.get("id"):raise Problem(403,"Chỉ chủ sở hữu được xem Graphify")
    snapshot=validate(fetcher()) if fetcher else fetch_snapshot()
    current=(os.environ if env is None else env).get("VERCEL_GIT_COMMIT_SHA","")
    return {"snapshot":snapshot,"deployment_commit":current if re.fullmatch(r"[a-f0-9]{40}",current) else None,"freshness":"match" if current==snapshot["commit"] else "different" if re.fullmatch(r"[a-f0-9]{40}",current) else "unknown"}

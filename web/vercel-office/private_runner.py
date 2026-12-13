"""Optional private, operator-owned Actions runner adapter.

Never dispatch to the public source repository or a GitHub-hosted runner.
Only a reviewed private workflow tag can be invoked. Public queries only.
The private result artifact contains at most five discovery candidates, not
documents, and expires after one day. No automatic retry or polling.
"""
import base64
import hashlib
import hmac
import io
import json
import re
import time
import zipfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.parse import urlsplit
from live_search import safe_url, get_raw, title

WORKFLOW="office-research.yml"
TAG="office-runner-v1"
MAX=128000
TICKET_TTL=1800
class RunnerProblem(Exception):
    def __init__(self,status,message):super().__init__(message);self.status=status

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def configuration(env):
    repo=env.get("OFFICE_RUNNER_PRIVATE_REPO","")
    token=env.get("OFFICE_RUNNER_GITHUB_TOKEN","")
    key=env.get("OFFICE_RUNNER_TICKET_KEY","")
    sha=env.get("OFFICE_RUNNER_REF_SHA","")
    if env.get("OFFICE_RUNNER_ENABLED")!="1" or env.get("OFFICE_RUNNER_OWNED_COMPUTE_CONFIRMED")!="1":
        raise RunnerProblem(503,"Private research runner chưa bật")
    if (not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}",repo)
        or repo.lower()=="hungle2006/ai-powered-writing-office-for-journalism"
        or len(token)<20 or len(token)>300 or not re.fullmatch(r"[0-9a-f]{64}",key)
        or not re.fullmatch(r"[0-9a-f]{40}",sha)):
        raise RunnerProblem(503,"Thiếu cấu hình runner riêng tư")
    return repo,token,bytes.fromhex(key),sha

def api(repo,token,path,method="GET",payload=None,redirect=False):
    headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json",
             "X-GitHub-Api-Version":"2026-03-10","User-Agent":"AIWritingOffice/1.0"}
    body=None
    if payload is not None:
        headers["Content-Type"]="application/json"
        body=json.dumps(payload,separators=(",",":")).encode()
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(Request("https://api.github.com/repos/"+repo+path,headers=headers,data=body,method=method),timeout=8) as response:
            if response.status!=200:raise RunnerProblem(502,"GitHub không trả mã job xác định")
            raw=response.read(MAX+1)
            if len(raw)>MAX:raise RunnerProblem(502,"Phản hồi runner vượt giới hạn")
            return json.loads(raw)
    except HTTPError as exc:
        if redirect and exc.code==302:return exc.headers.get("Location","")
        raise RunnerProblem(429 if exc.code==429 else 502,"GitHub từ chối yêu cầu runner") from None
    except (URLError,OSError,ValueError,RecursionError):
        raise RunnerProblem(503,"Không xác định được kết quả gọi runner; không tự thử lại") from None

def checked(env,transport=api):
    repo,token,key,sha=configuration(env)
    info=transport(repo,token,"")
    if not isinstance(info,dict) or info.get("private") is not True or info.get("visibility")!="private" or str(info.get("full_name","")).lower()!=repo.lower():
        raise RunnerProblem(403,"Chỉ chấp nhận repository runner riêng tư")
    tag=transport(repo,token,"/git/ref/tags/"+TAG)
    obj=tag.get("object",{}) if isinstance(tag,dict) else {}
    if not isinstance(obj,dict) or obj.get("type")!="commit" or obj.get("sha")!=sha:
        raise RunnerProblem(409,"Phiên bản runner đã thay đổi")
    wf=transport(repo,token,"/actions/workflows/"+WORKFLOW)
    if not isinstance(wf,dict) or wf.get("path")!=".github/workflows/"+WORKFLOW or wf.get("state")!="active" or type(wf.get("id")) is not int:
        raise RunnerProblem(503,"Workflow runner chưa khả dụng")
    return repo,token,key,sha,wf["id"]

def seal(obj,key):
    raw=json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")+"."+hmac.new(key,raw,hashlib.sha256).hexdigest()

def unseal(ticket,key,owner,repo,sha,now):
    try:
        if not isinstance(ticket,str) or len(ticket)>1800:raise ValueError()
        b,sig=ticket.split(".")
        raw=base64.urlsafe_b64decode(b+"="*((-len(b))%4))
        if not hmac.compare_digest(hmac.new(key,raw,hashlib.sha256).hexdigest(),sig):raise ValueError()
        data=json.loads(raw)
        if (set(data)!={"owner","repo","sha","run","query_sha256","expires"} or
            data["owner"]!=owner or data["repo"]!=repo or data["sha"]!=sha or
            type(data["run"]) is not int or data["run"]<1 or type(data["expires"]) is not int or data["expires"]<=now):
            raise ValueError()
        return data
    except (ValueError,TypeError,KeyError,UnicodeError):
        raise RunnerProblem(403,"Mã job không hợp lệ hoặc đã hết hạn") from None

def query_valid(q):
    return isinstance(q,str) and 1<=len(q)<=180 and q==q.strip() and not any(ord(c)<32 or ord(c)==127 or 0xd800<=ord(c)<=0xdfff for c in q)

def download(location):
    p=urlsplit(location)
    host=p.hostname or ""
    if p.scheme!="https" or p.username or p.password or p.port not in (None,443) or not (host.endswith(".blob.core.windows.net") or host.endswith(".actions.githubusercontent.com")):
        raise RunnerProblem(502,"Đích tải kết quả không được phép")
    try:return get_raw(location,{"Accept":"application/zip, application/octet-stream","Accept-Encoding":"identity","User-Agent":"AIWritingOffice/1.0"},limit=MAX,media_types=("application/zip","application/octet-stream","application/x-zip-compressed"))[0]
    except Exception:raise RunnerProblem(502,"Không tải được kết quả riêng tư") from None

def decode_result(raw,expected_hash):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries=z.infolist()
            if len(entries)!=1 or entries[0].filename!="result.json" or entries[0].file_size>MAX:raise ValueError()
            data=json.loads(z.read(entries[0]))
        if (not isinstance(data,dict) or set(data)!={"schema","query_sha256","results"} or
            data["schema"]!="office.private-runner-discovery.v1" or data["query_sha256"]!=expected_hash
            or not isinstance(data["results"],list) or len(data["results"])>5):raise ValueError()
        results=[]
        for row in data["results"]:
            if not isinstance(row,dict) or set(row)!={"title","url"} or not title(row["title"]) or safe_url(row["url"])!=row["url"]:raise ValueError()
            results.append({"title":title(row["title"]),"url":row["url"],"verification":"discovery_only_not_evidence"})
        return results
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,zipfile.BadZipFile,RecursionError):
        raise RunnerProblem(502,"Kết quả runner không đúng hợp đồng") from None

def dispatch(action,data,owner,env,transport=api,fetch_archive=download,clock=time.time,claim=None):
    if action=="search_runner_status":
        if set(data)!={"action"}:raise RunnerProblem(400,"Tham số không hợp lệ")
        if env.get("OFFICE_RUNNER_ENABLED")!="1":return {"enabled":False}
        repo,token,key,sha,wf=checked(env,transport)
        return {"enabled":True,"destination":repo,"mode":"private_owned_runner","storage":"temporary_candidate_artifact"}
    common={"action","expected_owner","consent"}
    if data.get("expected_owner")!=owner or data.get("consent") is not True:raise RunnerProblem(409,"Cần xác nhận tài khoản và yêu cầu")
    if action=="search_runner_start":
        if set(data)!=common|{"query","destination"} or not query_valid(data.get("query")):
            raise RunnerProblem(400,"Chỉ gửi từ khóa công khai tối đa 180 ký tự")
        repo,token,key,sha,wf=checked(env,transport)
        if data["destination"]!=repo:raise RunnerProblem(409,"Đích runner đã thay đổi")
        # Check existing active runs before dispatch; workflow concurrency also limits running jobs.
        runs=transport(repo,token,"/actions/workflows/"+WORKFLOW+"/runs?per_page=10")
        if not isinstance(runs,dict) or not isinstance(runs.get("workflow_runs"),list):raise RunnerProblem(502,"Không xác định được hàng đợi")
        if any(x.get("status")!="completed" for x in runs["workflow_runs"]):raise RunnerProblem(409,"Runner đang có tác vụ; không gửi trùng")
        # The upstream list is advisory. Only a committed, owner-scoped D1 claim
        # authorizes the POST. Never release it on ambiguous GitHub responses.
        if claim is None:raise RunnerProblem(503,"Chưa có khóa điều phối runner")
        if claim() is not True:raise RunnerProblem(409,"Tài khoản đã giữ lượt gửi runner; kiểm tra GitHub trước khi thử lại")
        r=transport(repo,token,"/actions/workflows/"+WORKFLOW+"/dispatches","POST",{"ref":TAG,"inputs":{"query":data["query"]}})
        run=r.get("workflow_run_id") if isinstance(r,dict) else None
        if type(run)is not int or run<1:raise RunnerProblem(502,"Không xác định được mã job; không tự gửi lại")
        expires=int(clock())+TICKET_TTL
        ticket=seal({"owner":owner,"repo":repo,"sha":sha,"run":run,
                     "query_sha256":hashlib.sha256(data["query"].encode()).hexdigest(),"expires":expires},key)
        return {"status":"queued","ticket":ticket,"run_id":run,"expires_at":expires}
    if action!="search_runner_result" or set(data)!=common|{"ticket"}:raise RunnerProblem(400,"Tham số không hợp lệ")
    repo,token,key,sha=configuration(env)
    t=unseal(data["ticket"],key,owner,repo,sha,int(clock()))
    repo,token,key,sha,wf=checked(env,transport)
    run=t["run"];r=transport(repo,token,"/actions/runs/"+str(run))
    if not isinstance(r,dict) or r.get("id")!=run or r.get("head_sha")!=sha or r.get("workflow_id")!=wf or r.get("event")!="workflow_dispatch" or r.get("run_attempt")!=1:
        raise RunnerProblem(409,"Job không khớp phiên bản được duyệt")
    state=r.get("status")
    if state!="completed":
        public_state={"queued":"queued","requested":"queued","waiting":"preparing",
                      "pending":"preparing","in_progress":"running"}.get(state,"unknown") if isinstance(state,str) else "unknown"
        return {"status":public_state,"run_id":run}
    conclusion=r.get("conclusion")
    if conclusion=="cancelled":return {"status":"cancelled","run_id":run}
    if conclusion=="timed_out":return {"status":"expired","run_id":run}
    if conclusion in ("failure","startup_failure","action_required","skipped","stale","neutral"):
        return {"status":"failed","run_id":run}
    if conclusion!="success":return {"status":"unknown","run_id":run}
    artifacts=transport(repo,token,"/actions/runs/"+str(run)+"/artifacts?per_page=10")
    rows=artifacts.get("artifacts") if isinstance(artifacts,dict) else None
    if not isinstance(rows,list):raise RunnerProblem(502,"Không xác định được kết quả")
    matching=[x for x in rows if x.get("name")=="office-result" and x.get("expired") is False and type(x.get("id")) is int and type(x.get("size_in_bytes")) is int and 0<x["size_in_bytes"]<=MAX]
    if len(matching)!=1:raise RunnerProblem(502,"Không có đúng một kết quả hợp lệ")
    location=transport(repo,token,"/actions/artifacts/"+str(matching[0]["id"])+"/zip",redirect=True)
    return {"status":"completed","run_id":run,"results":decode_result(fetch_archive(location),t["query_sha256"]),"storage":"temporary_candidate_artifact"}

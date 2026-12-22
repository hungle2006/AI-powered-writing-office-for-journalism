"""Opt-in same-origin Office Search bridge. No crawler writes or model calls."""
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
import re
import sys
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

from office_canonical_json import utf8 as encoded
from office_diagnostics import log_failure

ACTIONS=frozenset(("search_status","search_query","search_read","search_research","search_live_status","search_live","search_live_read","search_runner_status","search_runner_start","search_runner_result","search_runner_cancel","search_runner_recover"))
HEX=re.compile(r"[a-f0-9]{64}")
HOST=re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}")
MAX_RESPONSE=256000
WORKER_USER_AGENT="AI-Writing-Office-Native-Search/1.0"

class Problem(Exception):
    def __init__(self,status,message):
        super().__init__(message)
        self.status=status

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def configuration(env):
    url=env.get("OFFICE_SEARCH_URL","")
    token=env.get("OFFICE_SEARCH_TOKEN","")
    access_id=env.get("OFFICE_SEARCH_ACCESS_ID","")
    access_secret=env.get("OFFICE_SEARCH_ACCESS_SECRET","")
    try:
        p=urlsplit(url)
        valid=(p.scheme=="https" and p.hostname and HOST.fullmatch(p.hostname)
               and p.netloc==p.hostname and not p.path and not p.query and not p.fragment
               and not p.hostname.endswith((".local",".internal",".localhost",".test",".invalid")))
    except ValueError:
        valid=False
    if not valid or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",token):
        raise Problem(503,"Search Server chưa được cấu hình")
    mode=env.get("OFFICE_SEARCH_TRANSPORT","cloudflare-access")
    if mode=="workers-dev":
        if not re.fullmatch(r"ai-writing-office-native-search\.[a-z0-9-]+\.workers\.dev",p.hostname):
            raise Problem(503,"Search Worker chưa được cấu hình")
        # The dedicated Worker validates this separate credential before querying D1.
        return url,{"Authorization":"Bearer "+token,"Accept":"application/json",
                    "User-Agent":WORKER_USER_AGENT}
    if mode!="cloudflare-access":
        raise Problem(503,"Cấu hình kết nối Search không hợp lệ")
    # Require a dedicated Access service credential for the remote route.
    if not all(re.fullmatch(r"[A-Za-z0-9._-]{16,256}",v) for v in (access_id,access_secret)):
        raise Problem(503,"Search Access chưa được cấu hình")
    return url,{"Authorization":"Bearer "+token,"CF-Access-Client-Id":access_id,
                "CF-Access-Client-Secret":access_secret,"Accept":"application/json"}

def upstream(url,headers,path,payload):
    body=encoded(payload) if payload is not None else None
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(Request(url+path,data=body,
            headers={**headers,"Content-Type":"application/json"},method="POST" if body is not None else "GET"),timeout=8) as r:
            if r.status!=200 or r.headers.get_content_type()!="application/json":
                raise Problem(502,"Search Server trả phản hồi không hợp lệ")
            raw=r.read(MAX_RESPONSE+1)
            if len(raw)>MAX_RESPONSE:
                raise Problem(502,"Phản hồi Search quá lớn")
            return json.loads(raw)
    except HTTPError as exc:
        print(f"native_search: upstream_http_status={exc.code}", file=sys.stderr)
        raise Problem(429 if exc.code==429 else 502,"Search Server từ chối yêu cầu") from None
    except (URLError,OSError,ValueError,RecursionError):
        raise Problem(503,"Không kết nối được Search Server") from None

_INVALID_BOUNDED_TEXT = re.compile(r'[\x00-\x08\x0b-\x1f\ud800-\udfff]')

def bounded_text(value,size):
    return isinstance(value,str) and 0<len(value)<=size and not _INVALID_BOUNDED_TEXT.search(value)

def source(row,limit,with_id=False):
    keys={"id","url","title","excerpt","offset","body_sha256","raw_sha256","fetched_at","verification"}
    if with_id:keys.add("evidence_id")
    if (not isinstance(row,dict) or set(row)!=keys or
        not all(isinstance(row[k],str) and HEX.fullmatch(row[k]) for k in ("id","body_sha256","raw_sha256"))
        or not bounded_text(row["url"],2048) or not bounded_text(row["title"],2048)
        or not isinstance(row["excerpt"],str) or len(row["excerpt"])>limit
        or type(row["offset"]) is not int or not 0<=row["offset"]<=100000
        or not bounded_text(row["fetched_at"],64) or row["verification"]!="retrieved_not_fact_verified"):
        raise ValueError("invalid source")
    p=urlsplit(row["url"])
    if p.scheme!="https" or not p.hostname or p.username is not None or p.password is not None or p.port not in (None,443):
        raise ValueError("invalid source URL")
    if with_id and row["evidence_id"]!="web-"+row["id"][:24]+"-"+str(row["offset"]):
        raise ValueError("invalid evidence id")
    return row

def validate(action,result,payload):
    if not isinstance(result,dict) or len(encoded(result))>MAX_RESPONSE:
        raise ValueError("invalid result")
    if action=="search_status":
        if set(result)!={"pages","frontier","scope"} or type(result["pages"])is not int or result["pages"]<0 or not isinstance(result["frontier"],dict) or not bounded_text(result["scope"],200):
            raise ValueError("invalid status")
        if any(k not in ("pending","done","denied","error") or type(v)is not int or v<0 for k,v in result["frontier"].items()):
            raise ValueError("invalid frontier")
    elif action=="search_query":
        if set(result)!={"results","scope"} or not isinstance(result["results"],list) or len(result["results"])>payload["args"]["limit"] or not bounded_text(result["scope"],200):
            raise ValueError("invalid search")
        for row in result["results"]:source(row,800)
    elif action=="search_read":
        row=source(result,payload["args"]["length"])
        if row["id"]!=payload["args"]["id"] or row["offset"]!=payload["args"]["offset"]:
            raise ValueError("wrong source")
    elif action=="search_research":
        if set(result)!={"packet","sha256"} or not isinstance(result["sha256"],str) or not HEX.fullmatch(result["sha256"]):
            raise ValueError("invalid packet")
        packet=result["packet"]
        if not isinstance(packet,dict) or set(packet)!={"schema","query","sources","notice"} or packet["schema"]!="office.web-evidence.v1" or packet["query"]!=payload["query"] or not bounded_text(packet["notice"],500) or not isinstance(packet["sources"],list) or len(packet["sources"])>payload["limit"]:
            raise ValueError("invalid evidence")
        if not hmac.compare_digest(hashlib.sha256(encoded(packet)).hexdigest(),result["sha256"]):
            raise ValueError("packet digest mismatch")
        for row in packet["sources"]:source(row,700,True)
    return result

def dispatch(data,session,bridge,owner_for,env=os.environ,transport=upstream):
    action=data.get("action")
    if action not in ACTIONS:
        raise Problem(400,"Thao tác Search không hợp lệ")
    owner=owner_for(bridge,session)
    if action in ("search_runner_status","search_runner_start","search_runner_result","search_runner_cancel","search_runner_recover"):
        def claim():
            receipt=bridge("research_runner_claim",token_hash=session,expected_owner=owner)
            if not isinstance(receipt,dict) or set(receipt)!={"claimed"} or type(receipt["claimed"]) is not bool:
                raise Problem(502,"Không xác minh được khóa điều phối runner")
            return receipt["claimed"]
        def journal(operation,**fields):
            return bridge("research_runner_checkpoint_"+operation,token_hash=session,expected_owner=owner,**fields)
        return dispatch_runner(action,data,owner,env,claim=claim,journal=journal)
    if action in ("search_live_status","search_live","search_live_read"):
        return dispatch_live(action,data,owner,env,
            ncbi_permit=lambda: ncbi_lease(bridge,session,owner),
            browser_permit=lambda: browser_lease(bridge,session,owner))
    if env.get("OFFICE_SEARCH_ENABLED")!="1":
        if action=="search_status":return {"enabled":False}
        raise Problem(503,"Search chưa được bật")
    try:
        owners={str(uuid.UUID(v.strip())) for v in env.get("OFFICE_SEARCH_OWNERS","").split(",") if v.strip()}
    except ValueError:
        raise Problem(503,"Cấu hình quyền Search không hợp lệ") from None
    if owner not in owners:
        raise Problem(403,"Tài khoản chưa được cấp quyền Search")
    if action=="search_status":
        if set(data)!={"action"}:raise Problem(400,"Tham số không hợp lệ")
        path,payload="/v1/status",None
    else:
        # Explicit transfer of public query or snapshot reference, no project text or session.
        if data.get("expected_owner")!=owner or data.get("consent") is not True:
            raise Problem(409,"Cần xác nhận đúng tài khoản và dữ liệu gửi Search")
        common={"action","expected_owner","consent"}
        if action in ("search_query","search_research"):
            if not common|{"query"}<=data.keys()<=common|{"query","limit"}:
                raise Problem(400,"Tham số không hợp lệ")
            query=data["query"]
            maximum=5 if action=="search_research" else 20
            limit=data.get("limit",5)
            if not bounded_text(query,300) or not query.strip() or any(ord(c)<32 for c in query) or type(limit)is not int or not 1<=limit<=maximum:
                raise Problem(400,"Truy vấn hoặc giới hạn không hợp lệ")
            args={"query":query,"limit":limit}
            if action=="search_research":path,payload="/v1/research",args
            else:path,payload="/v1/tools/execute",{"name":"web_search","args":args}
        else:
            if not common|{"id"}<=data.keys()<=common|{"id","offset","length"}:
                raise Problem(400,"Tham số không hợp lệ")
            sid,offset,length=data["id"],data.get("offset",0),data.get("length",1200)
            if not isinstance(sid,str) or not HEX.fullmatch(sid) or type(offset)is not int or not 0<=offset<=100000 or type(length)is not int or not 1<=length<=4000:
                raise Problem(400,"Phạm vi nguồn không hợp lệ")
            path,payload="/v1/tools/execute",{"name":"web_read","args":{"id":sid,"offset":offset,"length":length}}
    url,headers=configuration(env)
    result=transport(url,headers,path,payload)
    try:result=validate(action,result,payload)
    except (ValueError,TypeError,UnicodeError,RecursionError):
        raise Problem(502,"Search Server trả dữ liệu không hợp lệ") from None
    return {"enabled":True,**result}

@contextmanager
def ncbi_lease(bridge,session,owner):
    nonce=uuid.uuid4().hex
    args={"token_hash":session,"expected_owner":owner,"nonce":nonce}
    receipt=bridge("ncbi_pmc_lease_claim",**args)
    if not isinstance(receipt,dict) or set(receipt)!={"claimed"} or type(receipt["claimed"]) is not bool:
        raise Problem(502,"Không xác minh được quyền tải NCBI PMC")
    if not receipt["claimed"]:raise Problem(429,"NCBI PMC đang xử lý một tài liệu; không tự gửi lại")
    try:
        yield
    finally:
        try:bridge("ncbi_pmc_lease_finish",**args)
        except Exception:
            # A lost release leaves the bounded lease held, with no retry.
            log_failure("search_ncbi_release_unconfirmed")


@contextmanager
def browser_lease(bridge,session,owner):
    args={"token_hash":session,"expected_owner":owner,"nonce":uuid.uuid4().hex}
    receipt=bridge("browser_run_arxiv_claim",**args)
    if not isinstance(receipt,dict) or set(receipt)!={"claimed"} or type(receipt["claimed"]) is not bool:
        raise Problem(502,"Không xác minh được quyền chạy Browser Run")
    if not receipt["claimed"]:raise Problem(429,"Browser Run đang giới hạn tần suất hoặc đã hết lượt hôm nay")
    try:
        yield
    finally:
        try:bridge("browser_run_arxiv_finish",**args)
        except Exception:log_failure("search_browser_release_unconfirmed")


def dispatch_live(action,data,owner,env,ncbi_permit=None,browser_permit=None):
    import live_search
    providers=live_search.configured(env)
    if not providers:
        if action=="search_live_status" and set(data)=={"action"}:return {"enabled":False}
        raise Problem(503,"Live Search chưa được bật")
    try:
        owners={str(uuid.UUID(v.strip())) for v in env.get("OFFICE_SEARCH_OWNERS","").split(",") if v.strip()}
    except ValueError:raise Problem(503,"Cấu hình quyền Search không hợp lệ") from None
    if owner not in owners:raise Problem(403,"Tài khoản chưa được cấp quyền Search")
    if action=="search_live_status":
        if set(data)!={"action"}:raise Problem(400,"Tham số không hợp lệ")
        from live_retrieval import archive_configured
        from ncbi_pmc_oai import FLAG as NCBI_FLAG
        from browser_run_arxiv import available as browser_ready
        return {"enabled":True,"providers":providers,"storage":"none",
                **({"archive_read":True} if archive_configured(env) else {}),
                **({"ncbi_pmc_read":True} if env.get(NCBI_FLAG)=="1" else {}),
                **({"arxiv_browser_read":True} if browser_ready(owner,env) else {})}
    if action=="search_live_read":
        if set(data)!={"action","expected_owner","consent","target"} or data.get("expected_owner")!=owner or data.get("consent") is not True:
            raise Problem(409,"Cần duyệt chính xác tài liệu công khai")
        try:
            target=data["target"]
            if isinstance(target,str) and target.startswith("arxiv-browser:"):
                from browser_run_arxiv import read
                return read(target,owner,env,browser_permit)
            if isinstance(target,str) and target.startswith("pmc-ncbi:"):
                from datetime import datetime,timezone
                from ncbi_pmc_oai import read
                receipt=read(target.removeprefix("pmc-ncbi:"),env,ncbi_permit)
                return {"schema":"office.live-read.v1","target":target,"receipt":receipt,
                        "retrieved_at":datetime.now(timezone.utc).isoformat(),"storage":"none","ai_calls":0}
            return live_search.read_public(target,env)
        except live_search.Unavailable as exc:raise Problem(429 if exc.code=="http_429" else 503,"Nguồn chưa khả dụng: "+exc.code) from None
        except (ValueError,KeyError,TypeError,OSError):raise Problem(502,"Không đọc được nguồn đã chọn") from None
        except Exception as exc:
            from scientific_runtime import EngineProblem
            if isinstance(exc,EngineProblem):raise Problem(exc.status,str(exc)) from None
            raise
    fields={"action","expected_owner","consent","query","providers","limit"}
    requested=data.get("providers")
    sends_render=isinstance(requested,list) and live_search.RENDER_PROVIDER in requested
    if sends_render:fields.add("render_consent")
    if (set(data)!=fields or data.get("expected_owner")!=owner or data.get("consent") is not True
        or (sends_render and data.get("render_consent") is not True)):
        raise Problem(409,"Cần xác nhận đúng truy vấn và tài khoản")
    try:return live_search.search(data["query"],data["providers"],data["limit"],env)
    except ValueError:raise Problem(400,"Truy vấn hoặc danh sách nguồn đã thay đổi") from None

def dispatch_runner(action,data,owner,env,claim=None,journal=None):
    import private_runner
    try:owners={str(uuid.UUID(v.strip())) for v in env.get("OFFICE_SEARCH_OWNERS","").split(",") if v.strip()}
    except ValueError:raise Problem(503,"Cấu hình quyền Search không hợp lệ") from None
    if owner not in owners:raise Problem(403,"Tài khoản chưa được cấp quyền Search")
    def journal_call(operation,**fields):
        try:return journal(operation,**fields)
        except Problem as exc:raise private_runner.RunnerProblem(exc.status,"Không xác minh được checkpoint runner") from None
    try:return private_runner.dispatch(action,data,owner,env,claim=claim,journal=journal_call if journal else None)
    except private_runner.RunnerProblem as exc:raise Problem(exc.status,str(exc)) from None

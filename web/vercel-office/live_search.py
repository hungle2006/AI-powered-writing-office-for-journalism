"""Zero-corpus public discovery. Results are transient metadata, not evidence.

No database, cache, model, arbitrary URL fetch, redirect or automatic retry.
The operator configures the exact optional SearXNG HTTPS endpoint; only the
fixed provider endpoints below can receive approved public search terms.
"""
import http.client
import ipaddress
import os
import json
import re
import socket
import ssl
_SSL_CONTEXT=ssl.create_default_context()
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode, urlsplit, quote
from datetime import datetime, timezone

from scientific_search import europepmc_rows

MAX_BYTES=512_000
RENDER_PROVIDER="searxng_render"
RENDER_DISCOVERY="https://ai-writing-office-searxng-pilot.onrender.com/v1/discovery"
RENDER_HEALTH="https://ai-writing-office-searxng-pilot.onrender.com/healthz"
RENDER_TOKEN=re.compile(r"[0-9a-f]{64}")
RENDER_ARTICLE=re.compile(r"https://arxiv\.org/abs/(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[A-Za-z]{2})?/[0-9]{7})(?:v[1-9][0-9]*)?")


def render_enabled(env):
    token=env.get("OFFICE_LIVE_RENDER_SEARCH_TOKEN","")
    return (env.get("OFFICE_LIVE_RENDER_SEARCH_ENABLED")=="1"
            and isinstance(token,str) and bool(RENDER_TOKEN.fullmatch(token)))

def origin(value):
    if not isinstance(value,str) or not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)+",value):
        raise ValueError("Expected an operator-controlled public HTTPS origin")
    host=urlsplit(value).hostname
    if host.endswith((".local",".internal",".test",".invalid",".localhost")):
        raise ValueError("Private origin")
    return value

def configured(env):
    if env.get("OFFICE_LIVE_SEARCH_ENABLED")!="1":
        return []
    result=["crossref","europepmc","wikipedia"]
    if env.get("OFFICE_LIVE_OPENALEX_KEYLESS")=="1":
        result.append("openalex")
    if env.get("OFFICE_LIVE_DOAJ_ENABLED")=="1":
        result.append("doaj")
    if env.get("OFFICE_LIVE_MARGINALIA_NONCOMMERCIAL")=="1":
        result.append("marginalia")
    if env.get("OFFICE_LIVE_SEARXNG_FREE_CONFIRMED")=="1":
        try: origin(env.get("OFFICE_LIVE_SEARXNG_ORIGIN",""))
        except ValueError: pass
        else: result.append("searxng")
    if render_enabled(env):result.append(RENDER_PROVIDER)
    return result

def request_for(provider,query,limit,env):
    headers={"User-Agent":"AIWritingOffice/1.0 (public research discovery)","Accept":"application/json","Accept-Encoding":"identity"}
    if provider=="crossref":
        endpoint="https://api.crossref.org/works"
        args={"query.bibliographic":query,"rows":limit,"select":"DOI,title,published"}
    elif provider=="europepmc":
        endpoint="https://www.ebi.ac.uk/europepmc/webservices/rest/search"
        args={"query":query,"format":"json","resultType":"lite","pageSize":limit}
    elif provider=="wikipedia":
        endpoint="https://vi.wikipedia.org/w/api.php"
        args={"action":"query","list":"search","srsearch":query,"srlimit":limit,"srprop":"","format":"json","formatversion":2}
    elif provider=="openalex":
        endpoint="https://api.openalex.org/works"
        args={"search":query,"per_page":limit,"select":"id,doi,display_name"}
    elif provider=="doaj":
        from scientific_runtime import EngineProblem, REGISTRY_ENDPOINTS, doaj_title_path
        try:
            path=doaj_title_path(query,limit)
        except EngineProblem:
            raise Unavailable("query_not_supported") from None
        return REGISTRY_ENDPOINTS["doaj"]+path,headers
    elif provider=="marginalia":
        endpoint="https://api2.marginalia-search.com/search"
        args={"query":query,"count":limit,"nsfw":1}
        headers["API-Key"]="public"
    elif provider=="searxng":
        endpoint=origin(env["OFFICE_LIVE_SEARXNG_ORIGIN"])+"/search"
        args={"q":query,"format":"json","safesearch":1}
    else: raise ValueError("Unknown provider")
    return endpoint+"?"+urlencode(args),headers

EUROPE_PMC_SEARCH_IDLE_SECONDS=15

TIMEOUT_PHASES=frozenset(("dns","tcp_connect","tls_handshake","request_write","response_headers","response_body"))

class Unavailable(Exception):
    def __init__(self,code,timeout_phase=None):
        self.code=code
        self.timeout_phase=timeout_phase if code=="network_timeout" and timeout_phase in TIMEOUT_PHASES else None

def doaj_idle_timeout(env=None):
    """Bound socket inactivity for DOAJ without changing other providers."""
    value=(os.environ if env is None else env).get("OFFICE_DOAJ_READ_IDLE_SECONDS","45")
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,3}",value):
        return 45
    return max(15,min(60,int(value)))

def get_raw(url,headers,*,limit=MAX_BYTES,media_types=("application/json",),archive_range=None,render_body=None):
    if not safe_url(url):raise ValueError("Invalid public HTTPS URL")
    p=urlsplit(url)
    if render_body is not None and (url!=RENDER_DISCOVERY or archive_range is not None
                                    or not isinstance(render_body,bytes) or not 1<=len(render_body)<=1024):
        raise ValueError("Invalid Render request contract")
    if any(key.lower()=="range" for key in headers):
        raise ValueError("Range must be set through the archive contract")
    if archive_range is not None:
        if (not isinstance(archive_range,tuple) or len(archive_range)!=2
            or any(type(n) is not int for n in archive_range)):
            raise ValueError("Invalid archive byte range")
        offset,size=archive_range
        if (p.netloc!="data.commoncrawl.org" or p.query or p.fragment
            or not re.fullmatch(r"/crawl-data/CC-MAIN-20[0-9]{2}-[0-9]{2}/segments/[0-9]{13}\.[0-9]{1,4}/warc/CC-MAIN-[0-9]{14}-[0-9]{14}-[0-9]{5}\.warc\.gz",p.path)
            or not 0<=offset<100_000_000_000 or not 0<size<=MAX_BYTES or size!=limit):
            raise ValueError("Invalid archive byte range")
        end=offset+size-1
        headers={**headers,"Range":f"bytes={offset}-{end}"}
    json_discovery=media_types==("application/json",) and archive_range is None
    doaj_discovery=(json_discovery and p.netloc=="doaj.org" and p.path.startswith("/api/v4/search/articles/"))
    europe_pmc_discovery=(json_discovery and p.netloc=="www.ebi.ac.uk"
                          and p.path=="/europepmc/webservices/rest/search")
    report_phase=doaj_discovery or europe_pmc_discovery
    try:
        addresses=list(dict.fromkeys(x[4][0] for x in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)))
    except TimeoutError:
        if not report_phase:raise
        raise Unavailable("network_timeout","dns") from None
    if not addresses or len(addresses)>32:
        raise Unavailable("dns_denied")
    for a in addresses:
        ip=ipaddress.ip_address(a)
        if not ip.is_global or ip.is_multicast or ip.is_reserved or getattr(ip,"ipv4_mapped",None) or getattr(ip,"scope_id",None):
            raise Unavailable("dns_denied")
    class Pinned(http.client.HTTPSConnection):
        def connect(self):
            sock=None;last_err=None
            for addr in addresses:
                try:
                    sock=socket.create_connection((addr,443),timeout=self.timeout)
                    break
                except TimeoutError as exc:
                    last_err=exc
                except OSError as exc:
                    last_err=exc
            if sock is None:
                if isinstance(last_err,TimeoutError):
                    if not report_phase:raise last_err
                    raise Unavailable("network_timeout","tcp_connect") from None
                raise last_err
            try:self.sock=self._context.wrap_socket(sock,server_hostname=self.host)
            except TimeoutError:
                sock.close()
                if not report_phase:raise
                raise Unavailable("network_timeout","tls_handshake") from None
            except BaseException:sock.close();raise
    timeout=(doaj_idle_timeout() if doaj_discovery else
             EUROPE_PMC_SEARCH_IDLE_SECONDS if europe_pmc_discovery else
             75 if render_body is not None or url==RENDER_HEALTH else 5)
    conn=Pinned(p.hostname,443,timeout=timeout,context=_SSL_CONTEXT)
    try:
        try:
            if render_body is None:
                conn.request("GET",(p.path or "/")+("?" + p.query if p.query else ""),headers=headers)
            else:
                conn.request("POST",p.path,body=render_body,headers=headers)
        except TimeoutError:
            if not report_phase:raise
            raise Unavailable("network_timeout","request_write") from None
        try:
            res=conn.getresponse()
        except TimeoutError:
            if not report_phase:raise
            raise Unavailable("network_timeout","response_headers") from None
        if res.status!=(206 if archive_range is not None else 200):
            raise Unavailable("http_"+str(res.status))
        if archive_range is not None:
            ranges=res.headers.get_all("Content-Range") or []
            lengths=res.headers.get_all("Content-Length") or []
            content_range=re.fullmatch(r"bytes "+str(offset)+"-"+str(end)+r"/([1-9][0-9]{0,11})",ranges[0]) if len(ranges)==1 else None
            if not content_range or int(content_range[1])<=end or lengths!=[str(size)] or res.headers.get_all("Transfer-Encoding"):
                raise Unavailable("invalid_archive_range")
        media=res.headers.get_content_type()
        if media not in media_types or res.getheader("Content-Encoding","identity").lower()!="identity":
            raise Unavailable("invalid_media")
        try:
            raw=res.read(limit+1)
        except TimeoutError:
            if not report_phase:raise
            raise Unavailable("network_timeout","response_body") from None
        if len(raw)>limit:raise Unavailable("response_limit")
        if archive_range is not None and len(raw)!=size:raise Unavailable("truncated_archive_range")
        return raw,media,res.getheader("X-Robots-Tag",""),res.headers.get_content_charset()
    finally:conn.close()

def get_json(url,headers):
    return json.loads(get_raw(url,headers)[0])

def get_render_results(query,env):
    if not render_enabled(env):
        raise ValueError("Render search is not configured")
    # A Free instance may sleep. Only wake it when the owner explicitly opts
    # into this provider; never run an automatic warm-up or send a second query.
    try:
        health=get_raw(RENDER_HEALTH,{"Accept":"application/json","Accept-Encoding":"identity"},limit=128)[0]
        ready=json.loads(health)
        if not isinstance(ready,dict) or set(ready)!={"ready"} or ready["ready"] is not True:
            raise ValueError("Render not ready")
    except (Unavailable,OSError,ValueError,TypeError,RecursionError,http.client.HTTPException):
        raise Unavailable("render_not_ready") from None
    body=json.dumps({"query":query.strip()},ensure_ascii=False,separators=(",",":")).encode("utf-8")
    headers={"Authorization":"Bearer "+env["OFFICE_LIVE_RENDER_SEARCH_TOKEN"],
             "Content-Type":"application/json","Accept":"application/json","Accept-Encoding":"identity"}
    raw=get_raw(RENDER_DISCOVERY,headers,limit=12_000,render_body=body)[0]
    return json.loads(raw)


def title(value):
    if not isinstance(value,str):return ""
    return " ".join(value.split())[:300]

def safe_url(value):
    if not isinstance(value,str) or not 1<=len(value)<=2048 or re.search(r"[\x00-\x20\\\x7f]",value):return None
    try:
        p=urlsplit(value)
        if p.scheme!="https" or p.username is not None or p.password is not None or p.port not in (None,443) or not p.hostname:
            return None
        if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+",p.hostname) or p.hostname.endswith((".local",".internal",".test",".invalid",".localhost")):
            return None
        try:ipaddress.ip_address(p.hostname)
        except ValueError:pass
        else:return None
        return p._replace(fragment="").geturl()
    except ValueError:return None

def doi_url(value):
    if not isinstance(value,str) or len(value)>250 or not re.fullmatch(r"10\.\d{4,9}/[^\s<>]+",value):return None
    return "https://doi.org/"+quote(value.lower(),safe="/")

def candidates(provider,data,limit):
    if not isinstance(data,dict) or "error" in data or "errMsg" in data:raise ValueError("invalid response")
    if provider==RENDER_PROVIDER and (
        set(data)!={"schema","engine","verification","results"} or
        data["schema"]!="office.render-searxng-pilot.v1" or data["engine"]!="arxiv" or
        data["verification"]!="discovery_only_not_evidence"):
        raise ValueError("Invalid Render discovery receipt")
    if provider=="crossref":rows=data["message"]["items"]
    elif provider=="europepmc":rows=europepmc_rows(data,limit)
    elif provider=="wikipedia":rows=data["query"]["search"]
    else:rows=data["results"]
    if not isinstance(rows,list) or (provider==RENDER_PROVIDER and len(rows)>5):
        raise ValueError("invalid rows")
    out=[]
    for row in rows[:limit]:
        if not isinstance(row,dict):continue
        name=row.get("title")
        if provider=="crossref":
            name=name[0] if isinstance(name,list) and name else None
            url=doi_url(row.get("DOI"))
        elif provider=="europepmc":
            url=doi_url(row.get("doi"))
            pmcid=row.get("pmcid")
            if not url and isinstance(pmcid,str) and re.fullmatch(r"PMC[1-9][0-9]{0,9}",pmcid):
                url="https://europepmc.org/articles/"+pmcid
            # A PubMed citation is a discovery link, never a full-text target.
            pmid=row.get("pmid")
            if (not url and row.get("source")=="MED" and isinstance(pmid,str)
                    and row.get("id")==pmid and re.fullmatch(r"[1-9][0-9]{0,9}",pmid)):
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        elif provider=="wikipedia":
            pageid=row.get("pageid")
            url="https://vi.wikipedia.org/?curid="+str(pageid) if type(pageid)is int and pageid>0 else None
        elif provider=="doaj":
            from scientific_runtime import doaj_item
            item=doaj_item(row)
            if item is None:continue
            name=item["title"][0]
            url=doi_url(item["DOI"])
        elif provider==RENDER_PROVIDER:
            value=row.get("url")
            url=value if isinstance(value,str) and RENDER_ARTICLE.fullmatch(value) else None
        elif provider=="openalex":
            name=row.get("display_name")
            value=row.get("doi")
            url=doi_url(value.removeprefix("https://doi.org/")) if isinstance(value,str) else None
            work=row.get("id")
            if not url and isinstance(work,str) and re.fullmatch(r"https://openalex.org/W[1-9][0-9]{0,15}",work):url=work
        else:
            value=row.get("url")
            # An Atom record may identify the canonical arXiv article with an HTTP ID.
            if provider=="searxng" and isinstance(value,str) and re.fullmatch(r"http://arxiv\.org/abs/(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[A-Za-z]{2})?/[0-9]{7})(?:v[1-9][0-9]*)?",value):
                value="https"+value[4:]
            url=safe_url(value)
        if url and title(name):
            entry={"title":title(name),"url":url,"provider":provider,"verification":"discovery_only_not_evidence"}
            if provider=="europepmc":
                pmcid=row.get("pmcid")
                if isinstance(pmcid,str) and re.fullmatch(r"PMC[1-9][0-9]{0,9}",pmcid):
                    entry["read_target"]="pmc:"+pmcid
            elif provider=="wikipedia":
                entry["read_target"]="wiki:"+str(pageid)
            elif provider in ("marginalia","searxng"):
                entry["read_target"]="web:"+url
            out.append(entry)
    return out

def search(query,providers,limit,env,transport=get_json):
    enabled=configured(env)
    default=[provider for provider in enabled if provider!=RENDER_PROVIDER]
    if (not isinstance(query,str) or not 1<=len(query.strip())<=180
        or any(ord(c)<32 or ord(c)==127 or 0xd800<=ord(c)<=0xdfff for c in query)
        or type(limit)is not int or not 1<=limit<=5
        or not isinstance(providers,list) or not providers or providers not in (enabled,default)):
        raise ValueError("Approve the exact enabled providers and public query")
    def one(provider):
        try:
            if provider==RENDER_PROVIDER:
                data=get_render_results(query,env)
            else:
                url,headers=request_for(provider,query,limit,env)
                data=transport(url,headers)
            rows=candidates(provider,data,limit)
            return {"provider":provider,"status":"ok","count":len(rows)},rows
        except Unavailable as exc:
            failure={"provider":provider,"status":exc.code,"count":0}
            if provider in ("doaj","europepmc") and exc.code=="network_timeout" and exc.timeout_phase in TIMEOUT_PHASES:
                failure["timeout_phase"]=exc.timeout_phase
            return failure,[]
        except socket.gaierror:
            status="dns_unavailable"
        except TimeoutError:
            status="network_timeout"
        except ssl.SSLError:
            status="tls_failed"
        except (ValueError,KeyError,TypeError,RecursionError,http.client.HTTPException):
            status="invalid_response"
        except OSError:
            status="network_unavailable"
        # Expose only fixed categories; exception text can contain request or network details.
        return {"provider":provider,"status":status,"count":0},[]
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        responses=list(pool.map(one,providers))
    # Reciprocal rank fusion: merge exact canonical URLs; never treat agreement as fact verification.
    merged={}
    read_targets={}
    for _,rows in responses:
        seen=set()
        for row in rows:
            key=row["url"]
            # Only distinct URLs take a rank position. Check every admitted
            # row for conflicting registry IDs, even when it has no vote.
            if row.get("read_target"):
                read_targets.setdefault(key,set()).add(row["read_target"])
            if key in seen:continue
            seen.add(key)
            item=merged.setdefault(key,{"title":row["title"],"url":key,"providers":[],"score":0.0,
                                       "verification":"discovery_only_not_evidence"})
            item["providers"].append(row["provider"])
            item["score"]+=1/(60+len(seen))
    ranked=sorted(merged.values(),key=lambda x:(-x["score"],x["url"]))[:15]
    for row in ranked:
        row.pop("score")
        targets=read_targets.get(row["url"],())
        direct=[target for target in targets if target.startswith(("pmc:","wiki:"))]
        if len(direct)>1:
            # Keep the title and citation link. Neither a conflicting ID nor
            # a generic web result is a safe automatic read suggestion.
            row["read_target_status"]="conflicting_read_targets"
        elif direct:
            row["read_target"]=direct[0]
        elif targets:
            # All generic routes carry the same exact URL used by this key.
            row["read_target"]="web:"+row["url"]
    return {"schema":"office.live-discovery.v1","query":query,"providers":[s for s,_ in responses],
            "results":ranked,"retrieved_at":datetime.now(timezone.utc).isoformat(),
            "storage":"none","ai_calls":0}

def read_target(value):
    if not isinstance(value,str) or len(value)>2060 or ":" not in value:
        raise ValueError("Choose an exact public source")
    kind,ident=value.split(":",1)
    if kind=="wiki" and re.fullmatch(r"[1-9][0-9]{0,11}",ident):return kind,ident
    if kind=="pmc" and re.fullmatch(r"PMC[1-9][0-9]{0,9}",ident):return kind,ident
    if kind in ("web","archive") and safe_url(ident)==ident and "*" not in ident:return kind,ident
    if kind=="oa" and doi_url(ident):return kind,ident
    if kind=="warc":
        from live_retrieval import parse_archive_ident
        parse_archive_ident(ident)
        return kind,ident
    raise ValueError("Invalid public read target")

def read_public(target,env,transport=get_json,oa_retrieve=None):
    """A separately approved read; no general URL fetch or document store."""
    kind,ident=read_target(target)
    if kind in ("web","archive","oa","warc"):
        from live_retrieval import retrieve
        receipt=retrieve(kind,ident,env)
        return {"schema":"office.live-read.v1","target":target,"receipt":receipt,"retrieved_at":datetime.now(timezone.utc).isoformat(),"storage":"none","ai_calls":0}
    if kind=="wiki":
        import hashlib
        url="https://vi.wikipedia.org/w/api.php?"+urlencode({"action":"query","prop":"extracts","pageids":ident,"explaintext":1,"exintro":1,"exchars":1200,"format":"json","formatversion":2})
        data=transport(url,{"Accept":"application/json","Accept-Encoding":"identity","User-Agent":"AIWritingOffice/1.0 (public page excerpt)"})
        pages=data["query"]["pages"]
        if not isinstance(pages,list) or len(pages)!=1 or pages[0].get("pageid")!=int(ident):
            raise ValueError("Wikipedia page mismatch")
        row=pages[0]
        excerpt=row.get("extract")
        if not isinstance(excerpt,str) or not excerpt.strip() or len(excerpt)>1500 or not title(row.get("title")):
            raise ValueError("No bounded text extract")
        receipt={"url":"https://vi.wikipedia.org/?curid="+ident,"title":title(row["title"]),"excerpt":excerpt,
                 "excerpt_sha256":hashlib.sha256(excerpt.encode()).hexdigest(),"license_note":"Wikipedia attribution and applicable CC BY-SA terms; check the source page.",
                 "verification":"retrieved_not_fact_verified"}
    else:
        if env.get("OFFICE_SCIENTIFIC_ENABLED")!="1" or env.get("OFFICE_SCIENTIFIC_OA_FULLTEXT_ENABLED")!="1":
            raise Unavailable("oa_fulltext_disabled")
        if oa_retrieve is None:
            from scientific_fulltext import retrieve as oa_retrieve
        data=oa_retrieve({"pmcid":ident,"approved_public_value":ident,"section_start":1,"section_count":1},env=env)
        document=data["document"]
        if document["pmcid"]!=ident or not data["matches"]:raise ValueError("OA document mismatch")
        receipt={"url":document["url"],"title":document["title"],"excerpt":data["matches"][0]["text"],
                 "document_sha256":document["document_sha256"],"raw_sha256":document["raw_sha256"],
                 "license_url":document["license_url"],"verification":"retrieved_not_fact_verified"}
    return {"schema":"office.live-read.v1","target":target,"receipt":receipt,"retrieved_at":datetime.now(timezone.utc).isoformat(),"storage":"none","ai_calls":0}

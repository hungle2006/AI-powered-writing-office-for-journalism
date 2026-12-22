"""Stateless, explicit public URL reads and lookup-only archive/OA discovery.

All outbound requests use the existing pinned HTTPS transport. No redirects,
cookies, user headers, browser egress, document cache or database.
"""
import hashlib
import json
import re
import time
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlencode, quote, urlsplit
from live_search import safe_url, get_raw, get_json, doi_url, title as bounded_title, Unavailable

UA="AIWritingOffice"
HEADERS={"User-Agent":UA+"/1.0 (explicit public source retrieval)","Accept-Encoding":"identity"}
SKIP={"script","style","noscript","template","svg","nav","header","footer","aside","form","iframe","object"}
# Preserve cell boundaries even when adjacent tags have no whitespace.
TEXT_BREAKS=dict.fromkeys(("p","div","article","section","h1","h2","h3","h4","li","br","tr","blockquote"),"\n") | {"td":" ","th":" "}

PUBLICATION_DATE=re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2}))?")
UNSAFE_BYLINE=re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069<>]")

def declared_date(value):
    if not PUBLICATION_DATE.fullmatch(value):return None
    try:
        return datetime.fromisoformat(value.replace("Z","+00:00")).date().isoformat()
    except ValueError:
        return None

class TextPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip=[];self.parts=[];self.titles=[];self.in_title=False;self.denied=False
        self.in_head=False
        self.authors=[]
        self.dates=set()
    def collect_meta(self,attrs):
        name=(attrs.get("name") or "").lower()
        prop=(attrs.get("property") or "").lower()
        value=attrs.get("content") or ""
        if name in ("author","citation_author") and len(self.authors)<8:
            if len(value)<=160 and not UNSAFE_BYLINE.search(value):
                author=" ".join(value.split())
                if author and author not in self.authors:self.authors.append(author)
        if (name=="citation_publication_date" or prop=="article:published_time") and len(self.dates)<2:
            date=declared_date(value.strip())
            if date:self.dates.add(date)
    def publication_metadata(self):
        if not self.authors and not self.dates:return None
        return {"authors":self.authors,"published_date":next(iter(self.dates)) if len(self.dates)==1 else None,
                "published_date_conflict":len(self.dates)>1,"verification":"page_declared_not_verified"}
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="head":self.in_head=True
        if tag=="body":self.in_head=False
        if tag=="meta" and self.in_head and not self.skip:self.collect_meta(a)
        if tag=="meta" and (a.get("name") or "").lower() in ("robots",UA.lower()):
            self.denied |= bool(set(re.findall(r"[a-z]+",(a.get("content") or "").lower())) & {"noindex","noarchive","none","nosnippet"})
        if tag in SKIP:self.skip.append(tag)
        if tag=="title":self.in_title=True
        if tag in TEXT_BREAKS and not self.skip:self.parts.append(TEXT_BREAKS[tag])
    def handle_endtag(self,tag):
        if tag=="head":self.in_head=False
        if tag in self.skip:del self.skip[len(self.skip)-1-self.skip[::-1].index(tag):]
        if tag=="title":self.in_title=False
        if tag in TEXT_BREAKS and not self.skip:self.parts.append(TEXT_BREAKS[tag])
    def handle_data(self,value):
        if self.in_title:self.titles.append(value)
        elif not self.skip:self.parts.append(value)

def literal_robots_delay(raw,path,*,max_delay=5):
    """RFC 9309 group and precedence handling for the supported literal subset.

    Return a bounded pause. A pattern can be ignored only if its literal
    prefix cannot match. Potentially applicable patterns and unknown encodings
    still stop the read; they never fall back to a permissive match.
    """
    try:
        lines=raw.decode("utf-8-sig").splitlines()
    except UnicodeError:
        raise Unavailable("robots_requires_review") from None
    groups=[]
    agents=set()
    rules=[]
    saw_path_rule=False
    for line in lines:
        key,sep,value=line.split("#",1)[0].partition(":")
        if not sep:continue
        key,value=key.strip().lower(),value.strip()
        if key=="user-agent":
            if saw_path_rule:
                groups.append((agents,rules))
                agents,rules=set(),[]
                saw_path_rule=False
            if value:agents.add(value.lower())
        elif agents and key in ("allow","disallow","crawl-delay","request-rate"):
            rules.append((key,value))
            if key in ("allow","disallow"):saw_path_rule=True
    if agents:groups.append((agents,rules))
    applicable=[group for agents,group in groups if UA.lower() in agents]
    if not applicable:applicable=[group for agents,group in groups if "*" in agents]

    delay=1
    best=None
    # Do not guess how an origin decodes or normalizes an ambiguous path.
    if re.search(r"[^!-~]|%|(?:^|/)\.{1,2}(?:/|\?|$)",path):
        raise Unavailable("robots_requires_review")
    for group in applicable:
        for key,value in group:
            if not value:continue
            if key in ("allow","disallow"):
                if not value.startswith("/") or re.search(r"[^!-~]|[%\\]",value):
                    raise Unavailable("robots_requires_review")
                # RFC 9309 §2.2.3: neither wildcard nor end anchor changes
                # the literal prefix. Do not try to rank applicable globs.
                prefix=re.split(r"[*$]",value,maxsplit=1)[0]
                if prefix!=value:
                    plain_path,query_separator,_=path.partition("?")
                    if (re.fullmatch(r"[A-Za-z0-9._~/-]+",plain_path)
                        and not query_separator and "//" not in plain_path
                        and not {".",".."} & set(plain_path.split("/"))
                        and not plain_path.startswith(prefix)):
                        continue
                    raise Unavailable("robots_requires_review")
                if path.startswith(value):
                    rank=(len(value),key=="allow")
                    best=max(best,rank) if best is not None else rank
            elif key=="crawl-delay":
                if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,3})?",value):
                    raise Unavailable("robots_requires_review")
                delay=max(delay,float(value))
            elif key=="request-rate":
                rate=re.fullmatch(r"([1-9][0-9]{0,5})/([1-9][0-9]{0,5})",value)
                if not rate:raise Unavailable("robots_requires_review")
                delay=max(delay,int(rate[2])/int(rate[1]))
    if best is not None and not best[1]:raise Unavailable("robots_denied")
    if delay>max_delay:raise Unavailable("crawl_delay_requires_review")
    return delay

def checked_robots(url,raw_transport,sleep=time.sleep):
    parsed=urlsplit(url)
    root="https://"+parsed.netloc
    try:
        raw,_,_,_=raw_transport(root+"/robots.txt",{**HEADERS,"Accept":"text/plain"},limit=64_000,media_types=("text/plain",))
    except Unavailable as exc:
        if exc.code not in ("http_404","http_410"):raise
        raw=b"User-agent: *\nAllow: /"
    path=(parsed.path or "/")+("?" + parsed.query if parsed.query else "")
    sleep(literal_robots_delay(raw,path))

def web_read(url,raw_transport=get_raw,sleep=time.sleep,*,archive_access_check=False):
    if safe_url(url)!=url:raise ValueError("Invalid URL")
    checked_robots(url,raw_transport,sleep)
    raw,media,directive,charset=raw_transport(url,{**HEADERS,"Accept":"text/html,text/plain,application/xhtml+xml"},limit=512_000,media_types=("text/html","text/plain","application/xhtml+xml"))
    return static_excerpt(url,raw,media,directive,charset,archive_access_check=archive_access_check)

def static_excerpt(url,raw,media,directive,charset,*,archive_access_check=False):
    if set(re.findall(r"[a-z]+",directive.lower())) & {"noindex","noarchive","none","nosnippet"}:
        raise Unavailable("robots_directive_denied")
    charset=(charset or "utf-8").lower()
    if charset not in ("utf-8","utf8","us-ascii","iso-8859-1","windows-1252","windows-1258"):
        raise Unavailable("unsupported_encoding")
    decoded=raw.decode(charset,errors="replace")
    metadata=None
    if media=="text/plain":
        title=url;body=decoded
    else:
        parser=TextPage();parser.feed(decoded);parser.close()
        if parser.denied:raise Unavailable("robots_directive_denied")
        metadata=parser.publication_metadata()
        title=" ".join(" ".join(parser.titles).split())[:300] or url
        body="\n".join(" ".join(line.split()) for line in "".join(parser.parts).splitlines() if line.strip())
    if re.search(r"verify (?:that )?you are human|checking your browser|access denied|just a moment|captcha|subscribe to continue|sign in to continue",title+" "+body[:500],re.I):
        raise Unavailable("access_requires_review")
    if archive_access_check and (re.search(r'"isAccessibleForFree"\s*:\s*(?:false|"false")',decoded,re.I)
        or re.search(r"verify (?:that )?you are human|checking your browser|access denied|subscribe to continue|sign in to continue|subscriber.only|đăng nhập để đọc|chỉ dành cho thuê bao",body,re.I)):
        raise Unavailable("access_requires_review")
    if len(body.strip())<80:raise Unavailable("dynamic_or_empty_page")
    excerpt=body[:1200]
    return {"title":title,"url":url,"excerpt":excerpt,"raw_sha256":hashlib.sha256(raw).hexdigest(),
            "excerpt_sha256":hashlib.sha256(excerpt.encode()).hexdigest(),"offset":0,
            "verification":"retrieved_not_fact_verified","method":"public_static_http",
            **({"publication_metadata":metadata} if metadata else {}),
            "license_note":"Public accessibility is not a reuse license; review rights before retaining or publishing."}

ARCHIVE_COLLECTION=r"CC-MAIN-20[0-9]{2}-(?:0[1-9]|[1-4][0-9]|5[0-3])"
ARCHIVE_ROWS=20
ARCHIVE_COMPRESSED_LIMIT=512_000
ARCHIVE_HTML_TYPES=("text/html","application/xhtml+xml","text/plain")
ARCHIVE_FILE_TAIL=r"/segments/[0-9]{13}\.[0-9]{1,4}/warc/CC-MAIN-[0-9]{14}-[0-9]{14}-[0-9]{5}\.warc\.gz"

def capture_timestamp(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{14}",value):
        return None
    try:
        datetime.strptime(value,"%Y%m%d%H%M%S")
    except ValueError:
        return None
    return value

def capture_pointer(row,index):
    """Validate an index-provided pointer without requesting or exposing it."""
    path=row.get("filename")
    offset,length=row.get("offset"),row.get("length")
    digest=row.get("digest")
    if (not isinstance(path,str) or not re.fullmatch(r"crawl-data/"+re.escape(index)+ARCHIVE_FILE_TAIL,path)
        or not isinstance(offset,str) or not re.fullmatch(r"0|[1-9][0-9]{0,10}",offset)
        or not isinstance(length,str) or not re.fullmatch(r"[1-9][0-9]{0,5}",length)
        or not isinstance(digest,str) or not re.fullmatch(r"[A-Z2-7]{32}",digest)
        or row.get("mime") not in ARCHIVE_HTML_TYPES
        or row.get("mime-detected",row.get("mime")) not in ARCHIVE_HTML_TYPES):
        return None
    size=int(length)
    if size>ARCHIVE_COMPRESSED_LIMIT:return None
    return path,int(offset),size,digest

def archive_configured(env):
    """Only explicitly reviewed complete public paths qualify, never origin wildcards."""
    raw=env.get("OFFICE_LIVE_WARC_REVIEWED_URLS","")
    if (env.get("OFFICE_LIVE_WEB_READ_ENABLED")!="1" or env.get("OFFICE_LIVE_WARC_ENABLED")!="1"
        or not isinstance(raw,str) or len(raw)>12_000):
        return frozenset()
    urls=raw.splitlines()
    if not 1<=len(urls)<=10:return frozenset()
    if any(not value or safe_url(value)!=value or "*" in value or "?" in value or len(value)>1990 for value in urls):
        return frozenset()
    return frozenset(urls)

def parse_archive_ident(ident):
    index,sep,remainder=ident.partition(":")
    stamp,sep2,url=remainder.partition(":")
    if (not sep or not sep2 or not re.fullmatch(ARCHIVE_COLLECTION,index)
        or not capture_timestamp(stamp) or not url or safe_url(url)!=url or "?" in url or "*" in url):
        raise ValueError("Choose the exact archive collection, UTC timestamp and source")
    return index,stamp,url

def archive_index_captures(url,index,raw_transport,stamp=None):
    if not isinstance(index,str) or not re.fullmatch(ARCHIVE_COLLECTION,index):raise ValueError("Invalid index")
    if not isinstance(url,str) or safe_url(url)!=url or "*" in url:raise ValueError("Exact URL required")
    args={"url":url,"matchType":"exact","output":"json","filter":"status:200","pageSize":1}
    if stamp is not None:args.update({"from":stamp,"to":stamp})
    endpoint="https://index.commoncrawl.org/"+index+"-index?"+urlencode(args)
    try:
        raw,_,_,_=raw_transport(endpoint,{**HEADERS,"Accept":"application/json,application/x-ndjson,text/plain"},limit=256_000,media_types=("application/json","application/x-ndjson","text/plain"))
    except Unavailable as exc:
        if exc.code=="http_404":raw=b""
        else:raise
    captures={}
    lines=raw.splitlines()
    if stamp is not None and len(lines)>ARCHIVE_ROWS:
        raise Unavailable("warc_capture_not_confirmed")
    for line in lines[:ARCHIVE_ROWS]:
        if not line.strip():continue
        try:
            row=json.loads(line)
        except RecursionError:
            raise ValueError("Invalid capture record") from None
        if not isinstance(row,dict):raise ValueError("Invalid capture record")
        if row.get("url")!=url or row.get("status")!="200":continue
        row_stamp=capture_timestamp(row.get("timestamp"))
        if row_stamp and (stamp is None or stamp==row_stamp):
            # More than one distinct pointer at the same time is ambiguous.
            captures.setdefault(row_stamp,set()).add(capture_pointer(row,index))
    return captures

def archive_lookup(url,json_transport=get_json,raw_transport=get_raw,env=None):
    if not isinstance(url,str) or safe_url(url)!=url or "*" in url:raise ValueError("Exact URL required")
    collections=json_transport("https://index.commoncrawl.org/collinfo.json",{**HEADERS,"Accept":"application/json"})
    if not isinstance(collections,list) or not collections or not isinstance(collections[0],dict):
        raise ValueError("No valid collection")
    index=collections[0].get("id")
    captures=archive_index_captures(url,index,raw_transport)
    dates=sorted(captures,reverse=True)
    selected=next((stamp for stamp in dates if len(captures[stamp])==1 and None not in captures[stamp]),None)
    note=f"{index}: {len(dates)} mốc chụp khớp URL trong phần chỉ mục đã kiểm tra."
    if selected:
        note+=f" Mốc HTML/văn bản phù hợp nhất trong phần đã kiểm tra: {selected} (UTC)."
    if selected and url in archive_configured(env or {}):
        note+=f" Mã để duyệt đọc riêng: warc:{index}:{selected}:{url}"
    note+=" Chỉ mới tra cứu chỉ mục; chưa tải hoặc đọc bản lưu."
    return {"title":"Tra cứu bản lưu Common Crawl","url":url,"excerpt":note,
            "verification":"lookup_only_not_evidence","method":"common_crawl_index",
            "archive":{"collection":index,"exact_capture_count":len(dates),"latest_candidate_utc":selected}}

def archive_read(ident,env,raw_transport=get_raw,sleep=time.sleep):
    from archive_record import ArchiveRecordError, decode_response
    allowed=archive_configured(env)
    if not allowed:raise Unavailable("warc_read_disabled")
    index,stamp,url=parse_archive_ident(ident)
    if url not in allowed:raise Unavailable("warc_source_not_reviewed")
    # Never use an archive to get around access restrictions on the current source.
    web_read(url,raw_transport,sleep,archive_access_check=True)
    pointers=archive_index_captures(url,index,raw_transport,stamp).get(stamp,set())
    if len(pointers)!=1 or None in pointers:raise Unavailable("warc_capture_not_confirmed")
    name,offset,size,digest=next(iter(pointers))
    media=("application/gzip","application/x-gzip","application/octet-stream")
    compressed,_,_,_=raw_transport("https://data.commoncrawl.org/"+name,
                                {**HEADERS,"Accept":", ".join(media)},limit=size,media_types=media,archive_range=(offset,size))
    try:
        record=decode_response(compressed,target=url,timestamp=stamp,cdx_digest=digest)
    except ArchiveRecordError:
        raise Unavailable("warc_record_not_confirmed") from None
    receipt=static_excerpt(url,record.body,record.media_type,"",record.charset,archive_access_check=True)
    return {**receipt,"method":"common_crawl_warc","verification":"archived_excerpt_not_fact_verified",
            "archive":{"collection":index,"capture_utc":record.timestamp,"record_id":record.record_id},
            "license_note":"Đoạn trích từ bản lưu; chưa xác minh nội dung hoặc quyền tái sử dụng."}


def unpaywall(doi,env,json_transport=get_json):
    from scientific_runtime import doi as canonical_doi, EngineProblem
    email=env.get("OFFICE_LIVE_UNPAYWALL_CONTACT","")
    if not isinstance(email,str) or not re.fullmatch(r"[^\s@]{1,100}@[^\s@]{1,150}\.[A-Za-z]{2,24}",email):raise Unavailable("unpaywall_contact_not_configured")
    try:
        if canonical_doi(doi)!=doi.lower():raise ValueError("Invalid exact DOI")
    except (EngineProblem,AttributeError):
        raise ValueError("Invalid exact DOI") from None
    endpoint="https://api.unpaywall.org/v2/"+quote(doi,safe="/")+"?"+urlencode({"email":email})
    data=json_transport(endpoint,{**HEADERS,"Accept":"application/json"})
    if (not isinstance(data,dict) or not isinstance(data.get("doi"),str)
        or data["doi"].lower()!=doi.lower() or type(data.get("is_oa")) is not bool):
        raise ValueError("Invalid Open Access response")
    is_oa=data["is_oa"]
    location=data.get("best_oa_location")
    candidate=None
    if is_oa and isinstance(location,dict):
        # The generic url may point directly at a PDF. This step presents only
        # an explicit landing-page candidate; it never resolves or fetches it.
        landing=safe_url(location.get("url_for_landing_page"))
        if (landing and "*" not in landing and len("web:"+landing)<=2060
            and not urlsplit(landing).path.lower().endswith(".pdf")
            and landing!=safe_url(location.get("url_for_pdf"))):
            license_name=location.get("license")
            if not isinstance(license_name,str) or not re.fullmatch(
                r"cc0|cc-by(?:-nc)?(?:-sa|-nd)?|public-domain|implied-oa",license_name
            ):
                license_name=None
            version=location.get("version")
            if version not in ("submittedVersion","acceptedVersion","publishedVersion"):version=None
            candidate={"url":landing,"read_target":"web:"+landing,"reported_license":license_name,
                       "version":version}
    note="Unpaywall báo có bản truy cập mở." if is_oa else "Unpaywall không báo có bản truy cập mở."
    if candidate:
        note+="\nGiấy phép do Unpaywall báo: "+(candidate["reported_license"] or "chưa rõ")+"."
        if candidate["version"]:note+="\nPhiên bản: "+candidate["version"]+"."
        note+="\nMã để duyệt đọc trang nguồn riêng: "+candidate["read_target"]
    elif is_oa:note+="\nKhông có trang nguồn HTTPS hợp lệ để đề xuất."
    note+="\nĐây là metadata, chưa đọc tài liệu và chưa xác nhận giấy phép."
    return {"title":bounded_title(data.get("title")) or "Tra cứu Open Access","url":doi_url(doi),
            "excerpt":note,"verification":"lookup_only_not_evidence","method":"unpaywall",
            "open_access":{"reported":is_oa,"candidate":candidate}}

def retrieve(kind,ident,env):
    if kind=="web":
        if env.get("OFFICE_LIVE_WEB_READ_ENABLED")!="1":raise Unavailable("web_read_disabled")
        return web_read(ident)
    if kind=="archive":return archive_lookup(ident,env=env)
    if kind=="warc":return archive_read(ident,env)
    if kind=="oa":return unpaywall(ident,env)
    raise ValueError("Unknown source")

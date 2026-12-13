"""Stateless, explicit public URL reads and lookup-only archive/OA discovery.

All outbound requests use the existing pinned HTTPS transport. No redirects,
cookies, user headers, browser egress, document cache or database.
"""
import hashlib
import json
import re
import time
from html.parser import HTMLParser
from urllib.parse import urlencode, quote, urlsplit
from urllib.robotparser import RobotFileParser
from live_search import safe_url, get_raw, get_json, doi_url, Unavailable

UA="AIWritingOffice"
HEADERS={"User-Agent":UA+"/1.0 (explicit public source retrieval)","Accept-Encoding":"identity"}
SKIP={"script","style","noscript","template","svg","nav","header","footer","aside","form","iframe","object"}
BLOCK={"p","div","article","section","h1","h2","h3","h4","li","br","tr","blockquote"}

class TextPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip=[];self.parts=[];self.titles=[];self.in_title=False;self.denied=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and (a.get("name") or "").lower() in ("robots",UA.lower()):
            self.denied |= bool(set(re.findall(r"[a-z]+",(a.get("content") or "").lower())) & {"noindex","noarchive","none","nosnippet"})
        if tag in SKIP:self.skip.append(tag)
        if tag=="title":self.in_title=True
        if tag in BLOCK and not self.skip:self.parts.append("\n")
    def handle_endtag(self,tag):
        if tag in self.skip:del self.skip[len(self.skip)-1-self.skip[::-1].index(tag):]
        if tag=="title":self.in_title=False
        if tag in BLOCK and not self.skip:self.parts.append("\n")
    def handle_data(self,value):
        if self.in_title:self.titles.append(value)
        elif not self.skip:self.parts.append(value)

def checked_robots(url,raw_transport,sleep=time.sleep):
    root="https://"+urlsplit(url).netloc
    try:
        raw,_,_,_=raw_transport(root+"/robots.txt",{**HEADERS,"Accept":"text/plain"},limit=64_000,media_types=("text/plain",))
    except Unavailable as exc:
        if exc.code not in ("http_404","http_410"):raise
        raw=b"User-agent: *\nAllow: /"
    rules=raw.decode("utf-8-sig").splitlines()
    if any(re.match(r"\s*(?:allow|disallow)\s*:",line,re.I) and any(c in line.split("#",1)[0].split(":",1)[1] for c in ("*","$")) for line in rules):
        raise Unavailable("robots_requires_review")
    robot=RobotFileParser()
    robot.parse(rules)
    if not robot.can_fetch(UA,url):raise Unavailable("robots_denied")
    rate=robot.request_rate(UA)
    delay=max(1,robot.crawl_delay(UA) or 1,rate.seconds/rate.requests if rate and rate.requests else 0)
    if delay>5:raise Unavailable("crawl_delay_requires_review")
    sleep(delay)

def web_read(url,raw_transport=get_raw,sleep=time.sleep):
    if safe_url(url)!=url:raise ValueError("Invalid URL")
    checked_robots(url,raw_transport,sleep)
    raw,media,directive,charset=raw_transport(url,{**HEADERS,"Accept":"text/html,text/plain,application/xhtml+xml"},limit=512_000,media_types=("text/html","text/plain","application/xhtml+xml"))
    if set(re.findall(r"[a-z]+",directive.lower())) & {"noindex","noarchive","none","nosnippet"}:
        raise Unavailable("robots_directive_denied")
    charset=(charset or "utf-8").lower()
    if charset not in ("utf-8","utf8","us-ascii","iso-8859-1","windows-1252","windows-1258"):
        raise Unavailable("unsupported_encoding")
    decoded=raw.decode(charset,errors="replace")
    if media=="text/plain":
        title=url;body=decoded
    else:
        parser=TextPage();parser.feed(decoded);parser.close()
        if parser.denied:raise Unavailable("robots_directive_denied")
        title=" ".join(" ".join(parser.titles).split())[:300] or url
        body="\n".join(" ".join(line.split()) for line in "".join(parser.parts).splitlines() if line.strip())
    if re.search(r"verify (?:that )?you are human|checking your browser|access denied|just a moment|captcha|subscribe to continue|sign in to continue",title+" "+body[:500],re.I):
        raise Unavailable("access_requires_review")
    if len(body.strip())<80:raise Unavailable("dynamic_or_empty_page")
    excerpt=body[:1200]
    return {"title":title,"url":url,"excerpt":excerpt,"raw_sha256":hashlib.sha256(raw).hexdigest(),
            "excerpt_sha256":hashlib.sha256(excerpt.encode()).hexdigest(),"offset":0,
            "verification":"retrieved_not_fact_verified","method":"public_static_http",
            "license_note":"Public accessibility is not a reuse license; review rights before retaining or publishing."}

def archive_lookup(url,json_transport=get_json,raw_transport=get_raw):
    if safe_url(url)!=url or "*" in url:raise ValueError("Exact URL required")
    collections=json_transport("https://index.commoncrawl.org/collinfo.json",{**HEADERS,"Accept":"application/json"})
    if not isinstance(collections,list) or not collections:raise ValueError("No collection")
    # Only a validated collection identifier is used, never an upstream-supplied URL.
    index=collections[0].get("id")
    if not isinstance(index,str) or not re.fullmatch(r"CC-MAIN-20[0-9]{2}-[0-9]{2}",index):raise ValueError("Invalid index")
    endpoint="https://index.commoncrawl.org/"+index+"-index?"+urlencode({"url":url,"matchType":"exact","output":"json","filter":"status:200","pageSize":1,"collapse":"urlkey"})
    try:
        raw,_,_,_=raw_transport(endpoint,{**HEADERS,"Accept":"application/json,application/x-ndjson,text/plain"},limit=256_000,media_types=("application/json","application/x-ndjson","text/plain"))
    except Unavailable as exc:
        if exc.code=="http_404":raw=b""
        else:raise
    captures=[]
    for line in raw.splitlines()[:20]:
        row=json.loads(line)
        if row.get("url")!=url or row.get("status")!="200":continue
        stamp=row.get("timestamp")
        if isinstance(stamp,str) and re.fullmatch(r"[0-9]{14}",stamp):captures.append(stamp)
    note="Collection "+index+"; exact URL matches: "+str(len(captures))+". "+", ".join(captures[:3])+". Archive index metadata only; no WARC was downloaded or read."
    return {"title":"Common Crawl archive lookup","url":url,"excerpt":note,"verification":"lookup_only_not_evidence","method":"common_crawl_index"}

def unpaywall(doi,env,json_transport=get_json):
    email=env.get("OFFICE_LIVE_UNPAYWALL_CONTACT","")
    if not isinstance(email,str) or not re.fullmatch(r"[^\s@]{1,100}@[^\s@]{1,150}\.[A-Za-z]{2,24}",email):raise Unavailable("unpaywall_contact_not_configured")
    if not doi_url(doi):raise ValueError("Invalid DOI")
    endpoint="https://api.unpaywall.org/v2/"+quote(doi,safe="/")+"?"+urlencode({"email":email})
    data=json_transport(endpoint,{**HEADERS,"Accept":"application/json"})
    if not isinstance(data,dict) or not isinstance(data.get("doi"),str) or data["doi"].lower()!=doi.lower():raise ValueError("DOI mismatch")
    location=data.get("best_oa_location") or {}
    candidate=safe_url(location.get("url_for_landing_page") or location.get("url")) if isinstance(location,dict) else None
    license_note=location.get("license") if isinstance(location,dict) else None
    note="Open access reported: "+("yes" if data.get("is_oa") is True else "no")+". "+("Candidate: "+candidate if candidate else "No HTTPS location returned.")+" License metadata: "+str(license_note or "unknown")[:80]+". Not retrieved full text."
    return {"title":str(data.get("title") or "Open access lookup")[:300],"url":doi_url(doi),"excerpt":note,"verification":"lookup_only_not_evidence","method":"unpaywall"}

def retrieve(kind,ident,env):
    if kind=="web":
        if env.get("OFFICE_LIVE_WEB_READ_ENABLED")!="1":raise Unavailable("web_read_disabled")
        return web_read(ident)
    if kind=="archive":return archive_lookup(ident)
    if kind=="oa":return unpaywall(ident,env)
    raise ValueError("Unknown source")

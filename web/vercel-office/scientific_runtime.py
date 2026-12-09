"""Bounded, stateless scientific tools over an authenticated project snapshot.

No LLM, model credentials, arbitrary outbound URLs, automatic retries, or writes.
Metadata is not evidence. All outputs are candidates, not publication approval.
"""
import hashlib
import json
import math
import re
import statistics
import unicodedata
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError

OPERATIONS = ("search", "evidence", "citation", "statistics", "knowledge", "review", "publication")
class EngineProblem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status

def require(ok, message):
    if not ok:
        raise EngineProblem(400, message)

def bounded(value, limit):
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit
            and not any(ord(c) < 32 and c not in "\n\t\r" for c in value), "Invalid text")
    return value.strip()

def tokens(value):
    s = unicodedata.normalize("NFC", value).casefold()
    return set(re.findall(r"[^\W_]+", s))

def fingerprint(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def registry(path):
    # Paths are constructed here only; no user-controlled host or redirect.
    request = Request("https://api.crossref.org/works" + path, headers={
        "Accept": "application/json", "User-Agent": "AIWritingOffice/1.0 (public bibliographic metadata)"})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=8) as response:
            raw = response.read(1_000_001)
    except HTTPError as e:
        raise EngineProblem(e.code if e.code in (404,429) else 502, "Crossref request failed; no retry") from None
    except (URLError, TimeoutError, OSError):
        raise EngineProblem(503, "Crossref unavailable; no retry") from None
    if len(raw) > 1_000_000:
        raise EngineProblem(502, "Registry response too large")
    try:
        message = json.loads(raw)["message"]
        if not isinstance(message, dict):
            raise ValueError()
        return message, hashlib.sha256(raw).hexdigest()
    except (ValueError, KeyError, TypeError, RecursionError):
        raise EngineProblem(502, "Invalid registry response") from None

def doi(value):
    value = bounded(value, 255)
    value = re.sub(r"^(?:https://(?:dx\.)?doi\.org/|doi:\s*)", "", value, flags=re.I)
    require(value.isascii() and re.fullmatch(r"10\.\d{4,9}/[^\s<>\"?#\\]+", value) is not None, "Invalid DOI")
    return value.lower()

def text_field(value, cap=500):
    return value[:cap] if isinstance(value, str) else ""

def metadata(item):
    if not isinstance(item, dict):
        return None
    try:
        ident = doi(item.get("DOI"))
    except EngineProblem:
        return None
    titles = item.get("title")
    title = text_field(titles[0]) if isinstance(titles, list) and titles else ""
    if not title:
        return None
    return {"doi": ident, "title": title, "url": "https://doi.org/"+quote(ident,safe="/"),
            "verification": "registry_metadata_only"}

def sources(project):
    rows = project.get("sources", [])
    require(isinstance(rows, list) and len(rows) <= 12, "Invalid project sources")
    result = []
    for i, row in enumerate(rows):
        require(isinstance(row, dict), "Invalid source")
        text = row.get("text", "")
        require(isinstance(text,str) and len(text)<=10000, "Invalid source text")
        result.append(("S"+str(i+1), text_field(row.get("title"),180), text))
    return result

def retrieve(project, query):
    terms = tokens(bounded(query, 180))
    require(bool(terms), "Query needs searchable terms")
    hits = []
    for ident, title, text in sources(project):
        digest = fingerprint(text)
        for match in re.finditer(r"[^\n.!?。]+(?:[.!?。]+|$)", text):
            start, end = match.span()
            while start < end and text[start].isspace():
                start += 1
            end = min(end, start+500)
            excerpt = text[start:end]
            score = len(terms & tokens(excerpt))
            if score:
                hits.append({"source_id":ident,"title":title,"start":start,"end":end,
                             "source_sha256":digest,"text":excerpt,"matched_terms":score})
    hits.sort(key=lambda x:(-x["matched_terms"],x["source_id"],x["start"]))
    return hits[:10]

def run(project, request):
    op = request.get("operation")
    require(op in OPERATIONS, "Unknown scientific operation")
    data = request.get("parameters", {})
    require(isinstance(data,dict), "Invalid parameters")
    base = {"schema":"office.scientific.v1","operation":op,"llm_calls":0,"ai_tokens":0,
            "network_used":False,"status":"candidate","project_revision":project.get("revision")}
    if op in ("search","citation"):
        # Explicit approval for this exact public value; never derive a public query from a private draft.
        value = bounded(data.get("query") if op=="search" else data.get("doi"),180 if op=="search" else 255)
        require(data.get("approved_public_value")==value, "Approve exact public query or DOI before sending")
        if op=="search":
            limit=data.get("limit",5)
            require(type(limit) is int and 1<=limit<=10,"Invalid result limit")
            message, digest=registry("?"+urlencode({"query.bibliographic":value,"rows":limit,"select":"DOI,title"}))
            items=message.get("items")
            if not isinstance(items,list):
                raise EngineProblem(502,"Invalid search response")
        else:
            ident=doi(value)
            message,digest=registry("/"+quote(ident,safe="/"))
            items=[message]
        records={}
        for item in items[:10]:
            record=metadata(item)
            if record:
                records[record["doi"]]=record
        if op=="citation" and ident not in records:
            raise EngineProblem(502,"Registry DOI mismatch")
        return {**base,"network_used":True,"registry":"crossref","response_sha256":digest,
                "records":list(records.values()),"limitation":"Metadata only; not full text or support for a claim."}
    if op in ("evidence","knowledge"):
        return {**base,"matches":retrieve(project,data.get("query")),
                "limitation":"Lexical retrieval from saved project only; excerpts are not verified claims."}
    if op=="statistics":
        values=data.get("values")
        require(isinstance(values,list) and 2<=len(values)<=10000 and all(
            type(v) in (int,float) and abs(v)<=1e100 and math.isfinite(v) for v in values),"Invalid numeric sample")
        return {**base,"n":len(values),"mean":statistics.mean(values),"median":statistics.median(values),
                "sample_sd":statistics.stdev(values),"min":min(values),"max":max(values),
                "limitation":"Descriptive statistics only; no hypothesis test or causal conclusion."}
    draft=project.get("draft","")
    require(isinstance(draft,str) and len(draft)<=220000,"Invalid draft")
    if op=="review":
        ids={ident for ident,_,_ in sources(project)}
        refs=set(re.findall(r"\[(S\d+)\]",draft))
        headings={m.group(1).strip().casefold() for m in re.finditer(r"^#{1,6}\s+(.+)$",draft,re.M)}
        return {**base,"checks":{"nonempty":bool(draft.strip()),"unknown_source_ids":sorted(refs-ids),
                "source_reference_present":bool(refs & ids),"headings":sorted(headings)[:50]},
                "requires_human_review":True,"limitation":"Structural checks only; semantic and methodological review pending."}
    require(bool(draft.strip()),"No draft to export")
    require(data.get("format","markdown")=="markdown","Only Markdown supported in this milestone")
    return {**base,"format":"markdown","filename":"manuscript-draft.md","content":draft,
            "sha256":fingerprint(draft),"limitation":"Unmodified draft; not journal-ready or approved for submission."}

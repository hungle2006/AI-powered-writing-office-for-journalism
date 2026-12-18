"""Bounded, stateless scientific tools over an authenticated project snapshot.

No LLM, model credentials, arbitrary outbound URLs, automatic retries, or writes.
Metadata is not evidence. All outputs are candidates, not publication approval.
"""
import hashlib
import json
import logging
import math
import re
import statistics
import unicodedata
import os
from heapq import nsmallest
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError
from scientific_search import EUROPEPMC_ENDPOINT, europepmc_path, europepmc_items

REGISTRY_ENDPOINTS = {
    "crossref": "https://api.crossref.org/works",
    "openalex": "https://api.openalex.org/works",
    "doaj": "https://doaj.org/api/v4/search/articles",
    "europepmc": EUROPEPMC_ENDPOINT,
}
OPERATIONS = ("search", "evidence", "citation", "statistics", "knowledge", "review", "publication")
DOAJ_FLAG = "OFFICE_SCIENTIFIC_DOAJ_ENABLED"
LOGGER = logging.getLogger(__name__)

def doaj_enabled(env=os.environ):
    return env.get(DOAJ_FLAG) == "1"

# Preserve decimal and thousands separators between digits in source excerpts.
SENTENCE = re.compile(r"(?:[^\n.!?。]|(?<=\d)\.(?=\d))+(?:[.!?。]+|(?=\n|$))")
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

def registry(path, *, service="crossref", key=None):
    # Paths are constructed here only; no user-controlled host or redirect.
    headers={"Accept":"application/json","User-Agent":"AIWritingOffice/1.0 (public bibliographic metadata)"}
    if key:headers["Authorization"]="Bearer "+key
    request = Request(REGISTRY_ENDPOINTS[service] + path, headers=headers)
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=8) as response:
            raw = response.read(1_000_001)
    except HTTPError as e:
        # Log only the fixed registry name and status. URLs, approved query text,
        # response bodies and authorization data may not enter diagnostics.
        LOGGER.warning("scientific_registry name=%s upstream_status=%s", service, e.code)
        status = e.code if e.code in (404, 429) else 503 if e.code in (503, 504) else 502
        raise EngineProblem(status, f"Bibliographic registry returned HTTP {e.code}; no retry") from None
    except (URLError, TimeoutError, OSError):
        raise EngineProblem(503, "Bibliographic registry unavailable; no retry") from None
    if len(raw) > 1_000_000:
        raise EngineProblem(502, "Registry response too large")
    try:
        parsed = json.loads(raw)
        message = parsed["message"] if service=="crossref" else parsed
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

CROSSREF_NOTICE_TYPES = frozenset({
    "retraction", "partial_retraction", "withdrawal", "removal",
    "expression_of_concern", "correction", "erratum", "corrigendum",
    "addendum", "reinstatement", "clarification", "new_version", "new_edition",
    "retraction_with_replacement", "other_update",
})
CROSSREF_NOTICE_SOURCES = ("publisher", "retraction-watch")


def crossref_editorial_updates(item, ident):
    """Bounded Crossref relations, never a conclusion about current validity."""
    notices, seen, limited = [], set(), False
    for key, direction in (("updated-by", "updated_by"), ("update-to", "update_to")):
        entries = item.get(key, [])
        if not isinstance(entries, list):
            limited = True
            continue
        limited |= len(entries) > 8
        for entry in entries[:8]:
            raw = entry.get("type") if isinstance(entry, dict) else None
            if not isinstance(raw, str) or not raw.strip() or len(raw) > 80:
                limited = True
                continue
            kind = re.sub(r"[-\s]+", "_", raw.strip().lower())
            if kind not in CROSSREF_NOTICE_TYPES:
                kind = "other_update"
            try:
                related = doi(entry.get("DOI")) if entry.get("DOI") is not None else None
            except EngineProblem:
                related, limited = None, True
            if related == ident:
                limited = True
                continue
            source = entry.get("source")
            if source not in CROSSREF_NOTICE_SOURCES:
                source = None
            token = (direction, kind, related, source)
            if token not in seen:
                seen.add(token)
                notices.append({"direction":direction, "type":kind, "doi":related, "source":source})
    return {"notices":notices, "limited":limited}


def text_field(value, cap=500):
    return "".join(c for c in value if ord(c)>=32 and not 0xd800<=ord(c)<=0xdfff)[:cap] if isinstance(value,str) else ""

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
    authors=item.get("author",[])
    authors=[" ".join(filter(None,[text_field(a.get("given"),100),text_field(a.get("family"),100)])) for a in authors[:20] if isinstance(a,dict)] if isinstance(authors,list) else []
    date=item.get("published",{})
    parts=date.get("date-parts",[]) if isinstance(date,dict) else []
    year=parts[0][0] if isinstance(parts,list) and parts and isinstance(parts[0],list) and parts[0] and type(parts[0][0]) is int else None
    journal=item.get("container-title")
    return {"doi": ident, "title": title, "url": "https://doi.org/"+quote(ident,safe="/"),
            "authors":authors,"year":year,"journal":text_field(journal[0]) if isinstance(journal,list) and journal else "",
            "verification": "registry_metadata_only"}

def doaj_title_path(value, limit):
    value = bounded(value, 180)
    require(type(limit) is int and 1 <= limit <= 10, "Invalid result limit")
    # DOAJ expects a Lucene field expression. The caller supplies only an
    # ordinary phrase; reject syntax that can break out of the quoted value.
    require(not any(c in value for c in ('"', "\\", "\r", "\n", "\t")) and
            not any(0xD800 <= ord(c) <= 0xDFFF for c in value),
            "DOAJ title search accepts plain single-line phrases")
    return "/" + quote(f'bibjson.title:"{value}"', safe="") + "?" + urlencode({"pageSize": limit})


def doaj_item(row):
    article = row.get("bibjson") if isinstance(row, dict) else None
    if not isinstance(article, dict):
        return None
    identifiers = article.get("identifier")
    dois = set()
    if isinstance(identifiers, list):
        for entry in identifiers[:20]:
            if not isinstance(entry, dict) or str(entry.get("type", "")).lower() != "doi":
                continue
            try:
                dois.add(doi(entry.get("id")))
            except EngineProblem:
                continue
    if len(dois) != 1:
        return None
    year = article.get("year")
    if type(year) is not int:
        year = int(year) if isinstance(year, str) and re.fullmatch(r"[0-9]{4}", year) else None
    authors = article.get("author")
    journal = article.get("journal")
    return {
        "DOI": next(iter(dois)), "title": [article.get("title")],
        "author": [{"given": a.get("name")} for a in authors[:20] if isinstance(a, dict)] if isinstance(authors, list) else [],
        "published": {"date-parts": [[year]]},
        "container-title": [journal.get("title")] if isinstance(journal, dict) else [],
    }


def validate_knowledge_source_ids(ids, available=12):
    known = {f"S{i}" for i in range(1, min(12, available) + 1)}
    require(isinstance(ids, list) and 1 <= len(ids) <= 12
            and all(isinstance(ident, str) and ident in known for ident in ids)
            and len(set(ids)) == len(ids), "Select unique source IDs from this project revision")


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

def _evidence_weights(terms, rows):
    counts = dict.fromkeys(terms, 0)
    for _, _, text in rows:
        for term in terms & tokens(text):
            counts[term] += 1
    return {term: math.log(1 + (len(rows) - count + 0.5) / (count + 0.5))
            for term, count in counts.items()}


def _evidence_candidates(terms, rows):
    weights = None
    for ident, title, text in rows:
        digest = fingerprint(text)
        for match in SENTENCE.finditer(text):
            start, stop = match.span()
            while start < stop and text[start].isspace():
                start += 1
            for offset in range(start, stop, 450):
                end = min(offset + 500, stop)
                excerpt = text[offset:end]
                matched = terms & tokens(excerpt)
                if not matched:
                    continue
                if weights is None:
                    # Once a hit exists, score it against every source, even
                    # those without hits. Empty searches need no ranking pass.
                    weights = _evidence_weights(terms, rows)
                score = round(sum(weights[t] for t in matched), 8)
                yield (-score, ident, offset), end, title, digest, excerpt, len(matched)


def retrieve(project, query):
    terms = tokens(bounded(query, 180))
    require(bool(terms), "Query needs searchable terms")
    # The same score/source/offset order applies; only the returned excerpts
    # need receipt IDs or a materialized response dictionary.
    best = nsmallest(10, _evidence_candidates(terms, sources(project)), key=lambda hit: hit[0])
    return [
        {"source_id": ident, "evidence_id": "ev-" + fingerprint(f"{ident}:{digest}:{start}:{end}"),
         "title": title, "start": start, "end": end, "source_sha256": digest, "text": excerpt,
         "matched_terms": matched, "relevance": -score}
        for (score, ident, start), end, title, digest, excerpt, matched in best
    ]


def descriptive_variance_requested(data):
    """Keep legacy checkpoints reproducible; only new inputs opt into variance."""
    if "include_variance" not in data:
        return False
    require(type(data["include_variance"]) is bool and data.get("method", "descriptive") == "descriptive",
            "include_variance must be boolean and is only supported for descriptive statistics")
    return data["include_variance"]


def run(project, request, *, env=os.environ, ncbi_permit=None, scoped_review=None):
    # Only the trusted Harness calls the optional reviewer after resolving
    # exact saved evidence. Request JSON cannot supply this callback.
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
            service=data.get("registry","crossref")
            require(isinstance(service,str) and service in REGISTRY_ENDPOINTS,"Unknown registry")
            if service=="crossref":
                message,digest=registry("?"+urlencode({"query.bibliographic":value,"rows":limit,"select":"DOI,title,author,published,container-title"}))
                items=message.get("items")
            elif service=="doaj":
                if not doaj_enabled(env):
                    raise EngineProblem(503,"DOAJ is not enabled; no request sent")
                message,digest=registry(doaj_title_path(value,limit),service="doaj")
                items=message.get("results")
                if isinstance(items,list):
                    items=[doaj_item(item) for item in items[:limit]]
            elif service=="europepmc":
                try:
                    path=europepmc_path(value,limit)
                except ValueError as exc:
                    raise EngineProblem(400,str(exc)) from None
                message,digest=registry(path,service="europepmc")
                try:
                    items=europepmc_items(message,limit)
                except ValueError as exc:
                    raise EngineProblem(502,str(exc)) from None
            else:
                key=os.getenv("OFFICE_OPENALEX_KEY","")
                if not key or os.getenv("OFFICE_OPENALEX_ENABLED")!="1":
                    raise EngineProblem(503,"OpenAlex is not configured; no fallback")
                message,digest=registry("?"+urlencode({"search":value,"per_page":limit,"select":"id,doi,title,publication_year,is_retracted"}),service="openalex",key=key)
                items=message.get("results")
                if isinstance(items,list):
                    items=[{"DOI":x.get("doi"),"title":[x.get("title")],"published":{"date-parts":[[x.get("publication_year")]]},"openalex_id":x.get("id"),"is_retracted":x.get("is_retracted")} for x in items[:limit] if isinstance(x,dict)]
            if not isinstance(items,list):
                raise EngineProblem(502,"Invalid search response")
        else:
            service="crossref"
            ident=doi(value)
            message,digest=registry("/"+quote(ident,safe="/"))
            items=[message]
        records={}
        for item in items[:10]:
            record=metadata(item)
            if record:
                if service=="openalex":
                    record.update(openalex_id=text_field(item.get("openalex_id"),150),is_retracted=item.get("is_retracted") if type(item.get("is_retracted")) is bool else None)
                records[record["doi"]]=record
        if op=="citation" and ident not in records:
            raise EngineProblem(502,"Registry DOI mismatch")
        limitation="Metadata only; not full text or support for a claim."
        editorial = {}
        if op=="citation":
            editorial["editorial_updates"] = crossref_editorial_updates(message, ident)
            limitation+=" No reported update in this response does not establish current validity."
        if service=="europepmc":
            limitation+=" Europe PMC records without a usable DOI are omitted; no publisher or full-text links were followed."
        return {**base,"network_used":True,"registry":service,"response_sha256":digest,
                "records":list(records.values()),"limitation":limitation,**editorial}
    if op=="evidence" and "pmc_provider" in data:
        from ncbi_pmc_oai import retrieve_sections
        return {**base,**retrieve_sections(data,env,ncbi_permit)}
    if op=="evidence" and "pmcid" in data:
        from scientific_fulltext import retrieve as retrieve_fulltext
        return {**base,**retrieve_fulltext(data,env=env)}
    if op=="evidence" and data.get("pdf_base64") is not None:
        from scientific_formats import extract_pdf
        return {**base,**extract_pdf(data["pdf_base64"], ocr=data.get("pdf_ocr",False), page_start=data.get("ocr_page_start",1))}
    if op=="evidence":
        return {**base,"matches":retrieve(project,data.get("query")),
                "limitation":"Lexical retrieval from saved project only; excerpts are not verified claims."}
    if op=="knowledge":
        from scientific_knowledge import POLICY, retrieve_passages
        rows=sources(project)
        scope={}
        if "source_ids" in data:
            ids=data["source_ids"]
            validate_knowledge_source_ids(ids, len(rows))
            selected=set(ids)
            # Filter before BM25 corpus statistics and retain revision-local identities and order.
            rows=[row for row in rows if row[0] in selected]
            scope={"source_scope":[row[0] for row in rows]}
        hits=retrieve_passages(rows,bounded(data.get("query"),180))
        require(hits is not None,"Query needs searchable terms")
        return {**base,**scope,"matches":hits,"retrieval_policy":POLICY,
                "abstained":not bool(hits),
                "abstention_reason":"no_passage_meets_relevance_policy" if not hits else None,
                "limitation":"Conservative lexical candidates with bounded bilingual aliases; not semantic embeddings or verified answers. An empty result does not prove the fact is absent."}
    if op=="statistics":
        include_variance = descriptive_variance_requested(data)
        if data.get("method","descriptive")!="descriptive":
            from scientific_stats import analyze
            return {**base,**analyze(data)}
        values=data.get("values")
        require(isinstance(values,list) and 2<=len(values)<=10000 and all(
            type(v) in (int,float) and abs(v)<=1e100 and math.isfinite(v) for v in values),"Invalid numeric sample")
        return {**base,"n":len(values),"mean":statistics.mean(values),"median":statistics.median(values),
                "sample_sd":statistics.stdev(values),"min":min(values),"max":max(values),
                **({"sample_variance": statistics.variance(values)} if include_variance else {}),
                "limitation":"Descriptive statistics only; no hypothesis test or causal conclusion."}
    draft=project.get("draft","")
    require(isinstance(draft,str) and len(draft)<=220000,"Invalid draft")
    if op=="review":
        if scoped_review is None:
            from scientific_review import review_with_claims, source_reference_checks
            rows=sources(project)
            audit,trace=review_with_claims(draft,rows)
            references=source_reference_checks(draft,(ident for ident,_,_ in rows))
        else:
            audit,trace,references=scoped_review(draft)
        headings={m.group(1).strip().casefold() for m in re.finditer(r"^#{1,6}\s+(.+)$",draft,re.M)}
        return {**base,"checks":{"nonempty":bool(draft.strip()),**references,"headings":sorted(headings)[:50]},
                "citation_audit":audit,"numeric_trace":trace,
                "requires_human_review":True,"limitation":"Structural checks only; semantic and methodological review pending."}
    require(bool(draft.strip()),"No draft to export")
    if data.get("format","markdown")!="markdown":
        from scientific_formats import export_draft
        return {**base,**export_draft(draft,data.get("format"))}
    return {**base,"format":"markdown","filename":"manuscript-draft.md","content":draft,
            "sha256":fingerprint(draft),"limitation":"Unmodified draft; not journal-ready or approved for submission."}

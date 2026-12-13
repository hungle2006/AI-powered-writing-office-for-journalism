"""Operator-only bounded public retrieval. No browser execution, proxy or paid API.

Prepare is offline. Exact digest approval covers every target and whether a
document may be indexed. Discovered links and registry metadata are candidates
only; neither can recursively dispatch network actions or become evidence.
"""
import hashlib
import hmac
import json
import re
import time
from urllib.parse import urlencode, urlsplit
from xml.etree.ElementTree import ParseError

from .engine import now_iso
from .extract import extract, XML_MEDIA
from .fetch import canonical, fetch, FetchError, UA
from .reviewed_sources import ALL_API_URLS, indicator_source

SCHEMA = "office.native-retrieval.v1"
REGISTRY = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
MAX_TARGETS = 4
MAX_LINKS = 30
MAX_BODY = 12_000


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def registry_url(query, limit):
    if (not isinstance(query, str) or not 1 <= len(query.strip()) <= 180
            or any(ord(c) < 32 or ord(c) == 127 or 0xd800 <= ord(c) <= 0xdfff for c in query)
            or type(limit) is not int or not 1 <= limit <= 10):
        raise ValueError("Explicit public registry query and limit 1–10 required")
    return REGISTRY + "?" + urlencode({"query": query.strip(), "format": "json",
                                      "resultType": "lite", "pageSize": limit})


def prepare(targets):
    if not isinstance(targets, list) or not 1 <= len(targets) <= MAX_TARGETS:
        raise ValueError("Supply one to four exact public targets")
    normalized = []
    for entry in targets:
        if not isinstance(entry, dict):
            raise ValueError("Invalid target")
        method = entry.get("method")
        if method == "registry":
            if set(entry) != {"method", "query", "limit"}:
                raise ValueError("Invalid registry target")
            registry_url(entry["query"], entry["limit"])
            normalized.append({"method":method, "query":entry["query"].strip(), "limit":entry["limit"]})
        elif method in ("discover", "read", "index"):
            required = {"method", "url", "reuse_confirmed"} if method == "index" else {"method", "url"}
            if set(entry) != required or (method == "index" and entry["reuse_confirmed"] is not True):
                raise ValueError("Explicit reuse permission required for indexing")
            url = canonical(entry["url"])
            normalized.append({**entry, "url":url})
        else:
            raise ValueError("Unknown retrieval method")
    if len({digest(x) for x in normalized}) != len(normalized):
        raise ValueError("Duplicate targets")
    plan = {"schema":SCHEMA, "targets":normalized, "ai_calls_allowed":0, "recursive_fetch":False}
    return {"plan":plan, "approval_sha256":digest(plan)}


def registry_candidates(raw, limit):
    data = json.loads(raw)
    if (not isinstance(data, dict) or type(data.get("hitCount")) is not int or data["hitCount"] < 0
            or not isinstance(data.get("resultList"), dict)
            or not isinstance(data["resultList"].get("result"), list)):
        raise ValueError("Invalid registry response")
    rows = data["resultList"]["result"]
    if len(rows) > limit or (not data["hitCount"] and rows):
        raise ValueError("Registry result budget exceeded")
    out = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid registry row")
        pmcid, doi, title = row.get("pmcid"), row.get("doi"), row.get("title")
        pmcid = pmcid if isinstance(pmcid, str) and re.fullmatch(r"PMC[1-9][0-9]{0,9}", pmcid) else None
        doi = doi if isinstance(doi, str) and len(doi)<=250 and re.fullmatch(r"10\.\d{4,9}/[^\s<>]+", doi) else None
        if isinstance(title, str) and 0<len(title)<=1000 and (pmcid or doi):
            out.append({"title":title,"doi":doi,"pmcid":pmcid,"open_access_reported":row.get("isOpenAccess")=="Y",
                        "verification":"metadata_only_not_evidence"})
    return out


def classify(reason):
    if reason in ("http_401","http_403","http_451","robots_denied","robots_complex","noindex","access_challenge"):
        return "official_api_or_authorized_manual_import"
    if reason in ("http_429","host_paused"):
        return "pause_host_review_retry_after"
    if reason == "empty_or_dynamic":
        return "authorized_browser_or_public_api"
    if reason == "unsupported_media":
        return "existing_pdf_ocr_or_document_engine"
    return "review_source_or_alternative_public_registry"


def execute(engine, preview, approved_sha256, *, transport=fetch, sleep=time.sleep, clock=time.time):
    if not isinstance(preview, dict) or not isinstance(preview.get("plan"), dict):
        raise ValueError("Prepare first")
    rebuilt = prepare(preview["plan"].get("targets"))
    if rebuilt != preview or not isinstance(approved_sha256, str) or not hmac.compare_digest(rebuilt["approval_sha256"], approved_sha256):
        raise PermissionError("Approve exact public targets before retrieval")
    reports, robots, blocked = [], {}, set()
    with engine._crawl_lock():
        for target in rebuilt["plan"]["targets"]:
            method = target["method"]
            url = registry_url(target["query"], target["limit"]) if method=="registry" else target["url"]
            host = urlsplit(url).hostname
            report = {"method":method,"url":url}
            try:
                if host in blocked:
                    raise FetchError("Host paused","host_paused")
                # Reuse pinned HTTPS and the existing robots/pacing implementation.
                robot = engine._robots(url, transport, sleep, clock, robots, discover_sitemaps=False)
                rate = robot.request_rate(UA)
                delay = max(1, robot.crawl_delay(UA) or 1, rate.seconds/rate.requests if rate and rate.requests else 0)
                if delay>60 or not robot.can_fetch(UA,url):
                    raise FetchError("Robots denied","robots_denied")
                engine._pace(host, delay, sleep, clock)
                status, media, raw, directive, charset = transport(url)
                if status != 200:
                    if status == 429:
                        blocked.add(host)
                    raise FetchError("HTTP unavailable",f"http_{status}")
                directives = set(re.findall(r"[a-z]+", directive.lower()))
                if directives & {"noindex","none"}:
                    raise FetchError("Not indexable","noindex")
                if method == "registry":
                    if media != "application/json":
                        raise FetchError("Unexpected registry media","unsupported_media")
                    report.update(status="metadata_candidates", candidates=registry_candidates(raw,target["limit"]))
                elif url in ALL_API_URLS and method != "discover":
                    if media != "application/json":
                        raise FetchError("Unexpected API media","unsupported_media")
                    source = indicator_source(url,raw,now_iso())
                    report.update(status="retrieved", title=source["title"], excerpt=source["body"],
                                  raw_sha256=source["raw_sha256"], verification="retrieved_not_fact_verified")
                    if method == "index":
                        report.update(status="indexed", id=engine._save(url,source["title"],source["body"],raw))
                else:
                    if media not in XML_MEDIA | {"text/html","application/xhtml+xml","text/plain"}:
                        raise FetchError("Unsupported media","unsupported_media")
                    title, body, links, noindex = extract(url,media,raw,charset)
                    if media not in XML_MEDIA and noindex:
                        raise FetchError("Not indexable","noindex")
                    if method=="discover":
                        candidates=[]
                        if not directives & {"nofollow","none"}:
                            for link in links:
                                try:
                                    link=canonical(link)
                                except ValueError:
                                    continue
                                if urlsplit(link).hostname==host and link not in candidates:
                                    candidates.append(link)
                                if len(candidates)>=MAX_LINKS:
                                    break
                        report.update(status="discovered", candidates=candidates, auto_fetched=False)
                    else:
                        if re.search(r"captcha|verify (?:that )?you are human|checking your browser|just a moment",title+" "+body[:300],re.I):
                            raise FetchError("Access challenge","access_challenge")
                        if media in XML_MEDIA or len(body.strip())<80:
                            raise FetchError("No substantial static text","empty_or_dynamic")
                        if len(body.encode()) > MAX_BODY:
                            raise FetchError("Text exceeds reviewed size budget","body_limit")
                        report.update(status="retrieved",title=title,excerpt=body[:700],
                                      raw_sha256=hashlib.sha256(raw).hexdigest(),verification="retrieved_not_fact_verified")
                        if method=="index":
                            report.update(status="indexed",id=engine._save(url,title,body,raw))
            except (ValueError,OSError,RuntimeError,ParseError) as exc:
                reason=exc.code if isinstance(exc,FetchError) else "invalid_or_unavailable"
                if reason=="robots_http_429":
                    blocked.add(host)
                    reason="http_429"
                report.update(status="manual_review",reason=reason,next_strategy=classify(reason))
            reports.append(report)
    return {"schema":"office.native-retrieval-result.v1","approval_sha256":approved_sha256,
            "targets":reports,"ai_calls":0,"recursive_fetch":False}

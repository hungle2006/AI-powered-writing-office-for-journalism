"""Exact-consent, bounded OA XML retrieval through the existing Evidence tool.

Only Europe PMC's documented fullTextXML API is contacted. Returned links,
DTDs, figures and supplements are never requested. License acceptance is narrow:
CC BY and CC0 with an explicit canonical license URI. No text is marked verified.
"""
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
import json
import os
import re
import socket
import ssl
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree as ET

from scientific_runtime import EngineProblem, NoRedirect
import scientific_search

FLAG = "OFFICE_SCIENTIFIC_OA_FULLTEXT_ENABLED"
MAX_BYTES = 2_000_000
XML_IDLE_SECONDS = 20
MAX_TEXT = 600_000
CHUNK_CHARACTERS = 8_000
FIRST_CONTENT = re.compile(r"\S")
MAX_SELECTION = 4
LICENSE = re.compile(r"https?://creativecommons\.org/(?:licenses/by/(?:2\.0|2\.5|3\.0|4\.0)|publicdomain/zero/1\.0)/?", re.I)
XLINK = "{http://www.w3.org/1999/xlink}href"
DOCTYPE = re.compile(r'<!DOCTYPE\s+article\s+(?:PUBLIC\s+"[^"<>\[\]]{1,300}"\s+"[^"<>\[\]]{1,300}"|SYSTEM\s+"[^"<>\[\]]{1,300}")\s*>', re.I)


def require(ok, message, status=400):
    if not ok:
        raise EngineProblem(status, message)


def enabled(env=os.environ):
    return env.get(FLAG) == "1"


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"PMC[1-9][0-9]{0,9}", value) is not None,
            "Use an exact public PMCID such as PMC9992853")
    return value


def selection(parameters):
    require(isinstance(parameters, dict) and set(parameters) <= {
        "pmcid", "approved_public_value", "section_start", "section_count", "expected_document_sha256"},
        "Do not mix public full-text retrieval with a private query, PDF or other fields")
    pmcid = identifier(parameters.get("pmcid"))
    require(parameters.get("approved_public_value") == pmcid, "Approve this exact public PMCID before retrieval")
    first, count = parameters.get("section_start", 1), parameters.get("section_count", 1)
    require(type(first) is int and 1 <= first <= 100 and type(count) is int and 1 <= count <= MAX_SELECTION,
            "Choose a starting text block from 1–100 and at most four blocks")
    expected = parameters.get("expected_document_sha256")
    require(expected is None or isinstance(expected, str) and re.fullmatch(r"[a-f0-9]{64}", expected),
            "Invalid expected document digest")
    return pmcid, first, count, expected


def fulltext_url(pmcid):
    # Use the same fixed registry origin as metadata discovery, never response URLs.
    return scientific_search.EUROPEPMC_ENDPOINT.removesuffix("/search") + "/" + identifier(pmcid) + "/fullTextXML"


def fetch_xml(pmcid):
    request = Request(fulltext_url(pmcid), headers={"Accept": "application/xml", "Accept-Encoding": "identity",
                      "User-Agent": "AIWritingOffice/1.0 (explicit single-article OA retrieval)"})
    phase = "connection or response headers"
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=XML_IDLE_SECONDS) as response:
            media = response.headers.get_content_type()
            require(media in ("application/xml", "text/xml", "application/jats+xml"), "Full-text API did not return XML")
            require(response.headers.get("Content-Encoding", "identity").lower() == "identity", "Unsupported full-text encoding")
            phase = "response body"
            raw = response.read(MAX_BYTES + 1)
    except HTTPError as error:
        status = error.code if error.code in (404, 429) else 502
        upstream = f" (HTTP {error.code})" if type(error.code) is int and 300 <= error.code <= 599 else ""
        raise EngineProblem(status, "Open-access full text unavailable"+upstream+"; no retry or publisher fallback") from None
    except (URLError, OSError, HTTPException) as error:
        reason = error.reason if isinstance(error, URLError) else error
        detail = ("DNS unavailable" if isinstance(reason, socket.gaierror) else
                  "TLS failed" if isinstance(reason, ssl.SSLError) else
                  f"timed out during {phase}" if isinstance(reason, TimeoutError) else
                  f"connection failed during {phase}")
        raise EngineProblem(503, "Full-text API "+detail+"; no retry") from None
    require(0 < len(raw) <= MAX_BYTES, "Full-text XML exceeds the 2 MB retrieval limit")
    return raw


def tag(element):
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def text(element):
    return " ".join("".join(element.itertext()).split()) if element is not None else ""


def parse_xml(raw, pmcid):
    require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_BYTES, "Invalid full-text XML")
    try:
        # XML must be UTF-8. This excludes alternate-encoding entity declarations.
        document = raw.decode("utf-8-sig")
        if "\x00" in document or re.search(r"<!\s*ENTITY", document, re.I):
            raise ValueError()
        if re.search(r"<!\s*DOCTYPE", document, re.I):
            # JATS commonly has an external DTD declaration. Remove only a flat
            # standard article declaration; internal subsets/entities fail closed.
            document, count = DOCTYPE.subn("", document)
            if count != 1 or re.search(r"<!\s*DOCTYPE", document, re.I):
                raise ValueError()
        root = ET.fromstring(document)
        if tag(root) != "article" or sum(1 for _ in root.iter()) > 50_000:
            raise ValueError()
    except (ValueError, UnicodeError, ET.ParseError, RecursionError):
        raise EngineProblem(422, "Unreadable or unsafe full-text XML; no external entities loaded") from None
    meta = root.find("./front/article-meta")
    require(meta is not None, "Full-text article metadata missing")
    ids = [text(element) for element in meta.findall("article-id")
           if element.get("pub-id-type") in ("pmc", "pmcid")]
    ids = [value if value.startswith("PMC") else "PMC"+value for value in ids]
    require(ids and set(ids) == {pmcid}, "Full-text PMCID mismatch")
    licenses = meta.findall("./permissions/license")
    require(len(licenses) == 1, "An unambiguous reusable article license is required")
    links = set()
    for element in licenses[0].iter():
        for link in (element.get(XLINK), element.get("href")):
            if not link:
                continue
            try:
                hostname = urlsplit(link).hostname
            except ValueError:
                raise EngineProblem(422,"Invalid article license URI; review manually") from None
            if hostname not in ("creativecommons.org", "www.creativecommons.org"):
                continue
            require(LICENSE.fullmatch(link), "Unsupported Creative Commons license URI; review manually", 422)
            # Collapse duplicate declarations, not different license versions
            # or license families. No priority is inferred from XML position.
            links.add("https://" + link.split("://", 1)[1].lower().rstrip("/") + "/")
    require(len(links) == 1,
            "One unambiguous CC BY or CC0 license URI is required; review manually", 422)
    canonical_license = links.pop()
    title = text(meta.find("./title-group/article-title"))
    require(bool(title) and len(title) <= 1_000, "Invalid article title")
    return root, title, canonical_license


def extract_document(raw, pmcid):
    root, title, license_url = parse_xml(raw, pmcid)
    authors = []
    for contributor in root.findall("./front/article-meta/contrib-group/contrib"):
        if contributor.get("contrib-type") not in (None, "author"):
            continue
        name = contributor.find("name")
        if name is None:
            name = contributor.find("collab")
        if name is not None and text(name):
            authors.append(" ".join(text(child) for child in name) if len(name) else text(name))
    require(len(authors)<=200, "Author attribution exceeds the bounded receipt; review manually")
    collected = [("Article title", title)]
    block_tags = {"p", "title", "table", "disp-formula", "mixed-citation", "element-citation", "citation"}
    def visit(element, heading, depth=0):
        require(depth <= 64, "Article XML nesting exceeds parser budget")
        name = tag(element)
        if name == "sec":
            heading = text(element.find("title")) or heading
        if name in block_tags:
            if name == "table":
                rows = ["\t".join(text(cell) for cell in row if tag(cell) in ("td", "th"))
                        for row in element.iter() if tag(row) == "tr"]
                value = "\n".join(rows)
            else:
                value = text(element)
            if value:
                collected.append((heading, value))
            return
        for child in element:
            visit(child, heading, depth+1)
    meta = root.find("./front/article-meta")
    for abstract in meta.findall("abstract"):
        visit(abstract, "Abstract")
    body = root.find("body")
    require(body is not None, "Article has no main text body")
    visit(body, "Main text")
    back = root.find("back")
    if back is not None:
        visit(back, "Back matter and references")
    document = "\n\n".join(value for _, value in collected)
    require(1 <= len(document) <= MAX_TEXT, "Article text exceeds extraction budget; nothing was silently truncated")
    # Partition every character into contiguous blocks, preferring paragraph,
    # sentence and word boundaries. No fixed prefix or middle/tail is discarded.
    chunks, start, block_starts = [], 0, []
    cursor = 0
    for heading, value in collected:
        block_starts.append((cursor, heading))
        cursor += len(value)+2
    while start < len(document):
        end = min(start+CHUNK_CHARACTERS, len(document))
        if end < len(document):
            boundary = next((position for separator in ("\n\n", ". ", " ")
                             if (position:=document.rfind(separator,start+CHUNK_CHARACTERS//2,end))>start), -1)
            if boundary > start:
                end = boundary+1
        # A paragraph split can leave its last newline at the start of the
        # next chunk. Keep those text offsets intact but label the text it opens.
        content = FIRST_CONTENT.search(document, start, end)
        heading_at = content.start() if content is not None else start
        heading = next(heading for offset, heading in reversed(block_starts) if offset <= heading_at)
        chunks.append({"block":len(chunks)+1, "section_title":heading,
                       "start":start, "end":end, "text":document[start:end]})
        start = end
    require(len(chunks) <= 100, "Article requires more than 100 text blocks")
    return title, license_url, document, chunks, authors


def retrieve(parameters, *, env=os.environ, transport=None):
    require(enabled(env), "Open-access full-text retrieval is not enabled", 503)
    pmcid, first, count, expected = selection(parameters)
    raw = (transport or fetch_xml)(pmcid)
    return evidence_blocks(raw, pmcid, first, count, expected, extract_document(raw, pmcid),
                           source_url="https://europepmc.org/articles/"+pmcid, retrieval_url=fulltext_url(pmcid))


def evidence_blocks(raw, pmcid, first, count, expected, extracted, *, source_url, retrieval_url):
    title, license_url, document, chunks, authors = extracted
    digest = hashlib.sha256(document.encode()).hexdigest()
    require(expected is None or expected == digest, "Article changed; review a fresh first block", 409)
    require(first <= len(chunks), "Requested text block is outside this article")
    chosen = chunks[first-1:first-1+count]
    matches = [{"source_id":pmcid, "evidence_id":"oa-"+hashlib.sha256((pmcid+":"+digest+":"+str(c["start"])+":"+str(c["end"])).encode()).hexdigest(),
                "title":title+" · "+c["section_title"], "start":c["start"], "end":c["end"],
                "source_sha256":digest, "text":c["text"]} for c in chosen]
    result = {"network_used":True, "matches":matches,
            "document":{"pmcid":pmcid, "title":title, "authors":authors, "url":source_url,
                        "retrieval_url":retrieval_url, "raw_sha256":hashlib.sha256(raw).hexdigest(),
                        "document_sha256":digest, "license_url":license_url,
                        "retrieved_at":datetime.now(timezone.utc).isoformat(),
                        "total_blocks":len(chunks), "first_block":first, "last_block":first+len(chosen)-1,
                        "next_block":first+len(chosen) if first+len(chosen)<=len(chunks) else None,
                        "extraction_status":"complete" if len(chosen)==len(chunks) else "selected_blocks",
                        "page":None, "verification":"retrieved_not_fact_verified"},
            "limitation":"Lawfully reusable OA XML text blocks, not verified claims. Offsets address the normalized extracted document; XML has no reliable PDF page numbers. Figures, supplements and external links were not fetched. Save selected blocks explicitly before project use."}
    require(len(json.dumps(result,ensure_ascii=False).encode()) <= 55_000,
            "Selected text exceeds the checkpoint budget; select fewer blocks without truncating evidence",413)
    return result

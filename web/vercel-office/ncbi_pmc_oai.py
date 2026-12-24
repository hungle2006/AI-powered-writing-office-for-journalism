"""Bounded, exact-id transport for the official NCBI PMC OAI-PMH service."""
import hashlib
import re
import zlib
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener
from xml.etree import ElementTree as ET

from scientific_fulltext import MAX_BYTES, evidence_blocks, extract_document, identifier, selection
from scientific_runtime import EngineProblem, NoRedirect

FLAG = "OFFICE_NCBI_PMC_FULLTEXT_ENABLED"
DESTINATION = "pmc.ncbi.nlm.nih.gov"
OAI_NS = "{http://www.openarchives.org/OAI/2.0/}"


def oai_id(pmcid):
    return "oai:pubmedcentral.nih.gov:" + identifier(pmcid)[3:]


def url_for(pmcid):
    return "https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?" + urlencode({
        "verb": "GetRecord", "identifier": oai_id(pmcid), "metadataPrefix": "pmc",
    })


def require(condition, code):
    if not condition:
        raise ValueError(code)


def decode_payload(raw, encoding):
    require(0 < len(raw) <= MAX_BYTES, "response_size")
    if encoding not in ("identity", ""):
        require(encoding in ("gzip", "deflate"), "response_encoding")
        inflater = zlib.decompressobj(31 if encoding == "gzip" else 15)
        try:
            raw = inflater.decompress(raw, MAX_BYTES + 1)
        except zlib.error:
            raise ValueError("response_compression") from None
        require(inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail,
                "response_compression")
        require(0 < len(raw) <= MAX_BYTES, "response_size")
    return raw


def extract_article(raw, pmcid):
    require(0 < len(raw) <= MAX_BYTES, "response_size")
    try:
        xml = raw.decode("utf-8-sig")
        require("\x00" not in xml and not re.search(r"<!\s*(DOCTYPE|ENTITY)", xml, re.I), "unsafe_xml")
        if "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():
            raise ValueError("Disallowed XML DTD/ENTITY declaration")
        root = ET.fromstring(xml)
    except (UnicodeError, ET.ParseError):
        raise ValueError("invalid_xml") from None
    require(root.tag == OAI_NS + "OAI-PMH", "oai_envelope")
    require(root.find(OAI_NS + "error") is None, "oai_refused_fulltext")
    records = root.findall(f"./{OAI_NS}GetRecord/{OAI_NS}record")
    require(len(records) == 1, "oai_record_count")
    headers = records[0].findall(OAI_NS + "header")
    metadata = records[0].findall(OAI_NS + "metadata")
    require(len(headers) == len(metadata) == 1 and headers[0].get("status") is None
            and headers[0].findtext(OAI_NS + "identifier") == oai_id(pmcid), "oai_record_mismatch")
    children = list(metadata[0])
    require(len(children) == 1 and children[0].tag.rsplit("}", 1)[-1] == "article", "oai_missing_article")
    article = children[0]
    if article.tag.startswith("{"):
        # OAI envelopes a namespaced JATS document. Normalize only its
        # uniform document namespace, never the OAI wrapper or attributes.
        ns = article.tag.partition("}")[0] + "}"
        require(ns != OAI_NS, "oai_invalid_article_namespace")
        front = article.findall(ns + "front")
        require(len(front) == 1 and len(front[0].findall(ns + "article-meta")) == 1,
                "oai_article_structure")
        protected = {"front", "article-meta", "article-id", "title-group",
                     "article-title", "permissions", "license", "body", "back"}
        for item in article.iter():
            if item.tag.startswith(ns):
                item.tag = item.tag[len(ns):]
            else:
                require(item.tag.rsplit("}", 1)[-1] not in protected, "oai_mixed_article_namespace")
    return ET.tostring(article, encoding="utf-8")


def fetch_record(pmcid):
    # Callers must acquire the shared provider lease before dispatch.
    request = Request(url_for(pmcid), headers={
        "Accept": "application/xml,text/xml", "Accept-Encoding": "gzip, deflate",
        "User-Agent": "AIWritingOffice/1.0 (explicit open-access full-text retrieval)",
    })
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=25) as response:
            require(response.status == 200 and response.headers.get_content_type() in ("application/xml", "text/xml"),
                    "invalid_http_response")
            return decode_payload(response.read(MAX_BYTES + 1), response.headers.get("Content-Encoding", "identity").lower())
    except HTTPError as exc:
        raise EngineProblem(exc.code if exc.code in (404,429) else 502,
                            f"NCBI PMC upstream HTTP {exc.code}; no retry") from None
    except (URLError,OSError) as exc:
        cause = exc.reason if isinstance(exc, URLError) else exc
        label = "timeout" if isinstance(cause, TimeoutError) else "network_error"
        raise EngineProblem(503, f"NCBI PMC: {label}; no retry") from None


def extract_record(raw, pmcid):
    return extract_document(extract_article(raw, pmcid), pmcid)


def leased_record(pmcid, env, permit, transport):
    identifier(pmcid)
    if env.get(FLAG)!="1" or permit is None:
        raise EngineProblem(503, "Chưa bật nguồn toàn văn NCBI PMC")
    # A failed or uncertain lease must prevent any outbound request.
    with permit():
        raw=(transport or fetch_record)(pmcid)
    return raw,extract_record(raw,pmcid)


def read(pmcid, env, permit, transport=None):
    raw,(title,license_uri,document,chunks,_)=leased_record(pmcid,env,permit,transport)
    block=chunks[0]
    excerpt=block["text"][:1200]
    if not excerpt or block["start"]!=0 or excerpt!=document[:len(excerpt)]:
        raise ValueError("invalid_excerpt")
    return {"title":title,"url":"https://pmc.ncbi.nlm.nih.gov/articles/"+pmcid+"/",
            "retrieval_url":url_for(pmcid),"method":"ncbi_pmc_oai_getrecord","excerpt":excerpt,
            "offset":0,"end":len(excerpt),"license_url":license_uri,
            "raw_sha256":hashlib.sha256(raw).hexdigest(),
            "document_sha256":hashlib.sha256(document.encode()).hexdigest(),
            "excerpt_sha256":hashlib.sha256(excerpt.encode()).hexdigest(),
            "verification":"retrieved_not_fact_verified"}


def section_selection(parameters):
    # Explicit destination consent is separate from Europe PMC and from Search.
    local = dict(parameters)
    if local.pop("pmc_provider", None)!="ncbi" or local.pop("approved_destination", None)!=DESTINATION:
        raise EngineProblem(400, "Cần duyệt đúng đích NCBI PubMed Central")
    return selection(local)


def retrieve_sections(parameters, env, permit, transport=None):
    pmcid, first, count, expected = section_selection(parameters)
    try:
        raw,extracted=leased_record(pmcid,env,permit,transport)
    except ValueError:
        raise EngineProblem(502,"Biên nhận toàn văn NCBI không hợp lệ; không tự thử lại") from None
    return evidence_blocks(raw,pmcid,first,count,expected,extracted,
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/"+pmcid+"/",retrieval_url=url_for(pmcid))

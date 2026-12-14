"""CI-only test of NCBI's official PMC OAI-PMH full-text route. No fallback."""
import argparse
import hashlib
import json
import re
import zlib
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener
from xml.etree import ElementTree as ET

from scientific_fulltext import MAX_BYTES, extract_document
from scientific_runtime import EngineProblem, NoRedirect

# Public education article previously reviewed for the Europe PMC smoke.
PMCID = "PMC9992853"
OAI_ID = "oai:pubmedcentral.nih.gov:9992853"
OAI_NS = "{http://www.openarchives.org/OAI/2.0/}"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
URL = "https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?" + urlencode({
    "verb": "GetRecord", "identifier": OAI_ID, "metadataPrefix": "pmc",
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


def extract_article(raw):
    require(0 < len(raw) <= MAX_BYTES, "response_size")
    try:
        xml = raw.decode("utf-8-sig")
        require("\x00" not in xml and not re.search(r"<!\s*(DOCTYPE|ENTITY)", xml, re.I), "unsafe_xml")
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
            and headers[0].findtext(OAI_NS + "identifier") == OAI_ID, "oai_record_mismatch")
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


def inspect(raw):
    _, license_uri, document, chunks, _ = extract_document(extract_article(raw), PMCID)
    require(license_uri == LICENSE, "fixture_license_changed")
    row = chunks[0]
    require(row["start"] == 0 and row["end"] > 0 and row["text"] == document[:row["end"]],
            "invalid_excerpt_offset")
    digest = hashlib.sha256(document.encode()).hexdigest()
    return {"pmcid": PMCID, "license": license_uri, "excerpt_chars": row["end"],
            "payload_sha256": hashlib.sha256(raw).hexdigest(), "document_sha256": digest}


def live():
    start = monotonic()
    request = Request(URL, headers={"Accept": "application/xml,text/xml",
                      "Accept-Encoding": "gzip, deflate", "User-Agent": "AIWritingOffice/1.0 (public OA CI fixture)"})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=25) as response:
            require(response.status == 200 and response.headers.get_content_type() in ("application/xml", "text/xml"),
                    "invalid_http_response")
            raw = decode_payload(response.read(MAX_BYTES + 1), response.headers.get("Content-Encoding", "identity").lower())
        evidence = inspect(raw)
    except HTTPError as exc:
        raise SystemExit(f"NCBI OAI fixture: upstream HTTP {exc.code}; no retry") from None
    except (URLError, OSError) as exc:
        cause = exc.reason if isinstance(exc, URLError) else exc
        label = "timeout" if isinstance(cause, TimeoutError) else "network_error"
        raise SystemExit(f"NCBI OAI fixture: {label}; no retry") from None
    except ValueError as exc:
        raise SystemExit(f"NCBI OAI fixture: {exc}; no retry") from None
    except EngineProblem as exc:
        raise SystemExit(f"NCBI OAI fixture: evidence validation failed ({exc.status}): {exc}") from None
    print(json.dumps({"route":"ncbi_pmc_oai_getrecord","elapsed_ms":round(1000*(monotonic()-start)),
                      "storage":"none","ai_calls":0,**evidence}))


def self_test():
    body = (f'<OAI-PMH xmlns="{OAI_NS[1:-1]}"><GetRecord><record><header>'
            f'<identifier>{OAI_ID}</identifier></header><metadata>'
            '<article xmlns="" xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>'
            f'<article-id pub-id-type="pmcid">{PMCID}</article-id><title-group><article-title>Education</article-title></title-group>'
            f'<permissions><license xlink:href="{LICENSE}"/></permissions>'
            '</article-meta></front><body><sec><title>Methods</title><p>Education fixture.</p></sec></body></article>'
            '</metadata></record></GetRecord></OAI-PMH>').encode()
    assert inspect(body)["excerpt_chars"] > 0
    namespaced = body.replace(b'<article xmlns=""', b'<article xmlns="urn:jats-fixture"')
    assert inspect(namespaced)["document_sha256"] == inspect(body)["document_sha256"]
    assert decode_payload(zlib.compress(body), "deflate") == body
    for bad in (body.replace(OAI_ID.encode(), b"other"), b"<!DOCTYPE test>"+body,
                body.replace(LICENSE.encode(), b"https://example.org/no-license"),
                body.replace(PMCID.encode(), b"PMC1234"),
                namespaced.replace(b"<permissions>", b'<permissions xmlns="urn:wrong">')):
        try:
            inspect(bad)
        except (ValueError, EngineProblem):
            pass
        else:
            raise AssertionError("accepted mismatched, unlicensed or unsafe fixture")
    try:
        decode_payload(zlib.compress(b"x" * (MAX_BYTES + 1)), "deflate")
    except ValueError:
        pass
    else:
        raise AssertionError("accepted oversized decompression")
    print("PMC OAI fixture safety checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    self_test() if parser.parse_args().self_test else live()

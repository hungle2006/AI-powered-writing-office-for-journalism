"""CI-only test of NCBI's official PMC OAI-PMH full-text route. No fallback."""
import argparse
import hashlib
import json
import zlib
from time import monotonic

from ncbi_pmc_oai import OAI_NS, decode_payload, extract_record, fetch_record, oai_id
from scientific_fulltext import MAX_BYTES
from scientific_runtime import EngineProblem

PMCID = "PMC9992853"
OAI_ID = oai_id(PMCID)
LICENSE = "https://creativecommons.org/licenses/by/4.0/"


def inspect(raw):
    _, license_uri, document, chunks, _ = extract_record(raw, PMCID)
    assert license_uri == LICENSE, "fixture_license_changed"
    row = chunks[0]
    assert row["start"] == 0 and row["end"] > 0 and row["text"] == document[:row["end"]], "invalid_excerpt_offset"
    digest = hashlib.sha256(document.encode()).hexdigest()
    return {"pmcid": PMCID, "license": license_uri, "excerpt_chars": row["end"],
            "payload_sha256": hashlib.sha256(raw).hexdigest(), "document_sha256": digest}


def live():
    start = monotonic()
    try:
        evidence = inspect(fetch_record(PMCID))
    except ValueError as exc:
        raise SystemExit(f"NCBI OAI fixture: {exc}; no retry") from None
    except EngineProblem as exc:
        raise SystemExit(f"NCBI OAI fixture: failed ({exc.status}): {exc}") from None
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

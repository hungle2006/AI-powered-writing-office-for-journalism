"""Fixed, public-only live registry smoke test. No AI or private project data."""
import argparse
import hashlib
import http.client
import json
import re
import socket
import ssl
from contextlib import ExitStack, contextmanager
from time import monotonic
from unittest.mock import patch
from scientific_runtime import EngineProblem, run
from scientific_fulltext import FLAG

def crossref():
    project={"revision":1,"sources":[],"draft":""}
    doi="10.1038/nature14539"
    citation=run(project,{"operation":"citation","parameters":{"doi":doi,"approved_public_value":doi}})
    assert citation["llm_calls"]==0 and citation["network_used"] is True
    assert citation["records"][0]["doi"]==doi and citation["records"][0]["title"]
    query="Deep learning LeCun Bengio Hinton"
    search=run(project,{"operation":"search","parameters":{"query":query,"approved_public_value":query,"limit":3}})
    assert search["llm_calls"]==0 and search["network_used"] is True and search["records"]
    assert len({x["doi"] for x in search["records"]})==len(search["records"])
    print(json.dumps({"schema":"office.scientific.live_smoke.v1","doi":doi,"search_records":len(search["records"]),
        "citation_title":citation["records"][0]["title"],"metadata_only":True,"llm_calls":0},ensure_ascii=True))
def doaj():
    query = "wind energy"
    limit = 5
    result = run({"revision": 1, "sources": [], "draft": ""}, {"operation": "search",
                 "parameters": {"registry": "doaj", "query": query, "approved_public_value": query,
                                "limit": limit}}, env={"OFFICE_SCIENTIFIC_DOAJ_ENABLED": "1"})
    records = result["records"]
    assert result["registry"] == "doaj" and result["network_used"] is True
    assert result["llm_calls"] == result["ai_tokens"] == 0
    assert 1 <= len(records) <= limit and len({row["doi"] for row in records}) == len(records)
    assert re.fullmatch(r"[0-9a-f]{64}", result["response_sha256"])
    assert all(row["title"] and row["url"].startswith("https://doi.org/") and
               row["verification"] == "registry_metadata_only" for row in records)
    print(json.dumps({"schema": "office.scientific.live_smoke.v1", "registry": "doaj",
                      "search_records": len(records), "response_sha256": result["response_sha256"],
                      "metadata_only": True, "llm_calls": 0}))

def europepmc():
    query="machine learning education"
    result=run({"revision":1,"sources":[],"draft":""},{"operation":"search","parameters":{
        "registry":"europepmc","query":query,"approved_public_value":query,"limit":3}})
    records=result["records"]
    assert result["network_used"] is True and result["registry"]=="europepmc"
    assert result["llm_calls"]==result["ai_tokens"]==0
    assert 1<=len(records)<=3 and all(r["verification"]=="registry_metadata_only" for r in records)
    assert re.fullmatch(r"[0-9a-f]{64}",result["response_sha256"])
    print(json.dumps({"schema":"office.scientific.live_smoke.v1","registry":"europepmc",
                      "search_records":len(records),"response_sha256":result["response_sha256"],
                      "metadata_only":True,"llm_calls":0}))

@contextmanager
def fulltext_timing():
    """Trace the existing single-request public CI fixture; no production hooks."""
    rows = []
    observed = (
        (socket, "getaddrinfo", "dns"),
        (socket.socket, "connect", "tcp_connect"),
        (ssl.SSLContext, "wrap_socket", "tls_handshake"),
        (http.client.HTTPConnection, "getresponse", "response_headers"),
        (http.client.HTTPResponse, "read", "response_body"),
    )

    def timed(fn, phase):
        def wrapped(*args, **kwargs):
            start = monotonic()
            status = "ok"
            try:
                return fn(*args, **kwargs)
            except TimeoutError:
                status = "timeout"
                raise
            except Exception:
                status = "error"
                raise
            finally:
                if len(rows) < 32:
                    rows.append({"phase": phase, "ms": round((monotonic() - start) * 1000), "status": status})
        return wrapped

    start = monotonic()
    try:
        with ExitStack() as stack:
            for owner, name, phase in observed:
                stack.enter_context(patch.object(owner, name, timed(getattr(owner, name), phase)))
            yield
    finally:
        # Intentionally omit provider response content, raw errors, IPs and hostnames.
        print(json.dumps({"schema": "office.scientific.fulltext_timing.v1",
                          "total_ms": round((monotonic() - start) * 1000), "phases": rows}), flush=True)


def europepmc_fulltext():
    # Public CC BY education article, fixed engineering fixture. No user inputs.
    pmcid = "PMC9992853"
    expected_license = "https://creativecommons.org/licenses/by/4.0/"
    try:
        with fulltext_timing():
            result = run({"revision": 1, "sources": [], "draft": ""}, {
                "operation": "evidence",
                "parameters": {"pmcid": pmcid, "approved_public_value": pmcid,
                               "section_start": 1, "section_count": 1},
            }, env={FLAG: "1"})
    except EngineProblem as exc:
        raise SystemExit(f"Europe PMC OA smoke failed (HTTP {exc.status}): {exc}") from None
    assert result["network_used"] is True and result["llm_calls"] == result["ai_tokens"] == 0
    doc = result["document"]
    assert doc["pmcid"] == pmcid and doc["license_url"] == expected_license
    assert doc["authors"] and doc["page"] is None
    assert doc["verification"] == "retrieved_not_fact_verified"
    assert doc["first_block"] == doc["last_block"] == 1
    assert all(re.fullmatch(r"[0-9a-f]{64}", doc[key]) for key in ("raw_sha256", "document_sha256"))
    match, = result["matches"]
    assert match["source_id"] == pmcid and match["source_sha256"] == doc["document_sha256"]
    assert match["start"] == 0 and match["end"] == len(match["text"]) > 0
    expected_id = hashlib.sha256(
        f'{pmcid}:{doc["document_sha256"]}:0:{match["end"]}'.encode()
    ).hexdigest()
    assert match["evidence_id"] == "oa-" + expected_id
    # Do not print the article, its text, authors, or evidence excerpts.
    print(json.dumps({"schema": "office.scientific.live_smoke.v1", "registry": "europepmc-fulltext",
                      "pmcid": pmcid, "license": doc["license_url"],
                      "blocks_returned": 1, "chars": match["end"], "document_sha256": doc["document_sha256"],
                      "verification": doc["verification"], "llm_calls": 0, "storage": "none"}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    checks = {"crossref": crossref, "doaj": doaj, "europepmc": europepmc,
              "europepmc-fulltext": europepmc_fulltext}
    parser.add_argument("--registry", choices=tuple(checks), default="crossref")
    checks[parser.parse_args().registry]()

if __name__ == "__main__":
    main()

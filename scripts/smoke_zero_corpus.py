"""Network smoke for keyless Live Search; never touches Production, D1 or AI."""
import argparse
import json
from hashlib import sha256

import live_search

# Public, unrelated subjects. Never substitute a real user query or project.
TOPICS = ("urban heat island", "điện gió ngoài khơi", "open access publishing")
ENV = {"OFFICE_LIVE_SEARCH_ENABLED": "1"}


def main():
    providers = live_search.configured(ENV)
    assert providers == ["crossref", "europepmc", "wikipedia"]
    reads = None
    missing = []
    for query in TOPICS:
        result = live_search.search(query, providers, 3, ENV)
        records = result["results"]
        assert result["schema"] == "office.live-discovery.v1"
        assert result["query"] == query and result["storage"] == "none" and result["ai_calls"] == 0
        assert [p["provider"] for p in result["providers"]] == providers
        assert len({r["url"] for r in records}) == len(records) <= 9
        assert all(r["verification"] == "discovery_only_not_evidence" for r in records)
        assert all(r["url"].startswith("https://") and "excerpt" not in r for r in records)
        if not records:
            missing.append(query)
        status = {"topic": query, "candidate_count": len(records), "providers": result["providers"],
                  "doi_count": sum(r["url"].startswith("https://doi.org/") for r in records),
                  "storage": result["storage"], "ai_calls": result["ai_calls"]}
        print(json.dumps(status, ensure_ascii=False), flush=True)
        if reads is None:
            reads = next((r["read_target"] for r in records if r.get("read_target", "").startswith("wiki:")), None)
    if reads:
        try:
            result = live_search.read_public(reads, ENV)
        except (live_search.Unavailable, OSError, ValueError, KeyError, TypeError) as exc:
            print(json.dumps({"source_read": "unavailable", "reason": getattr(exc, "code", type(exc).__name__)}))
        else:
            evidence = result["receipt"]
            assert result["storage"] == "none" and result["ai_calls"] == 0
            assert evidence["verification"] == "retrieved_not_fact_verified"
            assert evidence["excerpt_sha256"] == sha256(evidence["excerpt"].encode()).hexdigest()
            print(json.dumps({"source_read": "ok", "target": reads, "excerpt_characters": len(evidence["excerpt"]),
                              "excerpt_sha256": evidence["excerpt_sha256"]}))
    else:
        print(json.dumps({"source_read": "not_run", "reason": "no_wikipedia_candidate"}))
    if missing:
        raise SystemExit("No live candidates for: " + ", ".join(missing))


def doaj():
    env={**ENV,"OFFICE_LIVE_DOAJ_ENABLED":"1"}
    providers=live_search.configured(env)
    assert providers==["crossref","europepmc","wikipedia","doaj"]
    result=live_search.search("solar energy",providers,3,env)
    status=next(p for p in result["providers"] if p["provider"]=="doaj")
    hits=[r for r in result["results"] if "doaj" in r["providers"]]
    print(json.dumps({"doaj":status,"displayed":len(hits),"storage":result["storage"],"ai_calls":result["ai_calls"]}),flush=True)
    assert status["status"]=="ok" and 1<=len(hits)<=3
    assert result["storage"]=="none" and result["ai_calls"]==0
    assert all(r["url"].startswith("https://doi.org/") and r["verification"]=="discovery_only_not_evidence"
               and "excerpt" not in r and ("read_target" not in r or r["read_target"].startswith("pmc:"))
               for r in hits)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--with-doaj",action="store_true")
    (doaj if parser.parse_args().with_doaj else main)()

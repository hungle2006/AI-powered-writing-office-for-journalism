"""Fixed, public-only live registry smoke test. No AI or private project data."""
import argparse
import json
import re
from scientific_runtime import run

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

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", choices=("crossref", "doaj", "europepmc"), default="crossref")
    {"crossref":crossref,"doaj":doaj,"europepmc":europepmc}[parser.parse_args().registry]()

if __name__ == "__main__":
    main()

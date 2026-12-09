"""Fixed, public-only live registry smoke test. No AI or private project data."""
import json
from scientific_runtime import run

def main():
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
if __name__=="__main__":main()

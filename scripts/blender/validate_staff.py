import json,sys
from asset_validation import doc
from pathlib import Path
p=Path(sys.argv[1]);m=json.loads((p/"agents.json").read_text(encoding="utf-8"));r=json.loads((p/"integration-report.json").read_text(encoding="utf-8"))
base=doc(p/"office.glb");assert not base.get("skins")
assert len(m["agents"])==12 and len({a["id"] for a in m["agents"]})==12
assert not any(n.get("name","").startswith("Agent_") for n in base["nodes"])
for a in m["agents"]:
    d=doc(p/a["asset"]);assert sum(n.get("name")==a["node"] for n in d["nodes"])==1,a["id"]
    assert len(d["skins"])==1 and len(d["skins"][0]["joints"])==53,a["id"]
    assert sum("skin" in n and "mesh" in n for n in d["nodes"])==9,a["id"]
    assert any(a["animation"] in clip.get("name","") and clip.get("channels") for clip in d.get("animations",[])),a["id"]
    assert (p/a["asset"]).stat().st_size<20_000_000
assert r["rigged_agents"]==12 and all(x["collisions"]==0 and x["frames_checked"]==5 for x in r["agents"])
print("PASS 12 split rigged characters and environment",json.dumps(r))

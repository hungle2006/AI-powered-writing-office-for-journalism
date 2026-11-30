import json,struct,sys
from pathlib import Path
p=Path(sys.argv[1]);m=json.loads((p/"agents.json").read_text());r=json.loads((p/"integration-report.json").read_text())
def doc(path):
    b=path.read_bytes();magic,v,n=struct.unpack_from("<4sII",b);assert magic==b"glTF" and v==2 and n==len(b)
    return json.loads(b[20:20+struct.unpack_from("<I",b,12)[0]])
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

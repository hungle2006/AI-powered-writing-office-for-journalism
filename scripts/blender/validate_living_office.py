import json,struct,sys
from pathlib import Path
p=Path(sys.argv[1]);b=(p/"office.glb").read_bytes();magic,v,n=struct.unpack_from("<4sII",b);assert magic==b"glTF" and v==2 and n==len(b)
size=struct.unpack_from("<I",b,12)[0];d=json.loads(b[20:20+size]);agents=json.loads((p/"agents.json").read_text())
names=[n.get("name") for n in d["nodes"]];assert len(agents["agents"])==12 and all(names.count(a["node"])==1 for a in agents["agents"])
assert len(d["skins"])==1 and len(d["skins"][0]["joints"])==53
assert sum("skin" in n and "mesh" in n for n in d["nodes"])==9
assert not any("wdg_scruffy_beard" in str(n) for n in names)
assert any("atlas_idle_head" in a.get("name","") and len(a.get("channels",[]))>0 for a in d.get("animations",[]))
for f in ("office.blend","office.png","meeting.png","atlas-office.png","ATTRIBUTION.md","integration-report.json"):assert (p/f).stat().st_size>100,f
print("PASS: 12 unique agents; 1 rigged Atlas with 53 bones and idle animation; office renders and credits")

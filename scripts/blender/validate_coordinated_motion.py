import json,struct,sys
from pathlib import Path
p=Path(sys.argv[1]);m=json.loads((p/"agents.json").read_text());r=json.loads((p/"motion-report.json").read_text())
def doc(path):
    b=path.read_bytes();magic,v,n=struct.unpack_from("<4sII",b);assert magic==b"glTF" and v==2 and n==len(b)
    return json.loads(b[20:20+struct.unpack_from("<I",b,12)[0]])
base=doc(p/"office.glb");assert not base.get("skins") and len(base.get("images",[]))>=4
assert len(m["agents"])==12 and len(r["motion_types"])>=5
for a in m["agents"]:
    d=doc(p/a["asset"]);assert len(d["skins"])==1 and len(d["skins"][0]["joints"])==53,a["id"]
    assert sum("skin" in n and "mesh" in n for n in d["nodes"])==9,a["id"]
    clips=[x for x in d.get("animations",[]) if a["animation"] in x.get("name","")]
    assert len(clips)==1 and len(clips[0]["channels"])>=3,(a["id"],[x.get("name") for x in d.get("animations",[])])
    assert (p/a["asset"]).stat().st_size<25_000_000
assert all(x["frames_checked"]==97 and x["max_foot_error_m"]<=.035 and x["max_bone_scale_error"]<=.005 and x["loop_seam_m"]<=.012 for x in r["agents"])
print("PASS material textures, 12 rigs and tested animations",json.dumps(r))

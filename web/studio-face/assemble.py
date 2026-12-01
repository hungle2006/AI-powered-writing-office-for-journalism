import json,sys,shutil
from pathlib import Path
src,opt=map(Path,sys.argv[1:]);pub=Path("web/vercel-office/public")
manifest=json.loads((src/"agents.json").read_text());manifest["office_asset"]="room/office.gltf"
for a in manifest["agents"]:
 a["asset"]=a["asset"].replace(".glb",".gltf")
 d=json.loads((opt/a["asset"]).read_text())
 names={x for m in d["meshes"] for x in m.get("extras",{}).get("targetNames",[])}
 assert set(a["face_units"])<=names,a["id"]
 assert len(d["skins"][0]["joints"])==53
 assert len(d["animations"])>=1 and any(a["animation"]==x["name"] for x in d["animations"]),a["id"]
 assert sum("skin" in n and "mesh" in n for n in d["nodes"])==9
shutil.copytree(opt,pub,dirs_exist_ok=True,ignore=shutil.ignore_patterns("*-report.json","*.glb"))
(pub/"agents.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2));shutil.copy2(src/"ATTRIBUTION.md",pub/"ATTRIBUTION.md")

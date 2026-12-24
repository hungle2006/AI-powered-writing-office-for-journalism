"""Publish only structural metadata from a clean, tracked public Graphify graph."""
import json
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "graphify-out"
def main():
    g=json.loads((OUT/"graph.json").read_text(encoding="utf-8"))
    revision=json.loads((OUT/"SOURCE_REVISION.json").read_text(encoding="utf-8"))
    sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,timeout=30).strip()
    if revision.get("commit")!=sha or revision.get("dirty") is not False or g.get("built_at_commit") not in (sha,sha[:8],sha[:7]):
        raise ValueError("Only clean current graphs may be published")
    tracked=set(subprocess.check_output(["git","ls-files","-z"],cwd=ROOT,timeout=30).decode("utf-8").split("\x00"))
    allowed=(".py",".mjs",".js",".ts",".tsx",".jsx",".rs",".sql",".json",".toml",".yml",".yaml",".css",".html",".sh",".ps1",".c",".cpp",".h")
    nodes=[]; ids={}; links=[]
    for n in g["nodes"]:
        path=n.get("source_file")
        if not isinstance(path,str):continue
        p=Path(path)
        if p.is_absolute():
            try:p=p.relative_to(ROOT)
            except ValueError:continue
        path=p.as_posix()
        if path not in tracked or not path.endswith(allowed) or len(path)>240 or any(part.startswith(".") and part not in (".github",) for part in p.parts):continue
        label=n.get("label"); loc=n.get("source_location","")
        if not isinstance(label,str) or not 1<=len(label)<=180 or any(ord(c)<32 for c in label):continue
        m=re.fullmatch(r"L([1-9][0-9]{0,7})(?:-L?[0-9]+)?",str(loc))
        line=int(m[1]) if m else 0
        group=n.get("community",-1)
        ids[n["id"]]=len(nodes)
        nodes.append([label,path,line,group if type(group) is int and 0<=group<100000 else -1])
    for e in g["links"]:
        a,b=ids.get(e["source"]),ids.get(e["target"])
        confidence=e.get("confidence")
        relation=e.get("relation","")
        if a is not None and b is not None and a!=b and confidence in ("EXTRACTED","INFERRED") and isinstance(relation,str) and re.fullmatch(r"[A-Za-z0-9_ -]{1,40}",relation):
            links.append([a,b,confidence,relation])
    changed=subprocess.check_output(["git","diff","--name-only","HEAD^","HEAD"],cwd=ROOT,text=True,timeout=30).splitlines()
    changed=[p for p in changed if p in tracked and 0<len(p)<=240 and "\\" not in p and ":" not in p and all(ord(c)>=32 and ord(c)!=127 for c in p) and all(x not in ("",".","..") for x in p.split("/")) and (not p.startswith(".") or p.startswith(".github/"))]
    payload={"schema":"office.graphify.web.v1","commit":sha,"created_at":datetime.now(timezone.utc).isoformat(),
             "graphify_version":revision["graphify_version"],"total_nodes":len(g["nodes"]),"total_edges":len(g["links"]),
             "nodes":nodes,"edges":links,"changed":[p for p in changed if p in tracked and len(p)<=240][:100]}
    raw=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    if not nodes or not links or len(raw)>2_500_000:raise ValueError("Graph web export outside budget")
    (OUT/"website.json").write_bytes(raw)
    print("Graphify website export",sha,len(nodes),len(links),len(raw),"bytes")

if __name__=="__main__":main()

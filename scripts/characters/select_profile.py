"""Generate a licensed per-character manifest from the reviewed registry."""
import argparse,json
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument("--registry",required=True);p.add_argument("--profile",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    r=json.loads(Path(a.registry).read_text(encoding="utf-8"));matches=[x for x in r["profiles"] if x["id"]==a.profile]
    if len(matches)!=1:raise ValueError("Unknown profile")
    x=matches[0];m={k:r[k] for k in ("revision","addon","core_assets","rig","packs")};m.update(x)
    for item in m["assets"]:
        pack=m["packs"][item["pack"]]
        if pack["license"] not in ("CC0-1.0","CC-BY"):raise ValueError("Unapproved source license")
        if not pack["author"] or not pack["evidence"]:raise ValueError("Missing source attribution")
    if sum(i["type"]=="Hair" for i in m["assets"])!=1:raise ValueError("Expected one hair asset")
    Path(a.out).parent.mkdir(parents=True,exist_ok=True);Path(a.out).write_text(json.dumps(m,indent=2))
if __name__=="__main__":main()

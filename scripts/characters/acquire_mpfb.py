"""Resolve pinned MPFB distribution from Blender's official index and acquire CC0 pack."""
import argparse,json,zipfile,shutil
from pathlib import Path

if __package__:
    from .mpfb_addon import acquire_addon, download, sha
else:
    from mpfb_addon import acquire_addon, download, sha

def main():
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    m=json.loads(Path(a.manifest).read_text(encoding="utf-8"));out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
    addon, version = acquire_addon(m["addon"], out)
    pack=out/"system-assets.zip"
    if not pack.exists():download(m["core_assets"]["url"],pack,600_000_000)
    with zipfile.ZipFile(pack) as z:
        if z.testzip() is not None:raise ValueError("Corrupt asset pack")
        target=out/"assets";target.mkdir(exist_ok=True)
        for item in z.infolist():
            path=(target/item.filename).resolve()
            if not path.is_relative_to(target.resolve()):raise ValueError("Unsafe asset path")
            if item.is_dir():path.mkdir(parents=True,exist_ok=True);continue
            path.parent.mkdir(parents=True,exist_ok=True)
            with z.open(item) as src,path.open("wb") as dst:shutil.copyfileobj(src,dst)
    required=[m["skin"]]+[e["file"] for e in m["assets"]]
    found={}
    for name in required:
        paths=list((out/"assets").rglob(name))
        if len(paths)!=1:raise ValueError("Missing or ambiguous asset "+name+": "+str(len(paths)))
        found[name]=str(paths[0])
    report={"addon_version":version,"addon_sha256":sha(addon),"addon_hash_verified":True,"asset_pack_sha256":sha(pack),"asset_pack_hash_independently_pinned":False,"asset_license":m["core_assets"]["license"],"asset_paths":found}
    (out/"acquisition.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=="__main__":main()

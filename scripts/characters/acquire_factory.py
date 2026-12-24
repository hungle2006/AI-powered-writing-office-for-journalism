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
    # Each archive stays isolated; asset resolution never falls back across packs.
    required=[{"file":m["skin"],"pack":"system"}]+m["assets"]
    found={};provenance={}
    for key in sorted({e["pack"] for e in required}):
        spec=m["packs"][key];archive=out/(key+".zip")
        if not archive.exists():
            download(spec["url"],archive,600_000_000)
        target=out/"assets"/key;target.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(archive) as z:
            if z.testzip() is not None:raise ValueError("Corrupt archive "+key)
            if sum(i.file_size for i in z.infolist())>2_000_000_000:raise ValueError("Unpacked archive too large")
            for item in z.infolist():
                path=(target/item.filename).resolve()
                if not path.is_relative_to(target.resolve()):raise ValueError("Unsafe archive path")
                if item.is_dir():path.mkdir(parents=True,exist_ok=True);continue
                path.parent.mkdir(parents=True,exist_ok=True)
                with z.open(item) as src,path.open("wb") as dst:shutil.copyfileobj(src,dst)
        provenance[key]={**spec,"sha256":sha(archive),"independently_pinned":False}
        import re
        norm=lambda v:re.sub(r"[^a-z0-9]","",v.lower())
        for item in required:
            if item["pack"]!=key:continue
            name=item["file"];paths=list(target.rglob(name))
            if not paths:
                paths=[p for p in target.rglob("*") if p.is_file() and p.suffix.lower()==Path(name).suffix.lower() and norm(p.stem)==norm(Path(name).stem)]
            if len(paths)!=1:raise ValueError("Missing or ambiguous asset "+key+"/"+name+": "+str(len(paths)))
            found[name]=str(paths[0])
    report={"addon_version":version,"addon_sha256":sha(addon),"addon_hash_verified":True,"packs":provenance,"asset_paths":found}
    (out/"acquisition.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()

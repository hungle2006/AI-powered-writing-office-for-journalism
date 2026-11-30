"""Resolve pinned MPFB distribution from Blender's official index and acquire CC0 pack."""
import argparse,json,hashlib,urllib.request,urllib.parse,zipfile,shutil,time
from pathlib import Path
def download(url,path,limit):
    if not url.startswith("https://"):raise ValueError("HTTPS required")
    for i in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Blender/4.5 AssetReview"})
            with urllib.request.urlopen(req,timeout=90) as response,path.open("wb") as f:
                total=0
                while True:
                    data=response.read(1024*1024)
                    if not data:break
                    total+=len(data)
                    if total>limit:raise ValueError("Download too large")
                    f.write(data)
            return
        except Exception:
            path.unlink(missing_ok=True)
            if i==2:raise
            time.sleep(2**i)
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    m=json.loads(Path(a.manifest).read_text());out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
    api=m["addon"]["repository"];idx=out/"index.json";download(api,idx,30_000_000)
    doc=json.loads(idx.read_text());entries=doc.get("data",[])
    matches=[e for e in entries if e.get("id")==m["addon"]["id"] and e.get("version")==m["addon"]["version"]]
    if not matches:raise RuntimeError("Pinned extension absent from official index: "+m["addon"]["version"])
    entry=matches[0];url=urllib.parse.urljoin(api,entry["archive_url"]);expected=entry["archive_hash"]
    if not expected.startswith("sha256:"):raise ValueError("Missing official checksum")
    addon=out/"mpfb.zip"
    if not addon.exists() or sha(addon)!=expected[7:]:download(url,addon,200_000_000)
    if sha(addon)!=expected[7:]:raise ValueError("MPFB archive checksum mismatch")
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
    report={"addon_version":entry["version"],"addon_sha256":sha(addon),"addon_hash_verified":True,"packs":provenance,"asset_paths":found}
    (out/"acquisition.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()

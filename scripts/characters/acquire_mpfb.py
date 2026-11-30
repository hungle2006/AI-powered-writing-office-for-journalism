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
    report={"addon_version":entry["version"],"addon_sha256":sha(addon),"addon_hash_verified":True,"asset_pack_sha256":sha(pack),"asset_pack_hash_independently_pinned":False,"asset_license":m["core_assets"]["license"],"asset_paths":found}
    (out/"acquisition.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=="__main__":main()

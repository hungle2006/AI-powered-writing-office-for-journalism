"""Explicit one-time public asset recovery, with offline verification mode."""
import argparse, concurrent.futures, hashlib, json, pathlib, tempfile, urllib.request, urllib.parse, os
ROOT=pathlib.Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"web/vercel-office/asset-manifest.json"
PUBLIC=ROOT/"web/vercel-office/public"
def sha(data): return hashlib.sha1(data).hexdigest()
def path_for(root,name):
    p=pathlib.PurePosixPath(name)
    if not p.parts or p.is_absolute() or ".." in p.parts or "\\" in name or any(part.startswith(".") for part in p.parts):
        raise ValueError("Unexpected manifest path")
    path=root.joinpath(*p.parts)
    if not path.resolve().is_relative_to(root.resolve()) or any(x.is_symlink() for x in [path,*path.parents] if x.is_relative_to(root)):
        raise ValueError("Refuse symlink or path outside root")
    return path
def check(path,item):
    data=path.read_bytes()
    if (item["size"] is not None and len(data)!=item["size"]) or sha(data)!=item["sha1"]:
        raise RuntimeError("Checksum mismatch: "+item["path"])
def main():
    ap=argparse.ArgumentParser()
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recover",action="store_true")
    mode.add_argument("--verify",action="store_true")
    ap.add_argument("--manifest",type=pathlib.Path,default=MANIFEST,
                    help="Active release assets by default; historical manifest must be selected explicitly")
    args=ap.parse_args()
    manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
    entries=manifest["public_assets"]
    if args.verify:
        for item in entries: check(path_for(PUBLIC,item["path"]),item)
        print("Verified",len(entries),"pinned public assets without network")
        return
    origin="https://ai-writing-office.vercel.app/"
    with tempfile.TemporaryDirectory() as d:
        stage=pathlib.Path(d)
        def fetch(item):
            name=item["path"]
            target=path_for(stage,name);target.parent.mkdir(parents=True,exist_ok=True)
            previous=path_for(PUBLIC,name)
            if previous.is_file():
                try:
                    check(previous,item)
                    target.write_bytes(previous.read_bytes())
                    return
                except RuntimeError:pass
            url=origin+urllib.parse.quote(name,safe="/")
            req=urllib.request.Request(url,headers={"Cache-Control":"no-cache","User-Agent":"AI-Writing-Office-Recovery"})
            with urllib.request.urlopen(req,timeout=45) as r:
                if urllib.parse.urlsplit(r.geturl()).netloc!="ai-writing-office.vercel.app":
                    raise RuntimeError("Unexpected origin")
                limit=item["size"] if item["size"] is not None else 4*1024*1024
                data=r.read(limit+1)
                if len(data)>limit:raise RuntimeError("File exceeds pinned size limit")
            target.write_bytes(data);check(target,item)
            print("Verified",name,len(data),flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(fetch,entries))
        # All files must verify before any replacement.
        for item in entries:path_for(PUBLIC,item["path"])
        for item in entries:
            target=path_for(PUBLIC,item["path"])
            target.parent.mkdir(parents=True,exist_ok=True)
            data=path_for(stage,item["path"]).read_bytes()
            if target.is_file() and target.read_bytes()==data:continue
            temp=target.with_name(target.name+".recovery-tmp")
            with temp.open("xb") as f:f.write(data)
            os.replace(temp,target)
    print("Recovered",len(entries),"pinned public assets")
if __name__=="__main__":main()

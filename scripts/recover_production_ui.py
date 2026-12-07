"""Explicit one-time public asset recovery, with offline verification mode."""
import argparse, concurrent.futures, json, pathlib, tempfile, urllib.request, urllib.parse, os, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"web/vercel-office/asset-manifest.json"
PUBLIC=ROOT/"web/vercel-office/public"
# Use the same verifier as the standalone release build.
sys.path.insert(0, str(PUBLIC.parent))
from asset_verification import check, path_for, verify_assets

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
        count = verify_assets(PUBLIC, entries, exact_inventory=args.manifest.resolve() == MANIFEST.resolve())
        print("Verified",count,"pinned public assets without network")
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
                except ValueError:pass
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

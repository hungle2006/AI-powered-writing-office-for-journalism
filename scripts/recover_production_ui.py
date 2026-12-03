"""Explicit recovery command; never executed by the normal web build."""
import argparse, hashlib, json, pathlib, tempfile, urllib.request, urllib.parse, os
ROOT=pathlib.Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"docs/hybrid/production-baseline.json"
PUBLIC=ROOT/"web/vercel-office/public"
def sha(data): return hashlib.sha1(data).hexdigest()
def check(path,item):
    data=path.read_bytes()
    if len(data)!=item["size"] or sha(data)!=item["sha1"]:
        raise RuntimeError("Checksum mismatch: "+item["path"])
def path_for(root,name):
    p=pathlib.PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or len(p.parts)!=1:
        raise ValueError("Unexpected manifest path")
    return root/name
def main():
    ap=argparse.ArgumentParser()
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recover",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args=ap.parse_args()
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries=manifest["public_assets"]
    if args.verify:
        for item in entries: check(path_for(PUBLIC,item["path"]),item)
        print("Verified",len(entries),"pinned public UI assets without network")
        return
    origin="https://ai-writing-office.vercel.app/"
    with tempfile.TemporaryDirectory() as d:
        stage=pathlib.Path(d)
        for item in entries:
            name=item["path"]
            url=origin+urllib.parse.quote(name,safe="")
            req=urllib.request.Request(url,headers={"Cache-Control":"no-cache","User-Agent":"AI-Writing-Office-Recovery"})
            with urllib.request.urlopen(req,timeout=35) as r:
                if urllib.parse.urlsplit(r.geturl()).netloc!="ai-writing-office.vercel.app":
                    raise RuntimeError("Unexpected origin")
                data=r.read(item["size"]+1)
            target=path_for(stage,name);target.write_bytes(data);check(target,item)
            print("Verified",name,len(data))
        # No replacement occurs until all downloads are verified.
        PUBLIC.mkdir(parents=True,exist_ok=True)
        for item in entries:
            target=path_for(PUBLIC,item["path"])
            if target.is_symlink(): raise RuntimeError("Refuse symlink")
        for item in entries:
            name=item["path"]
            target=path_for(PUBLIC,name)
            temp=target.with_name(target.name+".recovery-tmp")
            with temp.open("xb") as f: f.write(path_for(stage,name).read_bytes())
            os.replace(temp,target)
    print("Recovered",len(entries),"pinned public UI assets")
if __name__=="__main__": main()

import json,sys,hashlib
from pathlib import Path
import brotli,gzip,zstandard as zstd
base,pub,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
def stat(p):
 files=[x for x in p.rglob("*") if x.is_file()]
 groups={}
 for x in files:
  k=x.suffix;groups[k]=groups.get(k,0)+x.stat().st_size
 code=[x for x in files if x.suffix in (".mjs",".js",".html",".css")]
 return {"total":sum(groups.values()),"by_extension":groups,"code_raw":sum(x.stat().st_size for x in code),"code_brotli_estimate":sum(len(brotli.compress(x.read_bytes(),quality=11)) for x in code),"files":len(files)}
a,b=stat(base),stat(pub)
old={str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest() for p in base.rglob("*.bin")}
new={}
for p in pub.rglob("*"):
 if not p.is_file():continue
 name=str(p.relative_to(pub))
 if name.endswith(".bin.gz"):raw=gzip.decompress(p.read_bytes());name=name.removesuffix(".gz")
 elif name.endswith(".bin.zst"):raw=zstd.ZstdDecompressor().decompress(p.read_bytes());name=name.removesuffix(".zst")
 elif name.endswith(".bin"):raw=p.read_bytes()
 else:continue
 assert name not in new,"Duplicate "+name
 new[name]=hashlib.sha256(raw).hexdigest()
assert old==new,"Binary assets changed"
r={"baseline":a,"optimized":b,"reduction_pct":100*(1-b["total"]/a["total"]),"code_raw_reduction_pct":100*(1-b["code_raw"]/a["code_raw"]),"code_brotli_estimated_reduction_pct":100*(1-b["code_brotli_estimate"]/a["code_brotli_estimate"]),"budget_pass":b["total"]*2<=a["total"],"decoded_binary_assets_identical":True,"brotli_note":"offline estimated encoded size, not measured Vercel transfer"}
(out/"size-report.json").write_text(json.dumps(r,indent=2));print("SIZE REPORT",json.dumps(r),flush=True)
if not r["budget_pass"]:raise SystemExit("50% total size budget not reached; do not publish")

"""Lossless additional packaging of GLTF metadata and meshopt buffers.
Use the smallest verified encoding per file; original geometry/animation bytes
must be identical on decode. No quantization, LOD or texture quality changes.
"""
import gzip,json,sys,hashlib
from pathlib import Path
import zstandard as zstd
pub,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
def encode(p):
 raw=p.read_bytes()
 choices=[("gz",gzip.compress(raw,compresslevel=9,mtime=0)),("zst",zstd.ZstdCompressor(level=22,write_checksum=True,write_content_size=True).compress(raw))]
 ext,data=min(choices,key=lambda x:len(x[1]))
 if len(data)>=len(raw):return p,{"file":str(p.relative_to(pub)),"before":len(raw),"after":len(raw),"encoding":"none","sha256":hashlib.sha256(raw).hexdigest()}
 decoded=gzip.decompress(data) if ext=="gz" else zstd.ZstdDecompressor().decompress(data)
 assert decoded==raw,p
 dest=p.with_name(p.name+"."+ext);dest.write_bytes(data);p.unlink()
 return dest,{"file":str(p.relative_to(pub)),"output":str(dest.relative_to(pub)),"before":len(raw),"after":len(data),"encoding":ext,"sha256":hashlib.sha256(raw).hexdigest()}
report=[];buffers={}
for p in sorted(pub.rglob("*.bin")):
 dest,row=encode(p);buffers[p.resolve()]=dest;report.append(row)
manifest=json.loads((pub/"agents.json").read_text());models=[(pub/manifest["office_asset"],manifest,"office_asset")]+[(pub/a["asset"],a,"asset") for a in manifest["agents"]]
for p,obj,key in models:
 raw=p.read_text()
 old,d=json.loads(raw),json.loads(raw)  # Independent baseline for round-trip verification.
 for buf in d["buffers"]:
  if "uri" not in buf:continue
  original=(p.parent/buf["uri"]).resolve()
  if original in buffers:buf["uri"]=buffers[original].relative_to(p.parent).as_posix()
 def normalize(x):
  return {**x,"buffers":[{**b,"uri":b["uri"].removesuffix(".gz").removesuffix(".zst")}
                         if "uri" in b else b for b in x["buffers"]]}
 assert normalize(d)==normalize(old),p
 p.write_text(json.dumps(d,separators=(",",":"),ensure_ascii=False))
 dest,row=encode(p);obj[key]=str(dest.relative_to(pub));report.append(row)
manifest["version"]="0.20.6.1-compact";manifest["asset_transport"]="lossless gzip/zstd where smaller"
(pub/"agents.json").write_text(json.dumps(manifest,ensure_ascii=False,separators=(",",":")))
r={"before":sum(x["before"] for x in report),"after":sum(x["after"] for x in report),"files":report,"lossless_roundtrip":True}
(out/"pack-report.json").write_text(json.dumps(r,indent=2));print("PACK REPORT",json.dumps(r),flush=True)

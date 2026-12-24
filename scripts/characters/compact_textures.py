"""Optimize web delivery without changing original geometry, alpha masks or runtime semantics.
Lossy RGB only after per-image quality gates, full resolution, exact alpha.
Normal/data maps are never lossy. Original assets remain in baseline Git commit.
"""
import hashlib,io,json,math,sys
from pathlib import Path
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity
public=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def size(p):return sum(x.stat().st_size for x in p.rglob("*") if x.is_file())
def require(ok,msg):
 if not ok:raise RuntimeError(msg)
before=size(public)
docs={p:json.loads(p.read_text(encoding="utf-8")) for p in public.rglob("*.gltf")}
images={};binary={p:sha(p) for p in public.rglob("*.bin")}
for p,d in docs.items():
 def source(index):
  t=d["textures"][index]
  return t.get("extensions",{}).get("EXT_texture_webp",{}).get("source",t.get("source"))
 for i,im in enumerate(d.get("images",[])):
  file=(p.parent/im["uri"]).resolve()
  require(file.is_file(),"Missing "+str(file))
  images.setdefault(file,{"refs":[],"protected":False,"names":set()})["refs"].append((p,i))
  images[file]["names"].add(im.get("name",""))
 for m in d.get("materials",[]):
  # Only baseColorTexture is eligible. Any texture referenced as data,
  # normal, metallic/roughness, AO or extension is protected.
  def visit(obj,key=""):
   if isinstance(obj,dict):
    if key.endswith("Texture") and key!="baseColorTexture" and isinstance(obj.get("index"),int):
     i=source(obj["index"]);im=d["images"][i];images[(p.parent/im["uri"]).resolve()]["protected"]=True
    for k,v in obj.items():visit(v,k)
   elif isinstance(obj,list):
    for v in obj:visit(v,key)
  visit(m)
report=[];replacements={}
for p,info in sorted(images.items(),key=lambda x:str(x[0])):
 orig=p.read_bytes()
 with Image.open(io.BytesIO(orig)) as f:im=f.convert("RGBA")
 arr=np.asarray(im);alpha=arr[:,:,3];rgb=arr[:,:,:3];visible=alpha>0
 # Preserve all pixels on data maps; no downsample or texture resolution change.
 best=orig;metrics={"encoding":"original","alpha_exact":True,"psnr_db":None,"ssim":None,"p99_rgb_error":0}
 if not info["protected"] and visible.any() and len(orig)>8192:
  for q in (84,88,92,95,98):
   buf=io.BytesIO()
   im.save(buf,format="WEBP",quality=q,method=6,lossless=False,alpha_quality=100,exact=True)
   encoded=buf.getvalue()
   if len(encoded)>=len(best):continue
   with Image.open(io.BytesIO(encoded)) as f:dec=np.asarray(f.convert("RGBA"))
   if dec.shape!=arr.shape or not np.array_equal(dec[:,:,3],alpha):continue
   delta=rgb[visible].astype(np.float32)-dec[:,:,:3][visible].astype(np.float32)
   mse=float(np.mean(delta*delta));psnr=99.0 if mse==0 else 10*math.log10(255*255/mse)
   if psnr<38:continue
   p99=float(np.percentile(np.abs(delta),99))
   if p99>13:continue
   # Compare premultiplied RGB (transparent pixels irrelevant). All pixels
   # retained at source resolution, SSIM measured on full image.
   a=(rgb.astype(np.float32)*(alpha[:,:,None]/255)).astype(np.uint8)
   z=(dec[:,:,:3].astype(np.float32)*(alpha[:,:,None]/255)).astype(np.uint8)
   if min(a.shape[:2])<7:continue
   ssim=float(structural_similarity(a,z,data_range=255,channel_axis=2))
   if ssim<.975:continue
   best=encoded;metrics={"encoding":"webp-q"+str(q),"alpha_exact":True,"psnr_db":psnr,"ssim":ssim,"p99_rgb_error":p99}
   break
 if best!=orig:
  dest=p.parent/(hashlib.sha256(best).hexdigest()+".webp")
  dest.write_bytes(best);replacements[p]=dest
 else:dest=p
 report.append({"source":p.name,"output":dest.name,"names":sorted(info["names"]),"size":list(im.size),"before":len(orig),"after":len(best),"protected":info["protected"],**metrics})
 print("TEXTURE",p.name,len(orig),len(best),metrics,flush=True)
for p,d in docs.items():
 old=json.loads(p.read_text(encoding="utf-8"))
 for i,im in enumerate(d.get("images",[])):
  path=(p.parent/im["uri"]).resolve()
  if path in replacements:
   im["uri"]="../textures/"+replacements[path].name
   im["mimeType"]="image/webp"
 # Assert metadata other than image URIs/mimetype identical, including all
 # materials, accessors, skins, animation, morphs, nodes and compression.
 def strip(x):
  x=json.loads(json.dumps(x))
  for im in x.get("images",[]):im.pop("uri",None);im.pop("mimeType",None)
  return x
 require(strip(d)==strip(old),"Changed scene semantics "+str(p))
 p.write_text(json.dumps(d,separators=(",",":"),ensure_ascii=False))
live=set()
for p,d in docs.items():
 for im in d.get("images",[]):live.add((p.parent/im["uri"]).resolve())
for p in replacements:
 if p not in live:p.unlink()
require(all(p.exists() for p in live),"Missing texture after rewrite")
require(all(sha(p)==v for p,v in binary.items()),"Geometry/animation buffer changed")
after=size(public)
(out/"texture-report.json").write_text(json.dumps({"before_public_bytes":before,"after_texture_stage_bytes":after,"geometry_binary_sha256":{str(p.relative_to(public)):v for p,v in binary.items()},"images":report,"source_resolution_preserved":True,"all_alpha_exact":True,"scene_metadata_unchanged_except_texture_uris":True},indent=2))
print("TEXTURE STAGE",before,after,flush=True)

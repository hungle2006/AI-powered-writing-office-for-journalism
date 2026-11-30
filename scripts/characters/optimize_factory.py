"""Lossless topology preservation, image-only web derivative; retains license credits."""
import io,json,struct,sys,hashlib
from pathlib import Path
from PIL import Image
from prepare_asset import inspect
def require(ok,msg):
    if not ok:raise ValueError(msg)
def load(p):
    b=p.read_bytes();magic,version,total=struct.unpack_from("<4sII",b);require(magic==b"glTF" and version==2 and total==len(b),"GLB header")
    n,k=struct.unpack_from("<I4s",b,12);require(k==b"JSON","JSON chunk")
    d=json.loads(b[20:20+n]);n2,k2=struct.unpack_from("<I4s",b,20+n);require(k2==b"BIN\0","BIN chunk")
    raw=b[28+n:28+n+n2]
    require(len(d["buffers"])==1 and not d.get("extensionsRequired"),"Unsupported source buffers")
    return d,raw
def main(out):
    src=out/"character-hq.glb";d,raw=load(src);before=inspect(d);views=d["bufferViews"]
    data=[raw[v.get("byteOffset",0):v.get("byteOffset",0)+v["byteLength"]] for v in views]
    original=list(data);normal=set();other_data=set()
    for m in d["materials"]:
        for k in ("normalTexture","occlusionTexture"):
            if k in m:normal.add(d["textures"][m[k]["index"]]["source"])
        p=m.get("pbrMetallicRoughness",{})
        if "metallicRoughnessTexture" in p:other_data.add(d["textures"][p["metallicRoughnessTexture"]["index"]]["source"])
    image_views={i["bufferView"] for i in d["images"]};report=[]
    require(not image_views.intersection(a["bufferView"] for a in d["accessors"]),"Image shares geometry accessor")
    for index,img in enumerate(d["images"]):
        i=img["bufferView"];im=Image.open(io.BytesIO(data[i]));im.load();old=im.size
        alpha="A" in im.getbands() or "transparency" in im.info
        if alpha:im=im.convert("RGBA");alpha=im.getchannel("A").getextrema()!=(255,255)
        # Preserve alpha and data maps; no lossy JPEG for normal/roughness.
        limit=1024 if index in normal|other_data or alpha else 2048
        im.thumbnail((limit,limit),Image.Resampling.LANCZOS);buf=io.BytesIO()
        if alpha or index in normal|other_data:
            im.convert("RGBA" if alpha else "RGB").save(buf,format="PNG",optimize=True);img["mimeType"]="image/png"
        else:
            im.convert("RGB").save(buf,format="JPEG",quality=92,subsampling=0,optimize=True);img["mimeType"]="image/jpeg"
        data[i]=buf.getvalue();report.append({"name":img.get("name",""),"before":old,"after":im.size,"alpha_preserved":alpha,"bytes":len(data[i])})
    require(all(data[i]==original[i] for i in range(len(data)) if i not in image_views),"Geometry payload changed")
    binary=bytearray()
    for v,chunk in zip(views,data):
        binary.extend(b"\0"*((-len(binary))%4));v["byteOffset"]=len(binary);v["byteLength"]=len(chunk);binary.extend(chunk)
    binary.extend(b"\0"*((-len(binary))%4));d["buffers"][0]["byteLength"]=len(binary)
    j=json.dumps(d,separators=(",",":")).encode();j+=b" "*((-len(j))%4)
    result=struct.pack("<4sII",b"glTF",2,28+len(j)+len(binary))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(binary),b"BIN\0")+binary
    dst=out/"character-web.glb";dst.write_bytes(result);d2,_=load(dst);require(inspect(d2)==before,"GLB structure changed")
    r={"status":"pass","hq_bytes":src.stat().st_size,"web_bytes":len(result),"target_5MB_met":len(result)<=5_000_000,"candidate_12MB_budget_met":len(result)<=12_000_000,"geometry_unchanged":True,"textures":report,"web_sha256":hashlib.sha256(result).hexdigest()}
    (out/"web-report.json").write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
    require(r["candidate_12MB_budget_met"],"Web candidate exceeds 12 MB; HQ retained")
if __name__=="__main__":main(Path(sys.argv[1]))

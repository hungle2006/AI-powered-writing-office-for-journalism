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
def geometry_views(doc):
    """glTF accessors may omit bufferView (zero-filled) or use sparse overlays."""
    result=set()
    for a in doc.get("accessors",[]):
        if "bufferView" in a:result.add(a["bufferView"])
        if "sparse" in a:
            sp=a["sparse"]
            require(0<sp["count"]<=a["count"],"Invalid sparse accessor count")
            result.add(sp["indices"]["bufferView"])
            result.add(sp["values"]["bufferView"])
    return result
def extract_views(doc,raw):
    result=[]
    for v in doc["bufferViews"]:
        off=v.get("byteOffset",0);size=v["byteLength"]
        require(v["buffer"]==0 and off>=0 and size>0 and off+size<=len(raw),"Buffer view outside binary")
        result.append(raw[off:off+size])
    return result
def main(out):
    src=out/"character-hq.glb";d,raw=load(src);before=inspect(d);views=d["bufferViews"]
    data=extract_views(d,raw)
    original=list(data);normal=set();other_data=set()
    for m in d["materials"]:
        for k in ("normalTexture","occlusionTexture"):
            if k in m:normal.add(d["textures"][m[k]["index"]]["source"])
        p=m.get("pbrMetallicRoughness",{})
        if "metallicRoughnessTexture" in p:other_data.add(d["textures"][p["metallicRoughnessTexture"]["index"]]["source"])
    image_views={i["bufferView"] for i in d["images"]};report=[]
    require(len(image_views)==len(d["images"]),"Shared image bufferView unsupported")
    geo=geometry_views(d)
    require(all(0<=i<len(views) for i in geo|image_views),"Invalid bufferView reference")
    require(not image_views.intersection(geo),"Image shares regular or sparse geometry accessor")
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
    dst=out/"character-web.glb";dst.write_bytes(result);d2,raw2=load(dst);require(inspect(d2)==before,"GLB structure changed")
    check=extract_views(d2,raw2)
    require(d2["accessors"]==d["accessors"] and geometry_views(d2)==geo,"Accessor metadata changed")
    require(all(check[i]==original[i] for i in range(len(check)) if i not in image_views),"Non-image payload changed after serialization")
    r={"status":"pass","hq_bytes":src.stat().st_size,"web_bytes":len(result),"target_5MB_met":len(result)<=5_000_000,"candidate_12MB_budget_met":len(result)<=12_000_000,"geometry_unchanged":True,"protected_geometry_views":len(geo),"sparse_accessors":sum("sparse" in a for a in d["accessors"]),"implicit_zero_accessors":sum("bufferView" not in a for a in d["accessors"]),"textures":report,"web_sha256":hashlib.sha256(result).hexdigest()}
    (out/"web-report.json").write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
    require(r["candidate_12MB_budget_met"],"Web candidate exceeds 12 MB; HQ retained")
if __name__=="__main__":main(Path(sys.argv[1]))

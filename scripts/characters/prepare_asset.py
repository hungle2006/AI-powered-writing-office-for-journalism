"""Acquire, inspect and curate an actual third-party skinned GLB, without bpy."""
import argparse, hashlib, json, math, re, struct, urllib.request, time
from pathlib import Path

def require(ok,msg):
    if not ok: raise ValueError(msg)

def parse_glb(path):
    raw=Path(path).read_bytes()
    require(len(raw)>=20,"GLB header missing")
    magic,version,total=struct.unpack_from("<4sII",raw)
    require(magic==b"glTF" and version==2 and total==len(raw),"invalid GLB header")
    size,kind=struct.unpack_from("<I4s",raw,12)
    require(kind==b"JSON" and size%4==0 and 20+size<=len(raw),"invalid JSON chunk")
    return json.loads(raw[20:20+size]),raw[20+size:]

def write_glb(path,doc,tail):
    body=json.dumps(doc,separators=(",",":"),ensure_ascii=True).encode()
    body+=b" "*((-len(body))%4)
    Path(path).write_bytes(struct.pack("<4sII",b"glTF",2,20+len(body)+len(tail))+struct.pack("<I4s",len(body),b"JSON")+body+tail)

def inspect(doc):
    nodes=doc.get("nodes",[]); skins=doc.get("skins",[]); meshes=doc.get("meshes",[]); acc=doc.get("accessors",[])
    require(bool(skins),"no skin")
    require(all(len(s.get("joints",[]))>=10 and all(0<=j<len(nodes) for j in s["joints"]) for s in skins),"invalid humanoid joints")
    skinned=[n for n in nodes if "skin" in n and "mesh" in n]
    require(bool(skinned),"no skinned mesh nodes")
    triangles=0; weighted=0
    for n in nodes:
        if "mesh" not in n: continue
        for p in meshes[n["mesh"]]["primitives"]:
            require(p.get("mode",4)==4,"expected triangle primitives")
            attrs=p["attributes"]; count=acc[p["indices"]]["count"] if "indices" in p else acc[attrs["POSITION"]]["count"]
            require(count%3==0,"invalid triangle index count"); triangles+=count//3
            if "skin" in n:
                require("JOINTS_0" in attrs and "WEIGHTS_0" in attrs,"skinned primitive missing weights")
                require(acc[attrs["JOINTS_0"]]["count"]==acc[attrs["WEIGHTS_0"]]["count"]==acc[attrs["POSITION"]]["count"],"skin accessor counts disagree")
                weighted+=1
    animations=[]
    joint_ids={j for skin in skins for j in skin["joints"]}
    for a in doc.get("animations",[]):
        require(bool(a.get("channels")),"empty animation")
        bone_channels=[c for c in a["channels"] if c["target"].get("node") in joint_ids and c["target"].get("path") in ("rotation","translation","scale")]
        duration=max((acc[s["input"]].get("max",[0])[0]-acc[s["input"]].get("min",[0])[0] for s in a["samplers"]),default=0)
        animations.append({"name":a.get("name",""),"duration":duration,"bone_channels":len(bone_channels)})
    return {"triangles":triangles,"skins":len(skins),"joints":max(len(s["joints"]) for s in skins),"weighted_primitives":weighted,"animations":animations,"materials":[m.get("name","") for m in doc.get("materials",[])]}

def choose(doc):
    # Keep source motion unchanged; only rename genuinely matching clips.
    src=doc.get("animations",[]); used=set(); output=[]; mapping={}
    patterns=[("idle_standing",r"idle"),("walk_short",r"walk"),("seated_read",r"sit.*read|read.*sit"),("greeting",r"wave|greet"),("present_point",r"point|talk|explain|gesture"),("seated_idle",r"sit")]
    for alias,pattern in patterns:
        found=next((i for i,a in enumerate(src) if i not in used and re.search(pattern,a.get("name",""),re.I)),None)
        if found is None: continue
        used.add(found); a=dict(src[found]); mapping[alias]=a.get("name"); a["name"]=alias; output.append(a)
    require(all(x in mapping for x in ("idle_standing","walk_short")),"source does not contain both idle and walk")
    # No invented seated/read clip. If no matching third office clip exists,
    # preserve another original motion under its original name for inspection.
    if len(output)<3:
        raise ValueError("Fewer than three office-relevant source animations; no unrelated fallback")
    require(len(output)>=3,"source has fewer than three usable animations")
    doc["animations"]=output
    return mapping

def recolor(doc,style):
    changed=[]
    for m in doc.get("materials",[]):
        name=m.get("name",""); n=name.lower()
        p=m.setdefault("pbrMetallicRoughness",{})
        role=next((k for k in ("hair","tie","suit") if (k=="hair" and re.search(r"hair|beard",n)) or (k=="tie" and re.search(r"(^|[^a-z])tie([^a-z]|$)",n)) or (k=="suit" and re.search(r"suit|jacket|coat|blazer|cloth|shirt",n))),None)
        # Do not recolor unnamed or atlas materials: could alter skin/eyes.
        if role and not p.get("baseColorTexture"):
            p["baseColorFactor"]=style[role]; p["roughnessFactor"]=.8 if role=="suit" else .65
            changed.append({"material":name,"role":role})
    return changed

def download(source,path):
    for attempt in range(3):
        try:
            req=urllib.request.Request(source["url"],headers={"User-Agent":"AI-Writing-Office-Asset-Build/1.0"})
            with urllib.request.urlopen(req,timeout=45) as response:
                data=response.read(source["bytes"]+1)
            require(len(data)==source["bytes"],"unexpected asset size")
            digest=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            require(digest==source["git_blob_sha"],"source Git blob digest mismatch")
            path.write_bytes(data); return hashlib.sha256(data).hexdigest()
        except Exception as e:
            print("Download attempt failed:",e)
            if attempt==2: raise
            time.sleep(2**attempt)

def main():
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True);p.add_argument("--output-dir",required=True);args=p.parse_args()
    manifest=json.loads(Path(args.manifest).read_text(encoding="utf-8")); out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    source=manifest["source"]; require(source["license"]=="CC0-1.0","unapproved license")
    sha=download(source,out/"source.glb")
    doc,tail=parse_glb(out/"source.glb"); before=inspect(doc); mapping=choose(doc)
    require(set(manifest["animation_required"])<=set(mapping),"required office clips unavailable")
    changed=recolor(doc,manifest["style"])
    doc.setdefault("extras",{})["agent_id"]=manifest["id"]
    write_glb(out/"curated.glb",doc,tail); after=inspect(doc)
    require(after["triangles"]<=manifest["budgets"]["triangles"],"triangle budget")
    require(all(a["bone_channels"]>0 and a["duration"]>0 for a in after["animations"]),"clip is not animated on skeleton")
    report={"source":source,"sha256":sha,"input":before,"curated":after,"clip_mapping":mapping,"material_changes":changed,"seated_read_available":"seated_read" in mapping,"geometry_preserved":True}
    (out/"source-report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=="__main__": main()

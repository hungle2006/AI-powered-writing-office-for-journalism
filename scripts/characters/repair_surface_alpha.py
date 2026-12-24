"""Repair alpha classification in the actual published glTF files.
No geometry, vertex weights, textures, body morphs, skeletons or animation edits.
Keep deliberate cutouts, eliminate depth-sorting for all character surfaces.
"""
import json, hashlib, sys
from pathlib import Path
from PIL import Image
public=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
manifest=json.loads((public/"agents.json").read_text(encoding="utf-8"))
report=[]
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
for a in manifest["agents"]:
    path=public/a["asset"];doc=json.loads(path.read_text(encoding="utf-8"));old=json.loads(path.read_text(encoding="utf-8"))
    require(len(doc["skins"])==1 and len(doc["skins"][0]["joints"])==53,a["id"])
    role_by_mat={}
    for n in doc["nodes"]:
        if "mesh" not in n:continue
        require("skin" in n,a["id"]+" unskinned mesh "+n["name"])
        role=n.get("extras",{}).get("MhObjectType")
        require(role in ("Basemesh","Eyes","Teeth","Tongue","Clothes","Hair","Eyebrows","Eyelashes"),"Unknown material role "+str(role))
        for p in doc["meshes"][n["mesh"]]["primitives"]:
            mid=p["material"];require(mid not in role_by_mat or role_by_mat[mid]==role,"Shared incompatible material")
            role_by_mat[mid]=role
    require("Hair" in role_by_mat.values(),"No hair "+a["id"])
    rows=[]
    for i,m in enumerate(doc["materials"]):
        role=role_by_mat[i];pbr=m.get("pbrMetallicRoughness",{})
        t=doc["textures"][pbr["baseColorTexture"]["index"]]
        idx=t.get("extensions",{}).get("EXT_texture_webp",{}).get("source",t.get("source"))
        im=doc["images"][idx];image=(path.parent/im["uri"]).resolve()
        require(image.is_file(),"Missing "+str(image))
        with Image.open(image) as pic:
            hist=pic.convert("RGBA").getchannel("A").histogram()
        total=sum(hist);nonopaque=sum(hist[:255]);clear=sum(hist[:32]);intermediate=sum(hist[32:254])
        # Hair cards, lashes and brows require cutout coverage, not sorted
        # blending. Any other genuinely alpha-textured surface retains cutouts.
        # The threshold is deliberately lower for fine hair/lashes.
        cutout=role in ("Hair","Eyebrows","Eyelashes") or clear/total>.0005 or nonopaque/total>.01
        prev=m.get("alphaMode","OPAQUE")
        if cutout:
            m["alphaMode"]="MASK";m["alphaCutoff"]=.20 if role in ("Hair","Eyebrows","Eyelashes") else .5
            # Prevent accidental fully discarded material; source texture is not edited.
            require(sum(hist[int(m["alphaCutoff"]*255):])>0,"Empty alpha mask "+a["id"]+" "+role)
        else:
            m["alphaMode"]="OPAQUE";m.pop("alphaCutoff",None)
        rows.append({"material":m.get("name"),"role":role,"before":prev,"after":m["alphaMode"],"alpha_clear_fraction":clear/total,"alpha_nonopaque_fraction":nonopaque/total,"alpha_intermediate_fraction":intermediate/total,"cutoff":m.get("alphaCutoff"),"image_sha256":hashlib.sha256(image.read_bytes()).hexdigest()})
    require(all(m["alphaMode"]!="BLEND" for m in doc["materials"]),"Blend remains")
    # Metadata-only proof. Texture and binary buffers are not rewritten.
    require({k:v for k,v in doc.items() if k!="materials"}=={k:v for k,v in old.items() if k!="materials"},"Geometry or animation changed")
    path.write_text(json.dumps(doc,separators=(",",":")))
    report.append({"id":a["id"],"materials":rows,"skin_joints":53,"geometry_and_animation_unchanged":True})
manifest["version"]="0.20.4-surface-integrity";(public/"agents.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
(out/"surface-report.json").write_text(json.dumps({"status":"pass","agents":report,"visual_approval":False,"note":"Alpha metadata only; geometry or clothing penetration is a separate QA issue."},indent=2))
print("SURFACE PASS",len(report),"agents",sum(len(a["materials"]) for a in report),"materials")

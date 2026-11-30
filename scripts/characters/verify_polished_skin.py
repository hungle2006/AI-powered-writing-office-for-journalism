"""Verify real skin data and mesh identity against original MPFB GLB."""
import json,struct,math,sys
from pathlib import Path
def require(ok,msg):
    if not ok:raise ValueError(msg)
def load(path):
    b=Path(path).read_bytes();magic,version,size=struct.unpack_from("<4sII",b)
    require(magic==b"glTF" and version==2 and size==len(b),"Invalid GLB")
    n,typ=struct.unpack_from("<I4s",b,12);require(typ==b"JSON","JSON chunk")
    d=json.loads(b[20:20+n]);size,typ=struct.unpack_from("<I4s",b,20+n);require(typ==b"BIN\0","BIN chunk")
    return d,b[28+n:28+n+size]
def accessor(d,raw,index):
    a=d["accessors"][index];v=d["bufferViews"][a["bufferView"]]
    fmt={5121:"B",5123:"H",5125:"I",5126:"f"}[a["componentType"]]
    dim={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[a["type"]]
    item=struct.Struct("<"+fmt*dim);stride=v.get("byteStride",item.size)
    offset=v.get("byteOffset",0)+a.get("byteOffset",0)
    require("sparse" not in a and stride>=item.size,"Unsupported accessor")
    require(offset+(a["count"]-1)*stride+item.size<=v.get("byteOffset",0)+v["byteLength"]<=len(raw),"Accessor bounds")
    return [item.unpack_from(raw,offset+i*stride) for i in range(a["count"])]
def inspect(path):
    d,raw=load(path);require(len(d["skins"])==1,"Expected one skin")
    joint_names=[d["nodes"][i]["name"] for i in d["skins"][0]["joints"]]
    require(len(joint_names)==53 and len(set(joint_names))==53,"Joint count")
    results={}
    for n in d["nodes"]:
        if "mesh" not in n:continue
        name=n["name"];require(name not in results and n.get("skin")==0,"Unskinned or duplicate mesh "+name)
        tris=0;verts=0;error=0.
        for p in d["meshes"][n["mesh"]]["primitives"]:
            a=p["attributes"];require("JOINTS_0" in a and "WEIGHTS_0" in a,"Missing weights "+name)
            j=accessor(d,raw,a["JOINTS_0"]);w=accessor(d,raw,a["WEIGHTS_0"]);pos=accessor(d,raw,a["POSITION"])
            require(len(j)==len(w)==len(pos),"Attribute count "+name)
            require(all(all(0<=i<len(joint_names) for i in row) for row in j),"Invalid joint index "+name)
            require(all(all(math.isfinite(x) and x>=0 for x in row) for row in w),"Invalid weights "+name)
            err=max(abs(sum(row)-1) for row in w);require(err<.001,"Weight sum "+name);error=max(error,err)
            inds=accessor(d,raw,p["indices"]);require(len(inds)%3==0 and all(0<=row[0]<len(pos) for row in inds),"Index range "+name)
            verts+=len(pos);tris+=len(inds)//3
        results[name]={"type":n.get("extras",{}).get("MhObjectType"),"triangles":tris,"vertices":verts,"max_weight_error":error}
    require(len(results)==9,"Expected nine source mesh nodes")
    return {"joints":joint_names,"meshes":results}
def compare(base,candidate):
    a,b=inspect(base),inspect(candidate)
    require(a["joints"]==b["joints"] and a["meshes"].keys()==b["meshes"].keys(),"Character identity changed")
    for name,m in b["meshes"].items():
        before=a["meshes"][name]
        require(m["type"]==before["type"],"Asset type changed")
        if m["type"]=="Hair":require(m["triangles"]==2272,"Unexpected hair count")
        else:require(m["triangles"]==before["triangles"] and m["vertices"]==before["vertices"],"Nonhair topology changed "+name)
    return {"status":"pass","scope":"GLB skin data, indices and mesh identities",**b}
if __name__=="__main__":
    r=compare(sys.argv[1],sys.argv[2]);Path(sys.argv[3]).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))

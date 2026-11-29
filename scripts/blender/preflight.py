"""Check source syntax, candidate topology, proportions and explicit budgets.
Does not import bpy, run Blender, or certify visual quality.
"""
import ast
from collections import Counter
import json, math
from pathlib import Path
import sys
from character_geometry import proportions, head_surface, hair_surface

ROOT=Path(__file__).resolve().parents[2]
def require(ok,message):
    if not ok: raise ValueError(message)

def check_closed_mesh(vertices,faces):
    require(all(len(v)==3 and all(math.isfinite(x) for x in v) for v in vertices),"nonfinite vertex")
    edges=Counter(); directions=Counter(); triangles=0; volume=0.; graph={i:set() for i in range(len(vertices))}
    for f in faces:
        require(len(f)>=3 and len(set(f))==len(f),"degenerate face indices")
        require(all(0<=i<len(vertices) for i in f),"bad vertex index")
        for a,b in zip(f,f[1:]+f[:1]):
            edges[tuple(sorted((a,b)))]+=1
            directions[(a,b)]+=1
            graph[a].add(b); graph[b].add(a)
        p=vertices[f[0]]
        for i in range(1,len(f)-1):
            q=vertices[f[i]]; r=vertices[f[i+1]]
            u=[q[j]-p[j] for j in range(3)]; v=[r[j]-p[j] for j in range(3)]
            cross=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
            require(sum(c*c for c in cross)>1e-20,"zero area triangle")
            triangles+=1
            volume+=(p[0]*(q[1]*r[2]-q[2]*r[1])+p[1]*(q[2]*r[0]-q[0]*r[2])+p[2]*(q[0]*r[1]-q[1]*r[0]))/6
    require(all(n==2 for n in edges.values()),"open/nonmanifold edge")
    require(all(directions[(a,b)]==directions[(b,a)]==1 for a,b in edges),"inconsistent winding")
    require(bool(vertices) and all(graph.values()),"unused vertices")
    seen={0}; stack=[0]
    while stack:
        for n in graph[stack.pop()]-seen:
            seen.add(n); stack.append(n)
    require(len(seen)==len(vertices),"disconnected surface")
    require(volume>1e-9,"inverted or zero signed volume")
    return triangles

def check_proportions(p):
    require(p.neck_bottom<=p.collar_top-.015,"neck/collar gap")
    require(p.neck_top>=p.head_center-p.head_height+.02,"neck/head gap")
    require(.035<=p.neck_top-p.neck_bottom<=.17,"invalid neck length")
    require(.025<=p.head_center-p.head_height-p.collar_top<=.075,"visible neck proportion")
    require(.015<=p.trouser_waist-p.jacket_hem<=.10,"waist overlap out of range")

def main():
    for path in sorted((ROOT/"scripts/blender").glob("*.py")):
        ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
    checks=[]
    for variant in range(12):
        p=proportions(variant%4!=0,variant)
        check_proportions(p)
        head=check_closed_mesh(*head_surface(p.head_center,variant))
        hair=check_closed_mesh(*hair_surface(p.head_center,variant))
        require(head+hair<=4000,"candidate head/hair budget exceeded")
        checks.append({"variant":variant,"head_triangles":head,"hair_triangles":hair})
    result={"status":"pass","scope":"candidate geometry only; not Blender or full office",
            "variants":checks,"full_scene_budget":{"triangles_target":250000,"glb_bytes_target":12000000,"draw_calls_target":200},
            "requires_future_blender_validation":True,"requires_visual_review":True}
    out=ROOT/"build/preflight";out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=="__main__": main()

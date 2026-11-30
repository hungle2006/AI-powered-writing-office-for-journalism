"""Repair exported Blender deform weights without retaining mutable RNA group references."""
import math
from mathutils.kdtree import KDTree

def require(ok,msg):
    if not ok:raise RuntimeError(msg)

def normalize_deform_weights(obj,bone_names,allow_hair_donor=False):
    # Blender MeshVertex.groups entries are live RNA references. Removing an
    # entry can invalidate later entries in that vertex's array. Snapshot
    # plain integers/floats before changing ANY membership.
    ids={int(g.index) for g in obj.vertex_groups if g.name in bone_names}
    require(bool(ids),"No deform groups: "+obj.name)
    snapshot=[[(int(g.group),float(g.weight)) for g in v.groups if g.group in ids] for v in obj.data.vertices]
    require(all(math.isfinite(w) and w>=0 for row in snapshot for _,w in row),"Invalid source weights: "+obj.name)
    positive=[[(gi,w) for gi,w in row if w>1e-8] for row in snapshot]
    valid=[i for i,row in enumerate(positive) if row]
    missing=[i for i,row in enumerate(positive) if not row]
    require(bool(valid),"No weighted vertices: "+obj.name)
    require(not missing or allow_hair_donor,"Unweighted non-hair vertices: "+obj.name)
    distances=[]
    if missing:
        kd=KDTree(len(valid))
        for i in valid:kd.insert(obj.matrix_world@obj.data.vertices[i].co,i)
        kd.balance()
        for i in missing:
            _,near,dist=kd.find(obj.matrix_world@obj.data.vertices[i].co)
            require(dist<=.08,"Missing hair weight too far from donor: "+obj.name)
            distances.append(float(dist));positive[i]=list(positive[near])
    changed={};remove_by_group={}
    for i,row in enumerate(positive):
        top=sorted(row,key=lambda x:(-x[1],x[0]))[:4]
        total=math.fsum(w for _,w in top)
        require(total>1e-8,"Zero repaired weight: "+obj.name)
        expected=[(gi,w/total) for gi,w in top]
        old=snapshot[i]
        if len(old)!=len(expected) or dict(old).keys()!=dict(expected).keys() or any(abs(dict(old)[gi]-w)>1e-6 for gi,w in expected):
            changed[i]=expected
            for gi,_ in old:remove_by_group.setdefault(gi,[]).append(i)
    # Remove all affected memberships in group-index batches, then add only
    # expected influences. No read or iteration of live RNA during mutation.
    for gi,indices in sorted(remove_by_group.items()):
        obj.vertex_groups[gi].remove(indices)
    for i,row in changed.items():
        for gi,w in row:obj.vertex_groups[gi].add([i],w,"REPLACE")
    obj.data.update()
    worst=0.;bad=[]
    for i,v in enumerate(obj.data.vertices):
        actual=[(int(g.group),float(g.weight)) for g in v.groups if g.group in ids]
        err=abs(math.fsum(w for _,w in actual)-1)
        worst=max(worst,err)
        if err>=1e-4 or len(actual)>4 or any(not math.isfinite(w) or w<0 for _,w in actual):
            if len(bad)<8:bad.append({"vertex":i,"sum":sum(w for _,w in actual),"actual":actual,"expected":changed.get(i)})
        elif i in changed:
            exp=dict(changed[i]);act=dict(actual)
            if act.keys()!=exp.keys() or any(abs(act[g]-exp[g])>1e-5 for g in exp):
                if len(bad)<8:bad.append({"vertex":i,"actual":actual,"expected":changed[i]})
    require(not bad,"Invalid weights after repair: "+obj.name+"; samples="+str(bad))
    return {"mesh":obj.name,"normalized_vertices":len(changed),"zero_vertices_repaired":len(missing),"max_donor_distance_m":max(distances,default=0),"max_sum_error":worst}

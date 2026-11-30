"""Continuous rest mesh editing on the pinned Atlas; preserve original skeleton."""
import math
from mathutils import Vector
from polish_character import normalize

def smooth(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)

def sculpt(obj,rig):
    me=obj.data;me.update();world=obj.matrix_world;inv=world.inverted()
    pts=[world@v.co for v in me.vertices]
    lo=min(p.z for p in pts);height=max(p.z for p in pts)-lo
    scale=height/4.845;cx=(min(p.x for p in pts)+max(p.x for p in pts))/2
    mats={i:m.name.split(".")[0] for i,m in enumerate(me.materials) if m}
    use=[set() for _ in me.vertices]
    for f in me.polygons:
        for i in f.vertices:use[i].add(mats.get(f.material_index,""))
    groups={g.index:g for g in obj.vertex_groups}
    hips=obj.vertex_groups.get("Hips");abd=obj.vertex_groups.get("Abdomen")
    if not hips or not abd:raise ValueError("Pelvis weights missing")
    palms={}
    for side in ("L","R"):
        p=rig.matrix_world@rig.data.bones["Palm."+side].head_local
        end=rig.matrix_world@rig.data.bones["Fingers."+side].tail_local
        direction=(end-p).normalized();palms[side]=(p,direction)
    stats={"hem_vertices":0,"hem_reweighted":0,"hand_vertices":0,"scalp_vertices":0,"beard_vertices":0,"max_vertex_displacement_ratio":0.}
    normalmat=world.to_3x3().inverted().transposed()
    for vertex,p in zip(me.vertices,pts):
        u=use[vertex.index];x=(p.x-cx)/scale;y=p.y/scale;z=(p.z-lo)/scale
        new=p.copy()
        if u=={"Shirt"} and abs(x)<.68 and 2.34<z<2.95 and y>.02:
            # Rear-only hem, taper toward pelvis; pin boundaries and preserve UV.
            a=smooth((2.95-z)/.38)*smooth((y-.02)/.18)*smooth((.68-abs(x))/.15)
            if a>.001:
                new.y-=.055*scale*a
                new.z+=.022*scale*a
                stats["hem_vertices"]+=1
                values={g.group:g.weight for g in vertex.groups}
                # Blend abdomen-following tail towards pelvis, avoiding thigh-driven flare.
                transfer=0.
                for i,val in list(values.items()):
                    name=groups[i].name
                    if name=="Abdomen" or name.startswith("UpperLeg"):
                        amount=val*.36*a;values[i]-=amount;transfer+=amount
                if transfer>1e-8:
                    values[hips.index]=values.get(hips.index,0)+transfer
                    for i,val in values.items():groups[i].add([vertex.index],val,"REPLACE")
                    stats["hem_reweighted"]+=1
        if u=={"Skin"}:
            for side,(palm,axis) in palms.items():
                influence=sum(g.weight for g in vertex.groups if groups[g.group].name in ("Palm."+side,"MiddleHand."+side,"Fingers."+side,"Thumb1."+side,"Thumb2."+side))
                if influence<.7:continue
                delta=p-palm;along=delta.dot(axis);radial=delta-axis*along
                a=smooth((influence-.7)/.29)*smooth(along/(.035*height))
                if a>.001:
                    new=palm+axis*along*(1-.045*a)+radial*(1-.12*a)
                    stats["hand_vertices"]+=1
                break
        if u=={"Hair"} and z>4.49:
            a=smooth((z-4.49)/.17)
            angle=math.atan2(y,x)
            # Fine curved grooves on continuous scalp surface, not separate ribbons.
            wave=.65*math.sin(13*angle+8*(z-4.49))+.35*math.sin(25*angle+11*(z-4.49))
            new+=(normalmat@vertex.normal).normalized()*(.00065*height*a*wave)
            stats["scalp_vertices"]+=1
        if u=={"Hair"} and 4.12<z<4.37 and y<-.04:
            a=smooth((z-4.12)/.09)*smooth((4.37-z)/.10)
            new+=(normalmat@vertex.normal).normalized()*(-.00045*height*a)
            stats["beard_vertices"]+=1
        movement=(new-p).length/height
        stats["max_vertex_displacement_ratio"]=max(stats["max_vertex_displacement_ratio"],movement)
        vertex.co=inv@new
    me.update();normalize(obj,[rig])
    if stats["max_vertex_displacement_ratio"]>.016:raise ValueError("Regional sculpt excessive: "+str(stats))
    if not all(stats[k]>0 for k in ("hem_vertices","hem_reweighted","hand_vertices","scalp_vertices")):raise ValueError("Expected regional edits missing: "+str(stats))
    stats["new_finger_bones"]=0;stats["added_faces"]=0
    return stats

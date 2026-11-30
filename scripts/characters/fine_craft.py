"""Fine craft on existing Atlas mesh. No clothing overlays or new joints."""
import bpy,math
from mathutils import Vector
from regional_sculpt import smooth

def region_data(obj):
    me=obj.data;me.update();pts=[obj.matrix_world@v.co for v in me.vertices]
    lo=min(p.z for p in pts);height=max(p.z for p in pts)-lo
    scale=height/4.845;cx=(min(p.x for p in pts)+max(p.x for p in pts))/2
    mats={i:m.name.split(".")[0] for i,m in enumerate(me.materials) if m}
    use=[set() for _ in me.vertices]
    for f in me.polygons:
        for i in f.vertices:use[i].add(mats.get(f.material_index,""))
    return me,pts,lo,height,scale,cx,mats,use

def finish_color(obj):
    me,pts,lo,height,scale,cx,mats,use=region_data(obj)
    # Preserve the already working garment colors. Fill other loops explicitly
    # only for materials which actually use this shared color attribute.
    attr=me.color_attributes.get("TailoringColor")
    if attr is None:raise ValueError("Missing garment corner colors")
    target={"Hair","Beard chestnut","Lip natural","Details","TieTexture","Leather upper"}
    counts={}
    ranges={}
    for f in me.polygons:
        name=mats.get(f.material_index,"")
        if name not in target:continue
        for li in f.loop_indices:
            p=pts[me.loops[li].vertex_index];x=(p.x-cx)/scale;y=p.y/scale;z=(p.z-lo)/scale
            angle=math.atan2(y,x)
            if name=="Hair":
                # Coherent swept locks, crown-to-temple darkening and warm highlights.
                a=.5+.5*math.cos(12*angle+9*(z-4.49)+2.2*math.sin(3*angle))
                b=smooth((z-4.47)/.26);factor=.78+.37*a+.20*b
                c=(.051,.025,.012)
            elif name=="Beard chestnut":
                a=.5+.5*math.sin(62*x+12*z+2*math.sin(22*z));factor=.80+.29*a
                c=(.045,.026,.014)
            elif name=="Lip natural":
                a=math.exp(-(x/.055)**2);factor=.91+.11*a
                c=(.29,.145,.095)
            elif name in ("Details","TieTexture"):
                # Subtle woven ivory fabric, not a replacement collar overlay.
                a=.5+.5*math.cos(42*x+7*z);factor=.94+.06*a
                c=(.70,.69,.62) if name=="Details" else (.69,.70,.66)
            else:
                a=smooth((z-.025)/.11);factor=.75+.25*a;c=(.035,.029,.024)
            attr.data[li].color=(*(min(1,k*factor) for k in c),1)
            counts[name]=counts.get(name,0)+1
            r=ranges.setdefault(name,[factor,factor]);r[0]=min(r[0],factor);r[1]=max(r[1],factor)
    for i,name in mats.items():
        if name not in target or name not in counts:continue
        mat=me.materials[i];nodes=mat.node_tree.nodes;links=mat.node_tree.links
        bs=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
        for link in list(bs.inputs["Base Color"].links):links.remove(link)
        vc=nodes.new("ShaderNodeVertexColor");vc.layer_name=attr.name
        links.new(vc.outputs["Color"],bs.inputs["Base Color"])
    me.color_attributes.active_color=attr
    if not all(counts.get(n,0)>0 for n in ("Hair","Beard chestnut","Lip natural")):raise ValueError("Missing face finish region")
    return {"corner_counts":counts,"factor_ranges":ranges,"new_faces":0,"method":"continuous region color gradients"}

def optimize_hem(obj,rig,select_clip):
    me,pts,lo,height,scale,cx,mats,use=region_data(obj)
    inv=obj.matrix_world.inverted()
    selected={}
    for vert,p in zip(me.vertices,pts):
        x=(p.x-cx)/scale;y=p.y/scale;z=(p.z-lo)/scale
        if use[vert.index]=={"Shirt"} and abs(x)<.68 and 2.25<z<2.99 and y>.02:
            a=smooth((2.99-z)/.40)*smooth((y-.02)/.18)*smooth((.68-abs(x))/.15)
            if a>.01:selected[vert.index]=a
    if not selected:raise ValueError("Rear hem selection empty")
    originals={i:me.vertices[i].co.copy() for i in selected}
    scene=bpy.context.scene
    def evaluate(clip):
        end=select_clip(clip);scene.frame_set(max(2,end//2));bpy.context.view_layer.update()
        deps=bpy.context.evaluated_depsgraph_get();eo=obj.evaluated_get(deps);em=eo.to_mesh()
        try:
            if len(em.vertices)!=len(me.vertices):raise ValueError("Unexpected evaluated topology")
            p={i:eo.matrix_world@em.vertices[i].co for i in selected}
            hip=(rig.matrix_world@rig.pose.bones["UpperLeg.L"].head+rig.matrix_world@rig.pose.bones["UpperLeg.R"].head)/2
            if clip=="seated_idle":
                knee=(rig.matrix_world@rig.pose.bones["LowerLeg.L"].head+rig.matrix_world@rig.pose.bones["LowerLeg.R"].head)/2
                forward=knee-hip;forward.z=0;forward.normalize()
            else:forward=Vector((0,-1,0))
            rear=sorted((-(q-hip).dot(forward)/height for q in p.values()))
            return rear[min(len(rear)-1,int(.90*len(rear)))],p
        finally:eo.to_mesh_clear()
    baseline,base_seated=evaluate("seated_idle");_,base_standing=evaluate("idle_standing")
    trials=[];best=(baseline,0.,0.)
    def apply(dx,dz):
        for i,a in selected.items():me.vertices[i].co=inv@(pts[i]+Vector((0,-dx*height*a,dz*height*a)))
        me.update();obj.update_tag();bpy.context.view_layer.update()
    for dx,dz in ((.004,0),(.007,0),(.010,0),(.007,.003),(.010,.003)):
        apply(dx,dz);score,posed=evaluate("seated_idle");_,standing=evaluate("idle_standing")
        drift=max((standing[i]-base_standing[i]).length/height for i in selected)
        seated_drift=max((posed[i]-base_seated[i]).length/height for i in selected)
        accepted=math.isfinite(score) and drift<=.015 and seated_drift<=.02 and score<best[0]-1e-5
        trials.append({"inward_ratio":dx,"upward_ratio":dz,"seated_rear_extent_p90":score,"standing_max_drift":drift,"seated_max_drift":seated_drift,"accepted_as_best":accepted})
        if accepted:best=(score,dx,dz)
    apply(best[1],best[2])
    final,_=evaluate("seated_idle")
    if final>baseline+1e-5:raise ValueError("Rear hem regression")
    return {"vertices":len(selected),"before_rear_extent_p90":baseline,"after_rear_extent_p90":final,"improvement_ratio":baseline-final,"applied_inward_ratio":best[1],"applied_upward_ratio":best[2],"trials":trials,"scope":"one seated and one standing pose, not cloth simulation"}

"""Import actual rigged asset, validate deformation, export GLB and render review."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from motion_checks import sample_collection, displacement
p=argparse.ArgumentParser();p.add_argument("--output-dir",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(a.output_dir).resolve();source=json.loads((out/"source-report.json").read_text(encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out/"curated.glb"))
scene=bpy.context.scene
rigs=[o for o in scene.objects if o.type=="ARMATURE"]
meshes=[o for o in scene.objects if o.type=="MESH"]
if not rigs or not meshes: raise RuntimeError("Imported rig or mesh missing")
weighted=[o for o in meshes if any(m.type=="ARMATURE" and m.object in rigs for m in o.modifiers)]
if not weighted: raise RuntimeError("No actual armature modifier")
from polish_character import refine
polish=refine(weighted,rigs)
from detail_character import finish
from tailor_surface import refine_garment
if len(weighted)!=1 or len(rigs)!=1:raise RuntimeError("Expected pinned Atlas rig and mesh")
polish["garment"]=refine_garment(weighted[0])
from regional_sculpt import sculpt
polish["regional_sculpt"]=sculpt(weighted[0],rigs[0])
detail,detail_report=finish(weighted[0],rigs[0]);weighted.append(detail);meshes.append(detail)
polish["version"]="0.11.0";polish["base_revision"]="cf98d92f296fb8d12dc8655ac1520b81f8b1f426";polish["regional_details"]=detail_report
(out/"craft-report.json").write_text(json.dumps(polish,indent=2))
for obj in weighted:
    deform_names={b.name for r in rigs for b in r.data.bones if b.use_deform}
    valid_groups={g.index for g in obj.vertex_groups if g.name in deform_names}
    for v in obj.data.vertices:
        total=sum(g.weight for g in v.groups if g.group in valid_groups)
        if not math.isfinite(total) or abs(total-1)>0.025:
            raise RuntimeError("Invalid normalized deform weights: "+obj.name+" vertex "+str(v.index)+" total "+str(total))
tracks=[]
for obj in rigs:
    ad=obj.animation_data
    if ad:
        tracks.extend((obj,t) for t in ad.nla_tracks)
if not tracks: raise RuntimeError("Importer did not preserve animation tracks")
clip_names=list(source["clip_mapping"])
def select_clip(name):
    matched=0;end=1
    for obj in rigs:
        ad=obj.animation_data
        if not ad: continue
        ad.action=None
        for bone in obj.pose.bones: bone.matrix_basis=Matrix.Identity(4)
        for t in ad.nla_tracks:
            good=t.name==name or t.name.startswith(name+".") or any(s.action and (s.action.name==name or s.action.name.startswith(name+".")) for s in t.strips)
            t.mute=not good;t.is_solo=False
            if good:
                matched+=1
                for s in t.strips: end=max(end,int(s.frame_end))
    if not matched: raise RuntimeError("Missing imported track: "+name+"; "+str([t.name for _,t in tracks]))
    bpy.context.view_layer.update()
    return end
from fine_craft import finish_color,optimize_hem
polish["fine_color"]=finish_color(weighted[0])
polish["hem_pose_optimization"]=optimize_hem(weighted[0],rigs[0],select_clip)
(out/"craft-report.json").write_text(json.dumps(polish,indent=2))
# Probe actual evaluated mesh vertex motion across at least three frames.
def sample_vertices():
    deps=bpy.context.evaluated_depsgraph_get();points=[]
    for obj in weighted:
        eo=obj.evaluated_get(deps);m=eo.to_mesh()
        try:
            points.extend(sample_collection(m.vertices,lambda v: eo.matrix_world@v.co))
        finally:eo.to_mesh_clear()
    return points
def lowest_body_vertex():
    deps=bpy.context.evaluated_depsgraph_get();eo=weighted[0].evaluated_get(deps);me=eo.to_mesh()
    try:return min((eo.matrix_world@v.co).z for v in me.vertices)
    finally:eo.to_mesh_clear()
motion={}
for name in clip_names:
    end=select_clip(name);scene.frame_set(1);base=sample_vertices()
    maximum=0.;floor_samples=[lowest_body_vertex()]
    for f in (max(2,end//4),max(2,end//2),max(2,3*end//4),end):
        scene.frame_set(f);pts=sample_vertices()
        maximum=max(maximum,displacement(base,pts));floor_samples.append(lowest_body_vertex())
    if maximum<=1e-5: raise RuntimeError("No evaluated deformation: "+name)
    motion[name]={"frames":end,"max_sample_displacement":maximum,"lowest_z_samples":floor_samples,"lowest_z_range":max(floor_samples)-min(floor_samples)}
# Export before expensive renders. Every track remains independently addressable.
for obj,t in tracks:t.mute=False;t.is_solo=False
for rig in rigs: rig["agent_id"]="atlas"
scene.frame_set(1)
bpy.ops.export_scene.gltf(filepath=str(out/"atlas.glb"),export_format="GLB",export_animation_mode="NLA_TRACKS",export_animations=True,export_skins=True,export_extras=True)
from prepare_asset import parse_glb,inspect,require
export_doc,_=parse_glb(out/"atlas.glb")
export=inspect(export_doc)
names={a["name"] for a in export["animations"] if a["bone_channels"]>0 and a["duration"]>0}
require(set(clip_names)<=names,"missing exported clips: "+str(names))
require(6000<=export["triangles"]<=15000 and (out/"atlas.glb").stat().st_size<=12000000,"export budget")
(out/"blender-report.json").write_text(json.dumps({"rigs":len(rigs),"bones":sum(len(r.data.bones) for r in rigs),"weighted_meshes":len(weighted),"motion":motion,"visual_approval":False},indent=2))
(out/"export-preflight.json").write_text(json.dumps(export,indent=2))

end=select_clip("idle_standing");scene.frame_set(max(1,end//2))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"atlas.blend"))
# Bounds from evaluated meshes, so camera fitting does not depend on source units.
def bounds():
    deps=bpy.context.evaluated_depsgraph_get(); pts=[]
    for o in meshes:
        eo=o.evaluated_get(deps)
        pts.extend(eo.matrix_world@Vector(v) for v in eo.bound_box)
    lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)));hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)))
    return lo,hi
lo,hi=bounds();center=(lo+hi)/2;height=hi.z-lo.z
if height<=0: raise RuntimeError("Invalid bounds")
scene.world=bpy.data.worlds.new("Studio");scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.27,.34,.39,1);scene.world.node_tree.nodes["Background"].inputs[1].default_value=.55
def light(name,offset,power,color):
    d=bpy.data.lights.new(name,"AREA");d.energy=power*height**2;d.size=height*1.4;d.color=color
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=center+Vector(offset)*height;o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
light("Key",(1,-2,2),75,(1,.87,.74));light("Fill",(-2,-1,1),40,(.72,.85,1));light("Rim",(0,2,2),90,(1,.82,.65))
floor_z=min(motion["idle_standing"]["lowest_z_samples"])-.001*height
bpy.ops.mesh.primitive_plane_add(size=height*200,location=(center.x,center.y,floor_z))
floor=bpy.data.materials.new("Studio floor");floor.diffuse_color=(.11,.15,.17,1);bpy.context.object.data.materials.append(floor)
d=bpy.data.cameras.new("Review camera");cam=bpy.data.objects.new("Review camera",d);scene.collection.objects.link(cam);scene.camera=cam;d.type="ORTHO"
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=48;scene.cycles.use_denoising=True
scene.render.resolution_x=1000;scene.render.resolution_y=1250;scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
def render(name,angle,portrait=False,focus=None,zoom=None):
    target=center.copy(); target.z=lo.z+height*(.87 if portrait else .5)
    if focus is not None:target=focus.copy()
    cam.location=target+Vector((math.sin(angle)*3,-math.cos(angle)*3,.10 if portrait else .24))*height
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    d.ortho_scale=height*(zoom if zoom is not None else (.42 if portrait else 1.25))
    scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
# Fit before the expensive portrait and motion renders. Persist failure diagnostics.
seat_parts=[]
if "seated_idle" in clip_names:
    end=select_clip("seated_idle");scene.frame_set(max(2,end//2))
    from seat_fit import fit_chair
    try:
        seat_parts,seat=fit_chair(weighted[0],rigs[0],height,floor_z)
    except ValueError as error:
        (out/"seat-report.json").write_text(json.dumps({"status":"failed","reason":str(error)},indent=2))
        # Preserve character previews and fail the separate chair validator later.
        seat={"status":"failed","reason":str(error)}
        for ob in list(scene.objects):
            if ob.type=="MESH" and ob not in meshes and ob.name!="Plane" and (ob.name.startswith(("Upholstered seat","Front leg","Rear upright","Continuous side rail","Connected back cushion"))):
                bpy.data.objects.remove(ob,do_unlink=True)
    (out/"seat-report.json").write_text(json.dumps(seat,indent=2))
    for ob in seat_parts:ob.hide_render=True
    end=select_clip("idle_standing");scene.frame_set(max(1,end//2))
for name,angle in [("front",0),("three-quarter",math.pi/4),("side",math.pi/2),("back",math.pi)]:render(name,angle)
render("portrait",math.pi/8,True)
render("face-front",0,True)
render("face-profile",math.pi/2,True)
render("portrait-opposite",math.pi+math.pi/8,True)
render("hair-detail",math.pi/3,True,center+Vector((0,0,.43*height)),.25)
hand=rigs[0].matrix_world@rigs[0].pose.bones["Palm.L"].head
render("hand-detail",math.pi/3,True,hand,.21)
end=select_clip("walk_short")
for i,f in enumerate((1,max(2,end//4),max(2,end//2),max(2,3*end//4))):
    scene.frame_set(f);render("walk-pose" if i==0 else "walk-phase-"+str(i),math.pi/4)
if "seated_idle" in clip_names:
    end=select_clip("seated_idle");scene.frame_set(max(2,end//2));render("seated-pose",math.pi/4)
    render("seated-rear",math.pi*1.25)
    if seat_parts:
        for ob in seat_parts:ob.hide_render=False
        render("seated-chair-review",math.pi/4)
        render("seated-chair-side",math.pi/2)
        for ob in seat_parts:bpy.data.objects.remove(ob,do_unlink=True)
end=select_clip("idle_standing");scene.frame_set(max(1,end//2))
# Separate review file includes the lighting/camera, but GLB is still character-only.
bpy.ops.wm.save_as_mainfile(filepath=str(out/"atlas-studio.blend"))
(out/"blender-report.json").write_text(json.dumps({"rigs":len(rigs),"bones":sum(len(r.data.bones) for r in rigs),"weighted_meshes":len(weighted),"motion":motion,"visual_approval":False},indent=2))
print("Rigged asset exported and preview rendered")

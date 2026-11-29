"""Import actual rigged asset, validate deformation, export GLB and render review."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument("--output-dir",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(a.output_dir).resolve();source=json.loads((out/"source-report.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out/"curated.glb"))
scene=bpy.context.scene
rigs=[o for o in scene.objects if o.type=="ARMATURE"]
meshes=[o for o in scene.objects if o.type=="MESH"]
if not rigs or not meshes: raise RuntimeError("Imported rig or mesh missing")
weighted=[o for o in meshes if any(m.type=="ARMATURE" and m.object in rigs for m in o.modifiers)]
if not weighted: raise RuntimeError("No actual armature modifier")
for obj in weighted:
    if any(not v.groups for v in obj.data.vertices): raise RuntimeError("Unweighted vertices: "+obj.name)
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
        for t in ad.nla_tracks:
            good=t.name==name or t.name.startswith(name+".") or any(s.action and (s.action.name==name or s.action.name.startswith(name+".")) for s in t.strips)
            t.mute=not good;t.is_solo=False
            if good:
                matched+=1
                for s in t.strips: end=max(end,int(s.frame_end))
    if not matched: raise RuntimeError("Missing imported track: "+name+"; "+str([t.name for _,t in tracks]))
    bpy.context.view_layer.update()
    return end
# Probe actual evaluated mesh vertex motion across at least three frames.
def sample_vertices():
    deps=bpy.context.evaluated_depsgraph_get();points=[]
    for obj in weighted:
        eo=obj.evaluated_get(deps);m=eo.to_mesh()
        try:
            step=max(1,len(m.vertices)//256)
            points.extend(tuple(eo.matrix_world@v.co) for v in m.vertices[::step])
        finally:eo.to_mesh_clear()
    return points
motion={}
for name in clip_names:
    end=select_clip(name);scene.frame_set(1);base=sample_vertices()
    maximum=0.
    for f in (max(2,end//4),max(2,end//2),max(2,3*end//4),end):
        scene.frame_set(f);pts=sample_vertices()
        if len(pts)!=len(base): raise RuntimeError("Topology changed during animation")
        maximum=max(maximum,max((math.dist(x,y) for x,y in zip(base,pts)),default=0))
    if maximum<=1e-5: raise RuntimeError("No evaluated deformation: "+name)
    motion[name]={"frames":end,"max_sample_displacement":maximum}
# Export all imported NLA tracks, before introducing cameras/lights/floor.
for obj,t in tracks:t.mute=False;t.is_solo=False
scene.frame_set(1)
bpy.ops.export_scene.gltf(filepath=str(out/"atlas.glb"),export_format="GLB",export_animation_mode="NLA_TRACKS",export_animations=True,export_skins=True,export_extras=True)
rigs[0]["agent_id"]="atlas"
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
bpy.ops.mesh.primitive_plane_add(size=height*200,location=(center.x,center.y,lo.z-.003*height))
floor=bpy.data.materials.new("Studio floor");floor.diffuse_color=(.11,.15,.17,1);bpy.context.object.data.materials.append(floor)
d=bpy.data.cameras.new("Review camera");cam=bpy.data.objects.new("Review camera",d);scene.collection.objects.link(cam);scene.camera=cam;d.type="ORTHO"
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=40;scene.cycles.use_denoising=True
scene.render.resolution_x=900;scene.render.resolution_y=1100;scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
def render(name,angle,portrait=False):
    target=center.copy(); target.z=lo.z+height*(.87 if portrait else .5)
    cam.location=target+Vector((math.sin(angle)*3,-math.cos(angle)*3,.10 if portrait else .24))*height
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    d.ortho_scale=height*(.42 if portrait else 1.25)
    scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
for name,angle in [("front",0),("three-quarter",math.pi/4),("side",math.pi/2),("back",math.pi)]:render(name,angle)
render("portrait",math.pi/8,True)
render("portrait-opposite",math.pi+math.pi/8,True)
end=select_clip("walk_short");scene.frame_set(max(2,end//3));render("walk-pose",math.pi/4)
(out/"blender-report.json").write_text(json.dumps({"rigs":len(rigs),"bones":sum(len(r.data.bones) for r in rigs),"weighted_meshes":len(weighted),"motion":motion,"visual_approval":False},indent=2))
print("Rigged asset exported and preview rendered")

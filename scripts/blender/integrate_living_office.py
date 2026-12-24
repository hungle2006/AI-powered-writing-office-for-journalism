"""Integrate the approved-source Atlas Control derivative into the original 12-agent office."""
import bpy,sys,math,json,argparse
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
p=argparse.ArgumentParser();p.add_argument("--office",required=True);p.add_argument("--atlas",required=True);p.add_argument("--out",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
source=Path(a.office).resolve();atlas=Path(a.atlas).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
bpy.ops.wm.open_mainfile(filepath=str(source/"office.blend"))
scene=bpy.context.scene;old=bpy.data.objects.get("Agent_Atlas");require(old is not None,"Old Atlas missing")
for o in list(old.children_recursive):bpy.data.objects.remove(o,do_unlink=True)
bpy.data.objects.remove(old,do_unlink=True)
before=set(scene.objects)
bpy.ops.import_scene.gltf(filepath=str(atlas/"character-web.glb"))
imported=[o for o in scene.objects if o not in before];rigs=[o for o in imported if o.type=="ARMATURE"];require(len(rigs)==1,"One Atlas rig required")
rig=rigs[0];require(len(rig.data.bones)==53,"53 bones required")
meshes=[o for o in imported if o.type=="MESH" and any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers)]
require(len(meshes)==9,"Nine skinned character meshes without beard expected")
require(not any("beard" in o.name.lower() for o in meshes),"Unwanted beard")
helpers=[o for o in imported if o.type=="MESH" and o not in meshes]
shapes={b.custom_shape for b in rig.pose.bones if b.custom_shape}
require(all(o in shapes for o in helpers),"Unexpected mesh")
for o in helpers:o.hide_render=True
# Pose natural lowered arms, using directions in armature coordinates.
def aim(name,target):
    pb=rig.pose.bones[name];v=pb.tail-pb.head
    require(v.length>1e-5,"Zero length bone "+name)
    q=v.normalized().rotation_difference(Vector(target).normalized())
    point=pb.head.copy();pb.matrix=Matrix.Translation(point)@q.to_matrix().to_4x4()@Matrix.Translation(-point)@pb.matrix
    bpy.context.view_layer.update()
for suffix in ("l","r"):
    pb=rig.pose.bones["upperarm_"+suffix];sign=1 if pb.head.x>0 else -1
    aim("upperarm_"+suffix,(sign*.17,-.08,-1))
    aim("lowerarm_"+suffix,(sign*.12,-.20,-1))
# Group all imported roots with a new stable semantic agent root.
root=bpy.data.objects.new("Agent_Atlas",None);scene.collection.objects.link(root)
for o in imported:
    if o.parent is None and o not in helpers:
        world=o.matrix_world.copy();o.parent=root;o.matrix_world=world
bpy.context.view_layer.update()
def bounds():
    dg=bpy.context.evaluated_depsgraph_get();pts=[o.evaluated_get(dg).matrix_world@Vector(v) for o in meshes for v in o.evaluated_get(dg).bound_box]
    return Vector(tuple(min(p[i] for p in pts) for i in range(3))),Vector(tuple(max(p[i] for p in pts) for i in range(3)))
lo,hi=bounds();height=hi.z-lo.z;require(1.1<height<2.2,"Unexpected model height")
scale=1.75/height;root.scale=(scale,)*3;root.rotation_euler.z=math.radians(-45)
root.location=(6.08,3.70,0.055-lo.z*scale);bpy.context.view_layer.update()
lo,hi=bounds();require(abs(lo.z-.055)<.02,"Feet ground mismatch")
root["agent_id"]="atlas";root["pose"]="standing";root["model"]="atlas-office-control"
# Actual subtle head motion, not a walk/typing animation.
head=rig.pose.bones["head"];head.rotation_mode="QUATERNION";initial=head.rotation_quaternion.copy()
scene.render.fps=24;scene.frame_start=1;scene.frame_end=97
for frame,angle in [(1,0),(25,3),(49,0),(73,-3),(97,0)]:
    head.rotation_quaternion=initial@Quaternion((0,0,1),math.radians(angle));head.keyframe_insert(data_path="rotation_quaternion",frame=frame,group="Head idle")
if rig.animation_data and rig.animation_data.action:rig.animation_data.action.name="atlas_idle_head"
scene.frame_set(1);bpy.context.view_layer.update()
# Verify the actual evaluated Atlas geometry against nearby authored furniture.
from mathutils.bvhtree import BVHTree
dg=bpy.context.evaluated_depsgraph_get()
def bvh(o):
    eo=o.evaluated_get(dg);me=eo.to_mesh()
    try:return BVHTree.FromPolygons([eo.matrix_world@v.co for v in me.vertices],[tuple(p.vertices) for p in me.polygons],all_triangles=False)
    finally:eo.to_mesh_clear()
furniture=[o for o in before if o.type=="MESH" and any(k in o.name.lower() for k in ("conference table","table pedestal","chair","meeting screen","meeting media wall")) and o.name in bpy.data.objects]
trees=[(o.name,bvh(o)) for o in furniture]
collisions=[]
for frame in (1,25,49,73,97):
    scene.frame_set(frame);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    for o in meshes:
        tree=bvh(o)
        for name,other in trees:
            if tree.overlap(other):collisions.append({"frame":frame,"mesh":o.name,"furniture":name})
require(not collisions,"Atlas intersects meeting furniture: "+str(collisions[:8]))
scene.frame_set(1)
manifest=json.loads((source/"agents.json").read_text(encoding="utf-8"));manifest["version"]="0.16-preview";manifest["rigged"]=False;manifest["rigged_agents"]=["atlas"]
for agent in manifest["agents"]:
    if agent["id"]=="atlas":agent.update({"position":list(root.location),"pose":"standing","activity":"coordination","mesh":"mpfb_skinned","rigged":True,"animation":"atlas_idle_head"})
    else:agent["rigged"]=False
require(len(manifest["agents"])==12 and all(bpy.data.objects.get(x["node"]) for x in manifest["agents"]),"Agent registry mismatch")
(out/"agents.json").write_text(json.dumps(manifest,indent=2))
(out/"ATTRIBUTION.md").write_text((atlas/"ATTRIBUTION.md").read_text(encoding="utf-8"))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
# Convert font and curve objects in a copy of the scene's export state.
bpy.ops.object.select_all(action="DESELECT")
for o in list(scene.objects):
    if o.type in ("FONT","CURVE"):
        bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.convert(target="MESH");bpy.ops.object.select_all(action="DESELECT")
for o in scene.objects:
    if o.type in ("MESH","EMPTY","ARMATURE") and o not in helpers and not o.name.startswith("Render backdrop"):
        o.hide_set(False);o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/"office.glb"),export_format="GLB",use_selection=True,export_extras=True,export_skins=True,export_animations=True)
# Render original architectural camera and new integrated character detail.
cam=scene.camera;require(cam is not None,"Office camera missing")
scene.render.engine="CYCLES";scene.cycles.samples=40;scene.cycles.use_denoising=True;scene.render.resolution_percentage=100
def render(name,location,target,scale,w,h):
    cam.location=location;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(out/name);bpy.ops.render.render(write_still=True)
render("office.png",(18,-25,19),(0,0,.65),21.8,1600,1200)
render("meeting.png",(10,-3,6),(4.9,2.6,1),6.4,1400,1000)
render("atlas-office.png",(3.8,1.1,1.9),(6.08,3.70,1.1),2.25,1000,1250)
(out/"integration-report.json").write_text(json.dumps({"status":"pass","agents":12,"rigged_agents":1,"bones":53,"weighted_meshes":len(meshes),"height_m":float(hi.z-lo.z),"furniture_collision_frames":5,"collisions":collisions,"motion":"atlas_idle_head only","other_agents":"legacy static","visual_approval":False},indent=2))

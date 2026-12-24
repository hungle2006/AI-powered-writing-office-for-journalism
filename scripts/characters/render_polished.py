"""Import the optimized rigged GLB in Blender, validate and render real previews."""
import bpy,sys,math,json,argparse,struct
from mathutils import Matrix
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:]);out=Path(a.out).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out/"atlas-polished.glb"))
scene=bpy.context.scene
expected=json.loads((out/"skin-report.json").read_text(encoding="utf-8"))
rigs=[o for o in scene.objects if o.type=="ARMATURE"];all_meshes=[o for o in scene.objects if o.type=="MESH"]
def require(ok,msg):
    if not ok:raise ValueError(msg)
diagnostic={"status":"checking","scene_meshes":[{"name":o.name,"data":o.data.name,"type":o.get("MhObjectType"),"modifiers":[{"type":m.type,"target":m.object.name if m.type=="ARMATURE" and m.object else None} for m in o.modifiers]} for o in all_meshes],"rigs":[{"name":o.name,"bones":len(o.data.bones)} for o in rigs]}
(out/"import-diagnostics.json").write_text(json.dumps(diagnostic,indent=2))
print(json.dumps(diagnostic,indent=2))
require(len(rigs)==1 and len(rigs[0].data.bones)==53,"Rig count")
rig=rigs[0];require({b.name for b in rig.data.bones}==set(expected["joints"]),"Bone names differ")
# Blender may add a mesh object used only as an armature's custom display shape.
# Only ignore proven bone-display shapes, never ignore an unweighted character mesh.
helpers={b.custom_shape for b in rig.pose.bones if b.custom_shape}
meshes=[];used=set()
for name,info in expected["meshes"].items():
    exact=[o for o in all_meshes if o.name==name]
    if not exact:
        exact=[o for o in all_meshes if o.name.startswith(name+".") and o.name[len(name)+1:].isdigit()]
    require(len(exact)==1,"Missing or ambiguous imported character mesh: "+name)
    o=exact[0];require(o not in used,"Duplicate mesh mapping")
    used.add(o);meshes.append(o)
    require(any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers),"Missing armature modifier: "+name)
    ids={g.index for g in o.vertex_groups if g.name in expected["joints"]}
    require(bool(ids) and len(o.data.vertices)>0,"Empty deform groups: "+name)
    require(all(abs(sum(g.weight for g in v.groups if g.group in ids)-1)<.025 for v in o.data.vertices),"Weight normalization: "+name)
    o.data.calc_loop_triangles();require(len(o.data.loop_triangles)==info["triangles"],"Triangle count: "+name)
extras=[o for o in all_meshes if o not in used]
require(all(o in helpers for o in extras),"Unexpected non-character meshes: "+str([o.name for o in extras if o not in helpers]))
for o in extras:o.hide_render=True
weighted=meshes
hair=[o for o in meshes if "short01" in o.name];require(len(hair)==1,"Hair missing")
# Confirm actual deformation of fitted hair when rotating the head.
def sample_hair():
    dg=bpy.context.evaluated_depsgraph_get();eo=hair[0].evaluated_get(dg);me=eo.to_mesh()
    try:return [eo.matrix_world@v.co for v in me.vertices]
    finally:eo.to_mesh_clear()
bpy.context.view_layer.update();before=sample_hair()
head=rig.pose.bones["head"];original=head.matrix_basis.copy()
try:
    head.matrix_basis=original@Matrix.Rotation(math.radians(12),4,"Z")
    bpy.context.view_layer.update();after=sample_hair()
    require(len(before)==len(after),"Hair topology changed with pose")
    movement=max((a-b).length for a,b in zip(before,after))
    require(movement>.001,"No evaluated hair movement")
finally:
    head.matrix_basis=original;bpy.context.view_layer.update()
diagnostic.update({"status":"pass","character_meshes":len(meshes),"display_helpers":[o.name for o in extras],"hair_pose_displacement_m":movement})
(out/"import-diagnostics.json").write_text(json.dumps(diagnostic,indent=2))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"atlas-polished.blend"))
deps=bpy.context.evaluated_depsgraph_get();pts=[o.evaluated_get(deps).matrix_world@Vector(v) for o in meshes for v in o.evaluated_get(deps).bound_box]
lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)));hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)));height=hi.z-lo.z;center=(lo+hi)/2
require(.8<height<2.6,"Unexpected height")
world=bpy.data.worlds.new("Neutral charcoal studio");world.use_nodes=True;scene.world=world;world.node_tree.nodes["Background"].inputs[0].default_value=(.20,.24,.29,1);world.node_tree.nodes["Background"].inputs[1].default_value=.40
for name,off,power,color,size in [("Key",(1,-2,2),115,(1,.91,.81),1.15),("Fill",(-2,-1,1),65,(.81,.90,1),1.4),("Hair rim",(0,2,2),130,(1,.82,.65),.9)]:
    d=bpy.data.lights.new(name,"AREA");d.energy=power*height**2;d.size=height*size;d.color=color
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=center+Vector(off)*height;o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
d=bpy.data.cameras.new("Review");cam=bpy.data.objects.new("Review",d);scene.collection.objects.link(cam);scene.camera=cam;d.type="ORTHO"
scene.render.engine="CYCLES";scene.cycles.samples=64;scene.cycles.use_denoising=True;scene.render.resolution_x=1000;scene.render.resolution_y=1250;scene.render.resolution_percentage=100
def render(name,angle,focus,scale,elevation=.08):
    cam.location=focus+Vector((math.sin(angle)*3,-math.cos(angle)*3,elevation))*height;cam.rotation_euler=(focus-cam.location).to_track_quat("-Z","Y").to_euler();d.ortho_scale=height*scale
    scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
focus=Vector((center.x,center.y,lo.z+.91*height))
for name,angle in [("hair-front",0),("hair-three-quarter",math.pi/4),("hair-profile",math.pi/2),("hair-back",math.pi)]:render(name,angle,focus,.26)
render("hair-crown",math.pi/4,focus+Vector((0,0,.035*height)),.23,1.6)
render("full-body",math.pi/4,center,1.2)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"atlas-studio.blend"))
(out/"blender-report.json").write_text(json.dumps({"status":"pass","rigs":1,"bones":53,"weighted_meshes":len(weighted),"hair_triangles":2272,"hair_pose_displacement_m":movement,"display_helpers":[o.name for o in extras],"renders":6,"visual_approval":False,"animation_retargeted":False},indent=2))

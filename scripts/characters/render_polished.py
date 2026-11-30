"""Import the optimized rigged GLB in Blender, validate and render real previews."""
import bpy,sys,math,json,argparse
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:]);out=Path(a.out).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out/"atlas-polished.glb"))
scene=bpy.context.scene
rigs=[o for o in scene.objects if o.type=="ARMATURE"];meshes=[o for o in scene.objects if o.type=="MESH"]
def require(ok,msg):
    if not ok:raise ValueError(msg)
require(len(rigs)==1 and len(rigs[0].data.bones)==53,"Rig count")
weighted=[o for o in meshes if any(m.type=="ARMATURE" and m.object==rigs[0] for m in o.modifiers)]
require(len(weighted)==len(meshes)==9,"Weighted mesh count")
for o in weighted:
    bones={b.name for b in rigs[0].data.bones};ids={g.index for g in o.vertex_groups if g.name in bones}
    require(all(abs(sum(g.weight for g in v.groups if g.group in ids)-1)<.025 for v in o.data.vertices),"Weight normalization: "+o.name)
hair=[o for o in meshes if "short01" in o.name];require(len(hair)==1,"Hair missing")
hair[0].data.calc_loop_triangles();require(len(hair[0].data.loop_triangles)==2272,"Hair triangle count")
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
(out/"blender-report.json").write_text(json.dumps({"status":"pass","rigs":1,"bones":53,"weighted_meshes":len(weighted),"hair_triangles":2272,"renders":6,"visual_approval":False,"animation_retargeted":False},indent=2))

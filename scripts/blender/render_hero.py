"""G2 candidate views, only after G1 geometry passes; no full office."""
import argparse,sys,json
from pathlib import Path
import bpy
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument("--output-dir",required=True)
args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(args.output_dir).resolve()
assert json.loads((out/"geometry-report.json").read_text(encoding="utf-8"))["status"]=="pass"
scene=bpy.context.scene
scene.world=bpy.data.worlds.new("Studio");scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.32,.38,.44,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.5
def area(name,loc,power,size,color):
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=loc
    o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat("-Z","Y").to_euler()
area("Key",(2,3,4),260,3,(1,.84,.70))
area("Fill",(-3,2,2.8),130,3,(.75,.85,1))
area("Rim",(0,-3,3),240,2,(1,.8,.62))
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,.008))
floor=bpy.data.materials.new("Backdrop");floor.diffuse_color=(.095,.13,.15,1)
bpy.context.object.data.materials.append(floor)
d=bpy.data.cameras.new("Review camera");cam=bpy.data.objects.new("Review camera",d);scene.collection.objects.link(cam)
scene.camera=cam;d.type="ORTHO"
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=48;scene.cycles.use_denoising=True
scene.render.resolution_x=800;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
for name,loc,target,scale in [("front",(0,4,1.05),(0,0,.86),1.95),("three-quarter",(2.7,3.4,1.65),(0,0,.96),2.15),("side",(4,0,1.05),(0,0,.96),2.15),("back",(0,-4,1.05),(0,0,.96),2.15),("portrait",(0.85,3,1.58),(0,0,1.48),.64)]:
    cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler();d.ortho_scale=scale
    scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
print("G2 candidate views generated; human visual approval still required")

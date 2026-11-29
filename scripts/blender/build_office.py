"""Procedural room geometry for headless CI, not final artwork."""
import argparse
import sys
from pathlib import Path
import bpy
from mathutils import Vector

parser=argparse.ArgumentParser()
parser.add_argument("--output-dir",required=True)
args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(args.output_dir).resolve()
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

def material(name,color):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(*color,1)
    return m

wood=material("Oak",(0.58,0.35,0.19))
sage=material("Sage",(0.20,0.38,0.29))
ivory=material("Ivory",(0.83,0.79,0.68))
ink=material("Ink",(0.04,0.07,0.09))
screen=material("Screen",(0.17,0.43,0.5))

def box(name,loc,size,mat):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object
    o.name=name
    o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat)
    bevel=o.modifiers.new("Soft edges","BEVEL")
    bevel.width=0.025
    bevel.segments=2
    o.modifiers.new("Normals","WEIGHTED_NORMAL")
    return o

box("Floor",(0,0,-0.12),(8,6,0.24),wood)
box("Back wall",(0,3,1.35),(8,0.15,2.7),ivory)
box("Left wall",(-4,0,1.35),(0.15,6,2.7),ivory)
for i,x in enumerate((-2.4,0,2.4)):
    box(f"Desk_{i}",(x,1.2,0.82),(1.8,0.9,0.10),wood)
    for dx in (-0.76,0.76):
        for dy in (-0.34,0.34):
            box(f"Leg_{i}",(x+dx,1.2+dy,0.39),(0.08,0.08,0.78),ink)
    box(f"Monitor_{i}",(x,1.5,1.22),(0.75,0.12,0.46),ink)
    box(f"Display_{i}",(x,1.433,1.22),(0.67,0.012,0.38),screen)
    box(f"MonitorStand_{i}",(x,1.5,0.98),(0.10,0.12,0.24),ink)
    box(f"Chair_{i}",(x,0.18,0.46),(0.55,0.55,0.12),sage)
    box(f"ChairBack_{i}",(x,-0.08,0.75),(0.55,0.12,0.62),sage)
    box(f"ChairBase_{i}",(x,0.18,0.24),(0.18,0.18,0.48),ink)
box("Meeting table",(0,-1.65,0.76),(2.5,0.95,0.13),wood)
for x in (-0.9,0.9):
    box("Meeting leg",(x,-1.65,0.35),(0.14,0.65,0.7),ink)
scene=bpy.context.scene
scene.world=bpy.data.worlds.new("Office World")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(0.22,0.27,0.30,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=0.5
def area(name,location,energy,size):
    data=bpy.data.lights.new(name,"AREA")
    data.energy=energy
    data.shape="DISK"
    data.size=size
    obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    obj.location=location
    obj.rotation_euler=(Vector((0,0,0))-obj.location).to_track_quat("-Z","Y").to_euler()
area("Key",(2,-4,8),1800,6)
area("Fill",(-3,1,6),900,5)
camera_data=bpy.data.cameras.new("Camera")
camera=bpy.data.objects.new("Camera",camera_data)
scene.collection.objects.link(camera)
camera.location=(10,-12,10)
camera.rotation_euler=(Vector((0,0,0.8))-camera.location).to_track_quat("-Z","Y").to_euler()
camera_data.type="ORTHO"
camera_data.ortho_scale=12
scene.camera=camera
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=16
scene.cycles.use_denoising=True
scene.render.resolution_x=800
scene.render.resolution_y=600
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.filepath=str(out/"office.png")
bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
bpy.ops.object.select_all(action="DESELECT")
for obj in scene.objects:
    if obj.type=="MESH":
        obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/"office.glb"),export_format="GLB",use_selection=True)
bpy.ops.render.render(write_still=True)

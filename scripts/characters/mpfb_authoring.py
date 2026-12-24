"""Shared authoring steps; the published renderer and assets do not import this module."""
import argparse
import importlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def service(suffix,key):
    for name in tuple(sys.modules):
        if name.endswith("mpfb.services."+suffix):
            return getattr(importlib.import_module(name),key)
    raise RuntimeError("MPFB module missing: "+suffix)

def export_hierarchy(human, Export, Object):
    root=Export.create_character_copy(human,name_suffix="_export")
    body=Object.find_object_of_type_amongst_nearest_relatives(root,"Basemesh")
    require(body is not None,"Missing export body")
    Export.bake_modifiers_remove_helpers(body,bake_masks=True,bake_subdiv=True,remove_helpers=True,also_proxy=True)
    children=Object.get_list_of_children(root)
    export_objects=[root]+list(children)
    meshes=[o for o in export_objects if o.type=="MESH"];rigs=[o for o in export_objects if o.type=="ARMATURE"]
    require(bool(meshes) and bool(rigs),"Export hierarchy incomplete")
    for o in bpy.context.scene.objects:o.hide_render=o not in export_objects
    for o in export_objects:o.hide_render=False
    return root, export_objects, meshes, rigs


def review_bounds(meshes):
    deps=bpy.context.evaluated_depsgraph_get()
    pts=[o.evaluated_get(deps).matrix_world@Vector(v) for o in meshes for v in o.evaluated_get(deps).bound_box]
    lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)));hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)))
    height=hi.z-lo.z;require(.8<height<2.6,"Unexpected candidate height "+str(height))
    center=(lo+hi)/2
    return lo, center, height


def review_renderer(out, center, height):
    scene=bpy.context.scene;scene.world=bpy.data.worlds.new("Atlas Studio");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[1].default_value=.45
    for name,off,energy in [("Key",(1,-2,2),140),("Fill",(-2,-1,1),75),("Rim",(0,2,2),100)]:
        d=bpy.data.lights.new(name,"AREA");d.energy=energy*height**2;d.size=height*1.2;o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=center+Vector(off)*height;o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
    d=bpy.data.cameras.new("Review");cam=bpy.data.objects.new("Review",d);scene.collection.objects.link(cam);scene.camera=cam;d.type="ORTHO"
    scene.render.engine="CYCLES";scene.cycles.samples=40;scene.cycles.use_denoising=True;scene.render.resolution_x=900;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
    def render(name,angle,focus,scale):
        cam.location=focus+Vector((math.sin(angle)*3,-math.cos(angle)*3,.1))*height;cam.rotation_euler=(focus-cam.location).to_track_quat("-Z","Y").to_euler();d.ortho_scale=height*scale
        scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
    return render



def authoring_inputs():
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True);p.add_argument("--cache",required=True);p.add_argument("--out",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    m=json.loads(Path(a.manifest).read_text(encoding="utf-8"));cache=Path(a.cache).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
    acq=json.loads((cache/"acquisition.json").read_text(encoding="utf-8"))
    return m, acq, out


def write_glb(path, root, export_objects, meshes):
    tri=0
    for o in meshes:
        o.data.calc_loop_triangles();tri+=len(o.data.loop_triangles)
    require(0<tri<=180000,"Candidate triangle budget exceeded")
    bpy.ops.object.select_all(action="DESELECT")
    for o in export_objects:o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_skins=True,export_animations=False,export_extras=True)
    from prepare_asset import parse_glb,inspect
    doc,_=parse_glb(path);glb=inspect(doc)
    return doc, glb


def fitted_assets(Human, human, manifest, asset_paths):
    for item in manifest["assets"]:
        before=set(bpy.data.objects)
        result=Human.add_mhclo_asset(asset_paths[item["file"]],human,asset_type=item["type"],material_type="GAMEENGINE",subdiv_levels=0)
        added=[o for o in bpy.data.objects if o not in before and o.type=="MESH"]
        require(bool(added),"Asset failed to load: "+item["file"])
        yield item, {"file":item["file"],"type":item["type"],"meshes":[o.name for o in added]}


def create_character(Human, macro, manifest, asset_paths, name):
    human=Human.create_human(scale=.1,macro_detail_dict=macro)
    human.name=name
    Human.set_character_skin(asset_paths[manifest["skin"]],human,skin_type="GAMEENGINE")
    rig=Human.add_builtin_rig(human,manifest["rig"]);require(rig is not None and rig.type=="ARMATURE","No game rig")
    return human

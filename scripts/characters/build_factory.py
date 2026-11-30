"""Initialize Atlas using authored MPFB core geometry, morphs, garments and rig."""
import bpy,sys,json,math,argparse,importlib
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument("--manifest",required=True);p.add_argument("--cache",required=True);p.add_argument("--out",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
m=json.loads(Path(a.manifest).read_text());cache=Path(a.cache).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
acq=json.loads((cache/"acquisition.json").read_text())
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def service(suffix,key):
    for name in tuple(sys.modules):
        if name.endswith("mpfb.services."+suffix):
            return getattr(importlib.import_module(name),key)
    raise RuntimeError("MPFB module missing: "+suffix)
# Extension is installed/enabled in a preceding Blender CLI process. Do not use
# factory startup (would reset the saved extension preference).
Human=service("humanservice","HumanService")
Target=service("targetservice","TargetService")
Export=service("exportservice","ExportService")
Object=service("objectservice","ObjectService")
for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
macro=Target.get_default_macro_info_dict()
macro.update(m["macro"])
# Profile-specific adult proportions; use the selected skin family for race morphs.
family=next(k for k in ("asian","african","caucasian") if k in m["skin"])
macro["race"]={k:float(k==family) for k in ("asian","african","caucasian")}
human=Human.create_human(scale=.1,macro_detail_dict=macro)
human.name=m["id"]+" | MPFB base"
Human.set_character_skin(acq["asset_paths"][m["skin"]],human,skin_type="GAMEENGINE")
rig=Human.add_builtin_rig(human,m["rig"]);require(rig is not None and rig.type=="ARMATURE","No game rig")
assets=[]
for item in m["assets"]:
    before=set(bpy.data.objects)
    result=Human.add_mhclo_asset(acq["asset_paths"][item["file"]],human,asset_type=item["type"],material_type="GAMEENGINE",subdiv_levels=0)
    added=[o for o in bpy.data.objects if o not in before and o.type=="MESH"]
    require(bool(added),"Asset failed to load: "+item["file"])
    assets.append({"file":item["file"],"type":item["type"],"meshes":[o.name for o in added],"pack":item["pack"],"license":m["packs"][item["pack"]]["license"],"author":m["packs"][item["pack"]]["author"]})
# Keep authoring mesh/shape keys separate from baked output.
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"character-authoring.blend"))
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
weighted=[o for o in meshes if any(mod.type=="ARMATURE" and mod.object in rigs for mod in o.modifiers)]
require(len(weighted)==len(meshes),"Unweighted character mesh")
require(len(rigs)==1 and len(rigs[0].data.bones)==53,"Unexpected rig")
sys.path.insert(0,str(Path(__file__).resolve().parent))
from normalize_weights import normalize_deform_weights
hair_stem=Path(next(i["file"] for i in m["assets"] if i["type"]=="Hair")).stem.lower()
bones={b.name for b in rigs[0].data.bones}
weight_repairs=[]
for o in weighted:
    is_hair=hair_stem in o.name.lower() or o.get("MhObjectType")=="Hair"
    weight_repairs.append(normalize_deform_weights(o,bones,is_hair))
(out/"weight-repairs.json").write_text(json.dumps(weight_repairs,indent=2))
tri=0
for o in meshes:
    o.data.calc_loop_triangles();tri+=len(o.data.loop_triangles)
require(0<tri<=180000,"Candidate triangle budget exceeded")
bpy.ops.object.select_all(action="DESELECT")
for o in export_objects:o.hide_set(False);o.select_set(True)
bpy.context.view_layer.objects.active=root
bpy.ops.export_scene.gltf(filepath=str(out/"character-hq.glb"),export_format="GLB",use_selection=True,export_skins=True,export_animations=False,export_extras=True)
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare_asset import parse_glb,inspect
doc,_=parse_glb(out/"character-hq.glb");glb=inspect(doc)
require(glb["triangles"]<=180000 and glb["joints"]==53,"GLB geometry/rig budget")
require(all("skin" in n for n in doc["nodes"] if "mesh" in n),"Unskinned exported mesh")
# Report a genuine deformation probe of the imported source-fitted hair.
hair=[o for o in weighted if o.get("MhObjectType")=="Hair"]
if not hair:hair=[o for o in weighted if Path(next(i["file"] for i in m["assets"] if i["type"]=="Hair")).stem.lower() in o.name.lower()]
require(len(hair)==1,"Hair identity not resolved")
from mathutils import Matrix
def hair_positions():
    dg=bpy.context.evaluated_depsgraph_get();eo=hair[0].evaluated_get(dg);me=eo.to_mesh()
    try:return [eo.matrix_world@v.co for v in me.vertices]
    finally:eo.to_mesh_clear()
bpy.context.view_layer.update();before=hair_positions()
head=rigs[0].pose.bones["head"];original=head.matrix_basis.copy()
try:
    head.matrix_basis=original@Matrix.Rotation(math.radians(12),4,"Z");bpy.context.view_layer.update()
    after=hair_positions();require(len(before)==len(after),"Hair topology changes during pose")
    movement=max((p-q).length for p,q in zip(before,after));require(movement>.001,"Hair does not move with head")
finally:
    head.matrix_basis=original;bpy.context.view_layer.update()
attribution=["# Asset credits — "+m["id"],"", "Assets are fitted to MPFB body; texture compression in web derivative. No endorsement implied."]
for key,pack in acq["packs"].items():
    attribution += ["", "## "+key, "Author: "+pack["author"], "License: "+pack["license"], "Source: "+pack["evidence"],"Archive SHA-256: "+pack["sha256"]]
    attribution += ["- "+item["file"] for item in m["assets"] if item["pack"]==key]
    if key=="system":attribution += ["- "+m["skin"]]
(out/"ATTRIBUTION.md").write_text("\n".join(attribution)+"\n")
# Derive framing from baked model, rather than assuming units.
deps=bpy.context.evaluated_depsgraph_get()
pts=[o.evaluated_get(deps).matrix_world@Vector(v) for o in meshes for v in o.evaluated_get(deps).bound_box]
lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)));hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)))
height=hi.z-lo.z;require(.8<height<2.6,"Unexpected candidate height "+str(height))
center=(lo+hi)/2
report={"status":"pass","profile":m["id"],"macro":macro,"hair_pose_displacement_m":movement,"weight_repairs":weight_repairs,"revision":m["revision"],"assets":assets,"source":acq,"mesh_count":len(meshes),"weighted_meshes":len(weighted),"rig_bones":sum(len(o.data.bones) for o in rigs),"height_m":height,"export":glb,"glb_bytes":(out/"character-hq.glb").stat().st_size,"animation_retargeted":False,"visual_approval":False,"integrated":False}
(out/"report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
scene=bpy.context.scene;scene.world=bpy.data.worlds.new("Atlas Studio");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[1].default_value=.45
for name,off,energy in [("Key",(1,-2,2),140),("Fill",(-2,-1,1),75),("Rim",(0,2,2),100)]:
    d=bpy.data.lights.new(name,"AREA");d.energy=energy*height**2;d.size=height*1.2;o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=center+Vector(off)*height;o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
d=bpy.data.cameras.new("Review");cam=bpy.data.objects.new("Review",d);scene.collection.objects.link(cam);scene.camera=cam;d.type="ORTHO"
scene.render.engine="CYCLES";scene.cycles.samples=40;scene.cycles.use_denoising=True;scene.render.resolution_x=900;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
def render(name,angle,focus,scale):
    cam.location=focus+Vector((math.sin(angle)*3,-math.cos(angle)*3,.1))*height;cam.rotation_euler=(focus-cam.location).to_track_quat("-Z","Y").to_euler();d.ortho_scale=height*scale
    scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
for name,angle in [("front",0),("three-quarter",math.pi/4),("side",math.pi/2),("back",math.pi)]:render(name,angle,center,1.20)
focus=Vector((center.x,center.y,lo.z+.91*height))
render("portrait",math.pi/8,focus,.27);render("portrait-opposite",-math.pi/8,focus,.27)
render("hair-profile",math.pi/2,focus,.27);render("hair-back",math.pi,focus,.27)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"character-studio.blend"))

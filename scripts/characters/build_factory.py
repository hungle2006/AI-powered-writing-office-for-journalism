"""Initialize Atlas using authored MPFB core geometry, morphs, garments and rig."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from mpfb_authoring import (authoring_inputs, create_character, export_hierarchy, fitted_assets,
                            require, review_bounds, review_renderer, service, write_glb)
m,acq,out=authoring_inputs()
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
human=create_character(Human,macro,m,acq["asset_paths"],m["id"]+" | MPFB base")
assets=[{**receipt,"pack":item["pack"],"license":m["packs"][item["pack"]]["license"],"author":m["packs"][item["pack"]]["author"]}
        for item,receipt in fitted_assets(Human,human,m,acq["asset_paths"])]
# Keep authoring mesh/shape keys separate from baked output.
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"character-authoring.blend"))
root,export_objects,meshes,rigs=export_hierarchy(human,Export,Object)
weighted=[o for o in meshes if any(mod.type=="ARMATURE" and mod.object in rigs for mod in o.modifiers)]
require(len(weighted)==len(meshes),"Unweighted character mesh")
require(len(rigs)==1 and len(rigs[0].data.bones)==53,"Unexpected rig")
from normalize_weights import normalize_deform_weights
hair_stem=Path(next(i["file"] for i in m["assets"] if i["type"]=="Hair")).stem.lower()
bones={b.name for b in rigs[0].data.bones}
weight_repairs=[]
for o in weighted:
    is_hair=hair_stem in o.name.lower() or o.get("MhObjectType")=="Hair"
    weight_repairs.append(normalize_deform_weights(o,bones,is_hair))
(out/"weight-repairs.json").write_text(json.dumps(weight_repairs,indent=2))
doc,glb=write_glb(out/"character-hq.glb",root,export_objects,meshes)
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
lo,center,height=review_bounds(meshes)
report={"status":"pass","profile":m["id"],"macro":macro,"hair_pose_displacement_m":movement,"weight_repairs":weight_repairs,"revision":m["revision"],"assets":assets,"source":acq,"mesh_count":len(meshes),"weighted_meshes":len(weighted),"rig_bones":sum(len(o.data.bones) for o in rigs),"height_m":height,"export":glb,"glb_bytes":(out/"character-hq.glb").stat().st_size,"animation_retargeted":False,"visual_approval":False,"integrated":False}
(out/"report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
render=review_renderer(out,center,height)
for name,angle in [("front",0),("three-quarter",math.pi/4),("side",math.pi/2),("back",math.pi)]:render(name,angle,center,1.20)
focus=Vector((center.x,center.y,lo.z+.91*height))
render("portrait",math.pi/8,focus,.27);render("portrait-opposite",-math.pi/8,focus,.27)
render("hair-profile",math.pi/2,focus,.27);render("hair-back",math.pi,focus,.27)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"character-studio.blend"))

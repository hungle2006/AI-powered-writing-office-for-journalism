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
macro["gender"]=0.0 # MPFB convention: 0 male, 1 female
human=create_character(Human,macro,m,acq["asset_paths"],"Atlas | MPFB base")
assets=[receipt for _,receipt in fitted_assets(Human,human,m,acq["asset_paths"])]
# Keep authoring mesh/shape keys separate from baked output.
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"atlas-authoring.blend"))
root,export_objects,meshes,rigs=export_hierarchy(human,Export,Object)
weighted=[o for o in meshes if any(mod.type=="ARMATURE" and mod.object in rigs for mod in o.modifiers)]
require(bool(weighted),"No weighted meshes")
doc,glb=write_glb(out/"atlas-base.glb",root,export_objects,meshes)
require(glb["triangles"]<=180000,"GLB triangle budget")
# Derive framing from baked model, rather than assuming units.
lo,center,height=review_bounds(meshes)
report={"status":"pass","revision":m["revision"],"assets":assets,"source":acq,"mesh_count":len(meshes),"weighted_meshes":len(weighted),"rig_bones":sum(len(o.data.bones) for o in rigs),"height_m":height,"export":glb,"glb_bytes":(out/"atlas-base.glb").stat().st_size,"animation_retargeted":False,"visual_approval":False,"integrated":False}
(out/"report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
render=review_renderer(out,center,height)
for name,angle in [("front",0),("three-quarter",math.pi/4),("side",math.pi/2),("back",math.pi)]:render(name,angle,center,1.20)
focus=Vector((center.x,center.y,lo.z+.91*height))
render("portrait",math.pi/8,focus,.27);render("portrait-opposite",math.pi+math.pi/8,focus,.27)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"atlas-studio.blend"))

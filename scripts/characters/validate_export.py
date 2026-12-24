import argparse,json
from pathlib import Path
from prepare_asset import parse_glb,inspect,require
p=argparse.ArgumentParser();p.add_argument("--output-dir",required=True);p.add_argument("--manifest",required=True);p.add_argument("--character-only",action="store_true");a=p.parse_args();out=Path(a.output_dir);manifest=json.loads(Path(a.manifest).read_text(encoding="utf-8"))
source=json.loads((out/"source-report.json").read_text(encoding="utf-8"));blender=json.loads((out/"blender-report.json").read_text(encoding="utf-8"))
doc,_=parse_glb(out/"atlas.glb");report=inspect(doc)
require(6000<=report["triangles"]<=manifest["budgets"]["triangles"],"export triangle budget")
craft=json.loads((out/"craft-report.json").read_text(encoding="utf-8"));require(all(x["rest_bounds_drift_ratio"]<=.045 for x in craft["mesh_refinement"]),"silhouette drift")
require(all(x["metallic"]==0 for x in craft["materials"]),"incorrect dielectric material")
require(len(craft["materials"])>=6,"material refinement incomplete")
require((out/"atlas.glb").stat().st_size<=manifest["budgets"]["glb_bytes"],"export size budget")
names={a["name"] for a in report["animations"] if a["bone_channels"]>0 and a["duration"]>0}
require(set(source["clip_mapping"])<=names,"export missing named animated clips: "+str(names))
require(len(names)>=3,"fewer than three animated clips")
require(all(v["max_sample_displacement"]>1e-5 for v in blender["motion"].values()),"deformation missing")
views=["front","three-quarter","side","back","portrait","portrait-opposite","face-front","face-profile","walk-pose","walk-phase-1","walk-phase-2","walk-phase-3"]
if "seated_idle" in names:
    views.extend(["seated-pose","seated-rear"])
    if not a.character_only:
        views.extend(["seated-chair-review","seated-chair-side"])
        seat=json.loads((out/"seat-report.json").read_text(encoding="utf-8"));require(seat["status"]=="pass" and seat["thigh_samples"]>=6 and seat["seat_surface_intersections"]==0 and seat["support_gap_ratio"]<=.037,"seat triangle clearance gate")
        require(seat["backrest_connected"] and seat["checked_part_count"]>=8 and seat["chair_part_surface_intersections"]==0,"connected chair collision gate")
views.extend(["hair-detail","hand-detail"])
require(craft["fine_color"]["new_faces"]==0 and len(craft["fine_color"]["corner_counts"])>=5,"fine color gate")
hem=craft["hem_pose_optimization"]
require(hem["after_rear_extent_p90"]<=hem["before_rear_extent_p90"]+1e-5,"rear hem regression")
require(craft["regional_sculpt"]["hem_reweighted"]>0 and craft["regional_sculpt"]["hand_vertices"]>0 and craft["regional_sculpt"]["added_faces"]==0,"regional sculpt gate")
require(craft["regional_sculpt"]["max_vertex_displacement_ratio"]<=.016,"regional sculpt displacement")
require(craft["garment"]["added_garment_faces"]==0 and craft["garment"]["surface_vertices_adjusted"]>0,"garment must be integrated")
require(craft["garment"]["max_displacement_ratio"]<=.0012+1e-8,"garment drift")
require(craft["regional_details"]["detail_triangles"]=={"iris":24,"pupil":24,"catchlight":24},"unexpected overlay geometry")
require(report["joints"]==31,"original skeleton changed")
require(report["triangles"]<=9850,"unexpected geometry growth")
for f in views:
    require((out/(f+".png")).read_bytes()[:8]==b"\x89PNG\r\n\x1a\n","missing preview "+f)
report["glb_bytes"]=(out/"atlas.glb").stat().st_size;report["status"]="pass";report["visual_approval"]=False
report["scope"]="character_only" if a.character_only else "character_and_chair"
(out/("character-export-report.json" if a.character_only else "export-report.json")).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

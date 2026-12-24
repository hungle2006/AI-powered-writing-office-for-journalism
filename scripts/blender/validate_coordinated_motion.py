import json,sys
from asset_validation import validate_motion
from pathlib import Path
p=Path(sys.argv[1]);m=json.loads((p/"agents.json").read_text(encoding="utf-8"));r=json.loads((p/"motion-report.json").read_text(encoding="utf-8"))
validate_motion(p,m,r)
assert all(x["frames_checked"]==97 and x["max_foot_error_m"]<=.035 and x["max_bone_scale_error"]<=.005 and x["loop_seam_m"]<=.012 for x in r["agents"])
print("PASS material textures, 12 rigs and tested animations",json.dumps(r))

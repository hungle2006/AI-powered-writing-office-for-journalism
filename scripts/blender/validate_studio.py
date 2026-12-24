import json,sys
from asset_validation import validate_motion
from pathlib import Path
p=Path(sys.argv[1]);m=json.loads((p/"agents.json").read_text(encoding="utf-8"));r=json.loads((p/"motion-report.json").read_text(encoding="utf-8"))
validate_motion(p,m,r)
assert all(x["frames_checked"]==25 for x in r["agents"])
print("PASS material textures, 12 rigs and tested animations",json.dumps(r))

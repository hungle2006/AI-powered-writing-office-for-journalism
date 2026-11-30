"""Run the same local module resolution as Blender before installation."""
import sys, math, json
from pathlib import Path
SCRIPT_DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(SCRIPT_DIR))
sys.path.insert(0,str(SCRIPT_DIR.parent/"blender"))
from refined_anatomy import head,hair,front
from preflight import check_closed_mesh
def main():
    h=check_closed_mesh(*head());k=check_closed_mesh(*hair())
    if h+k>12500:raise ValueError("Head and hair triangle budget")
    for sign in (-1,1):
        for x,z in ((.043,.027),(.024,.054),(.065,.053),(.030,-.057)):
            if not math.isfinite(front(sign*x,z)):raise ValueError("Invalid facial anchor")
    print(json.dumps({"status":"pass","head_triangles":h,"hair_triangles":k,"scope":"imports, closed meshes, landmark probes; not Blender or hand validation"}))
if __name__=="__main__":main()

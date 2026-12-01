import json,sys,math
from pathlib import Path
from PIL import Image
import numpy as np
from skimage.metrics import structural_similarity
d=Path(sys.argv[1]);rows=[]
for p in sorted(d.glob("*-before.png")):
 q=p.with_name(p.name.replace("-before.png","-after.png"))
 a=np.asarray(Image.open(p).convert("RGB"));b=np.asarray(Image.open(q).convert("RGB"))
 assert a.shape==b.shape,p.name
 x=a.astype(np.float32)-b.astype(np.float32);mse=float(np.mean(x*x));psnr=99 if mse==0 else 10*math.log10(255*255/mse)
 s=float(structural_similarity(a,b,channel_axis=2,data_range=255))
 row={"view":p.stem.removesuffix("-before"),"psnr_db":psnr,"ssim":s,"mean_absolute_rgb_error":float(np.abs(x).mean()),"pass":s>=.975 and psnr>=34}
 rows.append(row);print("VISUAL",json.dumps(row),flush=True)
assert len(rows)==28,("Missing view pairs",len(rows))
r={"status":"pass" if all(x["pass"] for x in rows) else "fail","pairs":rows,"visual_approval":False,"note":"Matched camera and frozen body poses, software GPU; metrics are not a substitute for human review"}
(d/"comparison-report.json").write_text(json.dumps(r,indent=2))
assert r["status"]=="pass","Image comparison failed"

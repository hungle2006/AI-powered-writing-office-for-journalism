"""Transfer official MPFB expression unit vertex deltas to the exact published body.
No changes to Basis, macro weights, skeleton, body clips, or materials.
Reject correspondence that cannot be verified rather than guess facial vertices.
"""
import bpy, sys, json, math, gzip, hashlib, itertools, shutil
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
a=sys.argv[sys.argv.index("--")+1:]
src,mpfb,out=map(lambda p:Path(p).resolve(),a);out.mkdir(parents=True,exist_ok=True);(out/"characters").mkdir(exist_ok=True)
def require(ok,msg):
 if not ok:raise RuntimeError(msg)
bpy.ops.wm.open_mainfile(filepath=str(src/"office.blend"))
scene=bpy.context.scene;scene.frame_set(1);bpy.context.view_layer.update()
manifest=json.loads((src/"agents.json").read_text())
raw=mpfb/"src/mpfb/data";obj=raw/"3dobjs/base.obj"
source=[Vector(tuple(map(float,l.split()[1:4]))) for l in obj.read_text().splitlines() if l.startswith("v ")]
require(len(source)>19000,"Unexpected upstream topology")
kd=KDTree(len(source))
for i,p in enumerate(source):kd.insert(p,i)
kd.balance()
# Search coordinate system and uniform scale using independent exact vertex
# correspondences. Upstream OBJ has helper faces that were removed at export.
def correspondence(points):
 sample=[points[i] for i in range(0,len(points),max(1,len(points)//360))]
 top=max(points,key=lambda p:p.z)
 best=None
 for order in itertools.permutations(range(3)):
  for signs in itertools.product((-1,1),repeat=3):
   orient=Matrix([[signs[i] if j==order[i] else 0 for j in range(3)] for i in range(3)])
   for scale in (.1,1.,10.,.01):
    m=orient*scale;inv=m.inverted()
    # Base mesh origin is normally unchanged; also allow measured crown alignment.
    crown=max(source,key=lambda p:(m@p).z);delta=top-m@crown
    shifts=[Vector((0,0,0)),Vector((0,delta.y,delta.z)),Vector((0,0,delta.z)),delta]
    for shift in shifts:
     ds=[kd.find(inv@(p-shift))[2]*scale for p in sample]
     n=sum(d<=.00015 for d in ds);score=(n,-sum(min(d,.02) for d in ds))
     if best is None or score>best[0]:best=(score,m,shift)
    # Exact match cannot be improved materially.
    if best and best[0][0]==len(sample) and best[0][1]>-1e-5:break
   if best and best[0][0]==len(sample) and best[0][1]>-1e-5:break
  if best and best[0][0]==len(sample) and best[0][1]>-1e-5:break
 _,m,shift=best;inv=m.inverted();mapping=[];errors=[]
 for p in points:
  _,i,d=kd.find(inv@(p-shift));mapping.append(i);errors.append(d*m.col[0].length)
 coverage=sum(d<=.00015 for d in errors)/len(errors)
 require(coverage>=.995,"Body vertex correspondence insufficient: "+str(coverage)+" best "+str(best[0]))
 return m,mapping,errors,coverage
def points(o):
 k=o.data.shape_keys
 return [v.co.copy() for v in (k.reference_key.data if k else o.data.vertices)]
def neutral(o):
 k=o.data.shape_keys
 p=points(o)
 if k:
  for b in k.key_blocks:
   if b==k.reference_key or b.value==0:continue
   ref=b.relative_key
   for i in range(len(p)):p[i]+=(b.data[i].co-ref.data[i].co)*b.value
 return p
def add(o,name,deltas):
 if not o.data.shape_keys:o.shape_key_add(name="Basis",from_mix=False)
 k=o.data.shape_keys;require(name not in k.key_blocks,"Duplicate "+name)
 b=o.shape_key_add(name=name,from_mix=False);b.relative_key=k.reference_key
 for i,d in enumerate(deltas):b.data[i].co=k.reference_key.data[i].co+d
 b.value=0.;b.slider_min=0;b.slider_max=1
 return b
# Use the same race-specific expression family already chosen in the
# original factory skin configuration. These are MPFB expression-unit assets,
# not ARKit face-unit targets; don't label them ARKit-compatible.
registry=json.loads(Path("data/characters/factory.json").read_text())
def profiles(data):
 if isinstance(data,dict):
  if "id" in data and "skin" in data:yield data
  for v in data.values():yield from profiles(v)
 elif isinstance(data,list):
  for v in data:yield from profiles(v)
profile={x["id"]:x for x in profiles(registry)}
units={"FaceBlinkL":"eye-left-closure","FaceBlinkR":"eye-right-closure","FaceBrowL":"eyebrows-left-inner-up","FaceBrowR":"eyebrows-right-inner-up","FaceSmile":"mouth-corner-puller","FacePress":"mouth-compression"}
report=[];hashes={}
for e in manifest["agents"]:
 aid=e["id"];root=bpy.data.objects[e["node"]];rig=next(o for o in root.children_recursive if o.type=="ARMATURE")
 meshes=[o for o in root.children_recursive if o.type=="MESH" and any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers)]
 require(len(meshes)==9 and len(rig.data.bones)==53,"Changed character "+aid)
 body=next(o for o in meshes if o.get("MhObjectType")=="Basemesh" or o.name.endswith("base_export"))
 base=points(body);m,mapping,err,coverage=correspondence(base)
 family=next((s for s in ("asian","african","caucasian") if s in str(profile.get(aid,{}).get("skin","")).lower()),"caucasian")
 original_weights={k.name:k.value for k in body.data.shape_keys.key_blocks}
 neutral_body=neutral(body);body.data.calc_loop_triangles()
 faces=[tuple(p.vertices) for p in body.data.loop_triangles]
 tree=BVHTree.FromPolygons(neutral_body,faces,all_triangles=True)
 accessories=[o for o in meshes if o.get("MhObjectType") in ("Eyebrows","Eyelashes") or "eyebrow" in o.name.lower() or "eyelash" in o.name.lower()]
 require(len(accessories)==2,"Missing brow/lash "+aid)
 # Project each accessory onto neutral facial surface and store barycentric
 # correspondence; interpolate expression deltas to keep lashes/brows attached.
 assoc={}
 for o in accessories:
  to_body=body.matrix_world.inverted()@o.matrix_world
  reverse=to_body.to_3x3().inverted()
  matches=[]
  for p in neutral(o):
   q=to_body@p;hit,normal,index,dist=tree.find_nearest(q)
   require(index is not None and dist<.025,"Accessory surface mismatch "+aid+" "+o.name+" "+str(dist))
   ii=faces[index];u,v,w=(neutral_body[i] for i in ii)
   weights=barycentric_transform(hit,u,v,w,Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
   matches.append((ii,weights))
  assoc[o]=(matches,reverse)
 stats={}
 for name,filename in units.items():
  p=raw/"targets/expression/units"/family/(filename+".target.gz")
  hashes[str(p.relative_to(mpfb))]=hashlib.sha256(p.read_bytes()).hexdigest()
  data={}
  for line in gzip.open(p,"rt"):
   q=line.split()
   if len(q)==4 and q[0].isdigit():data[int(q[0])]=Vector(tuple(map(float,q[1:])))
  require(data,"Empty target "+filename)
  d=[m@data.get(idx,Vector((0,0,0))) if err[i]<=.00015 else Vector((0,0,0)) for i,idx in enumerate(mapping)]
  count=sum(v.length>1e-6 for v in d);peak=max(v.length for v in d)
  require(count>=8 and .0003<peak<.055,"Unverified facial unit "+aid+" "+name+" "+str((count,peak)))
  add(body,name,d)
  for o,(matches,reverse) in assoc.items():
   ds=[reverse@sum((d[j]*weights[i] for i,j in enumerate(indices)),Vector((0,0,0))) for indices,weights in matches]
   add(o,name,ds)
  stats[name]={"vertices":count,"peak_m_local":peak}
 # Eye gaze is handled on the fitted eyeball mesh only, not the whole head.
 # Infer independent eye centres from the two halves in body-local coordinates.
 eye=next((o for o in meshes if o.get("MhObjectType")=="Eyes" or "low-poly" in o.name.lower()),None)
 require(eye is not None,"Missing eyeballs "+aid)
 ep=points(eye);to_body=body.matrix_world.inverted()@eye.matrix_world;to_eye=to_body.inverted()
 ec=[to_body@p for p in ep];mid=(min(p.x for p in ec)+max(p.x for p in ec))*.5
 group=[[i for i,p in enumerate(ec) if (p.x>=mid)==left] for left in (False,True)]
 require(all(len(g)>20 for g in group),"Eye split "+aid)
 centres=[]
 for g in group:
  lo=Vector(tuple(min(ec[i][j] for i in g) for j in range(3)));hi=Vector(tuple(max(ec[i][j] for i in g) for j in range(3)))
  require(.012<(hi-lo).length<.09,"Unexpected eyeball extent "+aid+" "+str(tuple(hi-lo)))
  centres.append((lo+hi)/2)
 for name,axis,degrees in (("FaceGazeL",(0,0,1),8),("FaceGazeR",(0,0,1),-8),("FaceGazeUp",(1,0,0),-6),("FaceGazeDown",(1,0,0),6)):
  q=Quaternion(Vector(axis),math.radians(degrees));ds=[Vector((0,0,0)) for p in ep]
  for g,c in zip(group,centres):
   for i in g:ds[i]=to_eye@(c+q@(ec[i]-c))-ep[i]
  add(eye,name,ds)
 require(all(abs(body.data.shape_keys.key_blocks[k].value-v)<1e-7 for k,v in original_weights.items()),"Identity weights changed")
 # Neutral facial state must preserve existing body and clothing shapes.
 require(all(k.value==0 for o in [body,*accessories,eye] for k in o.data.shape_keys.key_blocks if k.name.startswith("Face")),"Non-neutral export")
 bpy.ops.object.select_all(action="DESELECT")
 for o in [root,*root.children_recursive]:
  if o.type in ("ARMATURE","EMPTY") or o in meshes:o.hide_set(False);o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=str(out/"characters"/(aid+".glb")),export_format="GLB",use_selection=True,export_skins=True,export_animations=True,export_animation_mode="NLA_TRACKS",export_extras=True,export_morph=True)
 e["face_units"]=list(units)+["FaceGazeL","FaceGazeR","FaceGazeUp","FaceGazeDown"]
 report.append({"id":aid,"family":family,"correspondence":coverage,"max_match_error_m":max(err),"units":stats,"eye_mesh":eye.name,"brow_lash_meshes":[o.name for o in accessories],"identity_weights_preserved":True})
 print("FACIAL",json.dumps(report[-1]),flush=True)
manifest["version"]="0.20.3-face-candidate"
(out/"agents.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
(out/"face-report.json").write_text(json.dumps({"status":"candidate","agents":report,"asset_source":"makehumancommunity/mpfb2 v2.0.18","asset_license":"CC0-1.0","target_sha256":hashes,"visual_approval":False},indent=2))
shutil.copy2(src/"office.glb",out/"office.glb")
(out/"ATTRIBUTION.md").write_text((src/"ATTRIBUTION.md").read_text()+"\n\nFacial expression unit assets: MPFB v2.0.18, MakeHuman Community, CC0-1.0; https://github.com/makehumancommunity/mpfb2/blob/v2.0.18/LICENSE.ASSETS.md .\n")
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
# Close-up renders at fixed expression weights, with all body animations intact.
cam=scene.camera;scene.render.engine="CYCLES";scene.cycles.samples=32;scene.cycles.use_denoising=True
scene.render.resolution_x=720;scene.render.resolution_y=720;scene.render.resolution_percentage=100
for aid in ("atlas","mia","sofia","kai"):
 e=next(x for x in manifest["agents"] if x["id"]==aid);root=bpy.data.objects[e["node"]];rig=next(o for o in root.children_recursive if o.type=="ARMATURE");scene.frame_set(25)
 head=rig.matrix_world@rig.pose.bones["head"].head;fwd=(root.matrix_world.to_3x3()@Vector((0,-1,0))).normalized();focus=head+Vector((0,0,.055))
 cam.location=focus+fwd*.72+Vector((0,0,.035));cam.rotation_euler=(focus-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=.36
 for label,vals in (("neutral",{}),("blink",{"FaceBlinkL":1,"FaceBlinkR":1}),("focus",{"FaceBrowL":.32,"FaceBrowR":.26,"FaceGazeDown":.7,"FacePress":.18}),("smile",{"FaceSmile":.55,"FaceGazeL":.35})):
  for o in root.children_recursive:
   if o.type=="MESH" and o.data.shape_keys:
    for k in o.data.shape_keys.key_blocks:
     if k.name.startswith("Face"):k.value=vals.get(k.name,0)
  bpy.context.view_layer.update();scene.render.filepath=str(out/(aid+"-"+label+".png"));bpy.ops.render.render(write_still=True)
 for o in root.children_recursive:
  if o.type=="MESH" and o.data.shape_keys:
   for k in o.data.shape_keys.key_blocks:
    if k.name.startswith("Face"):k.value=0

"""Replace every legacy person with a verified MPFB model; export split web assets.
Geometry is checked in the real office, not on arbitrary detached preview poses.
"""
import bpy,sys,math,json,argparse,struct
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
from mathutils.bvhtree import BVHTree
p=argparse.ArgumentParser()
p.add_argument("--office",required=True);p.add_argument("--staff",required=True);p.add_argument("--atlas",required=True);p.add_argument("--out",required=True)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
src=Path(a.office).resolve();staff=Path(a.staff).resolve();atlas=Path(a.atlas).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True);(out/"characters").mkdir(exist_ok=True)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
bpy.ops.wm.open_mainfile(filepath=str(src/"office.blend"))
scene=bpy.context.scene
manifest=json.loads((src/"agents.json").read_text(encoding="utf-8"))
require(len(manifest["agents"])==12,"Expected 12 roles")
slots={}
for entry in manifest["agents"]:
    old=bpy.data.objects.get(entry["node"]);require(old is not None,"Missing legacy "+entry["node"])
    slots[entry["id"]]=(old.matrix_world.translation.copy(),old.rotation_euler.z,entry["pose"])
    for o in list(old.children_recursive):bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.objects.remove(old,do_unlink=True)
bpy.context.view_layer.update()
# Furniture, walls, plants and doors are physical obstacles; floor and intended
# seat cushion contact are excluded from intersection tests.
def bounds_for(objects):
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[o.evaluated_get(dg).matrix_world@Vector(v) for o in objects for v in o.evaluated_get(dg).bound_box]
    return tuple(min(p[i] for p in pts) for i in range(3)),tuple(max(p[i] for p in pts) for i in range(3))
def overlaps(a,b,pad=0):
    return all(a[0][i]<=b[1][i]+pad and b[0][i]<=a[1][i]+pad for i in range(3))
def bvh(o):
    dg=bpy.context.evaluated_depsgraph_get();eo=o.evaluated_get(dg);me=eo.to_mesh()
    try:return BVHTree.FromPolygons([eo.matrix_world@v.co for v in me.vertices],[tuple(p.vertices) for p in me.polygons],all_triangles=False)
    finally:eo.to_mesh_clear()
floor_terms=("oak strip","stone slab","floating plinth","central corridor","brass inlay","rug","zone marker","render backdrop","zone label")
environment=[o for o in scene.objects if o.type=="MESH" and not any(t in o.name.lower() for t in floor_terms)]
obstacles=[]
for o in environment:
    bb=bounds_for([o])
    if bb[1][2]>.12 and bb[0][2]<2.05:obstacles.append((o.name,bb,bvh(o)))
def collision(meshes, seated=False):
    bb=bounds_for(meshes)
    near=[(name,box,tree) for name,box,tree in obstacles if overlaps(bb,box) and not (seated and name.lower().startswith("seat cushion"))]
    hits=[]
    for o in meshes:
        box=bounds_for([o]);possible=[(name,tree) for name,other,tree in near if overlaps(box,other)]
        if not possible:continue
        tree=bvh(o)
        for name,other in possible:
            if tree.overlap(other):hits.append((o.name,name))
    return hits
def export(path,objs,animations=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False);o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_skins=True,export_animations=animations,export_extras=True)
# Convert text/curves before web export. Keep source office geometry otherwise.
for o in list(scene.objects):
    if o.type in ("FONT","CURVE"):
        bpy.ops.object.select_all(action="DESELECT");bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.convert(target="MESH")
base=[o for o in scene.objects if o.type in ("MESH","EMPTY") and not o.name.startswith("Render backdrop")]
export(out/"office.glb",base)
reports=[];credits=[];placed=[]
heights={"atlas":1.75,"sofia":1.67,"leo":1.72,"mia":1.64,"noah":1.78,"eva":1.66,"oliver":1.76,"emma":1.70,"kai":1.77,"luna":1.62,"hugo":1.82,"iris":1.68}
scene.render.fps=24;scene.frame_start=1;scene.frame_end=97
for entry in manifest["agents"]:
    aid=entry["id"];asset=atlas if aid=="atlas" else staff/("v0172-"+aid)
    report=json.loads((asset/"report.json").read_text(encoding="utf-8"));web=json.loads((asset/"web-report.json").read_text(encoding="utf-8"))
    require(report["status"]=="pass" and web["status"]=="pass" and web["geometry_unchanged"],"Unverified asset "+aid)
    require((asset/"character-web.glb").stat().st_size<=12_000_000,"Oversize character "+aid)
    credits.append((asset/"ATTRIBUTION.md").read_text(encoding="utf-8"))
    before=set(scene.objects);bpy.ops.import_scene.gltf(filepath=str(asset/"character-web.glb"))
    imported=[o for o in scene.objects if o not in before];rigs=[o for o in imported if o.type=="ARMATURE"]
    require(len(rigs)==1 and len(rigs[0].data.bones)==53,"Unexpected rig "+aid)
    rig=rigs[0];rig.name=aid+"_rig"
    meshes=[o for o in imported if o.type=="MESH" and any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers)]
    require(len(meshes)==9,"Nine weighted meshes expected: "+aid)
    helpers=[o for o in imported if o.type=="MESH" and o not in meshes]
    shapes={b.custom_shape for b in rig.pose.bones if b.custom_shape}
    require(all(o in shapes for o in helpers),"Unexpected imported mesh "+aid)
    for o in helpers:o.hide_render=True
    root=bpy.data.objects.new(entry["node"],None);scene.collection.objects.link(root)
    for o in imported:
        if o.parent is None and o not in helpers:
            matrix=o.matrix_world.copy();o.parent=root;o.matrix_world=matrix
    bpy.context.view_layer.update()
    lo,hi=bounds_for(meshes);height=hi[2]-lo[2];require(1.05<height<2.3,"Height "+aid)
    scale=heights[aid]/height;root.scale=(scale,)*3
    pos,angle,old_pose=slots[aid]
    # Original static people face local +Y; MPFB front is -Y.
    root.rotation_euler.z=angle+math.pi
    original={b.name:b.matrix_basis.copy() for b in rig.pose.bones}
    def restore():
        for b in rig.pose.bones:b.matrix_basis=original[b.name]
        bpy.context.view_layer.update()
    def aim(name,target):
        pb=rig.pose.bones[name];v=pb.tail-pb.head
        require(v.length>1e-5,"Zero length bone "+name)
        q=v.normalized().rotation_difference(Vector(target).normalized())
        point=pb.head.copy();pb.matrix=Matrix.Translation(point)@q.to_matrix().to_4x4()@Matrix.Translation(-point)@pb.matrix
        bpy.context.view_layer.update()
    def arms(seated=False):
        for suffix in ("l","r"):
            pb=rig.pose.bones["upperarm_"+suffix];sign=1 if pb.head.x>0 else -1
            aim("upperarm_"+suffix,(sign*.19,-.18,-1))
            aim("lowerarm_"+suffix,(sign*.10,-1,.08) if seated else (sign*.12,-.20,-1))
    def locate(x,y,z):
        root.location=(x,y,z);bpy.context.view_layer.update()
    def seat_pose(thigh_z,calf_y):
        restore();arms(True)
        for suffix in ("l","r"):
            sign=1 if rig.pose.bones["thigh_"+suffix].head.x>0 else -1
            aim("thigh_"+suffix,(sign*.13,-1,thigh_z))
            aim("calf_"+suffix,(sign*.03,calf_y,-1))
            aim("foot_"+suffix,(0,-1,-.20))
    mode=None;tries=[];seat_gap=None
    if old_pose=="seated":
        # Candidate fit: feet must reach floor, pelvis must sit within the
        # actual chair cushion range. Check every other furniture surface.
        for thigh_z,calf_y in [(-.08,.05),(-.20,.12),(.04,.10),(-.12,-.16)]:
            if mode:break
            for shift in (0,.04,-.04,.08,-.08):
                seat_pose(thigh_z,calf_y)
                forward=Vector((-math.sin(angle),math.cos(angle),0))
                x,y=pos.x+forward.x*shift,pos.y+forward.y*shift
                locate(x,y,0);lo,hi=bounds_for(meshes);locate(x,y,.055-lo[2])
                pelvis=rig.matrix_world@rig.pose.bones["pelvis"].head
                # Cushion surface is .545m; pelvis joint normally sits above it.
                if not .57<=pelvis.z<=.79:continue
                hits=collision(meshes,True)
                if not hits:mode="seated";seat_gap=pelvis.z-.545;break
                tries.append({"pose":"seated","hits":hits[:3]})
    if not mode:
        restore();arms(False)
        # Fall back explicitly to standing near the person's workstation,
        # only at geometrically clear sites. Do not fake seated interaction.
        forward=Vector((-math.sin(angle),math.cos(angle),0));side=Vector((math.cos(angle),math.sin(angle),0))
        offsets=[(0,0)] if old_pose!="seated" else []
        offsets += [(0,-.65),(.65,0),(-.65,0),(.65,-.65),(-.65,-.65),(0,-1.0),(.95,-.25),(-.95,-.25),(1.1,.5),(-1.1,.5),(0,1.35)]
        offsets += [(r*math.cos(t*math.tau/16),r*math.sin(t*math.tau/16)) for r in (1.25,1.6,2.0) for t in range(16)]
        for dx,dy in offsets:
            x,y=pos.x+side.x*dx+forward.x*dy,pos.y+side.y*dx+forward.y*dy
            if not (-7.0<x<7.0 and -5.0<y<4.85):continue
            locate(x,y,0);lo,hi=bounds_for(meshes);locate(x,y,.055-lo[2])
            bb=bounds_for(meshes)
            if any(overlaps(bb,other,.06) for other in placed):continue
            hits=collision(meshes)
            if not hits:mode="standing";break
            tries.append({"pose":"standing","hits":hits[:3]})
    require(mode is not None,"No collision-free position "+aid+"; "+str(tries[-6:]))
    bb=bounds_for(meshes);require(abs(bb[0][2]-.055)<.025,"Floor alignment "+aid)
    require(not any(overlaps(bb,other,.015) for other in placed),"Agent overlap "+aid)
    root["agent_id"]=aid;root["pose"]=mode
    # Key all bones at frame 1 and 97 to preserve fitted pose. Subtle head idle
    # is the only authored motion; no claim of walking or typing.
    for b in rig.pose.bones:
        b.rotation_mode="QUATERNION"
        b.keyframe_insert(data_path="location",frame=1,group=b.name);b.keyframe_insert(data_path="rotation_quaternion",frame=1,group=b.name);b.keyframe_insert(data_path="scale",frame=1,group=b.name)
    head=rig.pose.bones["head"];q=head.rotation_quaternion.copy()
    for frame,amount in [(1,0),(25,2),(49,0),(73,-2),(97,0)]:
        head.rotation_quaternion=q@Quaternion((0,0,1),math.radians(amount));head.keyframe_insert(data_path="rotation_quaternion",frame=frame,group="Head idle")
    action=rig.animation_data.action;action.name=aid+"_idle_head"
    for frame in (1,25,49,73,97):
        scene.frame_set(frame);bpy.context.view_layer.update()
        hits=collision(meshes,mode=="seated")
        require(not hits,"Animated furniture intersection "+aid+" frame "+str(frame)+": "+str(hits[:5]))
    scene.frame_set(1);bpy.context.view_layer.update()
    placed.append(bounds_for(meshes))
    for o in meshes:obstacles.append((o.name,bounds_for([o]),bvh(o)))
    export(out/"characters"/(aid+".glb"),[root]+[o for o in imported if o not in helpers and o.type in ("MESH","EMPTY","ARMATURE")],True)
    entry.update({"position":list(root.location),"pose":mode,"rigged":True,"mesh":"mpfb_skinned","animation":aid+"_idle_head","asset":"characters/"+aid+".glb"})
    reports.append({"id":aid,"original_pose":old_pose,"fitted_pose":mode,"height_m":heights[aid],"seat_pelvis_gap_m":seat_gap,"frames_checked":5,"collisions":0,"bytes":(out/"characters"/(aid+".glb")).stat().st_size,"rejected_candidates":len(tries)})
    print("INTEGRATED",json.dumps(reports[-1]),flush=True)
manifest.update({"version":"0.18","rigged":True,"rigged_agents":[e["id"] for e in manifest["agents"]],"split_assets":True})
(out/"agents.json").write_text(json.dumps(manifest,indent=2));(out/"ATTRIBUTION.md").write_text("\n\n".join(credits))
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
cam=scene.camera;scene.render.engine="CYCLES";scene.cycles.samples=40;scene.cycles.use_denoising=True
def render(name,loc,target,scale,w,h):
    cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(out/name);bpy.ops.render.render(write_still=True)
render("office.png",(18,-25,19),(0,0,.65),21.8,1600,1200)
render("research.png",(-2,-2,4),(-4.8,2.6,1),6.2,1400,1000)
render("editorial.png",(-2,-1.9,3.3),(-4.9,-2.7,1.05),5.4,1400,1000)
render("meeting.png",(10,-3,6),(4.6,2.5,1),6.4,1400,1000)
(out/"integration-report.json").write_text(json.dumps({"status":"pass","agents":reports,"rigged_agents":12,"seated":sum(x["fitted_pose"]=="seated" for x in reports),"motion":"head idle only","visual_approval":False},indent=2))

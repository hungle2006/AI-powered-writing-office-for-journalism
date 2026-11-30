"""v0.19: rebuild the existing office finishes and add checked skeleton motion.
Keep character geometry, skins, and profiles from the verified v0.18 blend.
"""
import bpy, math, json, sys, argparse, random
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.noise import noise_vector
p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--out",required=True)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:]);src=Path(a.source).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True);(out/"characters").mkdir(exist_ok=True)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
bpy.ops.wm.open_mainfile(filepath=str(src/"office.blend"))
scene=bpy.context.scene;scene.frame_set(1);bpy.context.view_layer.update()
manifest=json.loads((src/"agents.json").read_text())
roots={a["id"]:bpy.data.objects[a["node"]] for a in manifest["agents"]}
require(len(roots)==12,"Missing staff")
character_objects={o for r in roots.values() for o in [r,*r.children_recursive]}
env=[o for o in scene.objects if o not in character_objects and o.type=="MESH" and not o.name.startswith("Render backdrop")]
# Keep all character materials untouched; assign new environment-only materials.
def material(name,c,rough=.5,metal=0,emit=0,alpha=1):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,alpha)
    bs=m.node_tree.nodes.get("Principled BSDF")
    for k,v in {"Base Color":(*c,1),"Roughness":rough,"Metallic":metal,"Emission Color":(*c,1),"Emission Strength":emit,"Alpha":alpha}.items():bs.inputs[k].default_value=v
    return m
def texture_material(name,c,kind,rough):
    # Packed sRGB PNG gives the same surface character in Blender and GLB.
    m=material(name,c,rough);n=256;im=bpy.data.images.new(name+" surface",width=n,height=n,alpha=False)
    pixels=[]
    for y in range(n):
        for x in range(n):
            u=x/n;v=y/n
            if kind=="wood":
                grain=.55*math.sin(2*math.pi*(v*13+.16*math.sin(u*10)))+.25*math.sin(2*math.pi*(v*49+.45*math.sin(u*4)))+.20*noise_vector(Vector((u*4,v*85,3)))[0]
                factor=1+.15*grain
            elif kind=="stone":
                factor=1+.13*noise_vector(Vector((u*55,v*55,2)))[0]+.06*math.sin(18*u+7*math.sin(v*8))
            else:
                factor=1+.06*math.sin(x*math.pi/2)*math.sin(y*math.pi/2)+.07*noise_vector(Vector((u*45,v*45,7)))[0]
            pixels.extend([max(0,min(1,q*factor)) for q in c]+[1])
    im.colorspace_settings.name="Non-Color";im.pixels.foreach_set(pixels);im.pack()
    nodes=m.node_tree.nodes;tex=nodes.new("ShaderNodeTexImage");tex.image=im;tex.interpolation="Linear";m.node_tree.links.new(tex.outputs["Color"],nodes["Principled BSDF"].inputs["Base Color"])
    return m
wood=texture_material("Studio | American walnut",(.24,.105,.045),"wood",.37)
oak=texture_material("Studio | honey oak",(.44,.28,.145),"wood",.48)
stone=texture_material("Studio | honed ivory travertine",(.48,.43,.34),"stone",.56)
sage=texture_material("Studio | sage upholstery",(.13,.23,.16),"fabric",.86)
cream=texture_material("Studio | boucle",(.65,.56,.43),"fabric",.88)
rug=texture_material("Studio | woven moss",(.115,.17,.115),"fabric",.95)
plaster=material("Studio | warm plaster",(.51,.45,.36),.84)
graphite=material("Studio | anodized bronze-black",(.026,.038,.035),.37,.46)
brass=material("Studio | brushed champagne",(.54,.32,.13),.32,.66)
led=material("Studio | warm indirect LED",(.95,.53,.20),.36,0,2.0)
screen=material("Studio | editorial display",(.014,.047,.036),.33,0,.32)
window=material("Studio | daylight sky",(.36,.53,.64),.76,0,.38)
glass=material("Studio | clear meeting glass",(.55,.73,.65),.12,0,0,.22)
paper=material("Studio | warm sign lettering",(.83,.75,.57),.5,0,.35)
palette={"Walnut":wood,"Limestone":stone,"Honed terrazzo":stone,"Warm plaster":plaster,"Graphite":graphite,"Forest textile":sage,"Olive textile":sage,"Ivory fabric":cream,"Woven blue green":rug,"Cognac leather":sage,"Brushed brass":brass,"Warm light":led,"Screen dark blue":screen,"Tinted glass":glass,"Window dusk":window}
changed=0
for o in env:
    for slot in o.material_slots:
        old=slot.material
        if old is None:continue
        name=old.name.split(".")[0]
        new=oak if name.startswith("Oak plank") else palette.get(name)
        if new:slot.material=new;changed+=1
def box(name,loc,size,mat,bevel=.015):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat)
    if bevel:
        b=o.modifiers.new("Soft edge","BEVEL");b.width=bevel;b.segments=3
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o
def text(name,body,loc,size,mat,rot=(math.pi/2,0,0)):
    c=bpy.data.curves.new(name,"FONT");c.body=body;c.size=size;c.align_x="CENTER";c.extrude=.002
    o=bpy.data.objects.new(name,c);scene.collection.objects.link(o);o.location=loc;o.rotation_euler=rot;c.materials.append(mat);return o
def ring(name,loc,radius,minor,mat):
    bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=10,location=loc,major_radius=radius,minor_radius=minor)
    o=bpy.context.object;o.name=name;o.data.materials.append(mat)
    for p in o.data.polygons:p.use_smooth=True
    return o
new=[]
def add(*args,**kwargs):
    o=box(*args,**kwargs);new.append(o);return o
# Architectural shell: rear wall and mullions, slatted branding feature,
# narrow overhead soffit (open cutaway, never cover the whole office).
for y in [-1.15+i*.13 for i in range(43)]:
    add("Walnut acoustic batten",(-7.365,y,1.99),(.065,.055,2.48),wood,.008)
add("Brand sage panel",(-7.28,1.02,2.04),(.10,2.44,1.45),sage,.09)
new.append(text("Editorial studio branding","EDITORIAL STUDIO",(-7.218,1.02,2.39),.105,paper,(math.pi/2,0,math.pi/2)))
new.append(text("AI Writing Office branding","AI Writing Office",(-7.218,1.02,2.10),.21,paper,(math.pi/2,0,math.pi/2)))
new.append(text("Editorial branding subtitle","RESEARCH  /  WRITE  /  EDIT",(-7.218,1.02,1.83),.074,paper,(math.pi/2,0,math.pi/2)))
for z in (1.32,2.76):
    add("Brand cove light",(-7.215,1.02,z),(.025,2.33,.025),led,.008)
for x in [-7.25+i*.26 for i in range(56)]:
    add("Rear ceiling walnut fin",(x,4.92,3.20),(.075,.60,.12),wood,.008)
add("Rear ceiling fascia",(0,4.61,3.22),(14.8,.15,.15),wood,.025)
add("Rear indirect light",(0,4.53,3.14),(14.7,.038,.027),led,.006)
for x in (-7.50,7.50):
    add("Platform side light",(x,0,-.105),(.025,10.55,.025),led,.008)
add("Platform front light",(0,-5.32,-.105),(14.98,.027,.027),led,.008)
# Update the original workstations in their own coordinate spaces.
stations=[o for o in scene.objects if o.type=="EMPTY" and o.name.startswith("Station_")]
for st in stations:
    # A thin glow strip below the work surface, and a warm metal desk edge.
    for name,local,size,mat in [("Desk underglow",(0,.22,.795),(1.52,.025,.018),led),("Desk bronze lip",(0,.185,.862),(1.60,.018,.022),brass)]:
        o=add(name,(0,0,0),size,mat,.006);o.parent=st;o.matrix_parent_inverse=Matrix.Identity(4);o.location=local
# Replace blocky table lighting with a double suspended ring over meeting.
for radius,z in ((.77,2.69),(.58,2.64)):
    new.append(ring("Meeting pendant frame",(4.62,2.66,z),radius,.027,brass))
    new.append(ring("Meeting pendant diffuser",(4.62,2.66,z-.032),radius,.014,led))
for x,y in [(-4.8,2.8),(-.8,2.8),(-4.9,-2.8),(-.1,-2.8)]:
    new.append(ring("Workzone pendant accent",(x,y,2.79),.36,.018,led))
# Accent the actual existing bookshelf; no new obstacle in walking lanes.
for o in list(scene.objects):
    if o.type=="EMPTY" and o.name.startswith("Library shelf"):
        for z in (.61,1.13,1.65,2.18):
            q=add("Shelf warm LED",(0,0,0),(3.10,.025,.018),led,.004);q.parent=o;q.matrix_parent_inverse=Matrix.Identity(4);q.location=(0,-.23,z)
# Warmer indirect illumination in the Blender scene. Web has a separate PBR rig.
for o in scene.objects:
    if o.type=="LIGHT" and o.data.type=="AREA":
        o.data.energy*=.74
        if "Cool" not in o.name:o.data.color=(1,.84,.65)
scene.world.use_nodes=True;bg=scene.world.node_tree.nodes.get("Background")
if bg:bg.inputs[0].default_value=(.38,.46,.57,1);bg.inputs[1].default_value=.31
# Export geometry once, with all legacy people excluded.
bpy.context.view_layer.update()
for o in list(scene.objects):
    if o.type in ("FONT","CURVE") and o not in character_objects:
        bpy.ops.object.select_all(action="DESELECT");bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.convert(target="MESH")
def export(path,objects,animate=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.hide_set(False);o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_skins=True,export_animations=animate,export_extras=True)
env=[o for o in scene.objects if o not in character_objects and o.type in ("MESH","EMPTY") and not o.name.startswith("Render backdrop") and not o.name.startswith("Icosphere")]
export(out/"office.glb",env)
# Motion library uses existing skin and authored skeleton. Evaluate actual mesh
# surfaces against environment and the other agents. A safe fallback is reported.
def bbox(objects):
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[o.evaluated_get(dg).matrix_world@Vector(v) for o in objects for v in o.evaluated_get(dg).bound_box]
    return tuple(min(p[i] for p in pts) for i in range(3)),tuple(max(p[i] for p in pts) for i in range(3))
def overlap(a,b):return all(a[0][i]<=b[1][i] and b[0][i]<=a[1][i] for i in range(3))
def tree(o):
    dg=bpy.context.evaluated_depsgraph_get();eo=o.evaluated_get(dg);me=eo.to_mesh()
    try:return BVHTree.FromPolygons([eo.matrix_world@v.co for v in me.vertices],[tuple(f.vertices) for f in me.polygons],all_triangles=False)
    finally:eo.to_mesh_clear()
floor=("oak strip","stone slab","floating plinth","central corridor","brass inlay","rug","zone marker","zone label","platform")
obstacles=[]
for o in env:
    if o.type!="MESH" or any(k in o.name.lower() for k in floor):continue
    bb=bbox([o])
    if bb[1][2]>.13 and bb[0][2]<2.15:obstacles.append((o.name,bb,tree(o)))
def collision(meshes,other,seated=False):
    bb=bbox(meshes)
    near=[(n,b,t) for n,b,t in obstacles+other if overlap(bb,b) and not(seated and n.lower().startswith("seat cushion"))]
    for o in meshes:
        b=bbox([o]);pot=[(n,t) for n,q,t in near if overlap(b,q)]
        if not pot:continue
        t=tree(o)
        for n,k in pot:
            if t.overlap(k):return o.name+" / "+n
    return None
staff={}
for aid,root in roots.items():
    rigs=[o for o in root.children_recursive if o.type=="ARMATURE"];require(len(rigs)==1 and len(rigs[0].data.bones)==53,"Rig "+aid)
    rig=rigs[0];meshes=[o for o in root.children_recursive if o.type=="MESH" and any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers)]
    require(len(meshes)==9,"Skin "+aid)
    # Snapshot evaluated standing pose, detach previous animation.
    pose={b.name:b.matrix_basis.copy() for b in rig.pose.bones};rig.animation_data_clear();root.animation_data_clear()
    for b in rig.pose.bones:b.matrix_basis=pose[b.name]
    staff[aid]=(root,rig,meshes,pose,root.location.copy(),root.rotation_euler.copy())
bpy.context.view_layer.update()
static={aid:[(o.name,bbox([o]),tree(o)) for o in v[2]] for aid,v in staff.items()}
assigned={"atlas":"present","sofia":"read","oliver":"reach","leo":"typing","luna":"tablet","kai":"discuss","mia":"write","noah":"typing","emma":"think","eva":"read","hugo":"look","iris":"walk"}
labels={"present":"Thuyết trình","read":"Đọc tài liệu (cử chỉ)","reach":"Vươn tay lấy tài liệu (cử chỉ)","typing":"Gõ phím tại bàn","tablet":"Thao tác thiết bị (cử chỉ)","discuss":"Trao đổi","write":"Ghi chú tại bàn","think":"Suy nghĩ","look":"Quan sát","walk":"Đi bộ ngắn","idle":"Đứng chờ","stand_work":"Thao tác tay khi đứng"}
scene.render.fps=24;scene.frame_start=1;scene.frame_end=97
frames=list(range(1,98,8))
if frames[-1]!=97:frames.append(97)
reports=[]
for entry in manifest["agents"]:
    aid=entry["id"];root,rig,meshes,rest,home,rot=staff[aid]
    others=[t for k,ts in static.items() if k!=aid for t in ts]
    def reset():
        root.location=home;root.rotation_euler=rot
        for b in rig.pose.bones:b.matrix_basis=rest[b.name]
        bpy.context.view_layer.update()
    def aim(name,target):
        pb=rig.pose.bones[name];v=pb.tail-pb.head
        q=v.normalized().rotation_difference(Vector(target).normalized());h=pb.head.copy()
        pb.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@pb.matrix
        bpy.context.view_layer.update()
    def turn(name,axis,deg):
        b=rig.pose.bones[name];b.rotation_mode="QUATERNION"
        b.rotation_quaternion=b.rotation_quaternion@Quaternion(axis,math.radians(deg))
        bpy.context.view_layer.update()
    def arm(side,upper,lower):
        aim("upperarm_"+side,upper);aim("lowerarm_"+side,lower)
    def solve_leg(side,target_world,forward_world):
        inv=rig.matrix_world.inverted();target=inv@target_world
        thigh=rig.pose.bones["thigh_"+side];calf=rig.pose.bones["calf_"+side]
        start=thigh.head.copy();l1=(thigh.tail-thigh.head).length;l2=(calf.tail-calf.head).length
        d=target-start;length=d.length
        if not abs(l1-l2)+1e-5<length<l1+l2-1e-5:return False
        u=d.normalized();pref=inv.to_3x3()@forward_world;v=pref-u*pref.dot(u)
        if v.length<1e-5:return False
        x=(l1*l1-l2*l2+length*length)/(2*length);knee=start+u*x+v.normalized()*math.sqrt(max(0,l1*l1-x*x))
        aim("thigh_"+side,knee-start);aim("calf_"+side,target-rig.pose.bones["calf_"+side].head)
        return True
    station=bpy.data.objects.get("Station_"+aid.capitalize())
    def pose(mode,t,amp=1):
        reset();s=math.sin(t*math.tau);c=math.cos(t*math.tau)
        if mode in ("typing","write"):
            if station is None:return False
            st=station.matrix_world;forward=(st.to_3x3()@Vector((0,1,0))).normalized()
            right=(st.to_3x3()@Vector((1,0,0))).normalized()
            # Actual chair position and pelvis alignment, not fixed hip angles.
            root.rotation_euler.z=station.rotation_euler.z+math.pi
            bpy.context.view_layer.update()
            pelvis=rig.matrix_world@rig.pose.bones["pelvis"].head
            target=st@Vector((0,-.035,.665))
            root.location+=target-pelvis;bpy.context.view_layer.update()
            for side,sign in (("l",-1),("r",1)):
                ankle=st@Vector((sign*.125,.39,.14))
                if not solve_leg(side,ankle,forward):return False
                aim("foot_"+side,(0,-1,-.20))
                arm(side,(sign*-.12,-.18,-1),(0,-1,.22))
            # Seated hand gesture; actual keyboard contact checked below.
            for side,sign in (("l",-1),("r",1)):
                turn("hand_"+side,(1,0,0),amp*3*math.sin(t*math.tau*4+sign))
                for finger in ("index","middle","ring"):
                    turn(finger+"_01_"+side,(1,0,0),amp*5*math.sin(t*math.tau*4+sign))
            turn("head",(1,0,0),5+2*s)
            lo,hi=bbox(meshes)
            if not .015<=lo[2]<=.12:return False
        elif mode=="walk":
            # Short out-and-back walking route; advance along local forward
            # with alternating foot swing, not a stationary walking loop.
            distance=.48*amp*(1-c)
            forward=Vector((-math.sin(rot.z-math.pi),math.cos(rot.z-math.pi),0))
            root.location=home+forward*distance
            if t>.5:root.rotation_euler.z=rot.z+math.pi
            # Smooth turn during the end of each half cycle.
            ease=lambda x:x*x*(3-2*x)
            if .42<t<.58:root.rotation_euler.z=rot.z+math.pi*ease((t-.42)/.16)
            if t>.92:root.rotation_euler.z=rot.z+math.pi*(1+ease((t-.92)/.08))
            phase=t*math.tau*3
            for side,sign in (("l",1),("r",-1)):
                swing=math.sin(phase)*sign*.36*amp
                aim("thigh_"+side,(sign*.08,swing,-1))
                aim("calf_"+side,(0,max(0,-swing)*.85,-1))
                arm(side,(sign*.13,-swing*.7,-1),(sign*.08,-.12,-1))
            bpy.context.view_layer.update();lo,hi=bbox(meshes);root.location.z+=.055-lo[2]
        elif mode=="present":
            arm("r",(-.65,-.35,-.55),(-.7,-.55,.12+amp*.13*s));turn("head",(0,0,1),amp*6*s)
        elif mode=="discuss":
            arm("r",(-.23,-.27,-1),(-.28,-1,.2+amp*.15*s));arm("l",(.23,-.23,-1),(.35,-1,.1-amp*.12*s));turn("head",(0,0,1),amp*5*s)
        elif mode in ("read","tablet"):
            arm("l",(.18,-.22,-1),(-.18,-1,.48));arm("r",(-.18,-.22,-1),(.18,-1,.40+amp*.08*s))
            turn("head",(1,0,0),9+amp*3*s);turn("hand_r",(1,0,0),amp*5*s)
        elif mode=="reach":
            arm("r",(-.25,-.6,-.4+amp*.45*(1-c)),(-.10,-1,.25+amp*.22*(1-c)));turn("head",(0,0,1),amp*5*s)
        elif mode=="think":
            arm("r",(-.20,-.22,-1),(.18,-.55,.88));turn("head",(1,0,0),amp*5*s)
        elif mode=="stand_work":
            arm("r",(-.18,-.20,-1),(.06,-1,.13+amp*.12*s));turn("hand_r",(1,0,0),amp*6*s)
        elif mode=="look":
            turn("head",(0,0,1),amp*14*s);turn("spine_03",(0,0,1),amp*4*s)
        else:
            turn("head",(0,0,1),amp*3*s);turn("spine_03",(1,0,0),amp*.8*s)
        bpy.context.view_layer.update()
        return True
    wanted=assigned[aid];candidates=[(wanted,x) for x in (1,.65,.35)]
    if wanted in ("typing","write"):candidates += [("stand_work",x) for x in (1,.65,.35)]
    candidates += [("idle",.6)]
    chosen=None;rejected=[]
    for mode,amp in candidates:
        bad=None;contact=[]
        for frame in frames:
            if not pose(mode,(frame-1)/96,amp):bad="pose reach / floor";break
            hit=collision(meshes,others,mode in ("typing","write"))
            if hit:bad=hit;break
            if mode in ("typing","write"):
                st=station.matrix_world;target=st@Vector((0,.42,.95))
                hand=rig.matrix_world@rig.pose.bones["hand_r"].head
                contact.append((hand-target).length)
        if not bad and contact and max(contact)>.24:bad="hand too far from keyboard"
        if not bad:chosen=(mode,amp);break
        rejected.append({"mode":mode,"amplitude":amp,"reason":bad})
    require(chosen is not None,"No safe animation "+aid+" "+str(rejected))
    mode,amp=chosen
    # Key real skeleton curves at 8-frame intervals, with baked root travel.
    for frame in frames:
        require(pose(mode,(frame-1)/96,amp),"Pose changed unexpectedly")
        root.rotation_mode="QUATERNION"
        root.keyframe_insert(data_path="location",frame=frame);root.keyframe_insert(data_path="rotation_quaternion",frame=frame)
        root.rotation_mode="XYZ"
        for b in rig.pose.bones:
            b.rotation_mode="QUATERNION";b.keyframe_insert(data_path="location",frame=frame,group=b.name);b.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=b.name);b.keyframe_insert(data_path="scale",frame=frame,group=b.name)
    name=aid+"_"+mode
    rig.animation_data.action.name=name
    # Put root motion in the same GLB clip via NLA tracks of identical name.
    # Keep root rotation as Euler for source evaluation; export sampled quaternions.
    root.rotation_mode="QUATERNION"
    for obj in (root,rig):
        act=obj.animation_data.action
        track=obj.animation_data.nla_tracks.new();track.name=name;strip=track.strips.new(name,1,act);obj.animation_data.action=None
    scene.frame_set(1);bpy.context.view_layer.update()
    # Validate interpolated playback, not only authoring keys.
    for frame in range(1,98,4):
        scene.frame_set(frame);bpy.context.view_layer.update()
        hit=collision(meshes,others,mode in ("typing","write"))
        require(not hit,"Interpolated motion collision "+aid+" "+str(frame)+" "+str(hit))
    scene.frame_set(1);bpy.context.view_layer.update()
    static[aid]=[(o.name,bbox([o]),tree(o)) for o in meshes]
    objects=[root]+[o for o in root.children_recursive if o.type in ("MESH","EMPTY","ARMATURE") and (o.type!="MESH" or o in meshes)]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:o.hide_set(False);o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(out/"characters"/(aid+".glb")),export_format="GLB",use_selection=True,export_skins=True,export_animations=True,export_animation_mode="NLA_TRACKS",export_extras=True)
    entry.update({"animation":name,"motion":mode,"motion_label":labels[mode],"pose":"seated" if mode in ("typing","write") else "standing","position":list(root.location)})
    reports.append({"id":aid,"requested":wanted,"actual":mode,"amplitude":amp,"frames_checked":25,"rejected":rejected,"mesh_count":len(meshes)})
    print("MOTION",json.dumps(reports[-1]),flush=True)
manifest["version"]="0.19";manifest["motion_library"]=sorted(set(x["actual"] for x in reports))
require(len(manifest["motion_library"])>=5,"Motion variety too low")
(out/"agents.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2));(out/"ATTRIBUTION.md").write_text((src/"ATTRIBUTION.md").read_text())
report={"status":"pass","room_material_slots_changed":changed,"new_architectural_objects":len(new),"agents":reports,"motion_types":manifest["motion_library"],"seated":sum(x["actual"] in ("typing","write") for x in reports),"walking":sum(x["actual"]=="walk" for x in reports),"visual_approval":False}
(out/"motion-report.json").write_text(json.dumps(report,indent=2));bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
scene.render.engine="CYCLES";scene.cycles.samples=40;scene.cycles.use_denoising=True;cam=scene.camera
def render(name,loc,target,scale,w,h,frame=1):
    scene.frame_set(frame);cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(out/name);bpy.ops.render.render(write_still=True)
render("office.png",(17,-25,14),(0,0,.9),20.5,1600,1100,25)
render("research.png",(-1,-2,4),(-4.8,2.6,1.2),6.8,1200,900,33)
render("meeting.png",(10,-3,5.5),(4.6,2.5,1.15),6.5,1200,900,49)
render("editorial.png",(-2,-1.9,3.3),(-4.9,-2.7,1.0),5.8,1200,900,65)

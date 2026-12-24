"""v0.19: rebuild the existing office finishes and add checked skeleton motion.
Keep character geometry, skins, and profiles from the verified v0.18 blend.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

# Blender's --python entry point does not guarantee a sibling import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio_scene import (
    bbox,
    decorate_studio,
    make_collision_checker,
    open_studio,
    prepare_staff,
    require,
    tree,
)

parser = argparse.ArgumentParser()
parser.add_argument("--source", required=True)
parser.add_argument("--out", required=True)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
src = Path(args.source).resolve()
out = Path(args.out).resolve()
out.mkdir(parents=True, exist_ok=True)
(out / "characters").mkdir(exist_ok=True)

scene, manifest, roots = open_studio(src)
environment, changed, new_object_count = decorate_studio(scene, roots, out)
collision = make_collision_checker(environment)
staff, static = prepare_staff(roots)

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
(out/"agents.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2));(out/"ATTRIBUTION.md").write_text((src/"ATTRIBUTION.md").read_text(encoding="utf-8"))
report={"status":"pass","room_material_slots_changed":changed,"new_architectural_objects":new_object_count,"agents":reports,"motion_types":manifest["motion_library"],"seated":sum(x["actual"] in ("typing","write") for x in reports),"walking":sum(x["actual"]=="walk" for x in reports),"visual_approval":False}
(out/"motion-report.json").write_text(json.dumps(report,indent=2));bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
scene.render.engine="CYCLES";scene.cycles.samples=40;scene.cycles.use_denoising=True;cam=scene.camera
def render(name,loc,target,scale,w,h,frame=1):
    scene.frame_set(frame);cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(out/name);bpy.ops.render.render(write_still=True)
render("office.png",(17,-25,14),(0,0,.9),20.5,1600,1100,25)
render("research.png",(-1,-2,4),(-4.8,2.6,1.2),6.8,1200,900,33)
render("meeting.png",(10,-3,5.5),(4.6,2.5,1.15),6.5,1200,900,49)
render("editorial.png",(-2,-1.9,3.3),(-4.9,-2.7,1.0),5.8,1200,900,65)

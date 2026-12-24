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

assigned={"atlas":"present","sofia":"read","oliver":"reach","leo":"stand_work","luna":"tablet","kai":"discuss","mia":"idle","noah":"stand_work","emma":"think","eva":"read","hugo":"look","iris":"walk"}
labels={"present":"Thuyết trình","read":"Đọc tài liệu (cử chỉ)","reach":"Vươn tay lấy tài liệu (cử chỉ)","typing":"Gõ phím tại bàn","tablet":"Thao tác thiết bị (cử chỉ)","discuss":"Trao đổi","write":"Ghi chú tại bàn","think":"Suy nghĩ","look":"Quan sát","walk":"Bước tới và lùi","idle":"Đứng chờ","stand_work":"Thao tác tay khi đứng"}
scene.render.fps=24;scene.frame_start=1;scene.frame_end=97
frames=list(range(1,98,2))
if frames[-1]!=97:frames.append(97)
reports=[]
for entry in manifest["agents"]:
    aid=entry["id"];root,rig,meshes,rest,home,rot=staff[aid]
    others=[t for k,ts in static.items() if k!=aid for t in ts]
    root.rotation_mode="QUATERNION"
    home_q=rot.to_quaternion()
    for b in rig.pose.bones:b.rotation_mode="QUATERNION"
    def reset():
        root.location=home;root.rotation_quaternion=home_q
        for b in rig.pose.bones:b.matrix_basis=rest[b.name]
        bpy.context.view_layer.update()
    reset()
    foot_home={side:rig.matrix_world@rig.pose.bones["foot_"+side].head for side in ("l","r")}
    foot_rot={side:(rig.matrix_world@rig.pose.bones["foot_"+side].matrix).to_quaternion() for side in ("l","r")}
    forward=(root.matrix_world.to_3x3()@Vector((0,-1,0))).normalized()
    right=(root.matrix_world.to_3x3()@Vector((1,0,0))).normalized()
    def rotate_chain(name,axis,degrees):
        pb=rig.pose.bones[name];q=Quaternion(Vector(axis),math.radians(degrees));h=pb.head.copy()
        pb.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@pb.matrix
        bpy.context.view_layer.update()
    def smooth(t):return t*t*(3-2*t)
    def pulse(t):
        # Anticipation -> action -> recovery, with zero endpoint speed.
        return .5-.5*math.cos(math.tau*t)
    def step_offsets(t,amplitude):
        # Four sequential steps, one foot moves while the other remains
        # anchored. Return to the exact initial stance without spinning.
        l=r=0.;zl=zr=0.;stride=.20*amplitude
        k=min(3,int(t*4));u=min(1,max(0,t*4-k));e=smooth(u)
        lift=.035*amplitude*math.sin(math.pi*u)**2
        if k==0:l=stride*e;zl=lift
        elif k==1:l=stride;r=stride*e;zr=lift
        elif k==2:l=stride;r=stride*(1-e);zr=lift
        else:l=stride*(1-e);zl=lift
        return {"l":(l,zl),"r":(r,zr)}
    def lock_foot(side,target):
        if not solve_leg(side,target,forward):return False
        pb=rig.pose.bones["foot_"+side];current=(rig.matrix_world@pb.matrix).to_quaternion()
        delta_world=foot_rot[side]@current.inverted()
        rig_q=rig.matrix_world.to_quaternion()
        delta=rig_q.inverted()@delta_world@rig_q
        h=pb.head.copy();pb.matrix=Matrix.Translation(h)@delta.to_matrix().to_4x4()@Matrix.Translation(-h)@pb.matrix
        bpy.context.view_layer.update()
        return ((rig.matrix_world@pb.head)-target).length<=.018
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
        reset();t=max(0,min(1,t));s=math.sin(t*math.tau);g=pulse(t)
        # Shared timing drives pelvis, trunk, clavicles, arms and gaze.
        # Proximal joints lead; distal joints follow a slightly delayed pulse.
        lag=lambda delay:pulse(max(0,min(1,(t-delay)/(1-delay))))
        a=g*amp;follow=lag(.075)*amp
        side_bias={"present":-1,"reach":-1,"think":-1,"stand_work":-1,"discuss":.5,"read":.15,"tablet":.15,"look":.5,"idle":.2,"walk":0}[mode]
        offsets=step_offsets(t,amp) if mode=="walk" else {"l":(0,0),"r":(0,0)}
        centre=(offsets["l"][0]+offsets["r"][0])*.5
        # Slight knee flex creates reach margin for the ankle IK.
        root.location=home+forward*centre+right*(.008*side_bias*a)
        root.location.z-=.025+.012*a if mode!="walk" else .035+.005*a
        bpy.context.view_layer.update()
        rotate_chain("pelvis",(0,0,1),side_bias*2*a)
        for name,amount in (("spine_01",1.5),("spine_02",2.0),("spine_03",2.5)):
            rotate_chain(name,(0,0,1),side_bias*amount*a)
        lean=(2.5 if mode in ("read","tablet","stand_work","think") else .7)*a
        rotate_chain("spine_01",(1,0,0),lean*.35)
        rotate_chain("spine_02",(1,0,0),lean*.35)
        rotate_chain("spine_03",(1,0,0),lean*.30)
        rotate_chain("clavicle_r",(0,1,0),-2.0*a if side_bias<0 else .7*a)
        rotate_chain("clavicle_l",(0,1,0),1.2*a if mode in ("read","tablet","discuss") else .4*a)
        def blend_arm(side,upper,lower,amount):
            sign=1 if rig.pose.bones["upperarm_"+side].head.x>0 else -1
            u=Vector((sign*.17,-.08,-1)).lerp(Vector(upper),amount)
            l=Vector((sign*.12,-.20,-1)).lerp(Vector(lower),amount)
            arm(side,u,l)
        if mode=="present":
            blend_arm("r",(-.65,-.35,-.55),(-.7,-.55,.12),follow)
        elif mode=="discuss":
            blend_arm("r",(-.23,-.27,-1),(-.28,-1,.2),follow)
            blend_arm("l",(.23,-.23,-1),(.35,-1,.1),lag(.13)*amp)
        elif mode in ("read","tablet"):
            blend_arm("l",(.18,-.22,-1),(-.18,-1,.48),follow)
            blend_arm("r",(-.18,-.22,-1),(.18,-1,.40),follow)
        elif mode=="reach":
            blend_arm("r",(-.25,-.6,.05),(-.10,-1,.47),follow)
        elif mode=="think":
            blend_arm("r",(-.20,-.22,-1),(.18,-.55,.88),follow)
        elif mode=="stand_work":
            blend_arm("r",(-.18,-.20,-1),(.06,-1,.13),follow)
        elif mode=="walk":
            for side,sign in (("l",1),("r",-1)):
                swing=(offsets["r"][0]-offsets["l"][0])*sign
                arm(side,(sign*.13,-swing*.7,-1),(sign*.08,-.12,-1))
        # Wrist and fingers follow the arm rather than oscillating separately.
        if mode in ("read","tablet","present","reach","think","stand_work","discuss"):
            turn("hand_r",(1,0,0),2.5*follow)
            for i,finger in enumerate(("index","middle","ring","pinky")):
                for joint,weight in (("01",1),("02",.55),("03",.25)):
                    turn(finger+"_"+joint+"_r",(1,0,0),(2+i*.5)*weight*follow)
        gaze=(9 if mode=="look" else 4)*side_bias*a
        rotate_chain("neck_01",(0,0,1),gaze*.38)
        rotate_chain("head",(0,0,1),gaze*.62)
        if mode in ("read","tablet","think"):rotate_chain("head",(1,0,0),4*follow)
        # Leg IK runs after pelvis/trunk changes; each foot has a world-space
        # target and preserved foot orientation. No leg-length changes.
        for side,(advance,lift) in offsets.items():
            target=foot_home[side]+forward*advance+Vector((0,0,lift))
            if not lock_foot(side,target):return False
        bpy.context.view_layer.update()
        lo,hi=bbox(meshes)
        if lo[2]<.018 or lo[2]>.105:return False
        return True
    wanted=assigned[aid];candidates=[(wanted,x) for x in (1,.65,.35)]
    if wanted in ("typing","write"):candidates += [("stand_work",x) for x in (1,.65,.35)]
    candidates += [("idle",.6),("idle",.25),("idle",0)]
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
    # Key coordinated motion every two frames; preserve quaternion hemisphere.
    last_quat={}
    def continuous(obj,key):
        q=obj.rotation_quaternion.copy()
        if key in last_quat and q.dot(last_quat[key])<0:q.negate()
        obj.rotation_quaternion=q;last_quat[key]=q.copy()
    for frame in frames:
        require(pose(mode,(frame-1)/96,amp),"Pose changed unexpectedly")
        continuous(root,"root")
        root.keyframe_insert(data_path="location",frame=frame);root.keyframe_insert(data_path="rotation_quaternion",frame=frame)
        for b in rig.pose.bones:
            continuous(b,b.name);b.keyframe_insert(data_path="location",frame=frame,group=b.name);b.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=b.name);b.keyframe_insert(data_path="scale",frame=frame,group=b.name)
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
    max_foot_error=0.;max_scale_error=0.;start_pose=None;loop_error=0.
    for frame in range(1,98):
        scene.frame_set(frame);bpy.context.view_layer.update()
        hit=collision(meshes,others,False)
        require(not hit,"Interpolated motion collision "+aid+" "+str(frame)+" "+str(hit))
        offsets=step_offsets((frame-1)/96,amp) if mode=="walk" else {"l":(0,0),"r":(0,0)}
        for side,(advance,lift) in offsets.items():
            target=foot_home[side]+forward*advance+Vector((0,0,lift))
            error=((rig.matrix_world@rig.pose.bones["foot_"+side].head)-target).length
            max_foot_error=max(max_foot_error,error)
        for b in rig.pose.bones:
            max_scale_error=max(max_scale_error,max(abs(x-y) for x,y in zip(b.matrix_basis.to_scale(),rest[b.name].to_scale())))
        if frame in (1,97):
            points=[rig.matrix_world@b.head for b in rig.pose.bones]
            if start_pose is None:start_pose=points
            else:loop_error=max((x-y).length for x,y in zip(start_pose,points))
    require(max_foot_error<=.035,"Foot contact error "+aid+" "+str(max_foot_error))
    require(max_scale_error<=.005,"Bone scale drift "+aid+" "+str(max_scale_error))
    require(loop_error<=.012,"Loop seam "+aid+" "+str(loop_error))
    scene.frame_set(1);bpy.context.view_layer.update()
    static[aid]=[(o.name,bbox([o]),tree(o)) for o in meshes]
    objects=[root]+[o for o in root.children_recursive if o.type in ("MESH","EMPTY","ARMATURE") and (o.type!="MESH" or o in meshes)]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:o.hide_set(False);o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(out/"characters"/(aid+".glb")),export_format="GLB",use_selection=True,export_skins=True,export_animations=True,export_animation_mode="NLA_TRACKS",export_extras=True)
    entry.update({"animation":name,"motion":mode,"motion_label":labels[mode],"pose":"seated" if mode in ("typing","write") else "standing","position":list(root.location)})
    reports.append({"id":aid,"requested":wanted,"actual":mode,"amplitude":amp,"frames_checked":97,"max_foot_error_m":max_foot_error,"max_bone_scale_error":max_scale_error,"loop_seam_m":loop_error,"rejected":rejected,"mesh_count":len(meshes)})
    print("MOTION",json.dumps(reports[-1]),flush=True)
manifest["version"]="0.20.1";manifest["motion_library"]=sorted(set(x["actual"] for x in reports))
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

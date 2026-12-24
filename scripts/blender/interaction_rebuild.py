"""Measured workstation fitting on unchanged 53-bone characters.
No amplitude fallback. Authoring candidates are not accepted until mesh QA.
"""
import bpy, math, json, sys, argparse, hashlib
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion
p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--out',required=True);p.add_argument('--render',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True);(out/'characters').mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(Path(a.source).resolve()/'office.blend'))
scene=bpy.context.scene;scene.frame_set(1);scene.render.fps=24;scene.frame_end=97
manifest=json.loads(Path('web/vercel-office/public/agents.json').read_text(encoding="utf-8"))
roots={e['id']:bpy.data.objects[e['node']] for e in manifest['agents']}
people={o for r in roots.values() for o in [r,*r.children_recursive]}
# Keep the approved geometry and original skins; replace only the room with
# the already-published warm material version.
for o in list(scene.objects):
 if o not in people and o.type not in ('LIGHT','CAMERA'):bpy.data.objects.remove(o,do_unlink=True)
before=set(scene.objects);bpy.ops.import_scene.gltf(filepath=str(Path('web/vercel-office/public/office.glb').resolve()))
env=set(scene.objects)-before
for o in env:
 if o.type=='EMPTY' and o.name.startswith('Station_'):o['interaction_version']='measured-v1'
def mat(token):
 return next(m for m in bpy.data.materials if token in m.name)
wood=mat('American walnut');sage=mat('sage upholstery');metal=mat('bronze-black');brass=mat('champagne');paper=mat('warm sign');screen=mat('editorial display')
def box(name,loc,size,m,parent=None,bevel=.015):
 bpy.ops.mesh.primitive_cube_add(size=1);o=bpy.context.object;o.name=name;o.dimensions=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 o.data.materials.append(m)
 if bevel:b=o.modifiers.new('Soft edges','BEVEL');b.width=bevel;b.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 o.parent=parent;o.location=loc;env.add(o);return o
def rod(name,start,end,r,m,parent):
 start,end=Vector(start),Vector(end);bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=r,depth=(end-start).length);o=bpy.context.object;o.name=name;o.rotation_euler=(end-start).to_track_quat('Z','Y').to_euler();o.data.materials.append(m);o.parent=parent;o.location=(start+end)*.5;env.add(o);return o
def anchor(st,name,loc,aid):
 o=bpy.data.objects.new(aid+'/'+name,None);scene.collection.objects.link(o);o.parent=st;o.location=loc;o['anchor_type']=name;o['agent_id']=aid;o.empty_display_size=.04;env.add(o);return o
def aim(rig,name,target):
 b=rig.pose.bones[name];h=b.head.copy();v=b.tail-h;v2=Vector(target)-h
 if v2.length<1e-6:raise RuntimeError('Zero target '+name)
 q=v.normalized().rotation_difference(v2.normalized());b.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
def solve(rig,upper,lower,target,pole):
 inv=rig.matrix_world.inverted();target=inv@target;pole=inv@pole;b=rig.pose.bones[upper];c=rig.pose.bones[lower];s=b.head.copy();l1=(b.tail-s).length;l2=(c.tail-c.head).length;d=target-s;length=d.length
 if not abs(l1-l2)+1e-5<length<l1+l2-1e-5:raise RuntimeError('Unreachable '+upper+' '+str((length,l1+l2)))
 u=d.normalized();v=pole-s-u*(pole-s).dot(u)
 x=(l1*l1-l2*l2+length*length)/(2*length);joint=s+u*x+v.normalized()*math.sqrt(max(0,l1*l1-x*x));aim(rig,upper,joint);aim(rig,lower,target)
def fingerprint(meshes):
 h=hashlib.sha256()
 for o in sorted(meshes,key=lambda o:o.name):
  for v in o.data.vertices:h.update(bytes(str(tuple(v.co)),'ascii'));h.update(bytes(str([(g.group,g.weight) for g in v.groups]),'ascii'))
 return h.hexdigest()
reports=[];stations={};rigs={}
for entry in manifest['agents']:
 aid=entry['id'];root=roots[aid];rig=next(o for o in root.children_recursive if o.type=='ARMATURE');rigs[aid]=rig
 meshes=[o for o in root.children_recursive if o.type=='MESH' and any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)]
 assert len(rig.data.bones)==53 and len(meshes)==9
 original=fingerprint(meshes)
 for o in [root,rig]:o.animation_data_clear()
 for b in rig.pose.bones:b.rotation_mode='QUATERNION'
 rest={b.name:b.matrix_basis.copy() for b in rig.pose.bones};root.rotation_mode='QUATERNION'
 st=next((o for o in env if o.name=='Station_'+aid.capitalize()),None)
 if st:
  stations[aid]=st
  for o in list(st.children_recursive):env.discard(o);bpy.data.objects.remove(o,do_unlink=True)
  root.rotation_quaternion=st.matrix_world.to_quaternion()@Quaternion((0,0,1),math.pi);root.location=st.matrix_world.translation
  bpy.context.view_layer.update()
  # Bone lengths determine chair height, thigh room and desk reach.
  upperleg=(rig.matrix_world.to_3x3()@(rig.pose.bones['thigh_l'].tail-rig.pose.bones['thigh_l'].head)).length
  lowerleg=(rig.matrix_world.to_3x3()@(rig.pose.bones['calf_l'].tail-rig.pose.bones['calf_l'].head)).length
  ankle_z=.125;hip_z=lowerleg+ankle_z+.07;seat=hip_z-.115;desk=hip_z+.195
  pelvis=rig.matrix_world@rig.pose.bones['pelvis'].head;root.location.z+=hip_z-pelvis.z;bpy.context.view_layer.update()
  # Full clear underside; pedestals and cabinet are outside knee/foot volume.
  box(aid+' desk',(0,.64,desk-.025),(1.62,.78,.05),wood,st,.024)
  for x in (-.72,.72):
   rod(aid+' desk leg',(x,.95,.055),(x,.95,desk-.05),.025,metal,st);rod(aid+' desk rail',(x,.35,desk-.06),(x,.96,desk-.06),.02,metal,st)
  box(aid+' cable tray',(0,.92,desk-.09),(1.25,.1,.06),metal,st)
  box(aid+' seat',(0,-.055,seat-.05),(.51,.46,.10),sage,st,.045)
  box(aid+' back',(0,-.32,seat+.21),(.48,.085,.40),sage,st,.04)
  rod(aid+' chair stem',(0,-.055,.13),(0,-.055,seat-.1),.035,metal,st)
  for k in range(5):
   t=k*math.tau/5;x,y=.25*math.cos(t),-.055+.25*math.sin(t)
   rod(aid+' chair base',(0,-.055,.13),(x,y,.08),.018,metal,st);box(aid+' caster',(x,y,.065),(.06,.045,.055),metal,st,.015)
  box(aid+' keyboard',(0,.46,desk+.012),(.44,.15,.024),metal,st,.008)
  for j in range(3):
   for k in range(10):box(aid+' key',(-.194+k*.043,.413+j*.043,desk+.028),(.034,.031,.009),paper,st,.002)
  box(aid+' mouse',(.31,.46,desk+.022),(.065,.1,.035),metal,st,.018)
  rod(aid+' monitor stem',(0,.91,desk),(0,.91,desk+.22),.022,metal,st)
  box(aid+' monitor',(0,.91,desk+.35),(.65,.05,.37),metal,st,.02);box(aid+' display',(0,.88,desk+.35),(.60,.008,.32),screen,st,.005)
  for j in range(5):box(aid+' screen line',(-.04,.874,desk+.44-j*.04),(.39-j*.025,.003,.009),paper,st,.001)
  box(aid+' notebook',(-.57,.70,desk+.025),(.23,.28,.035),sage,st,.008)
  rod(aid+' lamp',(-.67,.92,desk),(-.67,.92,desk+.43),.009,brass,st);box(aid+' lamp shade',(-.57,.92,desk+.43),(.23,.12,.05),brass,st,.02)
  coords={'SeatAnchor':(0,-.055,seat),'PelvisAnchor':(0,0,hip_z),'LeftFootAnchor':(-.105,upperleg+.015,ankle_z),'RightFootAnchor':(.105,upperleg+.015,ankle_z),'LeftHandAnchor':(-.13,.40,desk+.085),'RightHandAnchor':(.13,.40,desk+.085),'KeyboardAnchor':(0,.46,desk+.032),'MouseAnchor':(.31,.46,desk+.05),'MonitorLookTarget':(0,.88,desk+.35),'BookGripAnchor':(-.57,.70,desk+.05),'TabletGripAnchor':(0,.45,desk+.15),'CupGripAnchor':(.62,.72,desk+.09),'StandingAnchor':(0,-.8,.055),'InteractionEntry':(.55,-.8,.055),'InteractionExit':(-.55,-.8,.055),'NavigationTarget':(0,-1,.055)}
  anchors={n:anchor(st,n,v,aid) for n,v in coords.items()};bpy.context.view_layer.update()
  base=root.location.copy()
  for frame in range(1,98,2):
   t=(frame-1)/96;g=math.sin(math.pi*t)**2
   for b in rig.pose.bones:b.matrix_basis=rest[b.name]
   root.location=base;root.location.z-=.003*g;bpy.context.view_layer.update()
   # Trunk leans into the work; IK re-solves the entire limb chain afterwards.
   for name,deg in [('spine_01',2),('spine_02',2),('spine_03',1),('neck_01',-2),('head',-3)]:
    b=rig.pose.bones[name];b.rotation_quaternion=b.rotation_quaternion@Quaternion((1,0,0),math.radians(deg*g))
   bpy.context.view_layer.update()
   for side,sign in [('l',-1),('r',1)]:
    ft=anchors['LeftFootAnchor' if side=='l' else 'RightFootAnchor'].matrix_world.translation.copy()
    pole=st.matrix_world@Vector((sign*.12,1,.5));solve(rig,'thigh_'+side,'calf_'+side,ft,pole)
    inv=rig.matrix_world.inverted();b=rig.pose.bones['foot_'+side];aim(rig,b.name,b.head+Vector((0,-1,-.12)))
    hand=anchors['LeftHandAnchor' if side=='l' else 'RightHandAnchor'].matrix_world.translation.copy();hand.z+=.004*math.sin(4*math.tau*t+(0 if side=='l' else math.pi))*g
    pole=st.matrix_world@Vector((sign*.55,.05,hip_z+.2));solve(rig,'upperarm_'+side,'lowerarm_'+side,hand,pole)
    b=rig.pose.bones['hand_'+side];aim(rig,b.name,b.head+Vector((0,-1,-.15)))
    for i,f in enumerate(('index','middle','ring','pinky')):
     for joint in ('01','02','03'):
      b=rig.pose.bones[f+'_'+joint+'_'+side];b.rotation_quaternion=b.rotation_quaternion@Quaternion((1,0,0),math.radians(6*g*(.5+.5*math.sin(4*math.tau*t+i))))
   bpy.context.view_layer.update()
   root.keyframe_insert(data_path='location',frame=frame);root.keyframe_insert(data_path='rotation_quaternion',frame=frame)
   for b in rig.pose.bones:
    b.keyframe_insert(data_path='location',frame=frame,group=b.name);b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name);b.keyframe_insert(data_path='scale',frame=frame,group=b.name)
  mode='seated_work';entry['pose']='seated';entry['interaction']={n:o.name for n,o in anchors.items()};entry['station']=st.name
  reports.append({'id':aid,'pose':'seated','seat_height_m':seat,'desk_height_m':desk,'upper_leg_m':upperleg,'lower_leg_m':lowerleg,'amplitude':1,'geometry_hash':original})
 else:
  # Keep existing published standing animation until a replacement is validated.
  # Explicitly report this unfinished portion instead of relabeling it complete.
  scene.frame_set(1)
  for b in rig.pose.bones:b.matrix_basis=rest[b.name]
  for frame in (1,97):
   for b in rig.pose.bones:
    b.keyframe_insert(data_path='location',frame=frame,group=b.name);b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name);b.keyframe_insert(data_path='scale',frame=frame,group=b.name)
   root.keyframe_insert(data_path='location',frame=frame);root.keyframe_insert(data_path='rotation_quaternion',frame=frame)
  mode='standing_pending';entry['pose']='standing';reports.append({'id':aid,'pose':'standing_pending','geometry_hash':original,'unfinished':True})
 name=aid+'_'+mode
 for o in (root,rig):
  act=o.animation_data.action;act.name=name;track=o.animation_data.nla_tracks.new();track.name=name;track.strips.new(name,1,act);o.animation_data.action=None
 scene.frame_set(1);bpy.context.view_layer.update();assert fingerprint(meshes)==original
 entry.update(animation=name,motion=mode,motion_label='Làm việc tại bàn · ứng viên kiểm định' if st else 'Chưa nâng cấp chuyển động',position=list(root.location))
 bpy.ops.object.select_all(action='DESELECT')
 for o in [root,*root.children_recursive]:
  if o.type in ('MESH','ARMATURE','EMPTY') and (o.type!='MESH' or o in meshes):o.hide_set(False);o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=str(out/'characters'/(aid+'.glb')),export_format='GLB',use_selection=True,export_skins=True,export_animations=True,export_animation_mode='NLA_TRACKS',export_extras=True)
 print('FIT',json.dumps(reports[-1]),flush=True)
manifest['version']='0.20.2-candidate';manifest['motion_library']=sorted(set(e['motion'] for e in manifest['agents']));(out/'agents.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));(out/'fit-report.json').write_text(json.dumps({'status':'candidate','visual_approval':False,'agents':reports},indent=2));(out/'ATTRIBUTION.md').write_text(Path('web/vercel-office/public/ATTRIBUTION.md').read_text(encoding="utf-8"))
scene.frame_set(25);bpy.context.view_layer.update();bpy.ops.object.select_all(action='DESELECT')
for o in env:
 if o.type in ('MESH','EMPTY'):o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/'office.glb'),export_format='GLB',use_selection=True,export_animations=False,export_extras=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'office.blend'))
if a.render:
 scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=False;scene.render.resolution_percentage=100
 cam=scene.camera
 for name,pos,target,scale,w,h in [('office',(18,-25,19),(0,0,.65),21.8,1280,900),('leo',(-.5,-1.4,2.7),(-1.8,1.8,.9),3.3,900,900)]:
  cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)

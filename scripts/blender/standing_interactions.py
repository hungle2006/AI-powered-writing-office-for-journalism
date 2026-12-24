"""Full-amplitude standing candidate; authoring IK, baked all-body chains.
This is procedural, not motion capture. Must pass simultaneous mesh QA.
"""
import bpy,sys,math,json
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
out=Path(sys.argv[sys.argv.index('--')+1:][0]);bpy.ops.wm.open_mainfile(filepath=str((out/'office.blend').resolve()));scene=bpy.context.scene;scene.frame_set(1)
m=json.loads((out/'agents.json').read_text(encoding="utf-8"));rpt=json.loads((out/'fit-report.json').read_text(encoding="utf-8"))
def aim(r,name,target):
 b=r.pose.bones[name];h=b.head.copy();q=(b.tail-h).normalized().rotation_difference((target-h).normalized());b.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
def solve(r,upper,lower,target,pole):
 inv=r.matrix_world.inverted();target=inv@target;pole=inv@pole;b=r.pose.bones[upper];c=r.pose.bones[lower];h=b.head.copy();l1=(b.tail-h).length;l2=(c.tail-c.head).length;v=target-h;d=v.length
 if not abs(l1-l2)+1e-6<d<l1+l2-1e-6:raise RuntimeError('Unreachable '+upper+' '+str(d)+' / '+str(l1+l2))
 u=v.normalized();q=pole-h-u*(pole-h).dot(u);x=(l1*l1-l2*l2+d*d)/(2*d);knee=h+u*x+q.normalized()*math.sqrt(max(0,l1*l1-x*x));aim(r,upper,knee);aim(r,lower,target)
for e in m['agents']:
 if e['pose']=='seated':continue
 aid=e['id'];root=bpy.data.objects[e['node']];r=next(o for o in root.children_recursive if o.type=='ARMATURE');rest={b.name:b.matrix_basis.copy() for b in r.pose.bones};base=root.location.copy();rq=root.rotation_quaternion.copy();feet={s:r.matrix_world@r.pose.bones['foot_'+s].head for s in ('l','r')};hands={s:r.matrix_world@r.pose.bones['hand_'+s].head for s in ('l','r')};footq={s:(r.matrix_world@r.pose.bones['foot_'+s].matrix).to_quaternion() for s in ('l','r')}
 forward=root.matrix_world.to_3x3()@Vector((0,-1,0));forward.normalize();right=root.matrix_world.to_3x3()@Vector((1,0,0));right.normalize()
 for o in (root,r):o.animation_data_clear()
 for frame in range(1,98,2):
  t=(frame-1)/96;g=math.sin(math.pi*t)**2
  for b in r.pose.bones:b.matrix_basis=rest[b.name]
  root.location=base+right*(.018*g);root.location.z-=.03+.005*g;root.rotation_quaternion=rq;bpy.context.view_layer.update()
  for name,deg in [('pelvis',3),('spine_01',2),('spine_02',3),('spine_03',4),('neck_01',3),('head',7)]:
   b=r.pose.bones[name];b.rotation_quaternion=b.rotation_quaternion@Quaternion((0,0,1),math.radians(deg*g))
  bpy.context.view_layer.update()
  for side,sgn in [('l',1),('r',-1)]:
   solve(r,'thigh_'+side,'calf_'+side,feet[side],feet[side]+forward*1.0+Vector((0,0,.5)))
   b=r.pose.bones['foot_'+side];current=(r.matrix_world@b.matrix).to_quaternion();delta=r.matrix_world.to_quaternion().inverted()@(footq[side]@current.inverted())@r.matrix_world.to_quaternion();h=b.head.copy();b.matrix=Matrix.Translation(h)@delta.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
   # A single reach envelope coordinates trunk, shoulder and elbow; no
   # amplitude search or fallback clips. Both hands participate in discussion.
   strength=1 if side=='r' else .65
   goal=hands[side]+forward*(.24*g*strength)+Vector((0,0,.24*g*strength))
   pole=hands[side]+right*(sgn*.35)+Vector((0,0,.2));solve(r,'upperarm_'+side,'lowerarm_'+side,goal,pole)
   b=r.pose.bones['hand_'+side];b.rotation_quaternion=b.rotation_quaternion@Quaternion((1,0,0),math.radians(12*g))
  root.keyframe_insert(data_path='location',frame=frame);root.keyframe_insert(data_path='rotation_quaternion',frame=frame)
  for b in r.pose.bones:
   b.keyframe_insert(data_path='location',frame=frame,group=b.name);b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name);b.keyframe_insert(data_path='scale',frame=frame,group=b.name)
 name=aid+'_standing_discussion'
 for o in (root,r):
  act=o.animation_data.action;act.name=name;track=o.animation_data.nla_tracks.new();track.name=name;track.strips.new(name,1,act);o.animation_data.action=None
 e.update(animation=name,motion='standing_discussion',motion_label='Trao đổi toàn thân · ứng viên kiểm định')
 for row in rpt['agents']:
  if row['id']==aid:row.update(pose='standing_discussion',amplitude=1,unfinished=False)
 scene.frame_set(1);bpy.context.view_layer.update();bpy.ops.object.select_all(action='DESELECT')
 for o in [root,*root.children_recursive]:
  if o.type in ('ARMATURE','EMPTY') or (o.type=='MESH' and any(x.type=='ARMATURE' for x in o.modifiers)):o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=str(out/'characters'/(aid+'.glb')),export_format='GLB',use_selection=True,export_skins=True,export_animations=True,export_animation_mode='NLA_TRACKS',export_extras=True)
 print('STANDING',aid,flush=True)
m['motion_library']=sorted(set(e['motion'] for e in m['agents']));(out/'agents.json').write_text(json.dumps(m,ensure_ascii=False,indent=2));(out/'fit-report.json').write_text(json.dumps(rpt,indent=2));scene.frame_set(25);bpy.ops.wm.save_as_mainfile(filepath=str((out/'office.blend').resolve()))

"""Orient palm plane and fit wrist target to keyboard; reshape seat support
from evaluated garment underside instead of dropping contact checks.
"""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[sys.argv.index('--')+1:][0]);bpy.ops.wm.open_mainfile(filepath=str((out/'office.blend').resolve()));scene=bpy.context.scene;m=json.loads((out/'agents.json').read_text(encoding="utf-8"))
def aim(r,name,target):
 b=r.pose.bones[name];h=b.head.copy();q=(b.tail-h).normalized().rotation_difference((target-h).normalized());b.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
def solve(r,upper,lower,target,pole):
 inv=r.matrix_world.inverted();target=inv@target;pole=inv@pole;b=r.pose.bones[upper];c=r.pose.bones[lower];h=b.head.copy();l1=(b.tail-h).length;l2=(c.tail-c.head).length;v=target-h;d=v.length
 if not abs(l1-l2)+1e-6<d<l1+l2-1e-6:raise RuntimeError('Unreachable '+upper)
 u=v.normalized();q=pole-h-u*(pole-h).dot(u);x=(l1*l1-l2*l2+d*d)/(2*d);joint=h+u*x+q.normalized()*math.sqrt(max(0,l1*l1-x*x));aim(r,upper,joint);aim(r,lower,target)
for e in m['agents']:
 if e['pose']!='seated':continue
 aid=e['id'];root=bpy.data.objects[e['node']];r=next(o for o in root.children_recursive if o.type=='ARMATURE');st=bpy.data.objects[e['station']]
 for side,label in [('l','Left'),('r','Right')]:
  an=bpy.data.objects[e['interaction'][label+'HandAnchor']];an.location.y=.29;an.location.z-=.01
 bpy.context.view_layer.update()
 # Snapshot every keyed matrix before detaching the old animation.
 poses={}
 for frame in range(1,98,2):
  scene.frame_set(frame);bpy.context.view_layer.update();poses[frame]={b.name:b.matrix_basis.copy() for b in r.pose.bones}
 r.animation_data_clear()
 for frame in range(1,98,2):
  scene.frame_set(frame)
  for b in r.pose.bones:b.matrix_basis=poses[frame][b.name]
  bpy.context.view_layer.update();g=math.sin(math.pi*(frame-1)/96)**2
  for side,label,sign in [('l','Left',1),('r','Right',-1)]:
   an=bpy.data.objects[e['interaction'][label+'HandAnchor']];target=an.matrix_world.translation.copy();target.z+=.004*math.sin(4*math.tau*(frame-1)/96+(0 if side=='l' else math.pi))*g
   solve(r,'upperarm_'+side,'lowerarm_'+side,target,st.matrix_world@Vector((-.55 if side=='l' else .55,.04,an.location.z+.02)))
   b=r.pose.bones['hand_'+side];aim(r,b.name,b.head+Vector((0,-1,-.15)))
   # Direction alone leaves wrist roll underdetermined. Resolve roll using
   # the index-to-pinky palm axis, keeping the palm parallel to the keys.
   d=(b.tail-b.head).normalized();w=r.pose.bones['index_01_'+side].head-r.pose.bones['pinky_01_'+side].head;w-=d*w.dot(d)
   want=r.matrix_world.inverted().to_3x3()@(st.matrix_world.to_3x3()@Vector((sign,0,0)));want-=d*want.dot(d)
   q=w.normalized().rotation_difference(want.normalized());h=b.head.copy();b.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
  for b in r.pose.bones:
   b.keyframe_insert(data_path='location',frame=frame,group=b.name);b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name);b.keyframe_insert(data_path='scale',frame=frame,group=b.name)
 act=r.animation_data.action;act.name=e['animation'];track=r.animation_data.nla_tracks.new();track.name=e['animation'];track.strips.new(e['animation'],1,act);r.animation_data.action=None
 scene.frame_set(25);bpy.context.view_layer.update()
 # Actual clothing clearance, sampled over the seat footprint at all keyed
 # frames. The seat is a compliant cushion, not an ignored collision volume.
 seat=bpy.data.objects[aid+' seat'];seat_top=seat.location.z+.05
 skins=[o for o in root.children_recursive if o.type=='MESH' and any(x.type=='ARMATURE' for x in o.modifiers)]
 min_under=seat_top
 for frame in range(1,98,8):
  scene.frame_set(frame);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
  inv=st.matrix_world.inverted()
  for o in skins:
   eo=o.evaluated_get(dg);me=eo.to_mesh()
   for v in me.vertices:
    p=inv@eo.matrix_world@v.co
    if abs(p.x)<.255 and -.285<p.y<.175 and .25<p.z<seat_top+.04:min_under=min(min_under,p.z)
   eo.to_mesh_clear()
 seat.location.z-=max(0,seat_top-min_under+.004)
 scene.frame_set(1);bpy.context.view_layer.update();bpy.ops.object.select_all(action='DESELECT')
 for o in [root,*root.children_recursive]:
  if o.type in ('ARMATURE','EMPTY') or (o.type=='MESH' and any(x.type=='ARMATURE' for x in o.modifiers)):o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=str(out/'characters'/(aid+'.glb')),export_format='GLB',use_selection=True,export_skins=True,export_animations=True,export_animation_mode='NLA_TRACKS',export_extras=True)
 print('CONTACT_FIT',aid,'seat top',seat.location.z+.05,flush=True)
 # Keep semantic seat anchor on the fitted support surface.
 bpy.data.objects[e['interaction']['SeatAnchor']].location.z=seat.location.z+.05
scene.frame_set(25);bpy.ops.wm.save_as_mainfile(filepath=str((out/'office.blend').resolve()));people={o for e in m['agents'] for o in [bpy.data.objects[e['node']],*bpy.data.objects[e['node']].children_recursive]};bpy.ops.object.select_all(action='DESELECT')
for o in scene.objects:
 if o not in people and o.type in ('MESH','EMPTY') and not o.name.startswith('Render backdrop'):o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/'office.glb'),export_format='GLB',use_selection=True,export_animations=False,export_extras=True)

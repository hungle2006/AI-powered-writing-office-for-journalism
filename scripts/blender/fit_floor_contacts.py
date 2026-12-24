"""Calibrate soles against the actual rug/floor surface, bake leg IK.
Keep full torso/arm animation and original skin weights.
"""
import bpy,sys,math,json
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[sys.argv.index('--')+1:][0]);bpy.ops.wm.open_mainfile(filepath=str((out/'office.blend').resolve()));scene=bpy.context.scene;scene.frame_set(1);manifest=json.loads((out/'agents.json').read_text(encoding="utf-8"));dg=bpy.context.evaluated_depsgraph_get();floors=[]
for o in scene.objects:
 if o.type!='MESH' or not any(s in o.name.lower() for s in ['oak strip','stone slab','rug','central corridor','platform']):continue
 eo=o.evaluated_get(dg);me=eo.to_mesh();floors.append((o.name,BVHTree.FromPolygons([eo.matrix_world@v.co for v in me.vertices],[tuple(p.vertices) for p in me.polygons])));eo.to_mesh_clear()
def floor_z(p):
 hits=[(hit[0].z,n) for n,t in floors if (hit:=t.ray_cast(Vector((p.x,p.y,.2)),Vector((0,0,-1)),.7))[0] is not None]
 if not hits:raise RuntimeError('No floor under foot')
 return max(hits)
def aim(r,name,target):
 b=r.pose.bones[name];h=b.head.copy();q=(b.tail-h).normalized().rotation_difference((target-h).normalized());b.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
def solve(r,side,target,pole):
 inv=r.matrix_world.inverted();target=inv@target;pole=inv@pole;b=r.pose.bones['thigh_'+side];c=r.pose.bones['calf_'+side];h=b.head.copy();l1=(b.tail-h).length;l2=(c.tail-c.head).length;v=target-h;d=v.length
 if not abs(l1-l2)+1e-6<d<l1+l2-1e-6:raise RuntimeError('Unreachable foot')
 u=v.normalized();q=pole-h-u*(pole-h).dot(u);x=(l1*l1-l2*l2+d*d)/(2*d);joint=h+u*x+q.normalized()*math.sqrt(max(0,l1*l1-x*x));aim(r,b.name,joint);aim(r,c.name,target)
report=[]
for e in manifest['agents']:
 aid=e['id'];root=bpy.data.objects[e['node']];r=next(o for o in root.children_recursive if o.type=='ARMATURE');scene.frame_set(1);bpy.context.view_layer.update();feet={s:r.matrix_world@r.pose.bones['foot_'+s].head for s in ('l','r')};shoe=next(o for o in root.children_recursive if o.type=='MESH' and 'shoes' in o.name);dg=bpy.context.evaluated_depsgraph_get();eo=shoe.evaluated_get(dg);me=eo.to_mesh();points=[eo.matrix_world@v.co for v in me.vertices];eo.to_mesh_clear();targets={};row={'id':aid,'feet':{}}
 for side in ('l','r'):
  other='r' if side=='l' else 'l';near=[p for p in points if (p-feet[side]).xy.length<=(p-feet[other]).xy.length];low=min(near,key=lambda p:p.z);z,name=floor_z(low);shift=z+.002-low.z;targets[side]=feet[side]+Vector((0,0,shift));row['feet'][side]={'floor':name,'floor_z_m':z,'initial_gap_m':low.z-z,'ankle_adjustment_m':shift}
  if e['pose']=='seated':bpy.data.objects[e['interaction']['LeftFootAnchor' if side=='l' else 'RightFootAnchor']].location.z+=shift
 hidden=[(o,o.hide_get()) for o in scene.objects if o.type=='MESH']
 for o,_ in hidden:o.hide_set(True)
 poses={};rotations={}
 for frame in range(1,98,2):
  scene.frame_set(frame);bpy.context.view_layer.update();poses[frame]={b.name:b.matrix_basis.copy() for b in r.pose.bones};rotations[frame]={s:(r.matrix_world@r.pose.bones['foot_'+s].matrix).to_quaternion() for s in ('l','r')}
 r.animation_data_clear();forward=(root.matrix_world.to_3x3()@Vector((0,-1,0))).normalized()
 for frame in range(1,98,2):
  scene.frame_set(frame)
  for b in r.pose.bones:b.matrix_basis=poses[frame][b.name]
  bpy.context.view_layer.update()
  for side in ('l','r'):
   solve(r,side,targets[side],targets[side]+forward*.8+Vector((0,0,.4)));b=r.pose.bones['foot_'+side];rq=r.matrix_world.to_quaternion();current=(r.matrix_world@b.matrix).to_quaternion();q=rq.inverted()@(rotations[frame][side]@current.inverted())@rq;h=b.head.copy();b.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
  for b in r.pose.bones:
   b.keyframe_insert(data_path='location',frame=frame,group=b.name);b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name);b.keyframe_insert(data_path='scale',frame=frame,group=b.name)
 act=r.animation_data.action;act.name=e['animation'];track=r.animation_data.nla_tracks.new();track.name=e['animation'];track.strips.new(e['animation'],1,act);r.animation_data.action=None
 for o,was_hidden in hidden:o.hide_set(was_hidden)
 scene.frame_set(1);bpy.context.view_layer.update();bpy.ops.object.select_all(action='DESELECT')
 for o in [root,*root.children_recursive]:
  if o.type in ('ARMATURE','EMPTY') or (o.type=='MESH' and any(x.type=='ARMATURE' for x in o.modifiers)):o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=str(out/'characters'/(aid+'.glb')),export_format='GLB',use_selection=True,export_skins=True,export_animations=True,export_animation_mode='NLA_TRACKS',export_extras=True)
 report.append(row);print('FLOOR_FIT',json.dumps(row),flush=True)
(out/'floor-fit.json').write_text(json.dumps(report,indent=2));scene.frame_set(25);bpy.ops.wm.save_as_mainfile(filepath=str((out/'office.blend').resolve()))

people={o for e in manifest['agents'] for o in [bpy.data.objects[e['node']],*bpy.data.objects[e['node']].children_recursive]}
bpy.ops.object.select_all(action='DESELECT')
for o in scene.objects:
 if o not in people and o.type in ('MESH','EMPTY') and not o.name.startswith('Render backdrop'):o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/'office.glb'),export_format='GLB',use_selection=True,export_animations=False,export_extras=True)

"""Playback QA: simultaneous evaluated meshes, every integer frame.
Reports all failures; never substitutes a smaller or static motion.
"""
import bpy,sys,json,argparse,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
p=argparse.ArgumentParser();p.add_argument('directory');p.add_argument('--step',type=int,default=1);p.add_argument('--phase-offset',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);d=Path(a.directory);bpy.ops.wm.open_mainfile(filepath=str((d/'office.blend').resolve()));scene=bpy.context.scene
m=json.loads((d/'agents.json').read_text(encoding="utf-8"));roots={e['id']:bpy.data.objects[e['node']] for e in m['agents']};people={o for r in roots.values() for o in [r,*r.children_recursive]}
rigs={k:next(o for o in r.children_recursive if o.type=='ARMATURE') for k,r in roots.items()};skins={k:[o for o in r.children_recursive if o.type=='MESH' and any(x.type=='ARMATURE' for x in o.modifiers)] for k,r in roots.items()}
if a.phase_offset:
 for i,entry in enumerate(m['agents']):
  for obj in (roots[entry['id']],rigs[entry['id']]):
   if obj.animation_data:
    for track in obj.animation_data.nla_tracks:
     for strip in track.strips:strip.frame_start-=i*.31*scene.render.fps;strip.repeat=2
def geom(o):
 dg=bpy.context.evaluated_depsgraph_get();eo=o.evaluated_get(dg);me=eo.to_mesh()
 try:
  v=[eo.matrix_world@p.co for p in me.vertices];bb=tuple(min(p[i] for p in v) for i in range(3)),tuple(max(p[i] for p in v) for i in range(3));t=BVHTree.FromPolygons(v,[tuple(f.vertices) for f in me.polygons]);return bb,t
 finally:eo.to_mesh_clear()
def overlap(a,b):return all(a[0][i]<=b[1][i] and b[0][i]<=a[1][i] for i in range(3))
# Only surfaces below the authored floor plane are non-obstacles. No chair or
# table is excluded, including cushions; physical contact is reported.
obstacles=[]
for o in scene.objects:
 if o in people or o.type!='MESH' or o.name.startswith('Render backdrop'):continue
 bb,t=geom(o)
 if bb[1][2]>.07 and bb[0][2]<2.1:obstacles.append((o.name,bb,t))
floor_fit={row['id']:row for row in json.loads((d/'floor-fit.json').read_text(encoding="utf-8"))} if (d/'floor-fit.json').exists() else {}
stats={e['id']:{'environment_hits':{},'agent_hits':{},'max_foot_error_m':0,'max_wrist_error_m':0,'min_mesh_z_m':10,'max_bone_scale_error':0,'max_motion_m':0,'max_joint_step_m':0,'loop_seam_m':0,'min_sole_clearance_m':10,'max_sole_clearance_m':-10} for e in m['agents']};starts={};foot_starts={};previous={};failures=[];frames=list(range(1,98,a.step))
if frames[-1]!=97:frames.append(97)
for frame in frames:
 scene.frame_set(frame);bpy.context.view_layer.update();dynamic={}
 for entry in m['agents']:
  aid=entry['id'];s=stats[aid];r=rigs[aid];dynamic[aid]=[(o.name,*geom(o)) for o in skins[aid]]
  if aid in floor_fit:
   shoe=next(o for o in skins[aid] if 'shoes' in o.name);dg=bpy.context.evaluated_depsgraph_get();eo=shoe.evaluated_get(dg);me=eo.to_mesh();verts=[eo.matrix_world@v.co for v in me.vertices];eo.to_mesh_clear();feet={side:r.matrix_world@r.pose.bones['foot_'+side].head for side in ('l','r')}
   for side in ('l','r'):
    other='r' if side=='l' else 'l';near=[v for v in verts if (v-feet[side]).xy.length<=(v-feet[other]).xy.length];gap=min(v.z for v in near)-floor_fit[aid]['feet'][side]['floor_z_m'];s['min_sole_clearance_m']=min(s['min_sole_clearance_m'],gap);s['max_sole_clearance_m']=max(s['max_sole_clearance_m'],gap)
  points=[r.matrix_world@b.head for b in r.pose.bones]
  if aid not in starts:starts[aid]=points
  if aid in previous:s['max_joint_step_m']=max(s['max_joint_step_m'],max((v-w).length for v,w in zip(points,previous[aid])))
  previous[aid]=points
  if frame==97:s['loop_seam_m']=max((v-w).length for v,w in zip(points,starts[aid]))
  s['max_motion_m']=max(s['max_motion_m'],max((v-w).length for v,w in zip(points,starts[aid])))
  s['min_mesh_z_m']=min(s['min_mesh_z_m'],min(x[1][0][2] for x in dynamic[aid]))
  s['max_bone_scale_error']=max(s['max_bone_scale_error'],max(abs(v-1) for b in r.pose.bones for v in b.scale))
  if entry['pose']!='seated':
   for side in ('l','r'):
    foot=r.matrix_world@r.pose.bones['foot_'+side].head;key=aid+'/'+side
    if key not in foot_starts:foot_starts[key]=foot.copy()
    s['max_foot_error_m']=max(s['max_foot_error_m'],(foot-foot_starts[key]).length)
  if entry['pose']=='seated':
   for side,label in [('l','Left'),('r','Right')]:
    foot=r.matrix_world@r.pose.bones['foot_'+side].head;target=bpy.data.objects[entry['interaction'][label+'FootAnchor']].matrix_world.translation;s['max_foot_error_m']=max(s['max_foot_error_m'],(foot-target).length)
    hand=r.matrix_world@r.pose.bones['hand_'+side].head;target=bpy.data.objects[entry['interaction'][label+'HandAnchor']].matrix_world.translation;s['max_wrist_error_m']=max(s['max_wrist_error_m'],(hand-target).length)
  for name,bb,t in dynamic[aid]:
   for other,ob,ot in obstacles:
    if overlap(bb,ob) and t.overlap(ot):
     key=name+' / '+other;s['environment_hits'].setdefault(key,[]).append(frame)
 for i,aid in enumerate(dynamic):
  for bid in list(dynamic)[i+1:]:
   for an,ab,at in dynamic[aid]:
    for bn,bb,bt in dynamic[bid]:
     if overlap(ab,bb) and at.overlap(bt):
      stats[aid]['agent_hits'].setdefault(bid,[]).append(frame);stats[bid]['agent_hits'].setdefault(aid,[]).append(frame)
 print('FRAME',frame,flush=True)
for aid,s in stats.items():
 if s['environment_hits'] or s['agent_hits'] or s['max_foot_error_m']>.018 or s['max_wrist_error_m']>.012 or s['max_bone_scale_error']>.005 or s['min_mesh_z_m']<.018 or s['max_motion_m']<.005 or s['loop_seam_m']>.012 or (aid in floor_fit and (s['min_sole_clearance_m']<-.002 or s['max_sole_clearance_m']>.006)) or (a.step==1 and s['max_joint_step_m']>.04):failures.append(aid)
report={'status':'fail' if failures else 'pass','frames_checked':len(frames),'frame_step':a.step,'simultaneous_agents':12,'phase_offsets':a.phase_offset,'failed_agents':failures,'agents':stats,'visual_approval':False,'limitations':['No self collision check','Surface intersections do not detect full containment','No real-device FPS benchmark']};(d/('interaction-qa-phase.json' if a.phase_offset else 'interaction-qa.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if failures:sys.exit(1)

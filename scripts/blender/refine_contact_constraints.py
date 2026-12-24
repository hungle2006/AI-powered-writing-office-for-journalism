"""Solve fingertip contacts and add pose-only skirt drape corrections.
Base mesh coordinates and all skin weights remain unchanged.
"""
import bpy,sys,math,json
from pathlib import Path
from mathutils import Vector,Matrix
out=Path(sys.argv[sys.argv.index('--')+1:][0]);bpy.ops.wm.open_mainfile(filepath=str((out/'office.blend').resolve()));scene=bpy.context.scene;m=json.loads((out/'agents.json').read_text(encoding="utf-8"));fit=json.loads((out/'fit-report.json').read_text(encoding="utf-8"));rows={r['id']:r for r in fit['agents']};report=[]
def aim(r,name,target):
 b=r.pose.bones[name];h=b.head.copy();q=(b.tail-h).normalized().rotation_difference((target-h).normalized());b.matrix=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)@b.matrix;bpy.context.view_layer.update()
def solve(r,upper,lower,target,pole):
 inv=r.matrix_world.inverted();target=inv@target;pole=inv@pole;b=r.pose.bones[upper];c=r.pose.bones[lower];h=b.head.copy();l1=(b.tail-h).length;l2=(c.tail-c.head).length;v=target-h;d=v.length
 if not abs(l1-l2)+1e-6<d<l1+l2-1e-6:raise RuntimeError('Unreachable '+upper+' '+str((d,l1+l2)))
 u=v.normalized();q=pole-h-u*(pole-h).dot(u);x=(l1*l1-l2*l2+d*d)/(2*d);joint=h+u*x+q.normalized()*math.sqrt(max(0,l1*l1-x*x));aim(r,upper,joint);aim(r,lower,target)
for e in m['agents']:
 if e['pose']!='seated':continue
 aid=e['id'];root=bpy.data.objects[e['node']];r=next(o for o in root.children_recursive if o.type=='ARMATURE');st=bpy.data.objects[e['station']];invst=st.matrix_world.inverted();desk=rows[aid]['desk_height_m'];seat=bpy.data.objects[aid+' seat'];seat.location.z=rows[aid]['seat_height_m']-.05-.004;bpy.data.objects[e['interaction']['SeatAnchor']].location.z=seat.location.z+.05
 # Hide mesh evaluation while solving bone matrices; restore before skin QA/export.
 hidden=[(o,o.hide_get()) for o in scene.objects if o.type=='MESH']
 for o,_ in hidden:o.hide_set(True)
 bpy.context.view_layer.update()
 poses={}
 for frame in range(1,98,2):
  scene.frame_set(frame);bpy.context.view_layer.update();poses[frame]={b.name:b.matrix_basis.copy() for b in r.pose.bones}
 r.animation_data_clear()
 for frame in range(1,98,2):
  scene.frame_set(frame)
  for b in r.pose.bones:b.matrix_basis=poses[frame][b.name]
  bpy.context.view_layer.update()
  for side in ('l','r'):
   for i,finger in enumerate(('index','middle','ring','pinky')):
    names=[finger+'_'+j+'_'+side for j in ('01','02','03')];bones=[r.pose.bones[n] for n in names];base=invst@r.matrix_world@bones[0].head;length=sum((r.matrix_world.to_3x3()@(b.tail-b.head)).length for b in bones);last=(r.matrix_world.to_3x3()@(bones[-1].tail-bones[-1].head)).length
    tip=Vector((base.x,base.y+length*.70,desk+.043+.003*(1-math.cos(math.tau*4*(frame-1)/96+i))))
    end=st.matrix_world@tip;direction=(st.matrix_world.to_3x3()@Vector((0,.82,-.57))).normalized();joint=end-direction*last
    solve(r,names[0],names[1],joint,st.matrix_world@(base+Vector((0,0,.2))))
    aim(r,names[-1],r.matrix_world.inverted()@end)
   names=['thumb_'+j+'_'+side for j in ('01','02','03')];bones=[r.pose.bones[n] for n in names];base=invst@r.matrix_world@bones[0].head;length=sum((r.matrix_world.to_3x3()@(b.tail-b.head)).length for b in bones);last=(r.matrix_world.to_3x3()@(bones[-1].tail-bones[-1].head)).length;sign=1 if side=='l' else -1
   tip=base+Vector((sign*length*.35,length*.65,0));tip.z=desk+.050;end=st.matrix_world@tip;direction=(st.matrix_world.to_3x3()@Vector((sign*.15,.82,-.55))).normalized();joint=end-direction*last
   solve(r,names[0],names[1],joint,st.matrix_world@(base+Vector((sign*.1,0,.2))))
   aim(r,names[-1],r.matrix_world.inverted()@end)
  for b in r.pose.bones:
   b.keyframe_insert(data_path='location',frame=frame,group=b.name);b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name);b.keyframe_insert(data_path='scale',frame=frame,group=b.name)
 act=r.animation_data.action;act.name=e['animation'];track=r.animation_data.nla_tracks.new();track.name=e['animation'];track.strips.new(e['animation'],1,act);r.animation_data.action=None
 for o,was_hidden in hidden:o.hide_set(was_hidden)
 scene.frame_set(25);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();corrected=0
 for o in root.children_recursive:
  if o.type!='MESH' or 'suit' not in o.name:continue
  mod=next((x for x in o.modifiers if x.type=='ARMATURE'),None)
  if not mod:continue
  if mod.use_deform_preserve_volume:raise RuntimeError('Drape correction expects linear skinning')
  # A corrective morph operates only in seated poses. It preserves the Basis
  # and vertex weights, and will be faded out by future stand-up actions.
  if not o.data.shape_keys:o.shape_key_add(name='Basis')
  old=o.data.shape_keys.key_blocks.get('SeatedClothDrape')
  if old:o.shape_key_remove(old)
  key=o.shape_key_add(name='SeatedClothDrape');bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();eo=o.evaluated_get(dg);me=eo.to_mesh();points=[v.co.copy() for v in me.vertices];eo.to_mesh_clear();o_to_r=r.matrix_world.inverted()@o.matrix_world;r_to_o=o.matrix_world.inverted()@r.matrix_world
  for v,co in zip(o.data.vertices,points):
   world=o.matrix_world@co;p=invst@world;top=seat.location.z+.05
   if not(abs(p.x)<.30 and -.34<p.y<.21 and .24<p.z<top+.012):continue
   target=p.copy();target.z=top+.014;world_target=st.matrix_world@target
   blend=Matrix(((0,0,0,0),)*4);total=0
   for g in v.groups:
    name=o.vertex_groups[g.group].name;b=r.pose.bones.get(name)
    if b and b.bone.use_deform:
     blend+=r_to_o@b.matrix@b.bone.matrix_local.inverted()@o_to_r*g.weight;total+=g.weight
   if total<=0:continue
   blend*=1/total
   key.data[v.index].co=blend.inverted()@(o.matrix_world.inverted()@world_target);corrected+=1
  key.value=1
 bpy.context.view_layer.update();bpy.ops.object.select_all(action='DESELECT')
 for o in [root,*root.children_recursive]:
  if o.type in ('ARMATURE','EMPTY') or (o.type=='MESH' and any(x.type=='ARMATURE' for x in o.modifiers)):o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=str(out/'characters'/(aid+'.glb')),export_format='GLB',use_selection=True,export_skins=True,export_animations=True,export_animation_mode='NLA_TRACKS',export_extras=True)
 row={'id':aid,'seated_drape_vertices':corrected,'basis_mesh_unchanged':True,'weights_unchanged':True};report.append(row);print('REFINED',json.dumps(row),flush=True)
# Put raised floor plaques flush with the finished floor rather than exempting
# their collisions, and move the obstructing meeting chair as a whole.
for o in scene.objects:
 if o.type=='MESH' and (o.name.startswith('Zone marker') or o.name.startswith('Zone label')):
  top=max((o.matrix_world@Vector(v)).z for v in o.bound_box)
  if top>.04:o.location.z-=top-.04
chair=bpy.data.objects.get('Back cushion.007')
if chair:
 # Imported meeting-chair parts retain their authored parent.
 parent=chair.parent
 if parent:
  if 'interaction_original_y' not in parent:parent['interaction_original_y']=parent.location.y
  parent.location.y=parent['interaction_original_y']+.45
scene.frame_set(25);bpy.context.view_layer.update();(out/'contact-refinement.json').write_text(json.dumps(report,indent=2));bpy.ops.wm.save_as_mainfile(filepath=str((out/'office.blend').resolve()));people={o for e in m['agents'] for o in [bpy.data.objects[e['node']],*bpy.data.objects[e['node']].children_recursive]};bpy.ops.object.select_all(action='DESELECT')
for o in scene.objects:
 if o not in people and o.type in ('MESH','EMPTY') and not o.name.startswith('Render backdrop'):o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/'office.glb'),export_format='GLB',use_selection=True,export_animations=False,export_extras=True)

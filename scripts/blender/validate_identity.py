"""Compare the original Basis meshes, weights, materials and rest skeleton.
Pose-specific corrective morphs are listed separately, never change Basis.
"""
import bpy,json,hashlib,sys
from pathlib import Path
source,out=map(Path,sys.argv[sys.argv.index('--')+1:])
def snapshot(path):
 bpy.ops.wm.open_mainfile(filepath=str(path.resolve()));result={}
 for root in bpy.context.scene.objects:
  if not root.name.startswith('Agent_'):continue
  rigs=[o for o in root.children_recursive if o.type=='ARMATURE']
  if not rigs:continue
  rig=rigs[0];h=hashlib.sha256();meshes=[o for o in root.children_recursive if o.type=='MESH' and any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)]
  for o in sorted(meshes,key=lambda o:o.name):
   for v in o.data.vertices:h.update(str(tuple(v.co)).encode());h.update(str([(g.group,g.weight) for g in v.groups]).encode())
   h.update(str([tuple(p.vertices) for p in o.data.polygons]).encode());h.update(str([slot.material.name if slot.material else None for slot in o.material_slots]).encode())
  bh=hashlib.sha256()
  for b in rig.data.bones:bh.update(str((b.name,tuple(b.head_local),tuple(b.tail_local),tuple(tuple(row) for row in b.matrix_local))).encode())
  result[root.name]={'basis_and_weights_materials_sha256':h.hexdigest(),'rest_skeleton_sha256':bh.hexdigest(),'bones':len(rig.data.bones),'skinned_meshes':len(meshes),'pose_correctives':[o.name for o in meshes if o.data.shape_keys and 'SeatedClothDrape' in o.data.shape_keys.key_blocks]}
 return result
original=snapshot(source/'office.blend');candidate=snapshot(out/'office.blend');failures=[]
for name,row in original.items():
 other=candidate.get(name)
 if not other or row['basis_and_weights_materials_sha256']!=other['basis_and_weights_materials_sha256'] or row['rest_skeleton_sha256']!=other['rest_skeleton_sha256'] or other['bones']!=53 or other['skinned_meshes']!=9:failures.append(name)
report={'status':'fail' if failures else 'pass','original_agents':len(original),'candidate_agents':len(candidate),'failures':failures,'agents':candidate};(out/'identity-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
if failures or len(candidate)!=12:sys.exit(1)

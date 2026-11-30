"""Exercise the actual Blender RNA mutation API before starting the staff matrix."""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from normalize_weights import normalize_deform_weights
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
def fixture(name):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([(0,0,0),(.01,0,0),(.02,0,0),(.03,0,0)],[],[(0,1,2),(1,2,3)])
    obj=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(obj)
    for i in range(6):obj.vertex_groups.new(name="bone"+str(i))
    obj.vertex_groups.new(name="non_deform")
    for i,w in enumerate([.45,.30,.17,.12,.08,.04]):obj.vertex_groups[i].add([0],w,"REPLACE")
    for i,w in enumerate([.3,.3,.3]):obj.vertex_groups[i].add([1],w,"REPLACE")
    obj.vertex_groups[2].add([2],1,"REPLACE")
    obj.vertex_groups[6].add([0,1,2,3],.2,"REPLACE")
    return obj
bones={"bone"+str(i) for i in range(6)}
o=fixture("test-hair")
r=normalize_deform_weights(o,bones,True)
assert r["zero_vertices_repaired"]==1
assert r["normalized_vertices"]==3
assert r["max_sum_error"]<1e-4
assert {g.group for g in o.data.vertices[0].groups if g.group<6}=={0,1,2,3}
assert abs(o.vertex_groups[6].weight(0)-.2)<1e-6
assert abs(o.vertex_groups[2].weight(3)-1)<1e-6
assert normalize_deform_weights(o,bones,True)["normalized_vertices"]==0
try:normalize_deform_weights(fixture("test-body"),bones,False)
except RuntimeError as e:assert "Unweighted non-hair" in str(e)
else:raise AssertionError("Missing body weights accepted")
far=fixture("far-hair");far.data.vertices[3].co.x=1
try:normalize_deform_weights(far,bones,True)
except RuntimeError as e:assert "too far" in str(e)
else:raise AssertionError("Distant donor accepted")
print("PASS: actual Blender RNA mutation, 4 influences, donor distance, non-deform preservation, idempotence and rejection gates")

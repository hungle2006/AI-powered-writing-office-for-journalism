"""G1: construct one standing sample, verify actual geometry before any render."""
import argparse, sys, json, math
from pathlib import Path
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from character_geometry import proportions, head_surface, hair_surface, head_front_y
from preflight import check_closed_mesh
p=argparse.ArgumentParser()
p.add_argument("--output-dir",required=True)
args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(args.output_dir).resolve(); out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,rgb,rough=.5,metal=0,emit=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; m.diffuse_color=(*rgb,1)
    b=m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*rgb,1)
    b.inputs["Roughness"].default_value=rough
    b.inputs["Metallic"].default_value=metal
    b.inputs["Emission Color"].default_value=(*rgb,1)
    b.inputs["Emission Strength"].default_value=emit
    return m


def finish(o,name,m):
    o.name=name; o.data.materials.append(m); return o

def box(name,loc,size,m,bevel=.035):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=finish(bpy.context.object,name,m); o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        b=o.modifiers.new("Rounded edges","BEVEL"); b.width=bevel; b.segments=3
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o

def ell(name,loc,scale,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12,location=loc)
    o=finish(bpy.context.object,name,m); o.scale=scale
    for f in o.data.polygons: f.use_smooth=True
    return o

def rod(name,a,b,r,m):
    a,b=Vector(a),Vector(b); d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(a+b)/2)
    o=finish(bpy.context.object,name,m)
    o.rotation_euler=d.to_track_quat("Z","Y").to_euler()
    for f in o.data.polygons: f.use_smooth=True
    return o


def mesh_obj(name,verts,faces,m):
    mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],faces); mesh.update()
    o=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(o)
    mesh.materials.append(m)
    for f in mesh.polygons: f.use_smooth=True
    return o

def loft(name,sections,m,segments=32):
    # sections: center and elliptical cross section in XY
    verts=[]; faces=[]
    for x,y,z,rx,ry in sections:
        for k in range(segments):
            a=k*math.tau/segments
            verts.append((x+rx*math.cos(a),y+ry*math.sin(a),z))
    for j in range(len(sections)-1):
        for k in range(segments):
            a=j*segments+k; b=j*segments+(k+1)%segments
            faces.append((a,b,b+segments,a+segments))
    faces.extend([tuple(reversed(range(segments))),tuple(range((len(sections)-1)*segments,len(sections)*segments))])
    return mesh_obj(name,verts,faces,m)

def tube(name,points,radii,m,segments=20):
    # Smooth ring interpolation around a continuous curved limb, no overlapping joint balls.
    pts=[Vector(p) for p in points]; verts=[]; faces=[]
    for i,p in enumerate(pts):
        direction=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        ref=Vector((1,0,0)) if abs(direction.x)<.85 else Vector((0,1,0))
        u=direction.cross(ref).normalized(); vv=direction.cross(u).normalized()
        for k in range(segments):
            a=k*math.tau/segments
            verts.append(tuple(p+radii[i]*(u*math.cos(a)+vv*math.sin(a))))
    for j in range(len(pts)-1):
        for k in range(segments):
            a=j*segments+k; b=j*segments+(k+1)%segments
            faces.append((a,b,b+segments,a+segments))
    faces.extend([tuple(reversed(range(segments))),tuple(range((len(pts)-1)*segments,len(pts)*segments))])
    o=mesh_obj(name,verts,faces,m)
    return o

def blend_parts(name,parts,m,voxel=.012):
    # Union overlapping garment sections into one seamless watertight mesh.
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts: obj.select_set(True)
    bpy.context.view_layer.objects.active=parts[0]
    bpy.ops.object.join()
    o=bpy.context.object; o.name=name
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.remesh_voxel_size=voxel
    bpy.ops.object.voxel_remesh()
    o.data.materials.clear(); o.data.materials.append(m)
    smooth=o.modifiers.new("Surface relaxation","SMOOTH"); smooth.factor=.55; smooth.iterations=4
    bpy.ops.object.modifier_apply(modifier=smooth.name)
    for f in o.data.polygons: f.use_smooth=True
    return o

def stroke(name,points,r,m):
    c=bpy.data.curves.new(name,"CURVE"); c.dimensions="3D"; c.resolution_u=12
    c.bevel_depth=r; c.bevel_resolution=2
    spline=c.splines.new("BEZIER"); spline.bezier_points.add(len(points)-1)
    for bp,p in zip(spline.bezier_points,points):
        bp.co=p; bp.handle_left_type="AUTO"; bp.handle_right_type="AUTO"
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); c.materials.append(m)
    return o


# The old primitive helpers are reused; the sample does not import the office build.
skin=mat("Warm skin",(.58,.32,.19),.67)
hair=mat("Chestnut",(.055,.026,.014),.55)
coat=mat("Forest wool",(.055,.14,.12),.82)
pants=mat("Charcoal",(.045,.06,.075),.78)
linen=mat("Ivory collar",(.78,.73,.62),.83)
dark=mat("Black leather",(.025,.028,.035),.55)
iris=mat("Brown eyes",(.055,.027,.012),.4)
white=mat("Eye white",(.77,.74,.67),.5)
rose=mat("Lips",(.31,.12,.095),.68)
brass=mat("Brass",(.48,.29,.12),.4,.6)
p=proportions(False,1); z=p.head_center; hip=p.hip; sh=p.collar_top-.065
head=mesh_obj("Hero head",*head_surface(z,1),skin)
cap=mesh_obj("Hero hair",*hair_surface(z,1),hair)
neck=loft("Hero neck",[(0,.008,p.neck_bottom,.058,.052),(0,.008,(p.neck_bottom+p.neck_top)/2,.054,.049),(0,.008,p.neck_top,.061,.055)],skin,24)
# Face details placed relative to the actual analytic head surface.
for side in (-1,1):
    x=side*.055; yy=head_front_y(x,.026,1)
    ell("Eye",(x,yy-.003,z+.026),(.023,.010,.013),white)
    ell("Iris",(x,yy+.007,z+.026),(.010,.004,.010),iris)
    ell("Catchlight",(x-.003,yy+.011,z+.029),(.003,.002,.003),white)
    stroke("Upper lid",[(xx,head_front_y(xx,dz,1)+.004,z+dz) for xx,dz in [(x-.019,.027),(x,.039),(x+.019,.027)]],.0025,hair)
    stroke("Brow",[(xx,head_front_y(xx,dz,1)+.002,z+dz) for xx,dz in [(x-.024,.055),(x,.062),(x+.024,.054)]],.0038,hair)
    ell("Ear",(side*.146,.001,z-.025),(.029,.027,.046),skin)
stroke("Lips",[(x,head_front_y(x,dz,1)+.001,z+dz) for x,dz in [(-.025,-.074),(0,-.079),(.025,-.074)]],.003,rose)
# Tailored garment and continuous sleeves.
jacket=[loft("Torso",[(0,0,p.jacket_hem,.165,.118),(0,0,hip+.02,.175,.132),(0,0,hip+.16,.152,.111),(0,0,sh-.03,.202,.119),(0,0,sh+.018,.158,.088),(0,.008,p.collar_top,.075,.065)],coat)]
trousers=[ell("Pelvis",(0,0,hip-.06),(.161,.112,.085),pants)]
for side in (-1,1):
    a=Vector((side*.165,0,sh-.025)); e=Vector((side*.225,.035,1.02)); hand=Vector((side*.195,.075,.806))
    cuff=e.lerp(hand,.84)
    jacket.append(tube("Sleeve",[a,a.lerp(e,.5),e,e.lerp(cuff,.6),cuff],[.067,.061,.052,.044,.034],coat))
    jacket.append(ell("Shoulder",a,(.065,.065,.064),coat))
    tube("Wrist",[cuff,hand],[.028,.024],skin)
    # relaxed palm, thumb and four rounded fingers: simplified stylization.
    ell("Palm",(hand.x,hand.y,hand.z-.018),(.033,.021,.044),skin)
    for i in range(4):
        xx=hand.x+(i-1.5)*.013
        ell("Finger",(xx,hand.y+.002,hand.z-.059+abs(i-1.5)*.004),(.0075,.010,.025),skin)
    ell("Thumb",(hand.x-side*.029,hand.y+.014,hand.z-.021),(.012,.013,.024),skin)
    start=Vector((side*.086,0,hip-.02)); knee=Vector((side*.106,.014,.49)); ankle=Vector((side*.109,.024,.135))
    trousers.append(tube("Trouser leg",[start,start.lerp(knee,.45),knee,knee.lerp(ankle,.55),ankle],[.082,.075,.065,.052,.042],pants))
    ell("Loafer",(ankle.x,ankle.y+.055,.078),(.073,.128,.055),dark)
    box("Sole",(ankle.x,ankle.y+.05,.027),(.143,.23,.026),dark,.012)
    stroke("Lapel",[(side*.048,.057,p.collar_top-.02),(side*.105,.108,sh-.057),(side*.045,.12,sh-.17)],.007,linen)
jacket=blend_parts("Hero jacket",jacket,coat,.012)
trousers=blend_parts("Hero trousers",trousers,pants,.012)
for obj in (jacket,trousers):
    bpy.context.view_layer.objects.active=obj
    dec=obj.modifiers.new("Preview reduction","DECIMATE"); dec.ratio=.55
    bpy.ops.object.modifier_apply(modifier=dec.name)
for j in range(3): ell("Jacket button",(0,.125,hip+.12+j*.06),(.008,.005,.008),brass)
box("Pocket badge",(.107,.113,sh-.105),(.05,.01,.027),brass,.005)
# Validate evaluated meshes, not merely their source parameters.
bpy.context.view_layer.update()
def evaluated(obj):
    deps=bpy.context.evaluated_depsgraph_get()
    eo=obj.evaluated_get(deps); me=eo.to_mesh()
    try:
        vertices=[tuple(eo.matrix_world@v.co) for v in me.vertices]
        faces=[tuple(f.vertices) for f in me.polygons]
        return vertices,faces
    finally: eo.to_mesh_clear()
report={}
for obj in (head,cap,neck,jacket,trousers):
    verts,faces=evaluated(obj)
    report[obj.name]={"triangles":check_closed_mesh(verts,faces),"closed":True}
# Check sample points genuinely inside both intersecting solids.
# Nearest-surface normals are used only for local intentional contacts.
def inside(obj,point):
    v,f=evaluated(obj); tree=BVHTree.FromPolygons(v,f,all_triangles=False)
    loc,norm,index,distance=tree.find_nearest(Vector(point))
    return loc is not None and (Vector(point)-loc).dot(norm)<-1e-5
contacts=[("neck_head",neck,head,(0,.008,p.neck_top-.012)),
          ("neck_collar",neck,jacket,(0,.008,p.neck_bottom+.012)),
          ("waist",jacket,trousers,(0,0,p.jacket_hem+.018))]
for name,a,b,point in contacts:
    if not (inside(a,point) and inside(b,point)): raise ValueError("Missing actual contact: "+name)
# Count evaluated triangles across all character objects before adding render stage.
tris=0
for obj in bpy.context.scene.objects:
    if obj.type in ("MESH","CURVE"):
        v,f=evaluated(obj); tris+=sum(len(poly)-2 for poly in f)
if tris>45000: raise ValueError("Hero preview exceeds 45000 triangles: "+str(tris))
(out/"geometry-report.json").write_text(json.dumps({"status":"pass","scope":"one standing static hero; local contacts only","meshes":report,"contacts":[x[0] for x in contacts],"triangles":tris,"rigged":False},indent=2))
# Save validated geometry before adding lights or rendering.
bpy.ops.wm.save_as_mainfile(filepath=str(out/"hero.blend"))
print("G1 PASS",tris)

"""Independent reference-driven component studies; metres, +Y face, Z up."""
import bpy,math,sys,json,argparse
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"blender"))
from preflight import check_closed_mesh
from character_geometry import head_surface,hair_surface,head_front_y
p=argparse.ArgumentParser();p.add_argument("--component",choices=["head","hand"],required=True);p.add_argument("--out",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def mat(name,c,r=.6):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
    bs=m.node_tree.nodes["Principled BSDF"];bs.inputs["Base Color"].default_value=(*c,1);bs.inputs["Roughness"].default_value=r
    return m
skin=mat("Warm skin",(.48,.255,.135),.54);skin.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value=.045
hair=mat("Chestnut",(.065,.030,.014),.57);hairlight=mat("Chestnut locks",(.083,.043,.021),.63)
beard=mat("Trimmed beard",(.060,.031,.017),.86);lip=mat("Natural lips",(.34,.127,.086),.59)
white=mat("Warm sclera",(.8,.76,.65),.34);iris=mat("Brown iris",(.14,.061,.018),.32);black=mat("Pupil",(.006,.004,.003),.24)
nail=mat("Nail",(.53,.30,.20),.42);inner=mat("Ear interior",(.35,.145,.085),.63)
def finish(o,m):
    o.data.materials.append(m)
    for f in o.data.polygons:f.use_smooth=True
    return o
def mesh(name,vs,fs,m):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update();o=bpy.data.objects.new(name,me);scene.collection.objects.link(o)
    return finish(o,m)
def ell(name,loc,scale,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20,location=loc);o=bpy.context.object;o.name=name;o.scale=scale
    return finish(o,m)
def curve(name,points,r,m):
    d=bpy.data.curves.new(name,"CURVE");d.dimensions="3D";d.resolution_u=16;d.bevel_depth=r;d.bevel_resolution=3;d.use_fill_caps=True
    s=d.splines.new("BEZIER");s.bezier_points.add(len(points)-1)
    for b,item in zip(s.bezier_points,points):
        b.co=item[:3];b.radius=item[3] if len(item)==4 else 1;b.handle_left_type=b.handle_right_type="AUTO"
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);d.materials.append(m);return o
def fuse(parts,name,voxel):
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:o.select_set(True)
    bpy.context.view_layer.objects.active=parts[0];bpy.ops.object.join();o=bpy.context.object;o.name=name
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.remesh_voxel_size=voxel;bpy.ops.object.voxel_remesh()
    sm=o.modifiers.new("Relax union surface","SMOOTH");sm.factor=.5;sm.iterations=4;bpy.ops.object.modifier_apply(modifier=sm.name)
    for f in o.data.polygons:f.use_smooth=True
    return o
def check(o):
    me=o.data;return check_closed_mesh([tuple(v.co) for v in me.vertices],[tuple(f.vertices) for f in me.polygons])
report={"component":a.component,"visual_approval":False,"integrated_into_atlas":False}
if a.component=="head":
    # New higher density continuous skull, sculpted jaw, nose, brow and recessed sockets.
    vs,fs=head_surface(0,0,segments=96,rings=64)
    # Increase jaw definition without distorting upper facial anchors.
    vs=[(x*(1+.13*math.exp(-((z+.087)/.035)**2)),y,z) for x,y,z in vs]
    head=mesh("Continuous head",vs,fs,skin)
    # Closed cap and broad swept volume. Locks are sculpted into the outer cap itself.
    hv,hf=hair_surface(0,0,segments=96,rings=30)
    stride=30*96+1
    for i,(x,y,z) in enumerate(hv[:stride]):
        if i==stride-1:continue
        ang=math.atan2(y-.001,x);t=(z+.04)/.23
        d=.0035*math.sin(15*ang+7*t+2*math.sin(ang))*min(1,max(0,t*2))
        hv[i]=(x*(1+d/.125),.001+(y-.001)*(1+d/.125),z+d*.45)
    scalp=mesh("Swept continuous hair shell",hv,hf,hair)
    ell("Neck",(0,-.006,-.169),(.055,.050,.068),skin)
    for sign in (-1,1):
        x=sign*.043;z=.027;y=head_front_y(x,z)
        ell("Recessed eyeball",(x,y-.014,z),(.024,.021,.018),white)
        ell("Iris",(x,y+.0055,z),(.0095,.0032,.0105),iris)
        ell("Pupil",(x,y+.008,z),(.0046,.0019,.0052),black)
        for upper in (True,False):
            pts=[]
            for j in range(13):
                t=-1+2*j/12;xx=x+.023*t;zz=z+(.012 if upper else -.009)*math.sqrt(max(0,1-t*t));yy=head_front_y(xx,zz)
                pts.append((xx,max(yy+.001,y+.0025+.006*(1-t*t)),zz,.48+.52*(1-t*t)))
            curve("Upper lid" if upper else "Lower lid",pts,.0028,skin)
        curve("Brow",[(sign*.024,head_front_y(sign*.024,.054)+.002,.054,.5),(x,head_front_y(x,.062)+.002,.062,1),(sign*.065,head_front_y(sign*.065,.053)+.002,.053,.4)],.004,hair)
        ell("Ear outer",(sign*.106,-.005,-.007),(.020,.026,.040),skin)
        ell("Ear concha",(sign*.119,.007,-.006),(.006,.016,.025),inner)
        curve("Helix",[(sign*.122,-.006,-.032,.65),(sign*.125,-.022,.007,1),(sign*.122,-.003,.029,1),(sign*.123,.014,.011,.6)],.0038,skin)
    # Beard coloration follows existing facial mesh; no detached beard panel.
    head.data.materials.append(beard)
    for f in head.data.polygons:
        x,y,z=f.center
        boundary=-.037-.022*math.exp(-(x/.031)**2)
        if y>.014 and z<boundary and z>-.145:f.material_index=1
    pts=[]
    for j in range(17):
        t=-1+2*j/16;x=.030*t;z=-.057+.003*t*t;pts.append((x,head_front_y(x,z)+.002,z,.35+.65*(1-t*t)))
    curve("Soft mouth line",pts,.0022,lip)
    report["validated_closed_meshes"]={"head":check(head),"hair":check(scalp)}
    report["facial_rig"]=False
    center=Vector((0,0,.014));size=.43
else:
    # Palm + four independently shaped fingers + opposing thumb; union into one skin.
    parts=[ell("Palm",(0,0,0),(.039,.018,.054),skin),ell("Wrist",(0,0,-.055),(.025,.015,.036),skin)]
    digits=[]
    for i,(x,length,r) in enumerate([(-.028,.059,.009),(-.010,.071,.0095),(.009,.066,.009),(.027,.051,.0077)]):
        pts=[Vector((x,0,.037)),Vector((x*1.12,.003,.037+length*.49)),Vector((x*1.19,.008,.037+length*.78)),Vector((x*1.22,.012,.037+length))]
        digits.append(("finger"+str(i+1),pts,r))
    digits.append(("thumb",[Vector((-.027,.002,-.018)),Vector((-.048,.012,.005)),Vector((-.058,.020,.026)),Vector((-.061,.022,.039))],.010))
    for name,pts,r in digits:
        for j,(u,v) in enumerate(zip(pts,pts[1:])):
            o=ell(name+str(j),(u+v)/2,(r*(1-.14*j),r*(1-.14*j),(v-u).length/2+r*.68),skin)
            o.rotation_euler=(v-u).to_track_quat("Z","Y").to_euler();parts.append(o)
    hand=fuse(parts,"Continuous five-digit hand",.0013);report["validated_closed_meshes"]={"hand":check(hand)}
    # Independent finger-chain armature; nearest segments with normalized blends.
    arm=bpy.data.armatures.new("Hand rig");rig=bpy.data.objects.new("Hand rig",arm);scene.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT");rig.select_set(True);bpy.context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode="EDIT")
    root=arm.edit_bones.new("Palm");root.head=(0,0,-.065);root.tail=(0,0,.035)
    segments=[("Palm",Vector(root.head),Vector(root.tail))]
    for name,pts,r in digits:
        parent=root
        for j,(u,v) in enumerate(zip(pts,pts[1:])):
            b=arm.edit_bones.new(name+"."+str(j+1));b.head=u;b.tail=v;b.parent=parent
            if j:b.use_connect=True
            parent=b;segments.append((b.name,u,v))
    bpy.ops.object.mode_set(mode="OBJECT")
    for name,_,_ in segments:hand.vertex_groups.new(name=name)
    for vert in hand.data.vertices:
        pos=hand.matrix_world@vert.co;ds=[]
        for name,u,v in segments:
            d=v-u;t=max(0,min(1,(pos-u).dot(d)/d.length_squared));ds.append(((pos-u-t*d).length,name))
        ws=[(1/max(.002,d)**4,n) for d,n in sorted(ds)[:3]];total=sum(w for w,n in ws)
        for w,n in ws:hand.vertex_groups[n].add([vert.index],w/total,"REPLACE")
    mod=hand.modifiers.new("Hand deformation","ARMATURE");mod.object=rig
    report["bones"]=len(arm.bones);report["digits"]=5
    report["normalized_weights"]=all(abs(sum(g.weight for g in v.groups)-1)<1e-5 for v in hand.data.vertices)
    if not report["normalized_weights"]:raise ValueError("Hand weight failure")
    for b in rig.pose.bones:
        b.rotation_mode="XYZ";b.rotation_euler=(0,0,0);b.keyframe_insert("rotation_euler",frame=1)
        if b.name!="Palm":b.rotation_euler.x=math.radians(15 if b.name.startswith("thumb") else 26)
        b.keyframe_insert("rotation_euler",frame=24)
    def positions(frame):
        scene.frame_set(frame);dg=bpy.context.evaluated_depsgraph_get();ob=hand.evaluated_get(dg);me=ob.to_mesh()
        try:return [ob.matrix_world@v.co for v in me.vertices]
        finally:ob.to_mesh_clear()
    p1,p2=positions(1),positions(24);report["pose_max_displacement"]=max((x-y).length for x,y in zip(p1,p2))
    if report["pose_max_displacement"]<.005:raise ValueError("Hand animation not deforming")
    scene.frame_set(1);center=Vector((0,0,.018));size=.245
# Save actual component blend, no changes to integrated Atlas.
scene.world=bpy.data.worlds.new("Studio");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[1].default_value=.5
for name,offset,power,color in [("Key",(1,2,2),120,(1,.86,.72)),("Fill",(-2,1,1),60,(.75,.85,1)),("Rim",(0,-2,2),90,(1,.89,.76))]:
    data=bpy.data.lights.new(name,"AREA");data.energy=power*size**2;data.size=size*1.4;data.color=color
    ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob);ob.location=center+Vector(offset)*size;ob.rotation_euler=(center-ob.location).to_track_quat("-Z","Y").to_euler()
data=bpy.data.cameras.new("Camera");cam=bpy.data.objects.new("Camera",data);scene.collection.objects.link(cam);scene.camera=cam;data.type="ORTHO";data.ortho_scale=size
scene.render.engine="CYCLES";scene.cycles.samples=48;scene.cycles.use_denoising=True;scene.render.resolution_x=900;scene.render.resolution_y=1050;scene.render.resolution_percentage=100
def render(name,angle):
    cam.location=center+Vector((math.sin(angle)*3,math.cos(angle)*3,.23))*size;cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(out/(name+".png"));bpy.ops.render.render(write_still=True)
for name,angle in [("front",0),("three-quarter",math.pi/4),("profile",math.pi/2),("back",math.pi)]:render(name,angle)
if a.component=="hand":scene.frame_set(24);render("flexed",math.pi/4);scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out/(a.component+".blend")))
report["status"]="pass";(out/"report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report))

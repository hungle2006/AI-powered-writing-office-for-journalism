"""Creative Campus v0.5: seamless garment meshes and custom sculpted facial topology."""
import argparse, sys, math, random
from pathlib import Path
import bpy
from mathutils import Vector, Matrix
p=argparse.ArgumentParser()
p.add_argument("--output-dir",required=True)
args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(args.output_dir).resolve()
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
rng=random.Random(42)

def mat(name,rgb,rough=.5,metal=0,emit=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; m.diffuse_color=(*rgb,1)
    b=m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*rgb,1)
    b.inputs["Roughness"].default_value=rough
    b.inputs["Metallic"].default_value=metal
    b.inputs["Emission Color"].default_value=(*rgb,1)
    b.inputs["Emission Strength"].default_value=emit
    return m

walnut=mat("Walnut",(.115,.049,.023),.37)
oak=[mat("Oak plank %d"%i,(.26+i*.018,.145+i*.011,.070+i*.006)) for i in range(5)]
ivory=mat("Limestone",(.82,.76,.65))
dark=mat("Graphite",(.035,.048,.052),.33,.2)
green=mat("Forest textile",(.055,.16,.13),.75)
olive=mat("Olive textile",(.22,.29,.17),.8)
linen=mat("Ivory fabric",(.7,.63,.48),.86)
brass=mat("Brushed brass",(.6,.34,.10),.3,.65)
terra=mat("Terracotta",(.53,.19,.10))
leaf=[mat("Leaf %d"%i,(.025+i*.022,.12+i*.038,.055+i*.014)) for i in range(4)]
paper=mat("Paper",(.91,.86,.73))
glass=mat("Window dusk",(.075,.18,.27),.35,0,.45)
city=mat("City silhouette",(.028,.075,.12),.65,0,.18)
citylight=mat("City windows",(.9,.54,.22),.4,0,1.4)
rose=mat("Face lips",(.32,.11,.09),.6)
cream=mat("Eye white",(.82,.77,.69),.38)
carpet=mat("Woven blue green",(.035,.095,.105),.94)
glow=mat("Warm light",(.97,.68,.34),.3,0,3)
display=mat("Screen dark blue",(.025,.10,.15),.3,0,.45)
mint=mat("Screen teal",(.15,.72,.62),.4,0,1.5)
blue=mat("Screen blue",(.25,.48,.88),.4,0,1)
white=mat("Screen white",(.75,.86,.84),.4,0,.8)
black=mat("Pupil",(.025,.02,.018))
skin=[mat("Skin %d"%i,c,.63) for i,c in enumerate([(.72,.43,.28),(.47,.24,.13),(.86,.60,.40),(.62,.34,.21)])]
hair=[mat("Hair %d"%i,c,.68) for i,c in enumerate([(.045,.025,.015),(.14,.065,.028),(.27,.13,.045)])]
shirts=[green,terra,olive,mat("Slate",(.15,.23,.35)),mat("Mustard",(.63,.37,.10)),linen]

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

def text(name,body,loc,size,m,rot=(math.pi/2,0,0)):
    c=bpy.data.curves.new(name,"FONT"); c.body=body; c.size=size
    c.align_x="CENTER"; c.extrude=.003
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o)
    o.location=loc; o.rotation_euler=rot; c.materials.append(m)
    return o


import json
from contextlib import contextmanager

# Physically based surface variation for Cycles. GLB uses material base colors;
# texture baking is a separate production step.
def texture(m,kind,scale,strength):
    n=m.node_tree.nodes; l=m.node_tree.links; bs=n.get("Principled BSDF")
    tex=n.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value=scale
    tex.inputs["Detail"].default_value=2.5
    coords=n.new("ShaderNodeTexCoord")
    if kind=="wood":
        mapping=n.new("ShaderNodeVectorMath"); mapping.operation="MULTIPLY"
        mapping.inputs[1].default_value=(1.5,65,8)
        l.new(coords.outputs["Object"],mapping.inputs[0]); l.new(mapping.outputs[0],tex.inputs["Vector"])
    else:
        l.new(coords.outputs["Generated"],tex.inputs["Vector"])
    ramp=n.new("ShaderNodeValToRGB")
    base=m.diffuse_color[:3]
    ramp.color_ramp.elements[0].position=.15
    ramp.color_ramp.elements[0].color=(*(max(.001,c*.72) for c in base),1)
    ramp.color_ramp.elements[1].position=.85
    ramp.color_ramp.elements[1].color=(*(min(1,c*1.20) for c in base),1)
    l.new(tex.outputs["Fac"],ramp.inputs["Fac"]); l.new(ramp.outputs["Color"],bs.inputs["Base Color"])
    bump=n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value=strength; bump.inputs["Distance"].default_value=.012
    l.new(tex.outputs["Fac"],bump.inputs["Height"]); l.new(bump.outputs["Normal"],bs.inputs["Normal"])
for m in [walnut,*oak]: texture(m,"wood",3,.18)
for m in [green,olive,linen,carpet,*shirts[3:]]: texture(m,"fabric",150,.23)
stone=mat("Honed terrazzo",(.50,.47,.40),.74); texture(stone,"stone",75,.16)
plaster=mat("Warm plaster",(.69,.63,.53),.82); texture(plaster,"stone",65,.09)
leather=mat("Cognac leather",(.32,.12,.045),.67); texture(leather,"fabric",110,.12)
navy=mat("Ink blue jacket",(.035,.08,.13),.82); texture(navy,"fabric",130,.16)
sage2=mat("Sage jacket",(.18,.30,.23),.82)
burgundy=mat("Burgundy knit",(.25,.045,.055),.85)
sand=mat("Sand trousers",(.38,.31,.21),.8)
shoe=mat("Leather shoes",(.035,.025,.017),.52)
soil=mat("Potting soil",(.05,.025,.012),.92)
skin=skin+[mat("Skin warm",(.53,.29,.17),.68),mat("Skin light",(.76,.48,.32),.65)]
shirts=[green,terra,olive,navy,burgundy,linen,sage2,leather]
glazing=mat("Tinted glass",(.28,.48,.56),.14)
bs=glazing.node_tree.nodes.get("Principled BSDF")
bs.inputs["Transmission Weight"].default_value=.87
bs.inputs["IOR"].default_value=1.45

def cylinder(name,loc,r,depth,m,vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=depth,location=loc)
    o=finish(bpy.context.object,name,m)
    for f in o.data.polygons: f.use_smooth=len(f.vertices)==4
    return o

def capsule(name,a,b,ra,rb,m):
    # tapered limb with rounded joints
    a,b=Vector(a),Vector(b); d=b-a
    bpy.ops.mesh.primitive_cone_add(vertices=20,radius1=ra,radius2=rb,depth=d.length,location=(a+b)/2)
    o=finish(bpy.context.object,name,m); o.rotation_euler=d.to_track_quat("Z","Y").to_euler()
    for f in o.data.polygons: f.use_smooth=True
    ell(name+" joint A",a,(ra,ra,ra),m)
    ell(name+" joint B",b,(rb,rb,rb),m)

def group_since(before,name,loc=(0,0,0),angle=0):
    scene=bpy.context.scene
    objects=list(set(scene.objects)-before)
    root=bpy.data.objects.new(name,None); scene.collection.objects.link(root)
    root.location=loc; root.rotation_euler[2]=angle
    bpy.context.view_layer.update()
    # Objects constructed in local coordinates; matrix_basis is preserved as local.
    for o in objects:
        if o.parent is None:
            local=o.matrix_world.copy()
            o.parent=root
            o.matrix_parent_inverse=Matrix.Identity(4)
            o.matrix_basis=local
    return root

@contextmanager
def group(name,loc=(0,0,0),angle=0):
    before=set(bpy.context.scene.objects)
    yield
    group_since(before,name,loc,angle)

def label(body,x,y,z,size=.17,m=paper):
    return text(body,body,(x,y,z),size,m)

def book(name,loc,size,m):
    x,y,z=loc; a,b,c=size
    box(name+" cover",loc,size,m,.007)
    box(name+" pages",(x,y-.004,z),(a*.84,b*.96,c*.88),paper,.003)

def plant(x,y,h=1.1,r=.27):
    with group("Plant",(x,y,0)):
        bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=r*.76,radius2=r,depth=.48,location=(0,0,.24))
        finish(bpy.context.object,"Matte planter",terra)
        cylinder("Soil",(0,0,.48),r*.90,.025,soil)
        for i in range(13):
            a=i*2.399; spread=rng.uniform(.16,.48)*h
            tip=(math.cos(a)*spread,math.sin(a)*spread,.5+h*rng.uniform(.38,1.0))
            rod("Stem",(0,0,.47),tip,.012,green)
            d=Vector((math.cos(a)*.55,math.sin(a)*.55,.6))
            o=ell("Leaf blade",Vector(tip)+d*.12,(.10*h,.012*h,.24*h),leaf[i%4])
            o.rotation_euler=d.to_track_quat("Z","Y").to_euler()

def shelf(x,y,width=2.6,angle=0):
    with group("Library shelf",(x,y,0),angle):
        box("Cabinet backing",(0,.24,1.12),(width,.10,2.24),walnut)
        for side in (-1,1): box("End panel",(side*(width/2-.045),0,1.12),(.09,.53,2.24),walnut)
        for z in (.10,.62,1.14,1.66,2.19):
            box("Shelf",(0,0,z),(width,.53,.07),walnut,.016)
        for row in range(4):
            xx=-width/2+.14
            while xx<width/2-.15:
                bw=rng.uniform(.075,.145); hh=rng.uniform(.25,.43)
                book("Reference book",(xx,-.015,.14+row*.52+hh/2),(bw,.34,hh),rng.choice(shirts+[paper]))
                xx+=bw+.025

def mug(x,y,z=.93):
    cylinder("Cup",(x,y,z+.052),.052,.104,ivory)
    cylinder("Coffee",(x,y,z+.104),.043,.004,walnut)
    bpy.ops.mesh.primitive_torus_add(major_segments=16,minor_segments=8,location=(x+.053,y,z+.055),major_radius=.032,minor_radius=.008,rotation=(math.pi/2,0,0))
    finish(bpy.context.object,"Cup handle",ivory)

def monitor(x,y,z=1.16,w=.68,chart=False):
    box("Monitor frame",(x,y,z),(w,.075,.42),dark,.035)
    box("Display",(x,y-.044,z),(w-.055,.012,.365),display,.012)
    if chart:
        for k in range(5):
            h=.045+.042*k
            box("Live chart",(x-.22+k*.10,y-.052,z-.15+h/2),(.055,.008,h),mint if k%2 else blue,.003)
    else:
        for k in range(5):
            box("Text line",(x-.075,y-.052,z+.12-k*.049),(.35-rng.random()*.1,.007,.014),white,.002)
        box("Sidebar",(x+w*.32,y-.052,z),(.085,.008,.28),mint,.002)
    rod("Stand",(x,y,.89),(x,y,z-.20),.035,dark)

def chair(x=0,y=0,m=green):
    box("Seat cushion",(x,y,.48),(.53,.53,.13),m,.09)
    box("Back cushion",(x,y-.25,.81),(.53,.115,.58),m,.09)
    rod("Chair column",(x,y,.14),(x,y,.42),.055,dark)
    for a in range(5):
        t=a*math.tau/5; xx=x+.24*math.cos(t); yy=y+.24*math.sin(t)
        rod("Chair base",(x,y,.13),(xx,yy,.085),.023,dark)
        ell("Caster",(xx,yy,.06),(.043,.043,.043),dark)

# Modular static characters: local axes +Y forward. Individual root empties
# are included in glTF for selection/positioning; they are not skeleton rigs.
# v0.5: continuous swept surfaces and fused clothing, with distinct silhouettes.
agents=[]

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

def face(name,z,st,hr,idx):
    # Shaped head: narrower jaw, full cheeks, flatter frontal face, built-in nose bridge.
    verts=[]; faces=[]; n=48; rings=32
    for j in range(1,rings):
        t=math.pi*j/rings
        zz=math.cos(t); radial=math.sin(t)
        jaw=.80+.20*(zz+1)/2
        for k in range(n):
            a=k*math.tau/n
            xx=.162*radial*math.cos(a)*jaw
            yy=.145*radial*math.sin(a)
            if math.sin(a)>0:
                yy+=.022*math.exp(-((xx/.028)**2+((zz+.08)/.21)**2))
                yy-=.006*math.exp(-(((abs(xx)-.056)/.027)**2+((zz-.12)/.11)**2))
            verts.append((xx,.008+yy,z+.202*zz))
    top=len(verts); verts.append((0,.008,z+.202)); bottom=len(verts); verts.append((0,.008,z-.202))
    for k in range(n):
        faces.append((top,k,(k+1)%n))
    for j in range(rings-2):
        for k in range(n):
            a=j*n+k; b=j*n+(k+1)%n
            faces.append((a,a+n,b+n,b))
    for k in range(n):
        a=(rings-2)*n+k; b=(rings-2)*n+(k+1)%n
        faces.append((a,bottom,b))
    o=mesh_obj(name+" face",verts,faces,st)
    # Recalculate normals for robust render and glTF.
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active=o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode="OBJECT")
    for side in (-1,1):
        ell(name+" ear",(side*.147,.004,z-.035),(.027,.029,.043),st)
        ell(name+" eye",(side*.055,.137,z+.026),(.020,.009,.012),cream)
        ell(name+" iris",(side*.055,.145,z+.026),(.009,.004,.009),black)
        ell(name+" highlight",(side*.055-.003,.149,z+.030),(.0025,.002,.0025),cream)
        stroke(name+" brow",[(side*.032,.143,z+.057),(side*.056,.139,z+.064),(side*.078,.127,z+.055)],.004,hr)
        stroke(name+" upper eyelid",[(side*.036,.139,z+.028),(side*.055,.147,z+.038),(side*.073,.135,z+.028)],.0025,hr)
    stroke(name+" lips",[(-.025,.134,z-.075),(0,.145,z-.079),(.025,.134,z-.075)],.0035,rose)
    # Hair is a single curved cap with asymmetric hairline and subtle strand ridges.
    hv=[]; hf=[]; hn=48; hrings=18
    for j in range(1,hrings+1):
        for k in range(hn):
            a=k*math.tau/hn
            front=max(0,math.sin(a))
            limit=1.99-.77*front+.13*math.sin(a*2+idx)
            if idx%4==2: limit+=.35*(1-front)
            t=limit*j/hrings
            wave=1+.025*math.sin(9*a+2*t)
            hv.append((.172*math.sin(t)*math.cos(a)*wave,-.006+.156*math.sin(t)*math.sin(a)*wave,z+.212*math.cos(t)+.023))
    ht=len(hv); hv.append((0,-.006,z+.235))
    for k in range(hn): hf.append((ht,k,(k+1)%hn))
    for j in range(hrings-1):
        for k in range(hn):
            a=j*hn+k; b=j*hn+(k+1)%hn; hf.append((a,b,b+hn,a+hn))
    cap=mesh_obj(name+" hair cap",hv,hf,hr)
    solid=cap.modifiers.new("Hair thickness","SOLIDIFY"); solid.thickness=.008
    if idx%4==1: ell(name+" tied bun",(0,-.145,z+.095),(.079,.076,.084),hr)
    if idx in (1,5,8):
        for side in (-1,1):
            pts=[(side*.055+.030*math.cos(a*math.tau/16),.157,z+.027+.021*math.sin(a*math.tau/16)) for a in range(17)]
            stroke(name+" spectacles",pts,.003,dark)
        stroke(name+" bridge",[(-.025,.157,z+.030),(0,.159,z+.035),(.025,.157,z+.030)],.003,dark)

def person(name,x,y,angle,idx,pose="seated",activity="writing"):
    before=set(bpy.context.scene.objects)
    st=skin[idx%len(skin)]; hr=hair[idx%3]; cloth=shirts[idx%len(shirts)]
    pants=sand if idx%3==1 else navy
    seated=pose=="seated"; hip=.63 if seated else .87
    headz=1.37 if seated else 1.66
    shoulder=hip+.39
    # Tailored body, varied shoulder width and waist. Neck and torso connect.
    width=.171+(idx%3)*.009
    jacket=[loft(name+" jacket core",[(0,0,hip-.06,width*.91,.11),(0,0,hip+.02,width,.122),(0,0,hip+.14,width*.86,.116),(0,.003,hip+.27,width*.99,.124),(0,0,shoulder-.035,width*1.16,.118),(0,0,shoulder+.015,width*.90,.09),(0,0,shoulder+.065,.075,.064)],cloth)]
    trousers=[ell(name+" pelvis",(0,0,hip-.015),(.174,.119,.115),pants)]
    ell(name+" neck",(0,.012,headz-.204),(.061,.058,.096),st)
    face(name,headz,st,hr,idx)
    for side in (-1,1):
        if seated: knee=Vector((side*.105,.25,.53)); ankle=Vector((side*.106,.30,.13))
        elif pose=="walking": knee=Vector((side*.10,side*.12,.49)); ankle=Vector((side*.11,side*.25,.115))
        else: knee=Vector((side*.105,.012,.49)); ankle=Vector((side*.11,.025,.115))
        start=Vector((side*.086,0,hip+.025))
        trousers.append(tube(name+" trouser leg",[start,start.lerp(knee,.46),knee,knee.lerp(ankle,.4),ankle],[.082,.079,.066,.059,.042],pants))
        ell(name+" loafer",(ankle.x,ankle.y+.055,.078),(.075,.129,.055),shoe)
        box(name+" shoe sole",(ankle.x,ankle.y+.05,.035),(.143,.23,.026),dark,.012)
        a=Vector((side*width,0,shoulder-.015))
        if seated:
            elbow=Vector((side*.218,.13,.91)); hand=Vector((side*.13,.39,.949))
            if activity=="reading": hand=Vector((side*.105,.30,1.07))
        elif pose=="presenting" and side==1:
            elbow=Vector((.30,.12,1.27)); hand=Vector((.43,.29,1.47))
        elif pose=="reading":
            elbow=Vector((side*.21,.12,1.11)); hand=Vector((side*.12,.30,1.18))
        else:
            elbow=Vector((side*.21,-side*.05,1.00)); hand=Vector((side*.18,side*.10,.84))
        cuff=elbow.lerp(hand,.82)
        jacket.append(tube(name+" continuous sleeve",[a,a.lerp(elbow,.48),elbow,elbow.lerp(cuff,.55),cuff],[.066,.064,.052,.047,.034],cloth))
        jacket.append(ell(name+" shoulder blend",a,(.065,.068,.069),cloth))
        tube(name+" wrist",[cuff,hand],[.028,.024],st)
        handobj=ell(name+" hand",hand,(.034,.047,.023),st)
        handobj.rotation_euler=(hand-cuff).to_track_quat("Y","Z").to_euler()
        # cuff, lapel seam and restrained garment stitching
        stroke(name+" lapel",[(side*.047,.075,shoulder+.048),(side*.105,.113,shoulder-.044),(side*.048,.125,shoulder-.135)],.008,linen)
    blend_parts(name+" garment seamless",jacket,cloth,.010)
    blend_parts(name+" trousers seamless",trousers,pants,.010)
    for j in range(3):
        ell(name+" button",(0,.125,hip+.115+j*.055),(.008,.005,.008),brass)
    box(name+" badge",(.105,.115,shoulder-.092),(.048,.009,.027),brass,.004)
    if pose=="reading": box("Held folder",(0,.33,1.18),(.27,.035,.32),paper,.009)
    if seated and activity=="reading": box("Open document",(0,.32,1.04),(.27,.20,.025),paper,.005)
    root=group_since(before,"Agent_"+name,(x,y,0),math.radians(angle))
    root["agent_id"]=name.lower(); root["pose"]=pose
    agents.append({"id":name.lower(),"node":root.name,"position":[x,y,0],"pose":pose,"activity":activity,"mesh":"continuous_static"})

def station(name,x,y,angle,idx,style="writer"):
    with group("Station_"+name,(x,y,0),math.radians(angle)):
        box("Desk top",(0,.63,.86),(1.70,.92,.09),walnut,.05)
        for dx in (-.68,.68):
            box("Desk side panel",(dx,.66,.43),(.075,.72,.83),dark,.015)
        box("Under desk cabinet",(-.55,.71,.42),(.39,.59,.71),green,.025)
        for z in (.23,.45,.66):
            box("Drawer seam",(-.55,.402,z),(.34,.014,.016),dark,.004)
            box("Brass pull",(-.55,.387,z+.07),(.12,.022,.022),brass,.005)
        chair()
        # Offset and low-profile monitors keep character face visible.
        monitor(.32,.94,1.13,.64,style=="data")
        if style=="data": monitor(-.43,.92,1.12,.56,True)
        box("Keyboard",(0,.42,.924),(.47,.16,.025),dark,.012)
        for j in range(3):
            for k in range(10):
                box("Key",( -.204+k*.045,.37+j*.045,.941),(.037,.036,.012),linen,.002)
        if style!="data":
            book("Notebook",(-.57,.65,.94),(.25,.31,.04),terra if style=="writer" else olive)
            rod("Desk lamp",(-.68,.95,.91),(-.68,.95,1.43),.016,brass)
            box("Lamp head",(-.57,.95,1.42),(.28,.13,.075),green,.032)
            box("Lamp diffuser",(-.57,.95,1.375),(.21,.10,.014),glow,.004)
        mug(.68,.56,.91)
        box("Desk pad",(.0,.49,.911),(.59,.32,.01),carpet,.005)
        ell("Wireless mouse",(.33,.45,.939),(.037,.065,.025),dark)
        if style=="reading":
            for j in range(3): book("Source dossier",(-.63,.78,.951+j*.045),(.22,.24,.04),[paper,green,terra][j])
        elif style=="writer":
            box("Sticky memo",(-.32,.78,.934),(.12,.12,.008),paper,.004)
        box("Nameplate",(.57,.21,.948),(.40,.10,.08),dark,.012)
        label(name.upper(),.57,.152,.928,.065)
    person(name,x,y,angle,idx,"seated",style)

# Architecture: wide central corridor and asymmetrical work clusters.
box("Floating plinth",(0,0,-.30),(15.6,11.1,.40),dark,.16)
box("Stone slab",(0,0,-.08),(15.2,10.7,.16),stone,.04)
for j in range(24):
    y=-5.12+j*.44
    for i in range(8):
        x=-6.58+i*1.88
        box("Oak strip",(x,y,.008),(1.85,.425,.036),rng.choice(oak),.003)
# Clear center path in terrazzo with inlaid border.
box("Central corridor",(0,-.25,.031),(14.7,1.22,.035),stone,.02)
for y in (-.84,.34): box("Brass inlay",(0,y,.053),(14.65,.018,.009),brass,.002)
# High wall structure; actual openings assembled from piers and transoms.
box("Rear low wall",(0,5.24,.36),(15.0,.20,.72),plaster,.025)
box("Rear top lintel",(0,5.24,3.13),(15.0,.20,.30),walnut,.02)
for x in (-7.42,-4.53,-1.55,1.43,4.41,7.42):
    box("Structural pier",(x,5.24,1.8),(.19,.22,2.9),plaster,.02)
for x in (-5.97,-3.04,-.06,2.92,5.92):
    box("Sky panel",(x,5.33,1.87),(2.73,.035,2.20),glass,.003)
    for k in range(9):
        bx=x-1.13+k*.28; h=rng.uniform(.35,1.35)
        box("City building",(bx,5.30,.78+h/2),(.21,.015,h),city,.003)
        for z in range(int(h/.19)):
            if rng.random()>.45: box("City light",(bx,5.287,.88+z*.19),(.047,.006,.038),citylight,.001)
    for dx in (-1.36,0,1.36): box("Window frame",(x+dx,5.17,1.87),(.05,.11,2.22),dark,.006)
    box("Window crossbar",(x,5.16,1.90),(2.72,.11,.045),dark,.005)
    box("Window sill",(x,5.12,.75),(2.78,.36,.085),walnut,.015)
box("West wall",(-7.48,1.65,1.65),(.18,7.2,3.30),plaster,.025)
box("West wainscot",(-7.35,1.65,.39),(.055,7.1,.78),green,.012)
for y in (-1.45,.05,1.55,3.05,4.55):
    box("Wall panel seam",(-7.31,y,.39),(.02,.023,.70),brass,.003)
# Research library
shelf(-6.99,3.14,3.35,math.pi/2)
box("Research rug",(-4.80,2.60,.041),(3.24,3.66,.025),carpet,.09)
station("Sofia",-5.25,2.0,-65,0,"reading")
station("Oliver",-3.92,3.80,115,1,"reading")
# Analysis room: two independent facing directions and dashboard wall.
box("Data rug",(-.90,2.77,.041),(3.15,3.55,.025),green,.08)
station("Leo",-1.79,1.79,-45,2,"data")
station("Luna",.09,3.50,135,3,"data")
box("Data dashboard stand",(-.95,4.58,1.45),(2.45,.13,1.15),dark,.05)
box("Data dashboard screen",(-.95,4.50,1.45),(2.28,.02,.99),display,.02)
label("DATA LAB",-.95,4.482,1.78,.13,mint)
for k in range(8):
    h=.12+.055*k
    box("Data wall bars",(-1.85+k*.23,4.48,1.01+h/2),(.15,.01,h),blue if k%2 else mint,.006)
# Coordination room, open-front glass partition with a walk-through gap.
box("Meeting rug",(4.55,2.58,.04),(4.65,4.48,.025),carpet,.10)
for y in (1.25,2.12,2.99,3.86,4.73):
    box("Meeting partition post",(2.16,y,1.13),(.065,.065,2.26),dark,.01)
for y in (2.555,3.425,4.295):
    box("Meeting glazing",(2.16,y,1.19),(.028,.81,1.94),glazing,.003)
for z in (.22,2.22): box("Partition rail",(2.16,3.42,z),(.075,3.55,.055),brass,.006)
cylinder("Round conference table",(4.62,2.66,.84),1.03,.12,walnut,64)
cylinder("Table pedestal",(4.62,2.66,.42),.28,.77,dark,32)
for idx,a in enumerate((0,math.pi/2,math.pi,math.pi*1.5)):
    xx=4.62+1.32*math.cos(a); yy=2.66+1.32*math.sin(a)
    with group("Meeting chair",(xx,yy,0),a+math.pi/2): chair(m=leather)
for a in (.1,1.9,3.6):
    book("Meeting report",(4.62+.64*math.cos(a),2.66+.64*math.sin(a),.925),(.26,.22,.035),paper)
mug(4.64,2.66,.90)
person("Atlas",5.72,3.74,195,4,"presenting","coordination")
person("Kai",4.62,1.34,0,5,"seated","reviewing")
box("Meeting media wall",(4.76,4.65,1.65),(2.50,.10,1.25),walnut,.05)
box("Meeting screen",(4.76,4.58,1.65),(2.27,.028,1.05),display,.02)
label("EDITORIAL REVIEW",4.76,4.553,1.95,.15,white)
for k in range(5):
    box("Review list",(4.76,4.553,1.73-k*.12),(1.52,.008,.025),mint if k%2 else white,.003)
# Foreground: writing studio and verification studio; fewer identical rows.
box("Writing rug",(-4.99,-2.88,.04),(4.20,3.30,.025),carpet,.10)
station("Mia",-5.8,-2.55,-55,6,"writer")
station("Noah",-3.68,-3.55,145,7,"writer")
person("Emma",-4.70,-1.56,35,8,"reading","editing")
box("Editorial noticeboard",(-7.34,-.95,1.85),(.10,1.60,1.1),walnut,.035)
for j in range(6):
    box("Pinned note",(-7.275,-1.48+j*.21,1.75+(j%2)*.21),(.014,.17,.23),paper,.004)
box("Verification rug",(-.07,-2.86,.04),(3.8,3.28,.025),green,.10)
station("Eva",-.96,-2.04,-80,9,"reading")
station("Hugo",.91,-3.67,115,10,"data")
# Publishing / lounge / cafe zone.
box("Lounge rug",(4.91,-3.1,.04),(4.10,3.25,.025),carpet,.09)
box("Sofa base",(6.20,-3.55,.30),(.85,2.55,.35),leather,.10)
box("Sofa back",(6.58,-3.55,.74),(.20,2.55,.72),leather,.10)
for yy in (-4.55,-3.55,-2.55):
    box("Sofa cushion",(6.15,yy,.52),(.67,.76,.17),linen,.09)
    box("Pillow",(6.43,yy,.87),(.19,.44,.38),rng.choice([green,terra,olive]),.08)
cylinder("Coffee table",(5.11,-3.60,.46),.47,.10,walnut)
cylinder("Coffee table base",(5.11,-3.60,.25),.11,.4,dark)
book("Magazine",(5.12,-3.60,.53),(.28,.24,.04),terra)
box("Cafe counter",(4.38,-4.69,.55),(2.57,.68,1.10),green,.055)
box("Cafe stone top",(4.38,-4.69,1.12),(2.67,.79,.12),stone,.04)
for x in [3.2+i*.16 for i in range(15)]: box("Counter fluting",(x,-4.334,.55),(.065,.025,.94),walnut,.012)
box("Espresso machine",(3.95,-4.69,1.40),(.63,.46,.45),dark,.07)
box("Coffee machine fascia",(3.95,-4.438,1.40),(.56,.04,.30),brass,.025)
for x in (3.83,4.06): rod("Coffee nozzle",(x,-4.407,1.39),(x,-4.407,1.27),.025,dark)
for x in (4.55,4.73,4.91): mug(x,-4.68,1.19)
person("Iris",3.38,-2.08,205,11,"walking","publishing")
# Decorative plants placed away from the main route.
for x,y,h in [(-6.72,4.77,1.1),(-3.1,4.65,.82),(1.55,4.68,.95),(6.96,4.76,1.2),(-6.95,-4.65,.85),(1.85,-4.77,.9),(6.91,-1.55,.88)]:
    plant(x,y,h)
# Architectural signs readable from the presentation camera.
for name,x,y in [("RESEARCH",-5.1,1.02),("DATA LAB",-.85,1.02),("STRATEGY",4.65,.92),("WRITING",-5.0,-4.75),("VERIFICATION",.0,-4.85),("LOUNGE",4.82,-1.45)]:
    box("Zone marker",(x,y,.061),(1.65,.24,.03),dark,.015)
    text("Zone label",name,(x,y-.075,.082),.125,paper,(0,0,0))
# Pendant lighting and a warm linear light on the west wall.
for x,y in [(-4.8,2.8),(-.8,2.8),(4.6,2.66),(-4.9,-2.8),(-.1,-2.8)]:
    rod("Pendant suspension",(x,y,3.40),(x,y,2.93),.012,dark)
    box("Pendant housing",(x,y,2.91),(1.02,.17,.09),dark,.035)
    box("Pendant LED",(x,y,2.855),(.96,.115,.018),glow,.01)

scene=bpy.context.scene
scene.world=bpy.data.worlds.new("Soft evening sky"); scene.world.use_nodes=True
bg=scene.world.node_tree.nodes["Background"]; bg.inputs[0].default_value=(.31,.39,.49,1); bg.inputs[1].default_value=.38
def area(name,loc,target,power,size,color):
    d=bpy.data.lights.new(name,"AREA"); d.energy=power; d.shape="DISK"; d.size=size; d.color=color
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
area("Softbox key",(1,-8,12),(0,0,0),3000,6,(1,.85,.70))
area("Cool window light",(-3,5,7),(-1,0,0),2700,6,(.68,.80,1))
area("Rim", (8,2,7),(0,0,0),1900,5,(1,.70,.45))
area("Fill",(-8,-4,5),(0,0,1),550,5,(.78,.88,1))
for x,y in [(-4.8,2.8),(-.8,2.8),(4.6,2.66),(-4.9,-2.8),(-.1,-2.8)]:
    area("Pendant pool",(x,y,2.82),(x,y,.1),50,1.1,(1,.74,.44))
ground=box("Render backdrop",(0,0,-.57),(200,200,.1),mat("Backdrop",(.028,.045,.06),.85),0)
d=bpy.data.cameras.new("Campus camera"); cam=bpy.data.objects.new("Campus camera",d); scene.collection.objects.link(cam)
d.type="ORTHO"; scene.camera=cam
scene.render.engine="CYCLES"; scene.cycles.device="CPU"; scene.cycles.samples=48
scene.cycles.use_denoising=True; scene.cycles.use_adaptive_sampling=True
scene.cycles.adaptive_threshold=.035
scene.render.resolution_percentage=100; scene.render.image_settings.file_format="PNG"
scene.view_settings.view_transform="AgX"
scene.view_settings.look="AgX - Medium High Contrast"
def frame(location,target,scale,width,height,name):
    cam.location=location; cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler()
    d.ortho_scale=scale; scene.render.resolution_x=width; scene.render.resolution_y=height
    scene.render.filepath=str(out/name)
frame((18,-25,19),(0,0,.65),21.8,1600,1200,"office.png")
bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
# Text conversion and export all authored geometry + meaningful root empties.
bpy.ops.object.select_all(action="DESELECT")
for obj in list(scene.objects):
    if obj.type in ("FONT","CURVE"):
        bpy.context.view_layer.objects.active=obj; obj.select_set(True)
        bpy.ops.object.convert(target="MESH"); bpy.ops.object.select_all(action="DESELECT")
for obj in scene.objects:
    if obj!=ground and obj.type in ("MESH","EMPTY"): obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/"office.glb"),export_format="GLB",use_selection=True)
(out/"agents.json").write_text(json.dumps({"version":"0.5","rigged":False,"coordinate_system":"Blender Z-up; glTF Y-up","agents":agents},indent=2),encoding="utf-8")
bpy.ops.render.render(write_still=True)
frame((-2,-1.9,3.3),(-4.9,-2.7,1.05),5.4,1200,900,"character-detail.png")
bpy.ops.render.render(write_still=True)
frame((10,-3,6),(4.6,2.5,1.0),6.4,1200,900,"meeting-detail.png")
bpy.ops.render.render(write_still=True)

# Additional camera deliberately faces Emma (local +Y, rotated 35 degrees).
# Render the character at close range with eye-level perspective.
frame((-5.65,-.18,1.80),(-4.70,-1.56,1.35),1.85,1000,1200,"portrait.png")
bpy.ops.render.render(write_still=True)

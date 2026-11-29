"""Creative Campus v0.4: original procedural architecture and static posed characters."""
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
leaf=[mat("Leaf %d"%i,(.045+i*.025,.18+i*.038,.09+i*.014)) for i in range(4)]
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
            o=ell("Leaf blade",Vector(tip)+d*.12,(.075*h,.025*h,.23*h),leaf[i%4])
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
agents=[]
def person(name,x,y,angle,idx,pose="seated",activity="writing"):
    before=set(bpy.context.scene.objects)
    st=skin[idx%len(skin)]; hr=hair[idx%3]; cloth=shirts[idx%len(shirts)]
    pants=sand if idx%3==1 else navy
    seated=pose=="seated"
    hip=.63 if seated else .87
    headz=1.37 if seated else 1.66
    shoulder=hip+.38
    # rounded jacket silhouette; smooth capsule legs with shoes
    ell(name+" hips",(0,0,hip),(.185,.125,.12),pants)
    ell(name+" jacket",(0,0,hip+.24),(.205,.137,.245),cloth)
    ell(name+" shoulders",(0,0,shoulder-.015),(.235,.135,.105),cloth)
    ell(name+" neck",(0,.015,headz-.205),(.069,.063,.091),st)
    ell(name+" head",(0,.015,headz),(.165,.149,.205),st)
    # small sculpted ears, narrow eyes rather than protruding eyeballs
    for side in (-1,1):
        ell(name+" ear",(side*.158,.005,headz-.025),(.033,.036,.052),st)
        ell(name+" eye",(side*.060,.151,headz+.027),(.022,.008,.013),cream)
        ell(name+" pupil",(side*.060,.158,headz+.027),(.010,.005,.010),black)
        ell(name+" brow",(side*.06,.145,headz+.061),(.028,.007,.007),hr)
        o=ell(name+" lapel",(side*.064,.122,shoulder-.065),(.048,.018,.092),linen)
        o.rotation_euler[1]=side*.32
    ell(name+" nose",(0,.155,headz-.018),(.020,.025,.031),st)
    ell(name+" smile",(0,.144,headz-.085),(.026,.006,.005),rose)
    # different hair silhouettes, sweeping strands
    ell(name+" hair crown",(0,-.032,headz+.108),(.173,.151,.116),hr)
    for j in range(5):
        o=ell(name+" hair sweep",(-.115+j*.047,.032,headz+.151-.008*j),(.049,.105,.052),hr); o.rotation_euler[1]=-.33
    if idx%4==1:
        ell(name+" bun",(0,-.15,headz+.10),(.095,.083,.09),hr)
    if idx%4==2:
        ell(name+" long hair",(0,-.09,headz-.055),(.168,.10,.22),hr)
    if idx in (1,5,8):
        for side in (-1,1):
            for k in range(12):
                a=k*math.tau/12; b=(k+1)*math.tau/12
                rod(name+" spectacle",(side*.060+.033*math.cos(a),.169,headz+.027+.024*math.sin(a)),(side*.060+.033*math.cos(b),.169,headz+.027+.024*math.sin(b)),.0035,dark)
        rod(name+" bridge",(-.027,.169,headz+.033),(.027,.169,headz+.033),.004,dark)
    for side in (-1,1):
        if seated:
            knee=(side*.115,.245,.52); ankle=(side*.115,.29,.13)
        elif pose=="walking":
            knee=(side*.105,side*.12,.49); ankle=(side*.11,side*.26,.115)
        else:
            knee=(side*.105,.012,.49); ankle=(side*.11,.025,.115)
        capsule(name+" thigh",(side*.10,0,hip),knee,.084,.073,pants)
        capsule(name+" calf",knee,ankle,.070,.044,pants)
        ell(name+" shoe",(ankle[0],ankle[1]+.052,.075),(.073,.13,.065),shoe)
        a=(side*.202,.005,shoulder)
        if seated:
            elbow=(side*.22,.12,.91); hand=(side*.14,.38,.94)
            if activity=="reading": hand=(side*.105,.30,1.07)
        elif pose=="presenting" and side==1:
            elbow=(.33,.11,1.27); hand=(.44,.29,1.47)
        elif pose=="reading":
            elbow=(side*.22,.12,1.11); hand=(side*.13,.30,1.18)
        else:
            elbow=(side*.22,-side*.05,1.00); hand=(side*.19,side*.10,.84)
        capsule(name+" sleeve",a,elbow,.065,.052,cloth)
        capsule(name+" forearm",elbow,hand,.043,.030,st)
        ell(name+" hand",hand,(.038,.048,.027),st)
    if pose=="reading":
        box("Held folder",(0,.33,1.18),(.27,.035,.32),paper,.009)
    if seated and activity=="reading":
        box("Open document",(0,.32,1.04),(.27,.20,.025),paper,.005)
    box("Staff badge",(.11,.13,shoulder-.09),(.060,.012,.038),brass,.005)
    root=group_since(before,"Agent_"+name,(x,y,0),math.radians(angle))
    root["agent_id"]=name.lower(); root["pose"]=pose
    agents.append({"id":name.lower(),"node":root.name,"position":[x,y,0],"pose":pose,"activity":activity})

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
        monitor(.28,.92,1.16,.66,style=="data")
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
box("Writing rug",(-4.99,-2.88,.04),(4.65,3.70,.025),carpet,.10)
station("Mia",-5.8,-2.55,-55,6,"writer")
station("Noah",-3.68,-3.55,145,7,"writer")
person("Emma",-4.70,-1.56,35,8,"reading","editing")
box("Editorial noticeboard",(-7.34,-.95,1.85),(.10,1.60,1.1),walnut,.035)
for j in range(6):
    box("Pinned note",(-7.275,-1.48+j*.21,1.75+(j%2)*.21),(.014,.17,.23),paper,.004)
box("Verification rug",(-.07,-2.86,.04),(4.1,3.70,.025),green,.10)
station("Eva",-.96,-2.04,-80,9,"reading")
station("Hugo",.91,-3.67,115,10,"data")
# Publishing / lounge / cafe zone.
box("Lounge rug",(4.91,-3.1,.04),(4.45,3.55,.025),carpet,.09)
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
area("Softbox key",(1,-8,12),(0,0,0),3500,8,(1,.84,.68))
area("Cool window light",(-3,5,7),(-1,0,0),2700,6,(.68,.80,1))
area("Rim", (8,2,7),(0,0,0),1900,5,(1,.70,.45))
area("Fill",(-8,-4,5),(0,0,1),900,5,(.78,.88,1))
for x,y in [(-4.8,2.8),(-.8,2.8),(4.6,2.66),(-4.9,-2.8),(-.1,-2.8)]:
    area("Pendant pool",(x,y,2.82),(x,y,.1),50,1.1,(1,.74,.44))
ground=box("Render backdrop",(0,0,-.57),(200,200,.1),mat("Backdrop",(.028,.045,.06),.85),0)
d=bpy.data.cameras.new("Campus camera"); cam=bpy.data.objects.new("Campus camera",d); scene.collection.objects.link(cam)
d.type="ORTHO"; scene.camera=cam
scene.render.engine="CYCLES"; scene.cycles.device="CPU"; scene.cycles.samples=40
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
    if obj.type=="FONT":
        bpy.context.view_layer.objects.active=obj; obj.select_set(True)
        bpy.ops.object.convert(target="MESH"); bpy.ops.object.select_all(action="DESELECT")
for obj in scene.objects:
    if obj!=ground and obj.type in ("MESH","EMPTY"): obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/"office.glb"),export_format="GLB",use_selection=True)
(out/"agents.json").write_text(json.dumps({"version":"0.4","rigged":False,"coordinate_system":"Blender Z-up; glTF Y-up","agents":agents},indent=2),encoding="utf-8")
bpy.ops.render.render(write_still=True)
frame((-2,-5.5,4.1),(-4.9,-2.7,1.0),5.8,1200,900,"character-detail.png")
bpy.ops.render.render(write_still=True)
frame((10,-3,6),(4.6,2.5,1.0),6.4,1200,900,"meeting-detail.png")
bpy.ops.render.render(write_still=True)

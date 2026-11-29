"""Boutique Editorial Studio v0.3: procedural art preview, static character meshes."""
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

def plant(x,y,h=.95):
    bpy.ops.mesh.primitive_cone_add(vertices=24,radius1=.19,radius2=.26,depth=.42,location=(x,y,.21))
    finish(bpy.context.object,"Ceramic planter",terra)
    for i in range(7):
        a=i*2.399; end=(x+math.cos(a)*.27,y+math.sin(a)*.27,.43+h*rng.uniform(.52,1))
        rod("Stem",(x,y,.4),end,.012,green)
        o=ell("Leaf",end,(.105,.045,.23),leaf[i%4]); o.rotation_euler=(.55*math.sin(a),.55*math.cos(a),a)

# Open-front cutaway architectural diorama.
box("Floating plinth",(0,0,-.33),(12.8,9.6,.45),dark,.15)
box("Floor slab",(0,0,-.095),(12.4,9.2,.16),walnut,.035)
for j in range(19):
    y=-4.5+j*.48
    for i in range(7):
        x=-5.3+i*1.76
        box("Parquet",(x,y,.003),(1.74,.463,.035),rng.choice(oak),.005)
box("Rear wall",(0,4.56,1.56),(12.4,.18,3.1),ivory)
box("West wall",(-6.13,1.15,1.56),(.18,6.65,3.1),ivory)
box("Rear dark wainscot",(0,4.44,.39),(12.2,.08,.78),green)
box("West wainscot",(-6.02,1.15,.39),(.055,6.5,.78),green)
for y in (-1.6,-.35,.9,2.15,3.4):
    box("Wall panel trim",(-5.975,y,.39),(.035,.035,.65),brass,.006)
for j,y in enumerate((-.55,1.12,2.79)):
    box("Gallery frame",(-5.99,y,1.93),(.085,1.20,1.25),walnut,.025)
    box("Gallery mat",(-5.94,y,1.93),(.018,1.09,1.14),paper,.012)
    box("Gallery artwork",(-5.924,y,1.93),(.013,.84,.90),[green,carpet,terra][j],.005)
    for k in range(4):
        ell("Abstract motif",(-5.91,y-.22+k*.14,1.79+k*.10),(.012,.15,.12),[brass,ivory,olive,linen][k])
    box("Gallery caption",(-5.93,y,1.20),(.018,.50,.12),dark,.012)
for y in (-1.55,3.75):
    box("Sconce mount",(-5.95,y,2.25),(.15,.19,.43),brass,.035)
    box("Sconce diffuser",(-5.85,y,2.25),(.08,.12,.32),glow,.025)
for x in (-4.65,-2.0,0.65):
    box("Window recess",(x,4.43,2.0),(2.3,.06,1.73),dark)
    box("Sky glass",(x,4.38,2.0),(2.16,.035,1.59),glass,.009)
    for j in range(9):
        bx=x-.94+j*.23
        height=rng.uniform(.18,.79)
        box("Skyline building",(bx,4.357,1.23+height/2),(.17,.011,height),city,.003)
        for k in range(int(height/.14)):
            if rng.random()>.35:
                box("Distant lit window",(bx,4.348,1.29+k*.13),(.04,.004,.033),citylight,.002)
    for dx in (-1.08,0,1.08):
        box("Window mullion",(x+dx,4.35,2.0),(.055,.07,1.62),dark,.006)
    box("Window crossbar",(x,4.35,2.0),(2.17,.07,.055),dark,.006)
box("Brand feature wall",(4.02,4.41,2.02),(3.45,.08,1.86),green,.04)
for x in [2.45+i*.16 for i in range(21)]:
    box("Walnut accent slat",(x,4.34,2.02),(.045,.045,1.73),walnut,.008)
box("Brand plaque",(4.02,4.26,2.03),(2.85,.08,.86),dark,.07)
text("Brand","THE NEWSROOM",(4.02,4.20,2.17),.22,paper)
text("Brand subtitle","AI  /  EDITORIAL STUDIO",(4.02,4.20,1.91),.105,mint)
# Desk faces toward positive Y; staff visible from front.
def chair(x,y,m=green):
    box("Chair seat",(x,y,.47),(.58,.58,.13),m,.09)
    box("Chair back",(x,y-.27,.79),(.58,.13,.62),m,.09)
    rod("Chair pedestal",(x,y,.12),(x,y,.43),.065,dark)
    for i in range(5):
        a=i*math.tau/5; rod("Chair spoke",(x,y,.15),(x+.26*math.cos(a),y+.26*math.sin(a),.08),.027,dark)

def staff(name,x,y,idx):
    s=skin[idx%4]; h=hair[idx%3]; shirt=shirts[idx%6]
    # Separate meshes for initial character art; future versions replace with skinned rigs.
    ell(name+" torso",(x,y,.84),(.21,.135,.30),shirt)
    ell(name+" neck",(x,y,1.105),(.07,.065,.09),s)
    ell(name+" head",(x,y+.012,1.32),(.181,.157,.218),s)
    ell(name+" jaw",(x,y+.045,1.227),(.135,.126,.107),s)
    for side in (-1,1):
        o=ell(name+" collar",(x+side*.055,y+.111,1.055),(.048,.025,.075),linen)
        o.rotation_euler[1]=side*.35
    box(name+" badge",(x+.105,y+.126,.977),(.074,.014,.045),brass,.008)
    ell(name+" hair",(x,y-.041,1.428),(.187,.157,.151),h)
    for j in range(5):
        o=ell(name+" sculpted hair lock",(x-.115+j*.053,y+.004,1.477-.013*j),(.055,.124,.055),h)
        o.rotation_euler[1]=-.32
    if idx in (1,4):
        ell(name+" hair bun",(x,y-.17,1.40),(.105,.105,.106),h)
    if idx%2:
        ell(name+" swept hair",(x-.10,y-.05,1.26),(.085,.10,.19),h)
    for side in (-1,1):
        ell(name+" ear",(x+side*.16,y,1.29),(.038,.044,.058),s)
        ell(name+" eye white",(x+side*.062,y+.151,1.35),(.031,.018,.020),cream)
        ell(name+" iris",(x+side*.062,y+.167,1.35),(.014,.008,.015),black)
        ell(name+" eye highlight",(x+side*.062-.004,y+.174,1.355),(.004,.003,.004),cream)
        o=ell(name+" eyebrow",(x+side*.062,y+.146,1.392),(.036,.009,.008),h)
        o.rotation_euler[1]=side*.12
        if idx in (1,3):
            xx=x+side*.062
            for a,b in [((xx-.041,y+.18,1.327),(xx+.041,y+.18,1.327)),((xx-.041,y+.18,1.373),(xx+.041,y+.18,1.373)),((xx-.041,y+.18,1.327),(xx-.041,y+.18,1.373)),((xx+.041,y+.18,1.327),(xx+.041,y+.18,1.373))]:
                rod(name+" glasses",a,b,.006,dark)
        # upper arms and forearms resting on desk
        a=(x+side*.18,y,.99); b=(x+side*.23,y+.23,.82); c=(x+side*.14,y+.48,.91)
        rod(name+" sleeve",a,b,.067,shirt)
        rod(name+" forearm",b,c,.046,s); ell(name+" hand",c,(.052,.072,.032),s)
        rod(name+" thigh",(x+side*.11,y,.63),(x+side*.12,y+.26,.52),.084,dark)
        rod(name+" shin",(x+side*.12,y+.26,.52),(x+side*.12,y+.30,.14),.06,dark)
        ell(name+" shoe",(x+side*.12,y+.35,.10),(.08,.15,.055),dark)
    ell(name+" nose",(x,y+.165,1.306),(.024,.032,.036),s)
    ell(name+" mouth",(x,y+.157,1.254),(.038,.009,.008),rose)
    if idx in (1,3):
        rod(name+" glasses bridge",(x-.021,y+.18,1.35),(x+.021,y+.18,1.35),.006,dark)

def desk(x,y,i,name):
    box("Desk top",(x,y+.62,.84),(1.85,.94,.10),walnut,.055)
    for dx in (-.79,.79):
        for dy in (.25,.99):
            rod("Desk legs",(x+dx,y+dy,.05),(x+dx,y+dy,.79),.034,dark)
    box("Monitor",(x,y+.94,1.19),(.76,.09,.45),dark,.025)
    box("Screen",(x,y+.885,1.19),(.69,.012,.38),display,.008)
    for k in range(4):
        box("Text UI",(x-.13+rng.uniform(-.02,.02),y+.873,1.30-k*.07),(.33-rng.random()*.09,.008,.017),white,.002)
    for k in range(4):
        h=.035+k*.027
        box("Chart bar",(x+.08+k*.057,y+.872,1.02+h/2),(.033,.009,h),mint if k%2 else blue,.002)
    rod("Monitor support",(x,y+.94,.91),(x,y+.94,1.03),.045,dark)
    box("Keyboard",(x,y+.40,.905),(.54,.19,.022),dark,.01)
    for a in range(3):
        for b in range(12):
            box("Keycap",(x-.245+b*.044,y+.34+a*.055,.922),(.035,.039,.014),linen,.004)
    box("Notebook cover",(x-.65,y+.58,.91),(.26,.33,.045),[terra,olive,green][i%3],.01)
    box("Notebook page",(x-.65,y+.58,.94),(.23,.30,.016),paper,.008)
    for k in range(5):
        box("Notebook ruled line",(x-.65,y+.48+k*.043,.95),(.15,.006,.002),dark,.001)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.056,depth=.10,location=(x+.67,y+.62,.95))
    finish(bpy.context.object,"Ceramic mug",ivory)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.045,depth=.003,location=(x+.67,y+.62,1.001))
    finish(bpy.context.object,"Coffee surface",walnut)
    rod("Desk lamp stem",(x-.72,y+.94,.90),(x-.72,y+.94,1.39),.018,brass)
    box("Desk lamp shade",(x-.60,y+.94,1.41),(.32,.16,.08),green,.035)
    box("Desk lamp diffuser",(x-.60,y+.94,1.365),(.25,.11,.014),glow,.006)
    box("Desk nameplate",(x+.59,y+.2,.94),(.47,.10,.08),dark,.015)
    text("Name "+name,name.upper(),(x+.59,y+.145,.92),.068,paper)
    chair(x,y); staff(name,x,y,i)
for i,(x,y,n) in enumerate([(-3.7,2.25,"Sofia"),(-1.35,2.25,"Leo"),(1.0,2.25,"Noah"),(-3.7,.05,"Mia"),(-1.35,.05,"Eva"),(1.0,.05,"Emma")]):
    before=set(bpy.context.scene.objects)
    desk(x,y,i,n)
    rotation=Matrix.Translation((x,y,0)) @ Matrix.Rotation(math.radians(-90),4,"Z") @ Matrix.Translation((-x,-y,0))
    bpy.context.view_layer.update()
    for obj in set(bpy.context.scene.objects)-before:
        obj.matrix_world=rotation @ obj.matrix_world
# Textile aisle runners
for x in (-2.55,-.2):
    box("Woven aisle runner",(x,1.03,.032),(.40,4.0,.025),carpet,.02)
# right boardroom
box("Meeting rug",(4.25,.78,.04),(3.15,4.1,.045),carpet,.12)
for y in (-.95,-.50,-.05,.40,.85,1.30,1.75,2.20):
    box("Meeting divider vertical",(2.69,y,1.15),(.055,.055,2.30),walnut,.012)
for z in (.20,1.19,2.30):
    box("Meeting divider rail",(2.69,.625,z),(.065,3.24,.055),brass,.007)
box("Conference table",(4.25,.8,.83),(1.52,2.55,.14),walnut,.15)
for yy in (-.08,1.68):
    box("Table support",(4.25,yy,.42),(.70,.20,.80),dark,.04)
for xx in (3.17,5.33):
    for yy in (.2,1.4):
        box("Meeting chair",(xx,yy,.45),(.55,.55,.13),green,.1)
        box("Meeting chair back",(xx+(-.24 if xx<4 else .24),yy,.78),(.13,.55,.62),green,.09)
        rod("Meeting chair base",(xx,yy,.08),(xx,yy,.42),.065,dark)
for yy in (.2,1.0,1.6):
    box("Meeting papers",(4.25,yy,.925),(.31,.25,.035),paper,.006)
box("Meeting screen",(4.23,3.30,1.76),(2.15,.12,1.19),dark,.065)
box("Meeting dashboard",(4.23,3.23,1.76),(2.02,.02,1.05),display,.02)
for j in range(6):
    h=.13+j*.09
    box("Dashboard bar",(3.65+j*.19,3.212,1.3+h/2),(.115,.009,h),mint if j%2 else blue,.005)
text("Dashboard label","EDITORIAL REVIEW",(4.23,3.21,2.10),.12,white)
# lounge and library in foreground left
box("Lounge rug",(-3.65,-3.10,.045),(3.9,2.35,.055),carpet,.13)
for j in range(12):
    box("Rug woven stripe",(-3.65,-4.1+j*.18,.076),(3.62,.012,.005),olive,.001)
box("Magazine pedestal",(-.93,-3.05,.48),(.62,.72,.94),green,.055)
for j in range(3):
    box("Magazine stack",(-.93,-3.05,.967+j*.035),(.42,.51,.031),[paper,terra,olive][j],.008)
box("Sofa seat",(-3.7,-3.78,.43),(2.65,.8,.34),linen,.13)
box("Sofa back",(-3.7,-4.10,.85),(2.65,.24,.79),linen,.13)
for x in (-4.94,-2.46):
    box("Sofa arm",(x,-3.77,.67),(.23,.76,.46),linen,.09)
for x,m in [(-4.45,terra),(-3.7,green),(-2.95,olive)]:
    box("Cushion",(x,-3.91,.84),(.43,.19,.4),m,.09)
box("Coffee table",(-3.7,-2.85,.43),(1.45,.65,.12),walnut,.13)
for x in (-4.15,-3.25):
    rod("Coffee table foot",(x,-2.85,.06),(x,-2.85,.37),.06,dark)
box("Book on coffee table",(-3.7,-2.85,.52),(.33,.24,.06),terra,.01)
# Low bookshelf at front-right.
for z in (.19,.67,1.15):
    box("Bookcase shelf",(3.98,-3.86,z),(3.1,.56,.10),walnut)
for x in (2.43,5.53):
    box("Bookcase end",(x,-3.86,.67),(.10,.56,1.20),walnut)
for row,z in enumerate((.25,.73)):
    for i in range(17):
        h=rng.uniform(.22,.39)
        box("Book",(2.64+i*.16,-3.86,z+h/2),(.13,.33,h),rng.choice(shirts+[paper]),.008)
for x,y in [(-5.62,3.9),(-5.60,-1.9),(2.18,3.9),(5.76,-1.8),(1.15,-3.95)]:
    plant(x,y)
# suspended lights represented with actual emissive diffusers
for x,y in [(-2.5,1.8),(.65,1.8),(4.25,.8)]:
    rod("Pendant cable",(x,y,3.45),(x,y,2.78),.018,dark)
    box("Pendant frame",(x,y,2.72),(1.3,.22,.12),dark,.04)
    box("Pendant diffuser",(x,y,2.65),(1.19,.16,.035),glow,.015)
scene=bpy.context.scene
scene.world=bpy.data.worlds.new("Studio atmosphere")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.30,.40,.52,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.45

def area(name,loc,target,power,size,color):
    d=bpy.data.lights.new(name,"AREA"); d.energy=power; d.shape="DISK"; d.size=size; d.color=color
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.location=loc; o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
area("Window daylight",(-5,1,8),(0,0,0),1700,5,(.66,.78,1))
area("Warm key",(5,-6,8),(0,0,0),2200,5,(1,.78,.53))
area("Rim light",(3,7,6),(0,1,0),1800,4,(1,.64,.39))
area("Soft fill",(0,-7,5),(0,0,0),450,5,(.74,.85,1))
for x,y in [(-2.5,1.8),(.65,1.8),(4.25,.8)]:
    area("Pendant pool",(x,y,2.61),(x,y,.1),55,1.0,(1,.62,.29))
# ground only used in render, not exported
ground=box("Studio backdrop",(0,0,-.64),(200,200,.1),mat("Backdrop",(.055,.085,.10),.85),0)
d=bpy.data.cameras.new("Editorial camera"); cam=bpy.data.objects.new("Editorial camera",d)
scene.collection.objects.link(cam); cam.location=(16,-21,14)
cam.rotation_euler=(Vector((0,0,.65))-cam.location).to_track_quat("-Z","Y").to_euler()
d.type="ORTHO"; d.ortho_scale=17.8; scene.camera=cam
scene.render.engine="CYCLES"; scene.cycles.device="CPU"; scene.cycles.samples=48; scene.cycles.use_denoising=True
scene.render.resolution_x=1440; scene.render.resolution_y=1080; scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"; scene.render.filepath=str(out/"office.png")
scene.view_settings.view_transform="AgX"
scene.view_settings.look="AgX - Medium High Contrast"
bpy.ops.wm.save_as_mainfile(filepath=str(out/"office.blend"))
# Convert text to mesh for glTF and include all designed geometry, excluding render stage.
bpy.ops.object.select_all(action="DESELECT")
for obj in list(scene.objects):
    if obj.type=="FONT":
        bpy.context.view_layer.objects.active=obj; obj.select_set(True)
        bpy.ops.object.convert(target="MESH"); bpy.ops.object.select_all(action="DESELECT")
for obj in scene.objects:
    if obj.type=="MESH" and obj!=ground: obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/"office.glb"),export_format="GLB",use_selection=True)
bpy.ops.render.render(write_still=True)
# Close-up looking across the foreground workstation.
cam.location=(2.5,-3.3,2.6)
cam.rotation_euler=(Vector((1.0,.05,1.05))-cam.location).to_track_quat("-Z","Y").to_euler()
d.ortho_scale=3.5
scene.render.resolution_x=1200
scene.render.resolution_y=900
scene.render.filepath=str(out/"character-detail.png")
bpy.ops.render.render(write_still=True)

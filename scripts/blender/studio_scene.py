"""Shared scene preparation for the two Blender office motion builds."""

import json
import math

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.noise import noise_vector


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def open_studio(src):
    """Open the source scene and resolve its twelve staff roots."""
    bpy.ops.wm.open_mainfile(filepath=str(src/"office.blend"))
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    manifest=json.loads((src/"agents.json").read_text(encoding="utf-8"))
    roots={a["id"]:bpy.data.objects[a["node"]] for a in manifest["agents"]}
    require(len(roots)==12,"Missing staff")
    return scene, manifest, roots


def material(name,c,rough=.5,metal=0,emit=0,alpha=1):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,alpha)
    bs=m.node_tree.nodes.get("Principled BSDF")
    for k,v in {"Base Color":(*c,1),"Roughness":rough,"Metallic":metal,"Emission Color":(*c,1),"Emission Strength":emit,"Alpha":alpha}.items():bs.inputs[k].default_value=v
    return m

def texture_material(name,c,kind,rough):
    # Packed sRGB PNG gives the same surface character in Blender and GLB.
    m=material(name,c,rough);n=256;im=bpy.data.images.new(name+" surface",width=n,height=n,alpha=False)
    pixels=[]
    for y in range(n):
        for x in range(n):
            u=x/n;v=y/n
            if kind=="wood":
                grain=.55*math.sin(2*math.pi*(v*13+.16*math.sin(u*10)))+.25*math.sin(2*math.pi*(v*49+.45*math.sin(u*4)))+.20*noise_vector(Vector((u*4,v*85,3)))[0]
                factor=1+.15*grain
            elif kind=="stone":
                factor=1+.13*noise_vector(Vector((u*55,v*55,2)))[0]+.06*math.sin(18*u+7*math.sin(v*8))
            else:
                factor=1+.06*math.sin(x*math.pi/2)*math.sin(y*math.pi/2)+.07*noise_vector(Vector((u*45,v*45,7)))[0]
            pixels.extend([max(0,min(1,q*factor)) for q in c]+[1])
    im.colorspace_settings.name="Non-Color";im.pixels.foreach_set(pixels);im.pack()
    nodes=m.node_tree.nodes;tex=nodes.new("ShaderNodeTexImage");tex.image=im;tex.interpolation="Linear";m.node_tree.links.new(tex.outputs["Color"],nodes["Principled BSDF"].inputs["Base Color"])
    return m

def box(name,loc,size,mat,bevel=.015):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat)
    if bevel:
        b=o.modifiers.new("Soft edge","BEVEL");b.width=bevel;b.segments=3
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o

def text(scene,name,body,loc,size,mat,rot=(math.pi/2,0,0)):
    c=bpy.data.curves.new(name,"FONT");c.body=body;c.size=size;c.align_x="CENTER";c.extrude=.002
    o=bpy.data.objects.new(name,c);scene.collection.objects.link(o);o.location=loc;o.rotation_euler=rot;c.materials.append(mat);return o

def ring(name,loc,radius,minor,mat):
    bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=10,location=loc,major_radius=radius,minor_radius=minor)
    o=bpy.context.object;o.name=name;o.data.materials.append(mat)
    for p in o.data.polygons:p.use_smooth=True
    return o

def export(path,objects,animate=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.hide_set(False);o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_skins=True,export_animations=animate,export_extras=True)

def bbox(objects):
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[o.evaluated_get(dg).matrix_world@Vector(v) for o in objects for v in o.evaluated_get(dg).bound_box]
    return tuple(min(p[i] for p in pts) for i in range(3)),tuple(max(p[i] for p in pts) for i in range(3))

def overlap(a, b):return all(a[0][i]<=b[1][i] and b[0][i]<=a[1][i] for i in range(3))

def tree(o):
    dg=bpy.context.evaluated_depsgraph_get();eo=o.evaluated_get(dg);me=eo.to_mesh()
    try:return BVHTree.FromPolygons([eo.matrix_world@v.co for v in me.vertices],[tuple(f.vertices) for f in me.polygons],all_triangles=False)
    finally:eo.to_mesh_clear()

def decorate_studio(scene, roots, out):
    """Update only environment materials and geometry, then export the room."""
    character_objects={o for r in roots.values() for o in [r,*r.children_recursive]}
    env=[o for o in scene.objects if o not in character_objects and o.type=="MESH" and not o.name.startswith("Render backdrop")]
    # Keep all character materials untouched; assign new environment-only materials.
    wood=texture_material("Studio | American walnut",(.24,.105,.045),"wood",.37)
    oak=texture_material("Studio | honey oak",(.44,.28,.145),"wood",.48)
    stone=texture_material("Studio | honed ivory travertine",(.48,.43,.34),"stone",.56)
    sage=texture_material("Studio | sage upholstery",(.13,.23,.16),"fabric",.86)
    cream=texture_material("Studio | boucle",(.65,.56,.43),"fabric",.88)
    rug=texture_material("Studio | woven moss",(.115,.17,.115),"fabric",.95)
    plaster=material("Studio | warm plaster",(.51,.45,.36),.84)
    graphite=material("Studio | anodized bronze-black",(.026,.038,.035),.37,.46)
    brass=material("Studio | brushed champagne",(.54,.32,.13),.32,.66)
    led=material("Studio | warm indirect LED",(.95,.53,.20),.36,0,2.0)
    screen=material("Studio | editorial display",(.014,.047,.036),.33,0,.32)
    window=material("Studio | daylight sky",(.36,.53,.64),.76,0,.38)
    glass=material("Studio | clear meeting glass",(.55,.73,.65),.12,0,0,.22)
    paper=material("Studio | warm sign lettering",(.83,.75,.57),.5,0,.35)
    palette={"Walnut":wood,"Limestone":stone,"Honed terrazzo":stone,"Warm plaster":plaster,"Graphite":graphite,"Forest textile":sage,"Olive textile":sage,"Ivory fabric":cream,"Woven blue green":rug,"Cognac leather":sage,"Brushed brass":brass,"Warm light":led,"Screen dark blue":screen,"Tinted glass":glass,"Window dusk":window}
    changed=0
    for o in env:
        for slot in o.material_slots:
            old=slot.material
            if old is None:continue
            name=old.name.split(".")[0]
            replacement=oak if name.startswith("Oak plank") else palette.get(name)
            if replacement:slot.material=replacement;changed+=1
    new_objects = []
    def add(*args,**kwargs):
        o=box(*args,**kwargs);new_objects.append(o);return o
    # Architectural shell: rear wall and mullions, slatted branding feature,
    # narrow overhead soffit (open cutaway, never cover the whole office).
    for y in [-1.15+i*.13 for i in range(43)]:
        add("Walnut acoustic batten",(-7.365,y,1.99),(.065,.055,2.48),wood,.008)
    add("Brand sage panel",(-7.28,1.02,2.04),(.10,2.44,1.45),sage,.09)
    new_objects.append(text(scene,"Editorial studio branding","EDITORIAL STUDIO",(-7.218,1.02,2.39),.105,paper,(math.pi/2,0,math.pi/2)))
    new_objects.append(text(scene,"AI Writing Office branding","AI Writing Office",(-7.218,1.02,2.10),.21,paper,(math.pi/2,0,math.pi/2)))
    new_objects.append(text(scene,"Editorial branding subtitle","RESEARCH  /  WRITE  /  EDIT",(-7.218,1.02,1.83),.074,paper,(math.pi/2,0,math.pi/2)))
    for z in (1.32,2.76):
        add("Brand cove light",(-7.215,1.02,z),(.025,2.33,.025),led,.008)
    for x in [-7.25+i*.26 for i in range(56)]:
        add("Rear ceiling walnut fin",(x,4.92,3.20),(.075,.60,.12),wood,.008)
    add("Rear ceiling fascia",(0,4.61,3.22),(14.8,.15,.15),wood,.025)
    add("Rear indirect light",(0,4.53,3.14),(14.7,.038,.027),led,.006)
    for x in (-7.50,7.50):
        add("Platform side light",(x,0,-.105),(.025,10.55,.025),led,.008)
    add("Platform front light",(0,-5.32,-.105),(14.98,.027,.027),led,.008)
    # Update the original workstations in their own coordinate spaces.
    stations=[o for o in scene.objects if o.type=="EMPTY" and o.name.startswith("Station_")]
    for st in stations:
        # A thin glow strip below the work surface, and a warm metal desk edge.
        for name,local,size,mat in [("Desk underglow",(0,.22,.795),(1.52,.025,.018),led),("Desk bronze lip",(0,.185,.862),(1.60,.018,.022),brass)]:
            o=add(name,(0,0,0),size,mat,.006);o.parent=st;o.matrix_parent_inverse=Matrix.Identity(4);o.location=local
    # Replace blocky table lighting with a double suspended ring over meeting.
    for radius,z in ((.77,2.69),(.58,2.64)):
        new_objects.append(ring("Meeting pendant frame",(4.62,2.66,z),radius,.027,brass))
        new_objects.append(ring("Meeting pendant diffuser",(4.62,2.66,z-.032),radius,.014,led))
    for x,y in [(-4.8,2.8),(-.8,2.8),(-4.9,-2.8),(-.1,-2.8)]:
        new_objects.append(ring("Workzone pendant accent",(x,y,2.79),.36,.018,led))
    # Accent the actual existing bookshelf; no new obstacle in walking lanes.
    for o in list(scene.objects):
        if o.type=="EMPTY" and o.name.startswith("Library shelf"):
            for z in (.61,1.13,1.65,2.18):
                q=add("Shelf warm LED",(0,0,0),(3.10,.025,.018),led,.004);q.parent=o;q.matrix_parent_inverse=Matrix.Identity(4);q.location=(0,-.23,z)
    # Warmer indirect illumination in the Blender scene. Web has a separate PBR rig.
    for o in scene.objects:
        if o.type=="LIGHT" and o.data.type=="AREA":
            o.data.energy*=.74
            if "Cool" not in o.name:o.data.color=(1,.84,.65)
    scene.world.use_nodes=True;bg=scene.world.node_tree.nodes.get("Background")
    if bg:bg.inputs[0].default_value=(.38,.46,.57,1);bg.inputs[1].default_value=.31
    # Export geometry once, with all legacy people excluded.
    bpy.context.view_layer.update()
    for o in list(scene.objects):
        if o.type in ("FONT","CURVE") and o not in character_objects:
            bpy.ops.object.select_all(action="DESELECT");bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.convert(target="MESH")
    env=[o for o in scene.objects if o not in character_objects and o.type in ("MESH","EMPTY") and not o.name.startswith("Render backdrop") and not o.name.startswith("Icosphere")]
    export(out/"office.glb",env)
    return env, changed, len(new_objects)


def make_collision_checker(env):
    """Cache the environment bounds and return the per-pose checker."""
    floor=("oak strip","stone slab","floating plinth","central corridor","brass inlay","rug","zone marker","zone label","platform")
    obstacles=[]
    for o in env:
        if o.type!="MESH" or any(k in o.name.lower() for k in floor):continue
        bb=bbox([o])
        if bb[1][2]>.13 and bb[0][2]<2.15:obstacles.append((o.name,bb,tree(o)))
    def collision(meshes,other,seated=False):
        bb=bbox(meshes)
        near=[(n,b,t) for n,b,t in obstacles+other if overlap(bb,b) and not(seated and n.lower().startswith("seat cushion"))]
        for o in meshes:
            b=bbox([o]);pot=[(n,t) for n,q,t in near if overlap(b,q)]
            if not pot:continue
            t=tree(o)
            for n,k in pot:
                if t.overlap(k):return o.name+" / "+n
        return None
    return collision


def prepare_staff(roots):
    """Snapshot each rig and cache the other agents' standing geometry."""
    staff={}
    for aid,root in roots.items():
        rigs=[o for o in root.children_recursive if o.type=="ARMATURE"];require(len(rigs)==1 and len(rigs[0].data.bones)==53,"Rig "+aid)
        rig=rigs[0];meshes=[o for o in root.children_recursive if o.type=="MESH" and any(m.type=="ARMATURE" and m.object==rig for m in o.modifiers)]
        require(len(meshes)==9,"Skin "+aid)
        # Snapshot evaluated standing pose, detach previous animation.
        pose={b.name:b.matrix_basis.copy() for b in rig.pose.bones};rig.animation_data_clear();root.animation_data_clear()
        for b in rig.pose.bones:b.matrix_basis=pose[b.name]
        staff[aid]=(root,rig,meshes,pose,root.location.copy(),root.rotation_euler.copy())
    bpy.context.view_layer.update()
    static={aid:[(o.name,bbox([o]),tree(o)) for o in v[2]] for aid,v in staff.items()}
    return staff, static

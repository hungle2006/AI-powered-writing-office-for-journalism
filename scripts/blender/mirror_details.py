"""Blender-built, bone-local tailoring details, without re-exporting accepted rigs.

Input: decoded baseline GLBs + original glTF JSON in build/mirror/input.
Output: small accessory GLBs, source .blend, measured placement report and renders.
The original body, skin weights, corrective shapes and animation bytes stay intact.
"""
import bpy, json, math, sys
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'build/mirror/input'; OUT=ROOT/'web/vercel-office/public/details'
QA=ROOT/'build/mirror'; OUT.mkdir(parents=True,exist_ok=True)
C=Matrix.Rotation(-math.pi/2,4,'X')
report=[]

def material(name,color,metal=0,rough=.4):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    s=m.node_tree.nodes.get('Principled BSDF');s.inputs['Base Color'].default_value=(*color,1)
    s.inputs['Metallic'].default_value=metal;s.inputs['Roughness'].default_value=rough
    return m

def curve(name,points,radius,mat):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=1
    c.bevel_depth=radius;c.bevel_resolution=2
    s=c.splines.new('POLY');s.points.add(len(points)-1)
    for p,v in zip(s.points,points):p.co=(*v,1)
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.data.materials.append(mat)
    bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.convert(target='MESH');o.select_set(False)
    return o

def sphere(name,p,scale,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=p)
    o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(mat)
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    for face in o.data.polygons:face.use_smooth=True
    o.select_set(False);return o

def raw_joint_matrix(doc,name):
    nodes=doc['nodes'];parents={c:i for i,n in enumerate(nodes) for c in n.get('children',[])}
    idx=next(i for i,n in enumerate(nodes) if n['name']==name)
    def local(i):
        n=nodes[i];t=Vector(n.get('translation',[0,0,0]));q=n.get('rotation',[0,0,0,1])
        return Matrix.LocRotScale(t,Quaternion((q[3],q[0],q[1],q[2])),Vector(n.get('scale',[1,1,1])))
    w=local(idx)
    while idx in parents:
        idx=parents[idx]
        if nodes[idx]['name'].startswith('Agent_'):break
        w=local(idx)@w
    return w

def build(person,index):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SRC/(person+'.glb')))
    rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
    agent=next(o for o in bpy.data.objects if o.name.startswith('Agent_'))
    agent.location=(0,0,0);agent.rotation_euler=(0,0,0);agent.scale=(1,1,1)
    rig.animation_data_clear();rig.data.pose_position='REST'
    bpy.context.view_layer.update()
    doc=json.loads((SRC/(person+'.gltf')).read_text(encoding="utf-8"))
    chrome=material('Mirror | polished palladium',(.58,.67,.79),.92,.2)
    dark=material('Mirror | graphite enamel',(.018,.03,.052),.5,.28)
    accent=material('Mirror | personal enamel',[(.04,.21,.44),(.05,.28,.23),(.32,.07,.12),(.25,.14,.4)][index%4],.35,.28)
    thread=material('Mirror | tailored stitch',(.23,.28,.36),.05,.76)
    all_details=[];groups={};placement=[]
    def add(o,bone):
        all_details.append(o);groups.setdefault(bone,[]).append(o)
    # Character-specific fitted frames, based on each source eye mesh.
    eye=next(o for o in bpy.data.objects if o.type=='MESH' and o.get('MhObjectType')=='Eyes')
    eye_points=[v.co for v in eye.data.vertices]
    eye_z=sum(v.z for v in eye_points)/len(eye_points)
    eye_y=min(v.y for v in eye_points)-.006
    half=max(abs(v.x) for v in eye_points)*.61
    has_frames=person in {'atlas','leo','noah','eva','oliver','hugo'}
    if has_frames:
        for side in [-1,1]:
            center=half*side;rx=half*.77;rz=rx*(.70 if index%2 else .81)
            points=[]
            for k in range(65):
                a=2*math.pi*k/64
                if index%2:x=math.copysign(abs(math.cos(a))**.72,math.cos(a));z=math.copysign(abs(math.sin(a))**.72,math.sin(a))
                else:x,z=math.cos(a),math.sin(a)
                points.append((center+rx*x,eye_y,eye_z+rz*z))
            add(curve(person+' | optical rim',points,.00115,chrome if index%3 else dark),'head')
            outer=side*(half+rx)
            add(curve(person+' | temple hinge',[(outer,eye_y,eye_z+.002),(outer*1.16,eye_y+.038,eye_z+.003),(outer*1.12,eye_y+.075,eye_z-.010)],.0012,dark),'head')
        add(curve(person+' | nose bridge',[(-half*.24,eye_y,eye_z+.004),(0,eye_y-.002,eye_z+.008),(half*.24,eye_y,eye_z+.004)],.00105,chrome),'head')
    # Fit every pin and stitch to the actual clothing surface by ray cast.
    clothes=[o for o in bpy.data.objects if o.type=='MESH' and o.get('MhObjectType')=='Clothes' and 'shoe' not in o.name]
    jacket=max(clothes,key=lambda o:len(o.data.vertices))
    tree=BVHTree.FromPolygons([v.co for v in jacket.data.vertices],[p.vertices[:] for p in jacket.data.polygons])
    chest=rig.data.bones['spine_03'];z0=chest.tail_local.z-.055
    def surface(x,z,offset=.0025):
        hit=tree.ray_cast(Vector((x,-1,z)),Vector((0,1,0)),2)
        if hit[0] is None:return None
        p=hit[0];placement.append({'part':'tailoring','clearance_m':offset});return Vector((p.x,p.y-offset,p.z))
    pin=surface(-.068,z0)
    if pin:
        add(sphere(person+' | lapel pin bezel',pin,(.0065,.0023,.0065),chrome),'spine_03')
        add(sphere(person+' | lapel enamel',pin+Vector((0,-.002,0)),(.0045,.0011,.0045),accent),'spine_03')
    for k in range(3):
        p=surface(.008,z0-.075-k*.041)
        if p:
            add(sphere(person+' | tailored button '+str(k),p,(.0037,.0017,.0037),dark),'spine_03')
            for dx in [-.001,.001]:
                add(sphere(person+' | button thread',p+Vector((dx,-.0014,0)),(.0005,.0005,.0013),thread),'spine_03')
    # A short welt with individual stitch lengths, following the fitted surface.
    for k in range(9):
        x=.038+k*.0045;p=surface(x,z0-.025,.0018);q=surface(x+.002,z0-.025,.0018)
        if p and q:add(curve(person+' | welt stitch '+str(k),[p,q],.00038,thread),'spine_03')
    # Save source meshes with actual bone deformation for native Blender playback.
    for bone,objects in groups.items():
        for o in objects:
            o.parent=rig;g=o.vertex_groups.new(name=bone);g.add(list(range(len(o.data.vertices))),1,'REPLACE')
            mod=o.modifiers.new('Follow original skeleton','ARMATURE');mod.object=rig
    rig.data.pose_position='POSE'
    bpy.ops.wm.save_as_mainfile(filepath=str(QA/(person+'-detail.blend')))
    # Export a compact bone-local companion. Derive basis from original glTF,
    # rather than assuming Blender's display-bone orientation matches glTF.
    bpy.ops.object.select_all(action='DESELECT')
    export_objects=[]
    for bone,objects in groups.items():
        transform=C.inverted()@raw_joint_matrix(doc,bone).inverted()@C
        for o in objects:
            cp=o.copy();cp.data=o.data.copy();cp.parent=None;cp.modifiers.clear();cp.matrix_world=Matrix.Identity(4)
            cp.data.transform(transform);bpy.context.collection.objects.link(cp);cp['attachBone']=bone
            cp.select_set(True);export_objects.append(cp)
    merged=[];by_bone={bone:[o for o in export_objects if o['attachBone']==bone] for bone in groups}
    for bone in groups:
        bpy.ops.object.select_all(action='DESELECT')
        selected=by_bone[bone]
        for o in selected:o.select_set(True)
        bpy.context.view_layer.objects.active=selected[0];bpy.ops.object.join()
        o=bpy.context.object;o.name=person+' | '+bone+' tailoring';o['attachBone']=bone
        slots=list(o.data.materials);unique=list(dict.fromkeys(slots))
        indices=[unique.index(slots[p.material_index]) for p in o.data.polygons]
        o.data.materials.clear()
        for m in unique:o.data.materials.append(m)
        for p,i in zip(o.data.polygons,indices):p.material_index=i
        merged.append(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in merged:o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(person+'.glb')),export_format='GLB',use_selection=True,export_animations=False,export_extras=True)
    tris=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in merged)
    report.append({'id':person,'detail_meshes':len(all_details),'triangles':tris,'bytes':(OUT/(person+'.glb')).stat().st_size,'optical_frames':has_frames,'surface_samples':len(placement),'minimum_tailoring_clearance_m':min((p['clearance_m'] for p in placement),default=None)})
    print('MIRROR_DETAIL',json.dumps(report[-1]),flush=True)

people=[a['id'] for a in json.loads((ROOT/'web/vercel-office/public/agents.json').read_text(encoding="utf-8"))['agents']]
for i,person in enumerate(people):build(person,i)
(QA/'details-report.json').write_text(json.dumps(report,indent=2))

"""Native Blender verification of the same palette and bone-local web details."""
import bpy,json,math
from pathlib import Path
from mathutils import Vector,Matrix

ROOT=Path(__file__).resolve().parents[2];QA=ROOT/'build/mirror';SRC=QA/'input'
palette=json.loads((Path(__file__).with_name('mirror_palette.json')).read_text(encoding="utf-8"))
C=Matrix.Rotation(-math.pi/2,4,'X')

def joint(doc,name):
    from mathutils import Quaternion
    nodes=doc['nodes'];parents={c:i for i,n in enumerate(nodes) for c in n.get('children',[])}
    i=next(i for i,n in enumerate(nodes) if n['name']==name)
    def local(i):
        n=nodes[i];q=n.get('rotation',[0,0,0,1])
        return Matrix.LocRotScale(Vector(n.get('translation',[0,0,0])),Quaternion((q[3],*q[:3])),Vector(n.get('scale',[1,1,1])))
    w=local(i)
    while i in parents:
        i=parents[i]
        if nodes[i]['name'].startswith('Agent_'):break
        w=local(i)@w
    return w

def polish():
    for m in bpy.data.materials:
        if not m.use_nodes:continue
        s=m.node_tree.nodes.get('Principled BSDF')
        if not s:continue
        for name,p in palette.items():
            if name in m.name:
                s.inputs['Base Color'].default_value=p['color'];s.inputs['Metallic'].default_value=p['metal'];s.inputs['Roughness'].default_value=p['rough']
                s.inputs['Coat Weight'].default_value=p.get('coat',0)
                if 'emission' in p:s.inputs['Emission Color'].default_value=(*p['emission'],1)
        if 'elegantsuit' in m.name:s.inputs['Roughness'].default_value=.83;s.inputs['Sheen Weight'].default_value=.22
        if 'shoes' in m.name:s.inputs['Roughness'].default_value=.36;s.inputs['Coat Weight'].default_value=.22

def look(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,p,energy,size,color,target=(0,0,0)):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=p;look(o,target)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SRC/'office-mirror.glb'))
people=json.loads((ROOT/'web/vercel-office/public/agents.json').read_text(encoding="utf-8"))['agents']
for person in people:
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(SRC/(person['id']+'.glb')))
    objects=set(bpy.data.objects)-before;rig=next(o for o in objects if o.type=='ARMATURE')
    doc=json.loads((SRC/(person['id']+'.gltf')).read_text(encoding="utf-8"))
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(ROOT/'web/vercel-office/public/details'/(person['id']+'.glb')))
    for o in set(bpy.data.objects)-before:
        if o.type!='MESH':continue
        bone=o.get('attachBone');assert bone in rig.data.bones,bone
        # The GLB's bone-local points are converted back to source-rest positions.
        o.data.transform(C.inverted()@joint(doc,bone)@C)
        o.matrix_world=Matrix.Identity(4);o.parent=rig
        g=o.vertex_groups.new(name=bone);g.add(list(range(len(o.data.vertices))),1,'REPLACE')
        mod=o.modifiers.new('Original bone attachment','ARMATURE');mod.object=rig
polish()
scene=bpy.context.scene;scene.frame_set(1)
scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=False
scene.world=bpy.data.worlds.new('Mirror Studio daylight');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.17,.23,.34,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.55
scene.view_settings.view_transform='AgX'
area('Main softbox',(2,-6,13),2800,11,(.8,.88,1))
area('Window rim',(-7,3,9),2400,9,(.65,.79,1))
area('Warm editorial fill',(8,4,8),1700,8,(1,.88,.73))
data=bpy.data.cameras.new('Overview');camera=bpy.data.objects.new('Overview',data);bpy.context.collection.objects.link(camera)
camera.location=(19,-24,21);look(camera,(0,0,.7));data.type='ORTHO';data.ortho_scale=25.5;scene.camera=camera
scene.render.resolution_x=1440;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
bpy.ops.wm.save_as_mainfile(filepath=str(QA/'mirror-office.blend'))
scene.render.filepath=str(QA/'mirror-office.png');bpy.ops.render.render(write_still=True)
# Portrait renders use the same native rig, pose and bone-following companion.
for name in ['atlas','sofia']:
    root=next(o for o in bpy.data.objects if o.name=='Agent_'+name.capitalize())
    rig=next(o for o in root.children_recursive if o.type=='ARMATURE')
    p=rig.matrix_world@rig.pose.bones['head'].head
    f=root.matrix_world.to_quaternion()@Vector((0,-1,0))
    camera.location=p+f*1.0+Vector((.12,0,.04));look(camera,p+Vector((0,0,-.12)))
    data.type='PERSP';data.lens=58
    scene.render.resolution_x=720;scene.render.resolution_y=900
    scene.render.filepath=str(QA/(name+'-portrait.png'));bpy.ops.render.render(write_still=True)

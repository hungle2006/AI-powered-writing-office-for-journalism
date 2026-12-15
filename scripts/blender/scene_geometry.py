"""Shared Blender geometry and material helpers for the hero and office builders."""

import math

import bpy
from mathutils import Vector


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

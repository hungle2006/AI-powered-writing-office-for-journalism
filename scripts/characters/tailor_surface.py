"""Sculpt and color the existing garment surface: no added lapel polygons."""
import math
import bpy
from mathutils import Vector

def smoothstep(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)

def band(x,z):
    # Normalized source units (rest height = 4.845). Smooth ends; no edge discontinuity.
    if not 3.37<z<3.99:return 0.
    u=(z-3.37)/.62
    path=.20+.09*math.sin(math.pi*u)-.055*u
    envelope=smoothstep((z-3.37)/.10)*smoothstep((3.99-z)/.12)
    return envelope*math.exp(-((abs(x)-path)/.048)**2)

def refine_garment(obj):
    me=obj.data;pts=[obj.matrix_world@v.co for v in me.vertices]
    lo=min(p.z for p in pts);height=max(p.z for p in pts)-lo;scale=height/4.845
    center=(max(p.x for p in pts)+min(p.x for p in pts))/2
    shirt={i for i,m in enumerate(me.materials) if m and m.name.split(".")[0]=="Shirt"}
    if not shirt:raise ValueError("Shirt material missing")
    use=[set() for _ in me.vertices]
    for f in me.polygons:
        for i in f.vertices:use[i].add(f.material_index)
    # A fold is carved on the original garment. Boundary vertices are pinned.
    inv=obj.matrix_world.to_3x3().inverted();normal_matrix=inv.transposed()
    values=[];moved=0;max_move=0.
    for vert,p in zip(me.vertices,pts):
        x=(p.x-center)/scale;z=(p.z-lo)/scale;y=p.y/scale
        front=smoothstep((-y-.025)/.12)
        b=band(x,z)*front
        if use[vert.index] and use[vert.index]<=shirt and b>.015:
            n=(normal_matrix@vert.normal).normalized()
            delta=.0012*height*b
            vert.co+=inv@(n*delta);moved+=1;max_move=max(max_move,delta)
        values.append(b)
    me.update()
    # Smooth tonal variation is embedded into the garment's own vertex colors.
    # No detached surfaces, no depth discontinuity, no collar intersection.
    colors=me.color_attributes.new(name="TailoringColor",type="FLOAT_COLOR",domain="CORNER")
    for i,loop in enumerate(me.loops):
        b=values[loop.vertex_index];base=(.043,.115,.095)
        c=tuple(x*(1-.22*b) for x in base)
        colors.data[i].color=(*c,1)
    for i in shirt:
        mat=me.materials[i];nodes=mat.node_tree.nodes;links=mat.node_tree.links
        bs=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
        for link in list(bs.inputs["Base Color"].links):links.remove(link)
        color=nodes.new("ShaderNodeVertexColor");color.layer_name=colors.name
        links.new(color.outputs["Color"],bs.inputs["Base Color"])
    me.color_attributes.active_color=colors
    me.calc_loop_triangles()
    if moved==0:raise ValueError("No garment vertices matched fold region")
    return {"surface_vertices_adjusted":moved,"max_displacement_ratio":max_move/height,"triangles":len(me.loop_triangles),"added_garment_faces":0,"seam_vertices_pinned":True,"method":"existing garment mesh and corner color"}

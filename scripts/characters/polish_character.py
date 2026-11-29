"""Atlas v0.8: topology refinement of the licensed rig, not a replacement body."""
import math, json, random
import bpy
from mathutils import Vector

def bounds(obj):
    pts=[obj.matrix_world@v.co for v in obj.data.vertices]
    return [min(p[i] for p in pts) for i in range(3)],[max(p[i] for p in pts) for i in range(3)]

def normalize(obj,rigs):
    names={b.name for r in rigs for b in r.data.bones if b.use_deform}
    groups={g.index:g for g in obj.vertex_groups if g.name in names}
    for vertex in obj.data.vertices:
        values=sorted(((g.group,g.weight) for g in vertex.groups if g.group in groups and g.weight>1e-8),key=lambda a:a[1],reverse=True)
        if not values: raise RuntimeError("Unweighted refined vertex "+str(vertex.index))
        chosen=values[:4];total=sum(w for _,w in chosen)
        for i,_ in values: groups[i].remove([vertex.index])
        for i,w in chosen: groups[i].add([vertex.index],w/total,"REPLACE")

def apply_first(obj,mod):
    bpy.ops.object.select_all(action="DESELECT");obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    while obj.modifiers.find(mod.name)>0: bpy.ops.object.modifier_move_up(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)

def texture(name,color,kind):
    # Original packed tile, not a borrowed texture. Subtle variation, preserves UVs.
    size=128;rng=random.Random(18);pixels=[]
    for y in range(size):
        for x in range(size):
            if kind=="fabric": d=.025*math.sin(x*math.tau/4)*math.sin(y*math.tau/4)+rng.uniform(-.014,.014)
            elif kind=="hair": d=.045*math.sin((x+.16*y)*math.tau/8)+rng.uniform(-.012,.012)
            else: d=rng.uniform(-.008,.008)
            # Image is tagged sRGB; convert linear source palette to sRGB.
            pixels.extend([max(0,min(1,(max(0,c*(1+d))**(1/2.2)))) for c in color[:3]]+[1])
    image=bpy.data.images.new(name,width=size,height=size,alpha=False)
    image.colorspace_settings.name="sRGB";image.pixels.foreach_set(pixels);image.update()
    image.pack();return image

def finish_materials():
    palette={
        "Shirt":((.043,.115,.095,1),.83,"fabric"),
        "Pants":((.027,.034,.045,1),.77,"fabric"),
        "Skin":((.32,.185,.093,1),.58,None),
        "Hair":((.051,.025,.012,1),.65,"hair"),
        "Eyes":((.025,.018,.012,1),.34,None),
        "Details":((.70,.69,.62,1),.83,"fabric"),
        "TieTexture":((.69,.70,.66,1),.84,"fabric")}
    report=[]
    for m in bpy.data.materials:
        key=m.name.split(".")[0]
        if key not in palette or not m.use_nodes:continue
        color,rough,kind=palette[key];nodes=m.node_tree.nodes;links=m.node_tree.links
        bs=next((n for n in nodes if n.type=="BSDF_PRINCIPLED"),None)
        if bs is None:continue
        # Source materials were 0.4 metallic even on skin/hair. Correct dielectric response.
        for socket in ("Base Color","Metallic","Roughness"):
            for link in list(bs.inputs[socket].links):links.remove(link)
        bs.inputs["Base Color"].default_value=color;bs.inputs["Metallic"].default_value=0
        bs.inputs["Roughness"].default_value=rough;m.diffuse_color=color
        if key=="Skin":bs.inputs["Subsurface Weight"].default_value=.035
        if kind:
            tex=nodes.new("ShaderNodeTexImage");tex.image=texture("Atlas "+key+" detail",color,kind);tex.extension="REPEAT"
            uv=nodes.new("ShaderNodeTexCoord");links.new(uv.outputs["UV"],tex.inputs["Vector"])
            links.new(tex.outputs["Color"],bs.inputs["Base Color"])
        report.append({"material":key,"metallic":0,"roughness":rough,"packed_texture":bool(kind)})
    return report

def refine(weighted,rigs):
    result=[]
    for obj in weighted:
        if obj.data.shape_keys:raise RuntimeError("Unexpected shape keys; subdivision requires review")
        before=bounds(obj);n0=len(obj.data.vertices);obj.data.calc_loop_triangles();t0=len(obj.data.loop_triangles)
        # Merge split glTF vertices only at practically identical local positions.
        # Asset is scaled 100x, so this threshold is microscopic in world units.
        weld=obj.modifiers.new("Join coincident source vertices","WELD");weld.merge_threshold=1e-7
        apply_first(obj,weld)
        # Recover quads where the source triangulation permits it; retain UV/material seams.
        bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.tris_convert_to_quads(face_threshold=math.radians(25),shape_threshold=math.radians(25),uvs=True,materials=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh=obj.data
        # Preserve material boundaries and hard edges: eyes, cuffs, shoe soles, hairline.
        edge_faces={}
        for face in mesh.polygons:
            for key in face.edge_keys:edge_faces.setdefault(tuple(sorted(key)),[]).append(face)
        crease=mesh.attributes.get("crease_edge") or mesh.attributes.new("crease_edge","FLOAT","EDGE")
        for edge in mesh.edges:
            adjacent=edge_faces.get(tuple(sorted(edge.vertices)),[])
            if len(adjacent)!=2: value=.75
            elif adjacent[0].material_index!=adjacent[1].material_index:value=.72
            elif adjacent[0].normal.angle(adjacent[1].normal,0)>math.radians(65):value=.48
            else:value=0.
            crease.data[edge.index].value=value
        sub=obj.modifiers.new("Rig-preserving surface refinement","SUBSURF");sub.levels=1;sub.render_levels=1
        apply_first(obj,sub)
        # Refine scalp silhouette with very small directional relief. Never modify beard/skin seam.
        mesh=obj.data;mesh.update()
        used=[set() for _ in mesh.vertices]
        for face in mesh.polygons:
            for i in face.vertices:used[i].add(face.material_index)
        hair_ids={i for i,m in enumerate(mesh.materials) if m and m.name.split(".")[0]=="Hair"}
        hair_vertices=[vertex for vertex in mesh.vertices if used[vertex.index] and used[vertex.index]<=hair_ids]
        count=0
        if hair_vertices:
            world=[obj.matrix_world@vertex.co for vertex in hair_vertices]
            ztop=max(p.z for p in world);zbottom=min(p.z for p in world)
            cx=sum(p.x for p in world)/len(world);cy=sum(p.y for p in world)/len(world)
            extent=max(before[1][2]-before[0][2],1e-8);inv=obj.matrix_world.to_3x3().inverted()
            for vertex,p in zip(hair_vertices,world):
                if p.z<zbottom+.60*(ztop-zbottom):continue
                angle=math.atan2(p.y-cy,p.x-cx)
                wave=math.sin(9*angle+5*(p.z-zbottom)/max(ztop-zbottom,1e-8))
                normal=(obj.matrix_world.to_3x3().inverted().transposed()@vertex.normal).normalized()
                vertex.co+=inv@(normal*(.0007*extent*wave));count+=1
        mesh.update()
        for poly in mesh.polygons:poly.use_smooth=True
        normalize(obj,rigs)
        after=bounds(obj);mesh.calc_loop_triangles()
        height=max(before[1][2]-before[0][2],1e-8)
        drift=max(abs(after[k][i]-before[k][i]) for k in (0,1) for i in range(3))/height
        if drift>.045:raise RuntimeError("Rest silhouette drift exceeds 4.5%: "+str(drift))
        result.append({"mesh":obj.name,"vertices_before":n0,"vertices_after":len(mesh.vertices),"triangles_before":t0,"triangles_after":len(mesh.loop_triangles),"rest_bounds_drift_ratio":drift,"scalp_vertices_refined":count})
    return {"version":"0.8.0","mesh_refinement":result,"materials":finish_materials(),"new_finger_topology":False,"new_face_topology":False,"visual_approval":False}

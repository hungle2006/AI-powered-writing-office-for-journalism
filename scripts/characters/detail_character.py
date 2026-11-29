"""Detailed region-specific finishing for the pinned Quaternius Atlas asset.
Rest-space coordinates derived from source geometry inspection, scaled by height.
Surface-projected details inherit actual base skin weights, not static accessories.
"""
import bpy,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

def material(name,color,rough):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1);bs.inputs["Metallic"].default_value=0
    bs.inputs["Roughness"].default_value=rough
    return m

def finish(obj,rig):
    mesh=obj.data;pts=[obj.matrix_world@v.co for v in mesh.vertices]
    low=min(p.z for p in pts);high=max(p.z for p in pts);height=high-low
    if height<=0:raise ValueError("Invalid source dimensions")
    scale=height/4.845
    cx=(min(p.x for p in pts)+max(p.x for p in pts))/2
    original={i:m.name.split(".")[0] for i,m in enumerate(mesh.materials) if m}
    # Separate shoe leather from eyeballs, scalp from facial hair, and lip region.
    sclera=material("Eye porcelain",(.61,.59,.53),.38)
    shoe=material("Leather upper",(.035,.029,.024),.51)
    sole=material("Leather sole",(.019,.017,.016),.79)
    beard=material("Beard chestnut",(.065,.035,.021),.82)
    lip=material("Lip natural",(.24,.102,.072),.64)
    mats=[sclera,shoe,sole,beard,lip]
    ids={}
    for mat in mats:
        mesh.materials.append(mat);ids[mat.name]=len(mesh.materials)-1
    counts={}
    for face in mesh.polygons:
        name=original.get(face.material_index,"");p=sum((pts[i] for i in face.vertices),Vector())/len(face.vertices)
        z=(p.z-low)/scale; y=p.y/scale
        target=None
        if name=="Eyes":
            target=sclera if z>4.2 else (sole if z<.045 else shoe)
        elif name=="Hair" and z<4.40 and y<-.035:target=beard
        elif name=="Skin" and 4.235<z<4.275 and abs((p.x-cx)/scale)<.085 and y<-.205:target=lip
        if target:
            face.material_index=ids[target.name];counts[target.name]=counts.get(target.name,0)+1
    # Build independent ray trees using original material assignments before
    # region split, reconstructed from the original face material or target.
    reverse={ids[sclera.name]:"Eyes",ids[shoe.name]:"Eyes",ids[sole.name]:"Eyes",ids[beard.name]:"Hair",ids[lip.name]:"Skin"}
    def tree(names):
        faces=[tuple(f.vertices) for f in mesh.polygons if original.get(f.material_index,reverse.get(f.material_index,"")) in names]
        return BVHTree.FromPolygons(pts,faces,all_triangles=False)
    eye_tree=tree({"Eyes"});hair_tree=tree({"Hair"});cloth_tree=tree({"Shirt","TieTexture","Details"});skin_tree=tree({"Skin"})
    kd=KDTree(len(pts))
    for i,p in enumerate(pts):kd.insert(p,i)
    kd.balance()
    verts=[];faces=[];material_indices=[];weights=[];detail_mats=[];stats={}
    def register(mat):
        if mat not in detail_mats:detail_mats.append(mat)
        return detail_mats.index(mat)
    def project(x,z,tree,offset):
        pos,n,idx,dist=tree.ray_cast(Vector((cx+x*scale,-height*2,low+z*scale)),Vector((0,1,0)),height*4)
        if pos is None:return None
        return pos+Vector((0,-offset*scale,0))
    def add(p):
        _,idx,_=kd.find(p)
        ws=[(g.group,g.weight) for g in mesh.vertices[idx].groups if g.weight>1e-7]
        if not ws:raise ValueError("No detail skin weights")
        weights.append(ws);verts.append(tuple(p));return len(verts)-1
    def patch(label,points,triangles,tree,mat,offset):
        pp=[project(x,z,tree,offset) for x,z in points]
        if any(p is None for p in pp):return False
        vi=[add(p) for p in pp];mi=register(mat)
        for t in triangles:
            faces.append(tuple(vi[i] for i in t));material_indices.append(mi)
        stats[label]=stats.get(label,0)+len(triangles);return True
    def ribbon(label,path,width,tree,mat,offset):
        # Densely sample each segment to track the underlying surface.
        for a,b in zip(path,path[1:]):
            dx=b[0]-a[0];dz=b[1]-a[1];length=math.hypot(dx,dz)
            if length<1e-8:continue
            ux=-dz/length*width/2;uz=dx/length*width/2
            steps=max(2,math.ceil(length/.025))
            for j in range(steps):
                p=(a[0]+dx*j/steps,a[1]+dz*j/steps)
                q=(a[0]+dx*(j+1)/steps,a[1]+dz*(j+1)/steps)
                patch(label,[(p[0]+ux,p[1]+uz),(p[0]-ux,p[1]-uz),(q[0]-ux,q[1]-uz),(q[0]+ux,q[1]+uz)],[(0,1,2),(0,2,3)],tree,mat,offset)
    def disk(label,x,z,rx,rz,tree,mat,offset):
        points=[(x,z)]+[(x+rx*math.cos(i*math.tau/12),z+rz*math.sin(i*math.tau/12)) for i in range(12)]
        return patch(label,points,[(0,1+i,1+(i+1)%12) for i in range(12)],tree,mat,offset)
    iris=material("Iris warm brown",(.065,.030,.012),.42)
    pupil=material("Pupil",(.008,.006,.005),.25)
    glint=material("Eye catchlight",(.91,.87,.77),.25)
    strand=material("Hair strand highlights",(.075,.040,.023),.75)
    whisker=material("Beard strand",(.085,.044,.026),.85)
    lapel=material("Forest folded lapel",(.030,.087,.069),.82)
    seam=material("Tailor edge stitch",(.084,.145,.115),.88)
    collar=material("Ivory collar",(.77,.74,.65),.82)
    button=material("Horn button",(.035,.026,.017),.5)
    for side in (-1,1):
        x=side*.107
        disk("iris",x,4.468,.022,.025,eye_tree,iris,.003)
        disk("pupil",x,4.468,.010,.014,eye_tree,pupil,.005)
        disk("catchlight",x-.006,4.479,.004,.005,eye_tree,glint,.007)
        ribbon("lapel",[(side*.13,3.99),(side*.27,3.82),(side*.20,3.68),(side*.12,3.39)],.055,cloth_tree,lapel,.008)
        ribbon("lapel seam",[(side*.16,3.96),(side*.29,3.82),(side*.23,3.66),(side*.14,3.40)],.008,cloth_tree,seam,.012)
        patch("shirt collar",[(side*.025,4.005),(side*.15,3.98),(side*.095,3.81)],[(0,1,2)],cloth_tree,collar,.011)
    for z in (3.30,3.10,2.90):disk("buttons",.13,z,.019,.019,cloth_tree,button,.011)
    ribbon("breast pocket",[(.24,3.57),(.40,3.56)],.025,cloth_tree,lapel,.012)
    ribbon("pocket stitching",[(.24,3.55),(.40,3.54)],.007,cloth_tree,seam,.013)
    # Swept scalp strokes and short beard strands: actual projected micro geometry.
    for i in range(9):
        x=-.19+i*.041
        ribbon("scalp strands",[(x,4.63),(x+.026,4.70),(x+.043,4.77)],.009,hair_tree,strand,.004)
    for i in range(9):
        x=-.13+i*.032
        ribbon("beard strands",[(x,4.19),(x+.006,4.15)],.006,hair_tree,whisker,.004)
    if not faces:raise ValueError("No surface details produced")
    detail_mesh=bpy.data.meshes.new("Atlas tailored detail mesh")
    detail_mesh.from_pydata(verts,[],faces);detail_mesh.update()
    detail=bpy.data.objects.new("Atlas tailored skinned details",detail_mesh);bpy.context.collection.objects.link(detail)
    for mat in detail_mats:detail_mesh.materials.append(mat)
    for f,mi in zip(detail_mesh.polygons,material_indices):f.material_index=mi;f.use_smooth=True
    for g in obj.vertex_groups:detail.vertex_groups.new(name=g.name)
    for i,ws in enumerate(weights):
        for gi,w in ws:detail.vertex_groups[gi].add([i],w,"REPLACE")
    mod=detail.modifiers.new("Inherited source rig","ARMATURE");mod.object=rig
    # Parent in world coordinates without changing the rest transform.
    world=detail.matrix_world.copy();detail.parent=rig;detail.matrix_world=world
    return detail,{"material_regions":counts,"detail_triangles":stats,"total_detail_faces":len(faces),"source_height":height,"finger_topology_changed":False,"facial_rig_added":False}

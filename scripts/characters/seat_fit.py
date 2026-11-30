"""Fit and validate a chair against evaluated body triangles in seated pose."""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from seat_geometry import search_seat,footprint_intervals,intersects_slab

def fit_chair(obj,rig,height,floor_z):
    deps=bpy.context.evaluated_depsgraph_get();eo=obj.evaluated_get(deps);mesh=eo.to_mesh()
    try:
        points=[eo.matrix_world@v.co for v in mesh.vertices]
        pants={i for i,m in enumerate(mesh.materials) if m and m.name.split(".")[0]=="Pants"}
        faces=[tuple(f.vertices) for f in mesh.polygons if f.material_index in pants]
        if not faces:raise ValueError("No evaluated trousers surface")
        tree=BVHTree.FromPolygons(points,faces,all_triangles=False)
        bone=lambda name:rig.matrix_world@rig.pose.bones[name].head
        hip=(bone("UpperLeg.L")+bone("UpperLeg.R"))/2
        knee=(bone("LowerLeg.L")+bone("LowerLeg.R"))/2
        f=knee-hip;f.z=0;thigh_length=f.length
        if thigh_length<.08*height:raise ValueError("Not a valid seated pose")
        f.normalize();side=Vector((-f.y,f.x,0))
        samples=[]
        for dx in (-.09,-.065,-.05,-.025,.025,.05,.065,.09):
            for dy in (-.055,-.035,0,.025,.04,.06,.08,.10):
                p=hip+side*(dx*height)+f*(dy*height);p.z=floor_z-.05*height
                loc,n,idx,dist=tree.ray_cast(p,Vector((0,0,1)),height*2)
                if loc is not None and loc.z>floor_z+.15*height and loc.z<hip.z+.06*height:
                    samples.append((dx,dy,(loc.z-floor_z)/height))
        if len(samples)<6:raise ValueError("Insufficient thigh contact samples: "+str(len(samples)))
        local=[((p-hip).dot(side)/height,(p-hip).dot(f)/height,(p.z-floor_z)/height) for p in points]
        mesh.calc_loop_triangles()
        tris=[tuple(local[i] for i in tri.vertices) for tri in mesh.loop_triangles]
        # Use clipped triangle intervals, not just vertices or a fixed rectangle.
        fit=search_seat(tris,samples,thigh_length/height,0.)
        width=fit["width"]*height;rear=fit["rear"]*height;front=fit["front"]*height
        thickness=fit["thickness"]*height;depth=front-rear;seat_z=floor_z+fit["top"]*height
        seat_center=hip+f*((front+rear)/2);seat_center.z=seat_z
        report={"status":"pass","thigh_samples":len(samples),"seat_top_z":seat_z,"floor_z":floor_z,"seat_height_ratio":fit["top"],"max_sampled_seat_penetration_ratio":0.0,"seat_surface_intersections":fit["surface_intersections"],"support_gap_ratio":fit["support_gap"],"fit_frame":bpy.context.scene.frame_current,"search":fit,"scope":"evaluated body triangle surface versus seat slab at one seated frame; not solid containment or animated chair collision"}
    finally:eo.to_mesh_clear()
    mat=bpy.data.materials.new("Review chair warm walnut");mat.diffuse_color=(.22,.12,.065,1)
    pad=bpy.data.materials.new("Review chair upholstery");pad.diffuse_color=(.075,.095,.09,1)
    objects=[];angle=math.atan2(side.y,side.x);parts=[]
    def box(name,x,y,z,dim,material,bevel=.003):
        pos=hip+side*(x*height)+f*(y*height);pos.z=floor_z+z*height
        # Conservative bounding-box vs clipped triangles before rounded bevel.
        wx,dy,hz=dim
        intervals=footprint_intervals(tris,x-wx/2,x+wx/2,y-dy/2,y+dy/2)
        if intersects_slab(intervals,z+hz/2,hz,.0004):
            raise ValueError("Chair part intersects evaluated body: "+name)
        bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
        ob=bpy.context.object;ob.name=name;ob.dimensions=tuple(k*height for k in dim);ob.rotation_euler.z=angle
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        mod=ob.modifiers.new("Rounded joinery","BEVEL");mod.width=min(bevel,min(dim)*.23)*height;mod.segments=3
        mod=ob.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
        ob.data.materials.append(material);objects.append(ob);parts.append(name)
        return ob
    # Connected frame. Choose backrest clearance using the full evaluated body,
    # then connect to rear legs and seat rails. All dimensions are normalized.
    width=fit["width"];rear=fit["rear"];front=fit["front"];top=fit["top"];thick=fit["thickness"]
    cy=(front+rear)/2;depth=front-rear
    box("Upholstered seat",0,cy,top-thick/2,(width,depth,thick),pad,.004)
    bottom=top-thick
    leg_z=bottom/2
    # Rear legs extend to support backrest, on either side of the body.
    # Search safe common back support location instead of unattached floating slab.
    back_y=None
    for k in range(19):
        y=rear-.013-k*.006
        check=footprint_intervals(tris,-width/2,width/2,y-.012,y+.012)
        if not intersects_slab(check,top+.225,.205,.001):
            back_y=y;break
    if back_y is None:raise ValueError("No clearance for connected backrest")
    lx=width*.43
    # Search supports at the edges; preserve seat dimensions and collision gate.
    for sign in (-1,1):
        x=sign*lx
        box("Front leg",x,front-.012,leg_z,(.014,.014,bottom),mat)
        box("Rear upright",x,back_y,(top+.225)/2,(.014,.014,top+.225),mat)
        span=cy-back_y
        box("Continuous side rail",x,(cy+back_y)/2,bottom-.008,(.014,span+.014,.016),mat)
    box("Connected back cushion",0,back_y,top+.1225,(width,.024,.205),pad,.006)
    report["chair_parts"]=parts
    report["checked_part_count"]=len(parts)
    report["backrest_connected"]=True
    report["chair_part_surface_intersections"]=0
    # Report exact static clearance metric separately from support sample gap.
    intervals=footprint_intervals(tris,-width/2,width/2,rear,front)
    above=[z0-top for z0,z1 in intervals if z0>=top]
    report["closest_surface_gap_ratio"]=min(above,default=None)
    return objects,report

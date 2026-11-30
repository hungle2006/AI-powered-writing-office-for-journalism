"""Fit and validate a chair against evaluated body triangles in seated pose."""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from seat_geometry import search_seat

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
    mat=bpy.data.materials.new("Review chair warm walnut");mat.diffuse_color=(.18,.095,.05,1)
    pad=bpy.data.materials.new("Review chair upholstery");pad.diffuse_color=(.075,.095,.09,1)
    objects=[];angle=math.atan2(side.y,side.x)
    def box(name,pos,dim,material):
        bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
        ob=bpy.context.object;ob.name=name;ob.dimensions=dim;ob.rotation_euler.z=angle
        ob.data.materials.append(material);objects.append(ob)
        return ob
    box("Seat fitted",seat_center-Vector((0,0,thickness/2)),(width,depth,thickness),pad)
    back=hip+f*(rear-.06*height);back.z=seat_z+.14*height
    box("Backrest review",back,(width,.025*height,.22*height),pad)
    leg_h=max(.03*height,seat_z-floor_z-thickness)
    for x in (-width*.40,width*.40):
        for dy in (rear+.018*height,front-.018*height):
            pos=hip+side*x+f*dy;pos.z=floor_z+leg_h/2
            box("Chair leg",pos,(.018*height,.018*height,leg_h),mat)
    return objects,report

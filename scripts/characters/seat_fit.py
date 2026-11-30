"""Fit a review chair to evaluated seated geometry, not the Hips origin."""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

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
        f=knee-hip;f.z=0
        thigh_length=f.length
        if thigh_length<.08*height:raise ValueError("Not a valid seated pose")
        f.normalize();side=Vector((-f.y,f.x,0))
        # Use the actual underside of both proximal thighs. The seat ends well before knees.
        offsets=[-.035*height,.0,.04*height,.08*height]
        samples=[]
        for dx in (-.05*height,-.025*height,.025*height,.05*height):
            for dy in offsets:
                p=hip+side*dx+f*dy
                p.z=floor_z-.05*height
                loc,n,idx,dist=tree.ray_cast(p,Vector((0,0,1)),height*2)
                if loc is not None and loc.z>floor_z+.15*height and loc.z<hip.z+.06*height:
                    samples.append(loc.z)
        if len(samples)<6:raise ValueError("Insufficient underside thigh contact samples: "+str(len(samples)))
        seat_z=min(samples)-.001*height
        rear=-.075*height;front=min(.12*height,thigh_length*.64)
        width=.26*height;depth=front-rear
        seat_center=hip+f*((front+rear)/2);seat_center.z=seat_z
        inside=[]
        for p in points:
            delta=p-seat_center
            if abs(delta.dot(side))<width/2 and abs(delta.dot(f))<depth/2 and seat_z-.025*height<p.z<seat_z:
                inside.append(seat_z-p.z)
        penetration=max(inside,default=0.)
        # Vertex-based proxy, not exhaustive triangle collision detection.
        report={"thigh_samples":len(samples),"seat_top_z":seat_z,"floor_z":floor_z,"seat_height_ratio":(seat_z-floor_z)/height,"max_sampled_seat_penetration_ratio":penetration/height,"fit_frame":bpy.context.scene.frame_current,"scope":"static seated frame, vertex samples only"}
        if not .15<report["seat_height_ratio"]<.55:raise ValueError("Implausible seat height")
        if penetration>.012*height:raise ValueError("Seat proxy intersects sampled body vertices: "+str(report))
    finally:eo.to_mesh_clear()
    mat=bpy.data.materials.new("Review chair warm walnut");mat.diffuse_color=(.18,.095,.05,1)
    pad=bpy.data.materials.new("Review chair upholstery");pad.diffuse_color=(.075,.095,.09,1)
    objects=[]
    angle=math.atan2(side.y,side.x)
    def box(name,pos,dim,material):
        bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
        ob=bpy.context.object;ob.name=name;ob.dimensions=dim;ob.rotation_euler.z=angle
        ob.data.materials.append(material);objects.append(ob)
        return ob
    box("Seat fitted",seat_center-Vector((0,0,.0125*height)),(width,depth,.025*height),pad)
    # Place backrest behind the hip, with clearance rather than embedding it in back.
    back=hip+f*(rear-.035*height);back.z=seat_z+.14*height
    box("Backrest review",back,(width,.025*height,.22*height),pad)
    leg_h=max(.03*height,seat_z-floor_z-.025*height)
    for x in (-.105,.105):
        for dy in (rear+.02*height,front-.02*height):
            pos=hip+side*(x*height)+f*dy;pos.z=floor_z+leg_h/2
            box("Chair leg",pos,(.018*height,.018*height,leg_h),mat)
    return objects,report

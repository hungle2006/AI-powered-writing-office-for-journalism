"""Pure triangle clipping for a chair seat's axis-aligned local footprint."""
import math

def clip_plane(poly,axis,bound,keep_greater):
    if not poly:return []
    sign=1 if keep_greater else -1
    result=[]
    prev=poly[-1];pd=sign*(prev[axis]-bound)
    for curr in poly:
        cd=sign*(curr[axis]-bound)
        if (pd>=0)!=(cd>=0):
            t=pd/(pd-cd)
            result.append(tuple(a+t*(b-a) for a,b in zip(prev,curr)))
        if cd>=0:result.append(curr)
        prev,pd=curr,cd
    return result

def footprint_intervals(triangles,x0,x1,y0,y1):
    result=[]
    for tri in triangles:
        if max(p[0] for p in tri)<x0 or min(p[0] for p in tri)>x1 or max(p[1] for p in tri)<y0 or min(p[1] for p in tri)>y1:continue
        poly=list(tri)
        for axis,bound,greater in ((0,x0,True),(0,x1,False),(1,y0,True),(1,y1,False)):
            poly=clip_plane(poly,axis,bound,greater)
            if not poly:break
        if poly:result.append((min(p[2] for p in poly),max(p[2] for p in poly)))
    return result

def intersects_slab(intervals,top,thickness,clearance=0):
    return any(z1>=top-thickness-clearance and z0<=top+clearance for z0,z1 in intervals)

def search_seat(triangles,samples,thigh_length,floor_z):
    """All dimensions normalized to standing height. Samples are (x,y,z).
    No silent relaxation of collision criteria; fail if no supported footprint."""
    best=None;tried=0
    for width in (.26,.24,.22,.20,.18):
        for rear in (-.075,-.06,-.045,-.09):
            for front in sorted(set(min(x,thigh_length*.68) for x in (.12,.10,.085,.07,.055))):
                if front-rear<.12:continue
                contacts=[z for x,y,z in samples if abs(x)<=width/2 and rear<=y<=front]
                if len(contacts)<6:continue
                intervals=footprint_intervals(triangles,-width/2,width/2,rear,front)
                if not intervals:continue
                support=min(contacts)
                for thickness in (.025,.020,.015):
                    for step in range(36):
                        top=support-.0015-step*.001
                        gap=support-top
                        if not .15<top-floor_z<.55:continue
                        tried+=1
                        if intersects_slab(intervals,top,thickness,.0007):continue
                        # Prefer close support, full width/depth and nominal thickness.
                        score=gap*4+(.26-width)*.14+(.195-(front-rear))*.12+(.025-thickness)*.12
                        candidate={"width":width,"rear":rear,"front":front,"top":top,"thickness":thickness,"support_gap":gap,"contact_samples":len(contacts),"clipped_triangle_count":len(intervals),"surface_intersections":0,"score":score}
                        if best is None or score<best["score"]:best=candidate
                        break
    if best is None:raise ValueError("No collision-free supported seat candidate; tested "+str(tried))
    best["candidates_tested"]=tried
    return best

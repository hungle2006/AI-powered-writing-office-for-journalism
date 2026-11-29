"""Pure Python candidate geometry for v0.6. No bpy dependency.

Coordinates are metres, Z-up, +Y forward. This module describes candidate
head/neck/hair surfaces; it does not replace the v0.5 scene yet.
"""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Proportions:
    seated: bool
    hip: float
    collar_top: float
    head_center: float
    head_height: float
    neck_bottom: float
    neck_top: float
    jacket_hem: float
    trouser_waist: float

def proportions(seated: bool, variant: int = 0):
    hip = .63 if seated else .87
    collar = hip + .39 + .065
    center = (1.37 if seated else 1.66) + .005 * (variant % 3 - 1)
    half_height = .202
    # Intentional insertion into each adjacent volume, not a visible gap.
    return Proportions(seated, hip, collar, center, half_height,
                       collar - .025, center - half_height + .045,
                       hip - .055, hip + .012)

def head_surface(z, variant=0, segments=32, rings=24):
    vertices=[]; faces=[]
    for j in range(1,rings):
        t=math.pi*j/rings
        zz=math.cos(t); rr=math.sin(t)
        jaw=.83+.17*(zz+1)/2
        for k in range(segments):
            a=math.tau*k/segments
            x=(.158+.002*(variant%3))*rr*math.cos(a)*jaw
            y=.145*rr*math.sin(a)
            if math.sin(a)>0:
                y += .022*math.exp(-((x/.028)**2+((zz+.08)/.21)**2))*rr
            vertices.append((x,.008+y,z+.202*zz))
    top=len(vertices); vertices.append((0,.008,z+.202))
    bottom=len(vertices); vertices.append((0,.008,z-.202))
    for k in range(segments):
        faces.append((top,k,(k+1)%segments))
    for j in range(rings-2):
        for k in range(segments):
            a=j*segments+k; b=j*segments+(k+1)%segments
            faces.append((a,a+segments,b+segments,b))
    last=(rings-2)*segments
    for k in range(segments):
        faces.append((last+k,bottom,last+(k+1)%segments))
    return vertices,faces

def hair_surface(z, variant=0, segments=32, rings=12):
    # Two connected layers, no open rim or mixed top winding.
    # The outer and inner crown use distinct vertices and opposite orientations.
    vertices=[]; faces=[]
    for layer in (0,1):
        inset=.007*layer
        for j in range(1,rings+1):
            for k in range(segments):
                a=math.tau*k/segments
                front=max(0,math.sin(a))
                limit=2.04-.78*front+.09*math.sin(a*2+variant)
                t=limit*j/rings
                wave=1+.012*math.sin(7*a+2*t)
                vertices.append(((.181-inset)*math.sin(t)*math.cos(a)*wave,
                                 -.003+(.165-inset)*math.sin(t)*math.sin(a)*wave,
                                 z+.025+(.220-inset)*math.cos(t)))
        vertices.append((0,-.003,z+.245-inset))
    stride=rings*segments+1
    def add(face,layer):
        f=tuple(i+layer*stride for i in face)
        faces.append(f if layer==0 else tuple(reversed(f)))
    for layer in (0,1):
        for k in range(segments):
            add((stride-1,k,(k+1)%segments),layer)
        for j in range(rings-1):
            for k in range(segments):
                a=j*segments+k; b=j*segments+(k+1)%segments
                add((a,a+segments,b+segments,b),layer)
    last=(rings-1)*segments
    for k in range(segments):
        a=last+k; b=last+(k+1)%segments
        faces.append((a,a+stride,b+stride,b))
    return vertices,faces

def head_front_y(x, dz, variant=0):
    """Analytic +Y facial surface at a given local x and relative z."""
    zz=dz/.202
    if abs(zz)>=1: raise ValueError("Outside head height")
    rr=math.sqrt(1-zz*zz)
    width=(.158+.002*(variant%3))*rr*(.83+.17*(zz+1)/2)
    if abs(x)>=width: raise ValueError("Outside head width")
    y=.145*rr*math.sqrt(1-(x/width)**2)
    y+=.022*math.exp(-((x/.028)**2+((zz+.08)/.21)**2))*rr
    return .008+y

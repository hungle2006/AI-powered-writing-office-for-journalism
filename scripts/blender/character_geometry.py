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
    center = (1.28 if seated else 1.52) + .004 * (variant % 3 - 1)
    half_height = .145
    # Intentional insertion into each adjacent volume, not a visible gap.
    return Proportions(seated, hip, collar, center, half_height,
                       collar - .025, center - half_height + .045,
                       hip - .055, hip + .012)

HEAD_HALF=.145

def facial_profile(zz,variant):
    rr=math.sqrt(max(0.,1-zz*zz))
    return (.113+.002*(variant%3))*rr*(.83+.17*(zz+1)/2), .106*rr

def front_relief(x,zz):
    def gauss(cx,cz,sx,sz):
        return math.exp(-(((x-cx)/sx)**2+((zz-cz)/sz)**2))
    bridge=.013*gauss(0,.13,.017,.32)
    tip=.036*gauss(0,-.11,.017,.16)
    wings=.009*(gauss(.019,-.16,.012,.12)+gauss(-.019,-.16,.012,.12))
    sockets=.008*(gauss(.043,.18,.020,.16)+gauss(-.043,.18,.020,.16))
    cheeks=.008*(gauss(.061,-.08,.024,.22)+gauss(-.061,-.08,.024,.22))
    muzzle=.006*gauss(0,-.43,.036,.14)
    chin=.008*gauss(0,-.72,.038,.18)
    return (bridge+tip+wings-sockets+cheeks+muzzle+chin)*math.sqrt(max(0.,1-zz*zz))

def head_surface(z, variant=0, segments=40, rings=30):
    vertices=[]; faces=[]
    for j in range(1,rings):
        t=math.pi*j/rings
        zz=math.cos(t); rr=math.sin(t)
        width,depth=facial_profile(zz,variant)
        for k in range(segments):
            a=math.tau*k/segments
            x=width*math.cos(a); y=depth*math.sin(a)
            if math.sin(a)>0: y+=front_relief(x,zz)*min(1.,math.sin(a)*3)
            vertices.append((x,.008+y,z+HEAD_HALF*zz))
    top=len(vertices); vertices.append((0,.008,z+HEAD_HALF))
    bottom=len(vertices); vertices.append((0,.008,z-HEAD_HALF))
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
                limit=2.03-.90*front+.16*math.sin(a*2+.5+variant*.15)*front
                t=limit*j/rings
                wave=1+.045*math.sin(9*a+3*t)*math.sin(t)
                crown=.018*math.sin(t)*math.cos(a+.6)*front
                vertices.append(((.125-inset)*math.sin(t)*math.cos(a)*wave,
                                 .001+(.121-inset)*math.sin(t)*math.sin(a)*wave,
                                 z+.016+(.161-inset)*math.cos(t)+crown))
        vertices.append((0,.001,z+.177-inset))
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
    zz=dz/HEAD_HALF
    if abs(zz)>=1: raise ValueError("Outside head height")
    width,depth=facial_profile(zz,variant)
    if abs(x)>=width: raise ValueError("Outside head width")
    sine=math.sqrt(1-(x/width)**2)
    return .008+depth*sine+front_relief(x,zz)*min(1.,sine*3)

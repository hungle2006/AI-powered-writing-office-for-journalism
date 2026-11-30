"""Reference head proportions; one analytic surface for mesh and feature placement."""
import math
from character_geometry import head_surface as old_head,head_front_y as old_front,hair_surface as old_hair
def gauss(x,z,cx,cz,sx,sz):
    return math.exp(-((x-cx)/sx)**2-((z-cz)/sz)**2)
def width_factor(z):
    return .94+.10*math.exp(-((z+.075)/.044)**2)-.035*math.exp(-((z-.065)/.055)**2)
def delta(x,z):
    return (-.013*gauss(x,z,0,-.016,.020,.026)
            -.006*(gauss(x,z,.043,.027,.024,.018)+gauss(x,z,-.043,.027,.024,.018))
            +.004*gauss(x,z,0,-.090,.045,.025))
def front(x,z):
    xx=x/width_factor(z)
    return old_front(xx,z)+delta(x,z)
def head():
    vs,fs=old_head(0,0,segments=64,rings=44)
    out=[]
    for x,y,z in vs:
        xx=x*width_factor(z)
        # Only forward surface; blend to zero at side and poles.
        change=delta(xx,z)*min(1,max(0,(y-.008)/.045))
        out.append((xx,y+change,z))
    return out,fs
def hair():
    # Smaller continuous cap with directional relief, less helmet-like silhouette.
    vs,fs=old_hair(0,0,segments=64,rings=24)
    stride=64*24+1
    out=[]
    for i,(x,y,z) in enumerate(vs):
        ang=math.atan2(y-.001,x)
        upper=max(0,min(1,(z-.035)/.14))
        outer=i<stride
        ridge=(.0018*math.cos(11*ang+10*upper+1.8*math.sin(ang))+
               .0012*math.cos(6*ang+7*upper))*upper if outer else 0
        # Side part; sweep crown laterally, keep lower rim pinned.
        out.append((x*.95+.012*upper**2,(y-.001)*.97+.001,z-.007*upper+ridge))
    return out,fs

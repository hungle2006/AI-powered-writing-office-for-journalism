"""Render an original wraparound visor onto the 16 normalized portrait poses.
Usage: python generate_lumen_visor.py original.webp output.webp
Offline only: Pillow and NumPy. The source alpha/sampling geometry is unchanged.
The cylindrical lens is projected from its 3D surface, using the pose-specific
head center, yaw, tilt and radius. Normals drive the specular coat and rim.
"""
import sys
from PIL import Image
import numpy as np

S = 384
YAW = [-72,-66,-60,-52,-42,-32,-21,-7,12,24,34,40,44,46,47,47]
EYE = [99,98,97,96,95,95,95,95,95,94,93,93,92,92,92,92]
source = Image.open(sys.argv[1]).convert("RGBA")
out = Image.new("RGBA", source.size)
rig = []
# Supersampling keeps the thin rim coherent at 384px.
m = 3
Y, X = np.mgrid[0:S*m, 0:S*m].astype(float)/m
for i, (degrees, eye) in enumerate(zip(YAW, EYE)):
    tile = source.crop((i%4*S,i//4*S,(i%4+1)*S,(i//4+1)*S))
    alpha = np.asarray(tile)[:,:,3]
    span = np.flatnonzero(alpha[eye]>128)
    cx = (span[0]+span[-1])/2
    rx = (span[-1]-span[0])/2*.99
    rig.append([round(cx/S,5),round(eye/S,5),round(rx/S,5)])
    yaw=np.deg2rad(degrees)
    # Orthographic projection of a cylindrical shell, front half only.
    # z=radius*cos(world); theta is the original frame-local lens coordinate.
    nx=(X-cx)/rx
    world=np.arcsin(np.clip(nx,-1,1))
    theta=world-yaw
    z=np.cos(world)
    q=np.abs(theta)/1.12
    top=eye-13+5*q*q+2*np.sin(world)*np.sin(yaw)
    # Rounded lower edge and raised nose bridge; no rectangular overlay.
    bottom=eye+13-8*np.exp(-(theta/.20)**2)-6*q**4+2*np.sin(world)*np.sin(yaw)
    inside=(np.abs(nx)<.996)&(q<=1)&(Y>=top)&(Y<=bottom)
    # Rim thickness projected through the curved surface.
    edge=np.minimum(np.minimum(Y-top,bottom-Y),(1-q)*rx*z)
    rim=np.clip(1-edge/2.1,0,1)
    # Glossy midnight material with moving specular reflection.
    sky=np.exp(-((theta+.48)/.24)**2)*(.35+.65*np.exp(-((Y-top-4)/6)**2))
    violet=np.exp(-((theta-.57)/.27)**2)*.7
    gleam=np.exp(-((Y-top-3)/1.5)**2)*np.exp(-((theta+.26)/.60)**2)
    base=np.stack([13+19*sky+27*violet,18+60*sky+9*violet,38+92*sky+55*violet],axis=2)
    rimcol=np.stack([87+87*violet+46*gleam,127+88*sky+41*gleam,217+30*sky+35*gleam],axis=2)
    rgb=base*(1-rim[...,None])+rimcol*rim[...,None]
    rgb+=gleam[...,None]*np.array([40,77,86])
    # Narrow curved temple arms taper toward the actual side of the head.
    arm=(np.abs(nx)<.996)&(q>1)&(np.abs(theta)<1.78)&(np.abs(Y-(eye-3+4*(q-1)))<2.5)
    rgb[arm]=np.stack([58+70*sky,87+62*sky,139+75*sky],axis=2)[arm]
    mask=(inside|arm).astype(np.uint8)*255
    coat=Image.fromarray(np.dstack([np.clip(rgb,0,255).astype(np.uint8),mask]),"RGBA").resize((S,S),Image.Resampling.LANCZOS)
    # Preserve the same silhouette/quantile distribution in both renderers.
    coat.putalpha(Image.fromarray(np.minimum(np.asarray(coat)[:,:,3],alpha)))
    result=Image.alpha_composite(tile,coat)
    result.putalpha(tile.getchannel("A"))
    out.paste(result,(i%4*S,i//4*S))
out.save(sys.argv[2],quality=92,method=6,exact=True)
print(rig)

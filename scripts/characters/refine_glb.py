"""Refine fitted MPFB hair and pack web textures without changing the skeleton."""
import argparse, io, json, struct, hashlib
from pathlib import Path
import numpy as np
from PIL import Image
DT={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}
N={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def require(x,msg):
    if not x: raise ValueError(msg)
def refine(src,dst,report):
    blob=src.read_bytes(); magic,version,length=struct.unpack_from('<4sII',blob)
    require(magic==b'glTF' and version==2 and length==len(blob),'GLB header')
    n,typ=struct.unpack_from('<I4s',blob,12);require(typ==b'JSON','JSON chunk')
    d=json.loads(blob[20:20+n]); bn,bt=struct.unpack_from('<I4s',blob,20+n);require(bt==b'BIN\0','BIN chunk')
    raw=blob[28+n:28+n+bn]; views=d['bufferViews'];payload=[raw[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']] for v in views]
    require(len(d['buffers'])==1 and not d.get('extensionsRequired'),'unsupported buffer layout')
    def read(i):
        a=d['accessors'][i];v=views[a['bufferView']];dtype=np.dtype(DT[a['componentType']]);width=N[a['type']]
        require('sparse' not in a and v.get('byteStride',dtype.itemsize*width)==dtype.itemsize*width,'accessor layout')
        return np.frombuffer(payload[a['bufferView']],dtype=dtype,count=a['count']*width,offset=a.get('byteOffset',0)).reshape(-1,width).copy()
    def write(i,x):
        a=d['accessors'][i];v=views[a['bufferView']];require(a.get('byteOffset',0)==0 and sum(k.get('bufferView')==a['bufferView'] for k in d['accessors'])==1,'shared accessor')
        x=np.ascontiguousarray(x,dtype=DT[a['componentType']]);payload[a['bufferView']]=x.tobytes();a['count']=len(x)
        if 'min' in a:a['min']=x.min(axis=0).tolist()
        if 'max' in a:a['max']=x.max(axis=0).tolist()
    hair=[node for node in d['nodes'] if node.get('extras',{}).get('MhObjectType')=='Hair' and 'mesh'in node]
    require(len(hair)==1,'expected one MPFB hair mesh');prim=d['meshes'][hair[0]['mesh']]['primitives'];require(len(prim)==1,'hair primitive count');p=prim[0];attrs=p['attributes'];V=read(attrs['POSITION']);F=read(p['indices']).reshape(-1,3)
    _,first,ids=np.unique(np.round(V,6),axis=0,return_index=True,return_inverse=True);base=V[first].copy();parent=list(range(len(base)))
    def root(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for a,b,c in ids[F]:
        for x in (b,c):parent[root(x)]=root(a)
    labels=np.array([root(i) for i in ids[F[:,0]]]);groups,counts=np.unique(labels,return_counts=True);order=np.argsort(-counts);big=groups[order[0]];keep=labels==big
    require(keep.sum()>=.5*len(F),'main cap missing')
    for g,c in zip(groups,counts):
        if c>=32:keep|=labels==g
    F2=F[keep];W=ids[F2];used=np.unique(W);neighbors=[set() for _ in base]
    for a,b,c in W:
        neighbors[a].update((b,c));neighbors[b].update((a,c));neighbors[c].update((a,b))
    orig=base.copy(); ymin,ymax=orig[used,1].min(),orig[used,1].max();height=ymax-ymin
    t=np.clip((orig[:,1]-(ymin+.38*height))/(.62*height),0,1);t=t*t*(3-2*t)
    for _ in range(3):
        nxt=base.copy()
        for i in used:
            if neighbors[i]:nxt[i]=base[i]+.18*t[i]*(base[list(neighbors[i])].mean(axis=0)-base[i])
        base=nxt
    x=orig[:,0];z=orig[:,2];ang=np.arctan2(z-(orig[used,2].min()+orig[used,2].max())/2,x)
    wave=.0018*np.cos(7*ang+5*t+1.1*np.sin(ang))*t
    base[used,0]+=(.009*t*t)[used]
    base[used,1]+=(.012*t*t+.004*t*np.clip(x/.07,-1,1)+wave)[used]
    base[used,2]-=(.004*t*t)[used]
    P=base[ids];drift=float(np.linalg.norm(P-V,axis=1).max());require(drift<.025,'hair displacement too large')
    normals=np.zeros_like(base);fn=np.cross(P[F2[:,1]]-P[F2[:,0]],P[F2[:,2]]-P[F2[:,0]])
    require(np.all(np.linalg.norm(fn,axis=1)>1e-12),'degenerate hair face')
    for j in range(3):np.add.at(normals,W[:,j],fn)
    norm=np.linalg.norm(normals,axis=1);new_norm=read(attrs['NORMAL']);valid=norm[ids]>1e-12;new_norm[valid]=normals[ids[valid]]/norm[ids[valid],None]
    used_vertices=np.unique(F2);remap=np.full(len(V),-1,dtype=np.int64);remap[used_vertices]=np.arange(len(used_vertices))
    for key,i in attrs.items():
        data=P if key=='POSITION' else new_norm if key=='NORMAL' else read(i)
        write(i,data[used_vertices])
    write(p['indices'],remap[F2].reshape(-1,1));hairmat=d['materials'][p['material']];hairmat['alphaMode']='MASK';hairmat['alphaCutoff']=.30;hairmat['pbrMetallicRoughness']['roughnessFactor']=.68
    texreport=[];normal_images={d['textures'][m['normalTexture']['index']]['source'] for m in d['materials'] if 'normalTexture'in m}
    for i,im in enumerate(d['images']):
        k=im['bufferView'];old=payload[k];img=Image.open(io.BytesIO(old));img.load();name=im.get('name','');oldsize=img.size
        alpha=img.mode=='RGBA' and img.getchannel('A').getextrema()!=(255,255)
        limit=2048 if 'skin' in name or 'male_diffuse' in name or 'casualsuit05_diffuse' in name else 1024
        if 'eyebrow' in name or 'eyelash' in name or 'teeth' in name or 'tongue' in name:limit=512
        img.thumbnail((limit,limit),Image.Resampling.LANCZOS)
        if 'short01' in name:
            rgba=np.array(img.convert('RGBA'));lum=rgba[:,:,:3].astype(np.float32)@np.array([.2126,.7152,.0722]);rgba[:,:,:3]=np.clip(np.stack([1.24*lum+10,.91*lum+4,.65*lum+1],axis=2),0,255).astype('uint8');img=Image.fromarray(rgba);alpha=True
        buf=io.BytesIO()
        if alpha or i in normal_images:
            img.convert('RGBA' if alpha else 'RGB').save(buf,format='PNG',optimize=True);im['mimeType']='image/png'
        else:
            img.convert('RGB').save(buf,format='JPEG',quality=92,subsampling=0,optimize=True);im['mimeType']='image/jpeg'
        payload[k]=buf.getvalue();texreport.append({'name':name,'before_size':oldsize,'after_size':img.size,'before_bytes':len(old),'after_bytes':len(payload[k]),'alpha_preserved':alpha})
        if not alpha and i not in normal_images:
            for m in d['materials']:
                tex=m.get('pbrMetallicRoughness',{}).get('baseColorTexture',{}).get('index')
                if tex is not None and d['textures'][tex]['source']==i:m['alphaMode']='OPAQUE';m.pop('alphaCutoff',None)
    new=bytearray()
    for v,data in zip(views,payload):
        new.extend(b'\0'*((-len(new))%4));v['byteOffset']=len(new);v['byteLength']=len(data);new.extend(data)
    new.extend(b'\0'*((-len(new))%4));d['buffers'][0]['byteLength']=len(new)
    j=json.dumps(d,separators=(',',':')).encode();j+=b' '*((-len(j))%4);output=struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(new))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(new),b'BIN\0')+new
    require(len(output)<8_000_000,'web GLB budget');dst.write_bytes(output)
    r={'status':'pass','scope':'binary GLB structure and fitted hair geometry; Blender render approval pending','input_sha256':hashlib.sha256(blob).hexdigest(),'output_sha256':hashlib.sha256(output).hexdigest(),'before_bytes':len(blob),'after_bytes':len(output),'hair_triangles_before':len(F),'hair_triangles_after':len(F2),'hair_components_before':len(groups),'hair_components_retained':len(np.unique(labels[keep])),'hair_max_displacement_m':drift,'joints':len(d['skins'][0]['joints']),'triangles':sum(d['accessors'][p['indices']]['count']//3 for m in d['meshes'] for p in m['primitives']),'textures':texreport,'visual_approval':False}
    report.write_text(json.dumps(r,indent=2));print(json.dumps({k:v for k,v in r.items() if k!='textures'},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('src',type=Path);p.add_argument('dst',type=Path);p.add_argument('report',type=Path);a=p.parse_args();refine(a.src,a.dst,a.report)

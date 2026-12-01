import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {decompress} from 'fzstd';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {attachTailoringAsset} from '../web/studio-natural/mirror-layer.mjs';

const pub='web/vercel-office/public/';
const baseline='532936418ac942eba3b2c68ddf71027270f55a88';
const doc=data=>JSON.parse(new TextDecoder().decode(decompress(data)));
function glb(path){const bytes=readFileSync(path);assert.equal(bytes.readUInt32LE(0),0x46546c67);const length=bytes.readUInt32LE(12);return {json:JSON.parse(bytes.subarray(20,20+length).toString()),bin:bytes.subarray(28+length)}}
function world(d,index){const n=d.nodes[index];const m=n.matrix?new THREE.Matrix4().fromArray(n.matrix):new THREE.Matrix4().compose(new THREE.Vector3().fromArray(n.translation||[0,0,0]),new THREE.Quaternion().fromArray(n.rotation||[0,0,0,1]),new THREE.Vector3().fromArray(n.scale||[1,1,1]));const parent=d.nodes.findIndex(x=>x.children?.includes(index));return parent<0?m:world(d,parent).multiply(m)}

test('room changes affect material metadata only; original character bytes and motion remain intact',()=>{
  const path=pub+'room/office.gltf.zst';const old=doc(execFileSync('git',['show',baseline+':'+path]));const next=doc(readFileSync(path));
  assert.notDeepEqual(next.materials,old.materials);
  for(const k of ['materials','extensionsUsed']){delete old[k];delete next[k]}
  assert.deepEqual(next,old);
  assert.equal(execFileSync('git',['diff',baseline,'--',pub+'characters',pub+'textures',pub+'room/office.bin.zst']).length,0);
});

test('all companion vertices attach to existing bones and stay near the fitted head or torso',()=>{
  const agents=JSON.parse(readFileSync(pub+'agents.json')).agents;
  for(const a of agents){
    const original=doc(readFileSync(pub+a.asset));const {json:d,bin}=glb(pub+'details/'+a.id+'.glb');let count=0;
    const agent=original.nodes.findIndex(x=>x.name===a.node);assert(agent>=0);
    const normalize=world(original,agent).invert();
    for(let ni=0;ni<d.nodes.length;ni++){
      const n=d.nodes[ni];if(n.mesh===undefined)continue;
      const bone=original.nodes.findIndex(x=>x.name===n.extras?.attachBone);assert(bone>=0,a.id+' missing bone');
      const mat=normalize.clone().multiply(world(original,bone)).multiply(world(d,ni));
      for(const p of d.meshes[n.mesh].primitives){
        const ac=d.accessors[p.attributes.POSITION],bv=d.bufferViews[ac.bufferView];assert.equal(ac.componentType,5126);assert.equal(ac.type,'VEC3');
        const offset=(bv.byteOffset||0)+(ac.byteOffset||0),stride=bv.byteStride||12;
        for(let i=0;i<ac.count;i++){
          const v=new THREE.Vector3(...[0,4,8].map(k=>bin.readFloatLE(offset+i*stride+k))).applyMatrix4(mat);assert([v.x,v.y,v.z].every(Number.isFinite));
          if(n.extras.attachBone==='head'){assert(Math.abs(v.x)<.15,a.id+' frame width');assert(v.y>1.35&&v.y<1.9,a.id+' head height');assert(v.z>-.15&&v.z<.3,a.id+' frame depth')}
          else{assert(Math.abs(v.x)<.22,a.id+' torso width');assert(v.y>.85&&v.y<1.6,a.id+' torso height');assert(Math.abs(v.z)<.4,a.id+' torso depth')}
        }
        count++;
      }
    }
    assert(count>=2,a.id+' missing tailoring');assert(count<=7,a.id+' excessive material draw calls');
  }
});

test('self-hosted font subsets are valid WOFF2 files within the font transfer budget',()=>{
  for(const w of [400,600]){const bytes=readFileSync(pub+'fonts/studio-sans-'+w+'.woff2');assert.equal(bytes.subarray(0,4).toString(),'wOF2');assert(bytes.length<30000)}
});

test('GLTFLoader multi-material groups attach to the actual animated bones',async()=>{
  for(const a of JSON.parse(readFileSync(pub+'agents.json')).agents){
    const bytes=readFileSync(pub+'details/'+a.id+'.glb');
    const parsed=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
    const rig=new THREE.Group(),head=new THREE.Bone(),chest=new THREE.Bone();head.name='head';chest.name='spine_03';rig.add(head,chest);
    const count=attachTailoringAsset(rig,a.id,parsed);assert(count>=2);assert(count<=7);
    for(const group of [...head.children,...chest.children])assert.equal(group.parent.name,group.userData.attachBone);
    head.position.x=.1;chest.position.x=.2;rig.updateMatrixWorld(true);
    assert.equal(rig.userData.tailoringMeshes,count);
  }
});

import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

// Physical surface response keeps the original textures, skinning and animation.
export function polishCharacter(root){
  const converted=new Map();
  root.traverse(o=>{
    if(!o.isMesh)return;
    const polish=m=>{
      if(converted.has(m))return converted.get(m);
      const n=m.name.toLowerCase();
      if(!/elegantsuit|jacket|shirt|knit|shoes/.test(n))return m;
      const p=new THREE.MeshPhysicalMaterial();THREE.MeshStandardMaterial.prototype.copy.call(p,m);p.defines={STANDARD:'',PHYSICAL:''};
      if(/shoes/.test(n)){p.roughness=.36;p.clearcoat=.22;p.clearcoatRoughness=.35}
      else{p.roughness=.83;p.sheen=.22;p.sheenRoughness=.76;p.sheenColor.set('#a4b3ca')}
      converted.set(m,p);return p;
    };
    o.material=Array.isArray(o.material)?o.material.map(polish):polish(o.material);
  });
}

export async function attachTailoring(root,id){
  const asset=await new GLTFLoader().loadAsync('./details/'+id+'.glb');
  return attachTailoringAsset(root,id,asset);
}

export function attachTailoringAsset(root,id,asset){
  const targets=[];
  // Resolve all bones first: a missing attachment never leaves a partial outfit.
  // A glTF node with multiple material primitives loads as a Group. Its bone
  // metadata belongs to that Group, rather than to each generated child mesh.
  asset.scene.traverse(o=>{if(o.userData.attachBone){const bone=root.getObjectByName(o.userData.attachBone);if(!bone)throw Error('Missing detail bone '+id+'/'+o.userData.attachBone);targets.push({o,bone})}});
  if(!targets.length)throw Error('Missing tailoring attachment metadata '+id);
  let count=0;
  for(const {o,bone} of targets){bone.add(o);o.traverse(child=>{if(child.isMesh){child.castShadow=true;child.receiveShadow=true;child.frustumCulled=false;count++}})}
  root.userData.tailoringMeshes=count;
  return count;
}

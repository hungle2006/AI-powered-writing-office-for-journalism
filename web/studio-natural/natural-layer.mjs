import * as THREE from 'three';
import {sampleBehavior,bindFace,faceValues} from './behavior.mjs';
const RAD=Math.PI/180;
const Y=new THREE.Vector3(0,1,0),X=new THREE.Vector3(1,0,0),Z=new THREE.Vector3(0,0,1);
export function createNaturalLayer(root,id,standing){
 const head=root.getObjectByName('head'),neck=root.getObjectByName('neck_01');
 if(!head?.isBone||!neck?.isBone)throw Error('Missing head/neck '+id);
 const nodes=[{bone:neck,share:.30},{bone:head,share:.70}];
 const facial=bindFace(root);
 let applied=false,last=sampleBehavior(id,0,standing,false);
 // Keep base pose separate. Restore it before every mixer update, even when
 // an animation action is paused; no quaternion drift/accumulation.
 for(const n of nodes){n.base=n.bone.quaternion.clone();n.delta=new THREE.Quaternion()}
 const q=new THREE.Quaternion(),inv=new THREE.Quaternion(),axis=new THREE.Vector3(),rootQ=new THREE.Quaternion(),part=new THREE.Quaternion(),parentQ=new THREE.Quaternion();
 function axisDelta(worldAxis,degrees){
   axis.copy(worldAxis).applyQuaternion(rootQ);
   return part.setFromAxisAngle(axis,degrees*RAD);
 }
 return {
   facialCount:facial.count,
   restore(){if(applied){for(const n of nodes)n.bone.quaternion.copy(n.base);facial.apply({});applied=false;root.updateMatrixWorld(true)}},
   apply(t,active,enabled=true){
    last=sampleBehavior(id,t,standing,active);
    if(!enabled)return last;
    root.getWorldQuaternion(rootQ);
    for(const n of nodes){
      n.base.copy(n.bone.quaternion);
      // Convert agent-space yaw, pitch and roll to bone local using the
      // evaluated parent frame (including earlier neck movement).
      n.bone.parent.getWorldQuaternion(parentQ);inv.copy(parentQ).invert();
      q.identity();
      for(const [a,v] of [[Y,last.yaw],[X,last.pitch],[Z,last.roll]]){
        const w=axisDelta(a,v*n.share);
        n.delta.copy(inv).multiply(w).multiply(parentQ);
        q.multiply(n.delta);
      }
      n.bone.quaternion.copy(q.multiply(n.base)).normalize();
      n.bone.updateMatrixWorld(true);
    }
    facial.apply(faceValues(id,t,last));applied=true;return last;
   },
   snapshot(){return last?{...last,facialUnits:facial.count}:null}
 }
}

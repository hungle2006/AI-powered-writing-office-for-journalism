/** Compare the readable camera port against the trusted pinned runtime functions. */
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFile} from 'node:fs/promises';
import * as THREE from 'three';
import {roomCameraFrame,fitOfficeCamera} from '../web/studio-natural/room-camera.mjs';
const pinned=await readFile(new URL('../web/vercel-office/public/app.mjs',import.meta.url),'utf8');
const begin=pinned.indexOf('// Fit the room');
const end=pinned.indexOf('\nvar ',begin);
assert.ok(begin>=0&&end>begin,'Pinned camera provenance must remain explicit');
const reference=await import('data:text/javascript;base64,'+Buffer.from(pinned.slice(begin,end)).toString('base64'));

test('camera framing matches pinned desktop, tablet and mobile math',()=>{
 for(const bounds of [[[-10,0,-8],[10,4,8]],[[4,-2,7],[12,9,24]]]){
  for(const aspect of [360/800,390/844,768/1024,1024/700,1366/900,2.5]){
   assert.deepEqual(roomCameraFrame(bounds,aspect),reference.roomCameraFrame(bounds,aspect));
  }
 }
 for(const aspect of [0,-1,NaN,Infinity])assert.throws(()=>roomCameraFrame([[0,0,0],[1,1,1]],aspect));
});

test('world bounds, cached fit, camera and target match the pinned implementation',()=>{
 const room=new THREE.Group();
 const mesh=new THREE.Mesh(new THREE.BoxGeometry(12,4,9));
 mesh.position.set(3,2,-4);mesh.rotation.y=.35;room.add(mesh);
 const hidden=new THREE.Mesh(new THREE.BoxGeometry(1000,1000,1000));hidden.visible=false;room.add(hidden);
 const roomCopy=room.clone(),camera=new THREE.PerspectiveCamera(38,390/844,.1,100);
 const referenceCamera=camera.clone(),controls={target:new THREE.Vector3()},referenceControls={target:new THREE.Vector3()};
 fitOfficeCamera(room,camera,controls);reference.fitOfficeCamera(roomCopy,referenceCamera,referenceControls);
 assert.deepEqual(camera.position.toArray(),referenceCamera.position.toArray());
 assert.deepEqual(camera.quaternion.toArray(),referenceCamera.quaternion.toArray());
 assert.deepEqual(controls.target.toArray(),referenceControls.target.toArray());
 assert.deepEqual(room.userData.officeCameraFit,roomCopy.userData.officeCameraFit);
 const cached=room.userData.officeCameraBounds;
 camera.aspect=1366/900;referenceCamera.aspect=camera.aspect;
 fitOfficeCamera(room,camera,controls);reference.fitOfficeCamera(roomCopy,referenceCamera,referenceControls);
 assert.equal(room.userData.officeCameraBounds,cached);
 assert.deepEqual(camera.position.toArray(),referenceCamera.position.toArray());
 assert.deepEqual(room.userData.officeCameraFit,roomCopy.userData.officeCameraFit);
});

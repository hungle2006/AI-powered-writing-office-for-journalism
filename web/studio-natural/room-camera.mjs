// Fit the room's actual world bounds, rather than a fixed camera distance.
export function roomCameraFrame(bounds,aspect,fov=38) {
 const [min,max]=bounds;
 if(!Number.isFinite(aspect)||aspect<=0)throw new Error('Invalid viewport aspect');
 const center=min.map((v,k)=>(v+max[k])/2);
 const length=Math.hypot(1,.83,1.42),direction=[1/length,.83/length,1.42/length];
 const width=Math.hypot(direction[0],direction[2]);
 const right=[direction[2]/width,0,-direction[0]/width];
 const up=[direction[1]*right[2],direction[2]*right[0]-direction[0]*right[2],-direction[1]*right[0]];
 const tan=Math.tan(fov*Math.PI/360),fillX=.9,fillY=.86;
 let distance=1.4;
 for(let mask=0;mask<8;mask++){
  const delta=min.map((v,k)=>((mask>>k)&1?max[k]:v)-center[k]);
  const dot=axis=>delta.reduce((n,v,k)=>n+v*axis[k],0);
  distance=Math.max(distance,dot(direction)+Math.abs(dot(right))/(tan*aspect*fillX),dot(direction)+Math.abs(dot(up))/(tan*fillY),dot(direction)+.25);
 }
 return {center,direction,right,up,distance};
}
export function fitOfficeCamera(root,camera,controls) {
 let bounds=root.userData.officeCameraBounds;
 if(!bounds){
  const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
  const Vec3=root.position.constructor;
  root.updateMatrixWorld(true);
  root.traverse(node=>{
   if(!node.isMesh||!node.visible||!node.geometry)return;
   if(!node.geometry.boundingBox)node.geometry.computeBoundingBox();
   const box=node.geometry.boundingBox;if(!box)return;
   for(let mask=0;mask<8;mask++){
    const point=new Vec3(mask&1?box.max.x:box.min.x,mask&2?box.max.y:box.min.y,mask&4?box.max.z:box.min.z).applyMatrix4(node.matrixWorld);
    [point.x,point.y,point.z].forEach((v,k)=>{min[k]=Math.min(min[k],v);max[k]=Math.max(max[k],v);});
   }
  });
  if(!min.every(Number.isFinite)||!max.every(Number.isFinite))return;
  bounds=root.userData.officeCameraBounds=[min,max];
 }
 const frame=roomCameraFrame(bounds,camera.aspect,camera.fov);
 controls.target.set(...frame.center);
 camera.position.set(...frame.center.map((v,k)=>v+frame.direction[k]*frame.distance));
 camera.lookAt(controls.target);camera.updateMatrixWorld();
 root.userData.officeCameraFit={aspect:camera.aspect,distance:frame.distance,bounds};
}

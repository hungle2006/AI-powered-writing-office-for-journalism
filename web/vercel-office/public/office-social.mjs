/** Local, display-only office social choreography. No API/provider calls. */
const radius=.30, step=.25, minX=-7.25,maxX=7.25,minZ=-5,maxZ=5;
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
const mix=(a,b,t)=>a+(b-a)*t;
const smooth=t=>t*t*(3-2*t);
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const roles=['atlas','sofia','leo','oliver','mia','noah','eva','emma','kai','luna','hugo','iris'];
export const roleName=id=>roles.includes(id)?id[0].toUpperCase()+id.slice(1):'Thành viên';

// Conservative 2D occupancy: room geometry above the floor and below head level.
// A blocked route is a normal outcome, never a license to walk through furniture.
export function planOfficePath(start,target,obstacles,people=[]){
 if(![start.x,start.z,target.x,target.z].every(Number.isFinite))return null;
 const blocked=p=>p.x<minX||p.x>maxX||p.z<minZ||p.z>maxZ||
  obstacles.some(b=>p.x>=b.minX-radius&&p.x<=b.maxX+radius&&p.z>=b.minZ-radius&&p.z<=b.maxZ+radius)||
  people.some(q=>distance(p,q)<.73);
 if(blocked(start))return null;
 const freeSegment=(a,b)=>{let n=Math.max(1,Math.ceil(distance(a,b)/.09));for(let i=0;i<=n;i++)if(blocked({x:mix(a.x,b.x,i/n),z:mix(a.z,b.z,i/n)}))return false;return true};
 const nx=Math.round((maxX-minX)/step)+1,nz=Math.round((maxZ-minZ)/step)+1;
 const point=k=>({x:minX+(k%nx)*step,z:minZ+Math.floor(k/nx)*step});
 const candidates=[];
 for(let k=0;k<nx*nz;k++){const p=point(k);if(distance(p,start)<.55&&freeSegment(start,p))candidates.push(k)}
 if(!candidates.length)return null;
 const parent=new Map(candidates.map(k=>[k,-1])),queue=[...candidates];
 let goal=-1;
 for(let i=0;i<queue.length;i++){
  const k=queue[i],p=point(k),d=distance(p,target);
  if(d>=1.05&&d<=1.65&&distance(start,p)>.35){goal=k;break}
  for(const [dx,dz] of [[1,0],[-1,0],[0,1],[0,-1]]){
   const x=k%nx+dx,z=Math.floor(k/nx)+dz;if(x<0||x>=nx||z<0||z>=nz)continue;
   const next=x+z*nx;if(parent.has(next)||!freeSegment(p,point(next)))continue;
   parent.set(next,k);queue.push(next);
  }
 }
 if(goal<0)return null;
 const path=[];for(let k=goal;k!==-1;k=parent.get(k))path.unshift(point(k));path.unshift({x:start.x,z:start.z});
 // Remove redundant grid corners only if the entire diagonal remains clear.
 const compact=[path[0]];for(let i=0;i<path.length-1;){let j=path.length-1;while(j>i+1&&!freeSegment(path[i],path[j]))j--;compact.push(path[j]);i=j}
 return compact;
}

export function collectOfficeObstacles(room){
 const out=[];room.updateMatrixWorld(true);
 // Characters are attached after the room: skip their entire subtrees.
 for(const object of room.children){
  if(object.userData.officeSocialAgent)continue;
  object.traverse(mesh=>{
   if(!mesh.isMesh||!mesh.geometry)return;
   if(!mesh.geometry.boundingBox)mesh.geometry.computeBoundingBox();
   const box=mesh.geometry.boundingBox?.clone().applyMatrix4(mesh.matrixWorld);
   if(box&&box.max.y>.16&&box.min.y<1.8&&[box.min.x,box.max.x,box.min.z,box.max.z].every(Number.isFinite))
    out.push({minX:box.min.x,maxX:box.max.x,minZ:box.min.z,maxZ:box.max.z});
  });
 }
 return out;
}

const speakerLines={
 atlas:'Cùng kiểm tra mục tiêu, phân công và kết quả trước khi chuyển bước.',
 sofia:'Tôi sẽ đối chiếu tài liệu và nguồn trước khi đưa ra nhận định.',
 leo:'Cần kiểm tra dữ liệu, phương pháp và các điểm chưa chắc chắn.',
 oliver:'Tôi sẽ rà soát bối cảnh và bằng chứng liên quan.',
 mia:'Tôi sẽ xây dựng bản nháp theo yêu cầu và nguồn đã duyệt.',
 noah:'Cần rà soát nội dung, cấu trúc và độ rõ ràng của bản thảo.',
 eva:'Tôi sẽ kiểm tra các trích dẫn và thông tin cần xác minh.',
 emma:'Cùng xem phần cần chỉnh sửa và thống nhất cách diễn đạt.',
 kai:'Cần kiểm định kết quả trước khi chuyển sang bước tiếp theo.',
 luna:'Tôi sẽ đối chiếu dữ liệu và các giả định của phép phân tích.',
 hugo:'Cần kiểm tra số liệu và ghi nhận những điểm còn thiếu.',
 iris:'Chỉ chuyển sang xuất bản khi các bước duyệt cần thiết đã hoàn tất.'
};
export function simulatedDialogue(from,to){
 return [{id:from,text:speakerLines[from]||'Cùng rà soát công việc.'},{id:to,text:'Đã hiểu yêu cầu. Hãy kiểm tra kết quả và checkpoint trước khi xác nhận.'}];
}

// All transforms are restored before the ordinary mixer runs again.
// Standing characters use their own contact-tested first pose and two-bone IK.
function makeWalker(agent){
 const node=agent.node, home=node.position.clone(), homeQ=node.quaternion.clone();
 agent.natural.restore();
 const clipTime=agent.action.time;
 const joints=[];node.traverse(o=>{if(o.isBone)joints.push(o)});
 const capture=()=>joints.map(o=>({p:o.position.clone(),q:o.quaternion.clone(),s:o.scale.clone()}));
 if(['l','r'].some(side=>['thigh_','calf_','foot_','upperarm_'].some(prefix=>!node.getObjectByName(prefix+side))))throw Error('Incomplete gait rig');
 const current=capture();agent.action.time=0;agent.mx.update(0);node.updateMatrixWorld(true);
 const ref=capture(),baseRoot=node.position.clone(),baseQ=node.quaternion.clone();
 const sides=['l','r'].map(side=>{
  const thigh=node.getObjectByName('thigh_'+side),calf=node.getObjectByName('calf_'+side),foot=node.getObjectByName('foot_'+side),arm=node.getObjectByName('upperarm_'+side);
  if(!thigh||!calf||!foot||!arm)throw Error('Incomplete gait rig');
  const hip=thigh.getWorldPosition(home.clone()),knee=calf.getWorldPosition(home.clone()),ankle=foot.getWorldPosition(home.clone());
  return {thigh,calf,foot,arm,l1:hip.distanceTo(knee),l2:knee.distanceTo(ankle),ankle:node.worldToLocal(ankle.clone()),footQ:node.getWorldQuaternion(homeQ.clone()).invert().multiply(foot.getWorldQuaternion(homeQ.clone()))};
 });
 const restorePose=(pose)=>{joints.forEach((o,i)=>{o.position.copy(pose[i].p);o.quaternion.copy(pose[i].q);o.scale.copy(pose[i].s)})};
 restorePose(current);node.position.copy(home);node.quaternion.copy(homeQ);agent.action.time=clipTime;node.updateMatrixWorld(true);
 const y=home.clone().set(0,1,0),q=homeQ.clone(),v=home.clone(),w=home.clone(),forward=home.clone(),right=home.clone();
 function aim(bone,child,target){
  const p=bone.getWorldPosition(v),c=child.getWorldPosition(w).sub(p).normalize(),dir=target.clone().sub(p).normalize();
  const delta=q.setFromUnitVectors(c,dir),parent=bone.parent.getWorldQuaternion(homeQ.clone());
  bone.quaternion.premultiply(parent.clone().invert().multiply(delta).multiply(parent)).normalize();bone.updateMatrixWorld(true);
 }
 function footIK(side,target){
  const hip=side.thigh.getWorldPosition(home.clone()),d=target.clone().sub(hip),length=clamp(d.length(),Math.abs(side.l1-side.l2)+.003,side.l1+side.l2-.003);
  const u=d.normalize(),pole=forward.clone().addScaledVector(u,-forward.dot(u));if(pole.lengthSq()<.0001)pole.copy(right);
  const a=(side.l1**2-side.l2**2+length**2)/(2*length),knee=hip.clone().addScaledVector(u,a).addScaledVector(pole.normalize(),Math.sqrt(Math.max(0,side.l1**2-a*a)));
  const ankle=hip.clone().addScaledVector(u,length);aim(side.thigh,side.calf,knee);aim(side.calf,side.foot,ankle);
  side.foot.quaternion.copy(side.foot.parent.getWorldQuaternion(homeQ.clone()).invert().multiply(node.getWorldQuaternion(homeQ.clone())).multiply(side.footQ)).normalize();
 }
 return {
  home:{x:home.x,z:home.z},
  pose(position,angle,travel,weight=1,walking=true,talk=null,time=0){
   agent.natural.restore();restorePose(ref);const turn=homeQ.clone().setFromAxisAngle(y,angle);
   node.position.set(position.x,baseRoot.y-(walking?.025:0),position.z);node.quaternion.copy(turn);
   node.updateMatrixWorld(true);forward.set(Math.sin(angle),0,Math.cos(angle));right.set(Math.cos(angle),0,-Math.sin(angle));
   for(let i=0;i<sides.length;i++){
    const side=sides[i],phase=((travel/.56+i*.5)%1+1)%1;
    const stride=walking?(phase<.5?mix(.14,-.14,phase*2):mix(-.14,.14,smooth((phase-.5)*2))):0;
    const lift=walking&&phase>=.5?.075*Math.sin(Math.PI*(phase-.5)*2):0;
    const target=node.localToWorld(side.ankle.clone()).addScaledVector(forward,stride);target.y+=lift+(walking?.025:0);
    footIK(side,target);
    if(walking){const parent=side.arm.parent.getWorldQuaternion(homeQ.clone());side.arm.quaternion.premultiply(parent.clone().invert().multiply(q.setFromAxisAngle(right,Math.sin(phase*Math.PI*2)*.15)).multiply(parent)).normalize()}
   }
   if(weight<1){for(let i=0;i<joints.length;i++){joints[i].position.lerp(current[i].p,1-weight);joints[i].quaternion.slerp(current[i].q,1-weight)}node.position.lerp(home,1-weight);node.quaternion.slerp(homeQ,1-weight)}
   if(talk){
    if(talk==='speak'){const side=sides[1],parent=side.arm.parent.getWorldQuaternion(homeQ.clone());side.arm.quaternion.premultiply(parent.clone().invert().multiply(q.setFromAxisAngle(right,-.19*Math.sin(time*3)**2)).multiply(parent)).normalize()}
    agent.natural.apply(time,true,true,talk);
   }
   node.updateMatrixWorld(true);
  },
  restore(){agent.natural.restore();restorePose(current);node.position.copy(home);node.quaternion.copy(homeQ);agent.action.time=clipTime;agent.mx.update(0);node.updateMatrixWorld(true)}
 };
}

export function createOfficeSocial({agents,room,onDirty,emit}){
 let active=null,obstacles=null,revision=0;
 const report=(phase,text,detail={})=>{const data={phase,text,revision:++revision,...detail};emit(data);return data};
 const position=a=>{const p=a.node.getWorldPosition(a.node.position.clone());return {x:p.x,z:p.z}};
 const angle=(a,b)=>Math.atan2(b.x-a.x,b.z-a.z);
 const find=id=>agents().find(a=>a.id===id);
 function stop(reason='Đã kết thúc trao đổi mô phỏng.'){
  if(!active)return;active.walker?.restore();active=null;report('idle',reason);onDirty();
 }
 function start(from,to){
  if(active)stop();
  const a=find(from),b=find(to);if(!a||!b||a===b)return report('idle','Chờ tải đủ hai thành viên.');
  const lines=simulatedDialogue(from,to),options=[a,b].filter(v=>v.standing);
  let mover=null,target=null,path=null,walker=null;
  if(options.length)obstacles??=collectOfficeObstacles(room());
  for(const candidate of options){
   const other=candidate===a?b:a,people=agents().filter(x=>x!==candidate).map(position);
   const candidatePath=planOfficePath(position(candidate),position(other),obstacles,people);
   if(candidatePath){
    try{walker=makeWalker(candidate);mover=candidate;target=other;path=candidatePath;break}catch{walker=null}
   }
  }
  active={a,b,mover,target,path,walker,at:0,segment:0,travel:0,phase:path?'approach':'talk',lines,origin:path?.[0],position:path?.[0]};
  if(path)report('approach',roleName(mover.id)+' đang tới trao đổi · mô phỏng',{from,to,mover:mover.id});
  else report('talk',roleName(from)+' trao đổi tại vị trí làm việc · mô phỏng',{from,to,lines,turn:0});
  onDirty();
 }
 function update(dt){
  if(!active)return false;
  const r=active;r.at+=dt;
  if(r.phase==='talk'){
   const turn=r.at<3?0:1;
   if(r.turn!==turn){r.turn=turn;report('talk',roleName(r.lines[turn].id)+' · trao đổi mô phỏng',{from:r.a.id,to:r.b.id,lines:r.lines,turn,mover:r.mover?.id})}
   if(r.walker)r.walker.pose(r.position,angle(r.position,position(r.target)),r.travel,1,false,r.lines[turn].id===r.mover.id?'speak':'listen',r.at);
   if(r.at>=6){
    if(!r.walker){stop();return true}
    r.path=[...r.path].reverse();r.segment=0;r.phase='return';r.at=0;report('return',roleName(r.mover.id)+' trở về vị trí · mô phỏng',{from:r.a.id,to:r.b.id,mover:r.mover.id});
   }
  }else{
   // Distance-driven gait, bounded by the checked polyline. No teleport.
   let remaining=.78*dt;
   while(remaining>0&&r.segment<r.path.length-1){
    const dest=r.path[r.segment+1],d=distance(r.position,dest),take=Math.min(d,remaining);
    if(d>.00001){r.angle=angle(r.position,dest);r.position={x:mix(r.position.x,dest.x,take/d),z:mix(r.position.z,dest.z,take/d)};r.travel+=take}
    remaining-=take;if(d<=take+.00001)r.segment++;else break;
   }
   const arriving=r.segment===r.path.length-1;
   r.walker.pose(r.position,r.angle??0,r.travel,r.phase==='approach'?clamp(r.at/.4,0,1):1,!arriving);
   if(arriving){if(r.phase==='return'){stop();return true}r.phase='talk';r.at=0;r.turn=-1}
  }
  return true;
 }
 return {start,stop,update,owns:id=>active?.mover?.id===id,interaction:id=>active?.phase==='talk'&&(active.a.id===id||active.b.id===id)?(active.lines[active.turn===1?1:0].id===id?'speak':'listen'):null,snapshot:()=>active?{phase:active.phase,mover:active.mover?.id??null,from:active.a.id,to:active.b.id,position:active.position??null}:null};
}

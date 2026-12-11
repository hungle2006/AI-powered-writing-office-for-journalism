/** Display-only bridge: the 3D renderer never requests data, dispatches work or receives draft contents. */
import {stateLabel} from './harness-state.mjs?v=1';

const rates={planning:.75,retrieving:.92,researching:.94,reading:.62,analyzing:.84,
 computing:1,writing:1.12,reviewing:.69};
// Must match the four-minute durable claim in backend/cloudflare/workflow-runtime.mjs.
// An old/expired claim is left unchanged in D1; it simply cannot drive animation.
const CLAIM_SECONDS=240;
const FRESH_MS=15000;
export const isExecutionPhase=state=>Object.hasOwn(rates,state);
export const hasCurrentClaim=(task,asOf)=>isExecutionPhase(task.state)&&task.timestamp<=asOf&&asOf<task.timestamp+CLAIM_SECONDS;
export function createOfficeMotion(roles={},asOf=0,receivedAt=0){
 const entries=Object.create(null);
 for(const [id,t] of Object.entries(roles))entries[id]={
  state:t.state,
  until:hasCurrentClaim(t,asOf)?receivedAt+Math.min((t.timestamp+CLAIM_SECONDS-asOf)*1000,FRESH_MS):receivedAt
 };
 return (id,replay={},now=receivedAt)=>{
  // Historical playback is intentionally separate from live checkpoint visualization.
  if(replay.started){const active=!!replay.running&&replay.active===id;return {active,rate:active?1:.16,source:'replay',label:'Phát lại mô phỏng'};}
  const entry=entries[id];
  if(!entry)return {active:false,rate:.7,source:'ambient',label:'Cử chỉ theo vai trò · mô phỏng'};
  if(isExecutionPhase(entry.state)){
   if(now<entry.until)return {active:true,rate:rates[entry.state],source:'checkpoint',label:stateLabel(entry.state)+' · theo checkpoint D1'};
   return {active:false,rate:.06,source:'stale',label:'Không còn xác nhận trạng thái mới · không tự chạy lại'};
  }
  return {active:false,rate:.06,source:'checkpoint',label:stateLabel(entry.state)+' · theo checkpoint D1'};
 };
}
let current=createOfficeMotion();
export function setOfficeMotion(rows,asOf){
 current=createOfficeMotion(rows??{},asOf,performance.now());
}
export function officeMotionProfile(id,replay,now=performance.now()){return current(id,replay,now)}

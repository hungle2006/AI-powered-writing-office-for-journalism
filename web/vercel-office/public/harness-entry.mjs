// Explicit same-tab handoff only. Never put the goal in the URL or send an API call.
const KEY='office.harness-entry.v1';
const TTL_MS=60000;
export const HARNESS_GOAL_LIMIT=1500;

export function stageHarnessGoal(owner,goal){
 if(typeof owner!=='string'||!owner||typeof goal!=='string'||!goal.trim()||goal.length>HARNESS_GOAL_LIMIT)return false;
 try{
  sessionStorage.setItem(KEY,JSON.stringify({owner,goal,expires:Date.now()+TTL_MS}));
  return true;
 }catch{return false}
}

export function takeHarnessGoal(){
 try{
  const raw=sessionStorage.getItem(KEY);
  sessionStorage.removeItem(KEY);
  if(!raw||raw.length>10000)return null;
  const d=JSON.parse(raw),now=Date.now();
  if(typeof d?.owner!=='string'||!d.owner||typeof d.goal!=='string'||!d.goal.trim()||d.goal.length>HARNESS_GOAL_LIMIT
    ||!Number.isSafeInteger(d.expires)||d.expires<=now||d.expires>now+TTL_MS)return null;
  return {owner:d.owner,goal:d.goal};
 }catch{return null}
}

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

// The Cloud login callback is fixed. Preserve only a validated, short-lived
// workflow pointer in the same tab, never a redirect URL or a workflow payload.
const WORKFLOW_KEY='office.harness-return.v1';
const WORKFLOW_TTL_MS=15*60*1000;
const RETURN_FRAGMENT='#resume-workflow=';
const validWorkflowId=id=>typeof id==='string'&&id.length===36&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id);

export function workflowCloudLoginHref(id){
 return './cloud.html'+(validWorkflowId(id)?RETURN_FRAGMENT+id:'');
}

export function captureWorkflowReturn(){
 if(!location.hash.startsWith(RETURN_FRAGMENT))return;
 const id=location.hash.slice(RETURN_FRAGMENT.length);
 try{
  if(validWorkflowId(id))sessionStorage.setItem(WORKFLOW_KEY,JSON.stringify({id,expires:Date.now()+WORKFLOW_TTL_MS}));
  else clearWorkflowReturn();
 }catch{}
 history.replaceState(history.state,'',location.pathname+location.search);
}

export function clearWorkflowReturn(){
 try{sessionStorage.removeItem(WORKFLOW_KEY)}catch{}
}

export function savedWorkflowHref(){
 try{
  const raw=sessionStorage.getItem(WORKFLOW_KEY),now=Date.now();
  if(!raw)return null;
  if(raw.length<=110){
   const {id,expires}=JSON.parse(raw)??{};
   if(validWorkflowId(id)&&Number.isSafeInteger(expires)&&expires>now&&expires<=now+WORKFLOW_TTL_MS)
    return './harness.html?workflow='+id;
  }
 }catch{}
 clearWorkflowReturn();
 return null;
}

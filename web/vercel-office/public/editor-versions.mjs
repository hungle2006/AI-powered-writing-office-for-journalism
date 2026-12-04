// Local-only snapshots; no publication or network requests.
export const validTaskId=id=>typeof id==='string'&&/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(id);
export function importTask(task,id,newId,now=Date.now()){
 if(!validTaskId(id)||!task||task.request_id!==id||task.status!=='completed'||typeof task.draft!=='string'||!task.draft.trim()||task.draft.length>12000)throw Error('Không có bản nháp đã lưu hợp lệ.');
 const role=typeof task.role==='string'?task.role.slice(0,40):'agent';
 return {id:newId,topic:'Bản thảo '+role+' · '+id.slice(0,8),kind:'journalism',sources:[{title:'',url:'',text:''}],draft:task.draft,notes:[],checks:[],status:'draft',updated:now,origin:{type:'cloud_agent_draft',request_id:id,role,model:typeof task.model==='string'?task.model.slice(0,160):'',imported_at:now},versions:[]};
}
export function exactContent(p){return JSON.stringify({topic:p.topic,kind:p.kind,draft:p.draft,sources:p.sources,origin:p.origin||null})}
export function approved(p){return p.status==='approved'&&typeof p.approvedContent==='string'&&p.approvedContent===exactContent(p)}
export function recordVersion(p,now=Date.now()){
 if(typeof p.draft!=='string'||!p.draft.trim()||p.draft.length>120000)throw Error('Bản thảo cần nội dung và không quá 120.000 ký tự.');
 const old=Array.isArray(p.versions)?p.versions:[];
 if(old[0]?.draft===p.draft)return old;
 const next=[{at:now,draft:p.draft},...old].slice(0,8);
 while(next.reduce((n,v)=>n+v.draft.length,0)>200000)next.pop();
 return next;
}
export function compareVersion(before,after){
 const a=before.split('\n'),b=after.split('\n');let head=0,tail=0;
 while(head<a.length&&head<b.length&&a[head]===b[head])head++;
 while(tail<a.length-head&&tail<b.length-head&&a[a.length-1-tail]===b[b.length-1-tail])tail++;
 return {unchanged:head+tail,removed:a.length-head-tail,added:b.length-head-tail};
}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export function exportHTML(p){
 if(!approved(p))throw Error('Cần duyệt đúng nội dung hiện tại.');
 return '<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>'+esc(p.topic||'Bản thảo')+'</title><style>body{max-width:780px;margin:40px auto;padding:0 20px;color:#202938;font:16px/1.7 system-ui}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}</style></head><body><h1>'+esc(p.topic||'Bản thảo')+'</h1><small>Duyệt nội dung cục bộ; chưa chứng minh kiểm chứng độc lập.</small><pre>'+esc(p.draft)+'</pre></body></html>';
}

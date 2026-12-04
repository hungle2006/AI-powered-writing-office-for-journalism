import {normalizeOverview,roleStatus,roleDetail} from './office-task-state.mjs?v=1';
// No polling, persistent account data, extra WebGL work or replay mutation.
const $=id=>document.getElementById(id);
const drawer=$('team-drawer'),panel=$('office-panel'),list=$('agents'),refresh=$('office-task-refresh'),status=$('office-task-status'),detail=$('office-task-detail');
let snapshot=null,pending=null;
const visible=()=>!drawer.hidden&&!panel.hidden&&!document.hidden&&document.body.dataset.v24View!=='dashboard';
function selected(){
 if(!snapshot){detail.textContent='Chưa xác minh dữ liệu của nhân sự.';return}
 const role=list.querySelector('button[data-id][aria-pressed="true"]')?.dataset.id;
 detail.textContent=role?role[0].toUpperCase()+role.slice(1)+' · '+roleDetail(snapshot.roles[role]):'Chọn nhân vật để xem thống kê nhiệm vụ.';
}
function paint(){
 for(const b of list.children){
  const id=b.dataset.id,info=snapshot?.roles[id],old=b.querySelector('.cloud-role-status');
  if(!info){old?.remove();delete b.dataset.cloudTaskState;continue}
  const value=roleStatus(info),badge=old||document.createElement('span');
  if(!old){badge.className='cloud-role-status';(b.querySelector('.name')?.parentElement||b).append(badge)}
  if(badge.textContent!==value.label)badge.textContent=value.label;
  b.dataset.cloudTaskState=value.kind;
 }
 selected();
}
function clear(message='Chưa kiểm tra dữ liệu Cloud.'){
 const old=pending;pending=null;old?.abort();snapshot=null;refresh.disabled=false;status.textContent=message;paint();
}
async function load(){
 if(!visible()||pending)return;
 snapshot=null;paint();status.textContent='Đang đọc trạng thái nhiệm vụ…';refresh.disabled=true;
 const controller=new AbortController();pending=controller;const timeout=setTimeout(()=>controller.abort(),12000);
 try{
  const response=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'ai_account_overview'}),signal:controller.signal});
  if(!response.ok)throw Error(response.status===401?'Đăng nhập Google qua Cloud để xem nhiệm vụ.':'Chưa có dữ liệu Cloud đã xác minh.');
  const data=normalizeOverview(await response.json());
  if(!data)throw Error('Dữ liệu tổng quan không hợp lệ.');
  if(pending!==controller||!visible())return;
  snapshot=data;status.textContent='Bản chụp lúc '+new Date(data.as_of*1000).toLocaleString('vi-VN')+' · '+data.totals.total+' nhiệm vụ V1 đã lưu.';paint();
 }catch(e){
  if(pending!==controller)return;
  snapshot=null;status.textContent=e.name==='AbortError'?'Hết thời gian kiểm tra; bấm làm mới để thử lại.':e.message;paint();
 }finally{clearTimeout(timeout);if(pending===controller){pending=null;refresh.disabled=false}}
}
refresh.addEventListener('click',load);
// Watch only the 12 renderer-created buttons and selection, never frame updates.
new MutationObserver(paint).observe(list,{childList:true});
new MutationObserver(selected).observe(list,{subtree:true,attributes:true,attributeFilter:['aria-pressed']});
const guard=()=>{if(!visible()&&(snapshot||pending))clear()};
const observer=new MutationObserver(guard);observer.observe(drawer,{attributes:true,attributeFilter:['hidden']});observer.observe(panel,{attributes:true,attributeFilter:['hidden']});observer.observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});
document.addEventListener('visibilitychange',guard);window.addEventListener('pagehide',()=>clear());window.addEventListener('pageshow',e=>{if(e.persisted)clear()});

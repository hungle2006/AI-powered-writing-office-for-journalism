// Account-scoped saved-task snapshot; never infer real-time activity or animate from historical counts.
export const ROLES=Object.freeze(['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris']);
export const KEYS=Object.freeze(['total','reserved','completed','failed','paused','review','waiting_approval','approved','rejected','revision_requested']);
function counts(v){
 return !!v&&KEYS.every(k=>Number.isSafeInteger(v[k])&&v[k]>=0)&&v.total===v.reserved+v.completed+v.failed+v.paused+v.review&&v.completed===v.waiting_approval+v.approved+v.rejected+v.revision_requested;
}
export function normalizeOverview(d){
 if(!d||d.schema!=='office.command-summary.v1'||d.scope!=='saved_v1_tasks'||!Number.isSafeInteger(d.as_of)||d.as_of<0||d.as_of>8640000000000||!counts(d.totals)||!Array.isArray(d.roles)||d.roles.length!==ROLES.length||!d.roles.every(r=>counts(r)&&ROLES.includes(r.role))||new Set(d.roles.map(r=>r.role)).size!==ROLES.length||!KEYS.every(k=>d.roles.reduce((n,r)=>n+r[k],0)===d.totals[k]))return null;
 const safe=r=>Object.fromEntries(KEYS.map(k=>[k,r[k]]));
 return {as_of:d.as_of,totals:safe(d.totals),roles:Object.fromEntries(d.roles.map(r=>[r.role,safe(r)]))};
}
export function roleStatus(r){
 if(!counts(r))return {kind:'unknown',label:'Chưa có dữ liệu'};
 if(r.review||r.reserved)return {kind:'attention',label:(r.review+r.reserved)+' yêu cầu cần kiểm tra'};
 if(r.waiting_approval)return {kind:'approval',label:r.waiting_approval+' bản nháp chờ duyệt'};
 if(r.failed||r.paused||r.revision_requested)return {kind:'attention',label:(r.failed+r.paused+r.revision_requested)+' nhiệm vụ cần xử lý'};
 if(r.total)return {kind:'recorded',label:r.total+' nhiệm vụ đã lưu'};
 return {kind:'empty',label:'Chưa có nhiệm vụ đã lưu'};
}
export function roleDetail(r){
 if(!counts(r))return 'Chưa xác minh dữ liệu của nhân sự.';
 return 'Đã lưu: '+r.total+' · Giữ quota: '+r.reserved+' · Cần kiểm tra: '+r.review+' · Chờ duyệt: '+r.waiting_approval+' · Đã duyệt: '+r.approved+' · Từ chối: '+r.rejected+' · Yêu cầu sửa: '+r.revision_requested+' · Thất bại: '+r.failed+' · Tạm dừng: '+r.paused+'.';
}

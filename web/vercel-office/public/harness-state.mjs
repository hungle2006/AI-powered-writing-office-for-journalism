export const RUNTIME_STATES=Object.freeze(['idle','planning','queued','waiting_approval','retrieving','researching','reading','analyzing','computing','writing','reviewing','waiting_dependency','paused','retryable_error','failed','cancelled','completed']);
const labels={idle:'Chưa có nhiệm vụ',planning:'Lập kế hoạch',queued:'Đã xếp hàng',waiting_approval:'Chờ xác nhận dữ liệu',retrieving:'Đang truy xuất',researching:'Đang nghiên cứu',reading:'Đang đọc',analyzing:'Đang phân tích',computing:'Đang tính toán',writing:'Đang tạo bản nháp',reviewing:'Đang kiểm tra',waiting_dependency:'Chờ bước phụ thuộc',paused:'Tạm dừng',retryable_error:'Cần kiểm tra trước khi chạy mới',failed:'Thất bại',cancelled:'Đã dừng',completed:'Đã ghi nhận kết quả'};
export const stateLabel=state=>labels[state]||'Chưa xác minh trạng thái';
// List rows carry queue controls, not execution states. Only an opened
// workflow has the detailed receipt needed to display completion or progress.
export function workflowOptionLabel(summary, opened){
 const detail=opened?.workflow_id===summary.workflow_id?opened:null;
 const status=detail?stateLabel(detail.state):
  summary.control==='queued'?'Đã lưu':stateLabel(summary.control);
 return summary.goal.slice(0,80)+' · '+status+' · P'+summary.priority;
}
// UX indication only. The server independently validates the exact source checkpoint.
export function missingDraftEvidence(workflow,node){
 if(workflow?.execution_policy?.mode!=='assisted'||node?.kind!=='model'||node.input?.id!=='assisted_draft'||
    !['queued','waiting_dependency','waiting_approval'].includes(node.state))return false;
 const inputs=node.input.deps.map(id=>workflow.nodes.find(n=>n?.task_id===id));
 if(!inputs.length||!inputs.every(n=>n?.state==='completed'&&n.result))return false;
 return !inputs.some(n=>{
  const rows=n.tool==='native_search'?n.result.native_search?.packet?.sources:
   n.tool==='evidence'?n.result.scientific?.matches:null;
  return Array.isArray(rows)&&rows.length>0;
 });
}
const previewable=new Set(['queued','waiting_dependency','waiting_approval']);
const progressing=new Set(['planning','retrieving','researching','reading','analyzing','computing','writing','reviewing']);
// The current background claim must describe this phase and node revision.
export function hasCurrentBackgroundClaim(node){
 const event=Array.isArray(node?.events)?node.events.at(-1):null;
 return progressing.has(node?.state)&&event?.dispatch==='background'&&
  event.state===node.state&&(event.claim_version===undefined||event.claim_version===node.version);
}
export const hasProgressingNodes=workflow=>workflow?.nodes.some(node=>(progressing.has(node.state)||Number.isSafeInteger(node.background_expires_at)))??false;

// The Worker bumps the job revision for control/plan changes and each
// task revision for claims, finishes, recovery and expiry. Compare the
// time-derived workflow expiry too; it can change without a DB write.
export function samePollView(a,b){
 return a.workflow_id===b.workflow_id&&a.version===b.version&&a.state===b.state&&a.control===b.control&&
   a.execution_policy?.expired===b.execution_policy?.expired&&
   a.nodes.length===b.nodes.length&&a.nodes.every((n,i)=>
     n.task_id===b.nodes[i].task_id&&n.version===b.nodes[i].version&&n.state===b.nodes[i].state&&n.background_expires_at===b.nodes[i].background_expires_at);
}

// Unit weights deliberately describe remaining dependency depth, not latency.
// A malformed/unsupported graph yields no hint; it never grants eligibility.
export function criticalPathDepth(workflow){
 const nodes=workflow?.nodes;
 if(!Array.isArray(nodes)||nodes.length>24)return new Map();
 const graph=new Map(),remaining=new Map(),successors=new Map();
 for(const node of nodes){
  const id=node?.task_id,deps=node?.input?.deps;
  if(typeof id!=='string'||graph.has(id)||!Array.isArray(deps)||deps.length>=nodes.length||new Set(deps).size!==deps.length)return new Map();
  graph.set(id,node);remaining.set(id,deps.length);successors.set(id,[]);
 }
 for(const [id,node] of graph)for(const dep of node.input.deps){
  if(!graph.has(dep))return new Map();
  successors.get(dep).push(id);
 }
 const order=[...remaining.keys()].filter(id=>remaining.get(id)===0);
 const viable=new Set();
 for(let i=0;i<order.length;i++){
  const id=order[i],node=graph.get(id);
  if(node.state==='completed'||((previewable.has(node.state)||progressing.has(node.state))&&
     node.input.deps.every(dep=>viable.has(dep))&&!missingDraftEvidence(workflow,node)))viable.add(id);
  for(const next of successors.get(id)){
   const count=remaining.get(next)-1;
   remaining.set(next,count);
   if(count===0)order.push(next);
  }
 }
 if(order.length!==nodes.length)return new Map();
 const depth=new Map();
 for(let i=order.length-1;i>=0;i--){
  const id=order[i];
  if(!viable.has(id)||graph.get(id).state==='completed')continue;
  let tail=0;
  for(const next of successors.get(id))tail=Math.max(tail,depth.get(next)??0);
  depth.set(id,1+tail);
 }
 return depth;
}

export function readyNodes(workflow){
 if(workflow?.control!=='queued'||workflow.execution_policy?.expired||!Array.isArray(workflow.nodes))return [];
 const completed=new Set(workflow.nodes.filter(n=>n?.state==='completed').map(n=>n.task_id));
 const ready=workflow.nodes.filter(n=>previewable.has(n?.state)&&!Number.isSafeInteger(n.background_expires_at)&&Array.isArray(n.input?.deps)&&
  n.input.deps.every(id=>completed.has(id))&&!missingDraftEvidence(workflow,n));
 if(ready.length<2)return ready;
 const depth=criticalPathDepth(workflow);
 // Preserve explicit user priority; prefer the longer viable branch within a tier.
 // This only orders candidates for exact preview. Worker claims still own execution.
 return ready.sort((a,b)=>b.input.priority-a.input.priority||
  (depth.get(b.task_id)??0)-(depth.get(a.task_id)??0)||(a.task_id>b.task_id?1:a.task_id<b.task_id?-1:0));
}
export function latestByRole(snapshot){if(snapshot?.schema!=='office.harness-overview.v1'||!Number.isSafeInteger(snapshot.as_of)||!Array.isArray(snapshot.tasks)||snapshot.tasks.length>100)return null;const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'],out={};for(const t of snapshot.tasks){if(!roles.includes(t.agent_id)||!RUNTIME_STATES.includes(t.state)||!Number.isSafeInteger(t.timestamp)||typeof t.task_id!=='string'||typeof t.workflow_id!=='string'||typeof t.goal!=='string')return null;if(!out[t.agent_id]||out[t.agent_id].timestamp<t.timestamp)out[t.agent_id]=t}return out}

const streamStatuses=new Set(['CANCELLED','UNKNOWN','INVALID_ARGUMENT','DEADLINE_EXCEEDED',
 'NOT_FOUND','ALREADY_EXISTS','PERMISSION_DENIED','RESOURCE_EXHAUSTED','FAILED_PRECONDITION',
 'ABORTED','OUT_OF_RANGE','UNIMPLEMENTED','INTERNAL','UNAVAILABLE','DATA_LOSS','UNAUTHENTICATED']);
export function describeStreamFailure(node){
 const d=node?.result?.diagnostic;
 if(node?.kind!=='model'||node.state==='completed'||d?.provider!=='Google Gemini'||d.code!=='stream_error')return '';
 const labels=[], code=d.stream_error_http_code;
 if(Number.isInteger(code)&&code>=400&&code<=599)labels.push('HTTP '+code);
 if(streamStatuses.has(d.stream_error_status))labels.push(d.stream_error_status);
 const open=d.http_status===200?'HTTP 200 chỉ xác nhận đã mở luồng. ':'';
 const error=labels.length?'Gemini báo lỗi trong luồng: '+labels.join(' · ')+'. ':
  'Gemini trả lỗi trong luồng. Biên nhận không có mã lỗi gốc. ';
 return open+error+'Bản nháp chưa hoàn tất; không tự gửi lại.';
}

// Only authenticated configuration and approval state, never platform health or quota.
// No start/stop, fallback, health check, or billing action is available here.
export function freeRuntimeRows(catalogue,decision) {
 const clefState=decision?.clefStatus==='approval_expired'?'Hết hạn phê duyệt'
  :decision?.clefStatus==='ready'&&decision?.clefEnabled===true?'Có phê duyệt Free Only':'Chưa đủ điều kiện';
 return [
  {label:'Cloudflare chính · Workers / D1', state:catalogue?.enabled===true?'Đã bật điều phối':'Chưa bật điều phối',
   detail:catalogue?.background_model_primary_only===true
    ?'Lưu trạng thái và checkpoint. Bước AI chạy nền vẫn cần duyệt chính xác.'
    :'Lưu trạng thái và checkpoint. Cấu hình hiện tại chưa cho phép bước AI chạy nền.'},
  {label:'Render Free', state:catalogue?.render_arxiv===true?'Đã cấu hình tìm arXiv':'Chưa bật cho tài khoản',
   detail:'Chỉ tìm tài liệu arXiv theo truy vấn đã duyệt. Không mở trình duyệt và không tự chuyển nguồn.'},
  {label:'Cloudflare Browser Run', state:'Chưa nối vào Harness',
   detail:'Không dùng cho các tác vụ hiện tại. Hạn mức và kết quả truy cập chưa được xác minh tại đây.'},
  {label:'Modal Jeeves', state:catalogue?.modal_maintenance===true?'Đang bảo trì':'Không tự dùng trong Free Only',
   detail:catalogue?.modal_maintenance===true?'Không gọi, kiểm tra định kỳ hay tự chuyển tác vụ sang Modal.':'Chỉ tư vấn quyết định khi có phê duyệt riêng. Không phải trình duyệt hoặc đường dự phòng.'},
  {label:'Modal · 2 Browser Worker', state:'Chưa nối vào Harness',
   detail:'Tách riêng với Jeeves. Không định tuyến tác vụ qua hai worker này.'},
  {label:'Cloudflare thứ hai · Clef', state:clefState,
   detail:'Chỉ tư vấn lập kế hoạch. Không xử lý bản thảo hay thay thế nhà cung cấp AI. Mỗi lượt cần duyệt riêng.'},
  {label:'Northflank', state:'Bản thử nghiệm chưa nối',
   detail:'Worker đọc web và kết nối dữ liệu chưa được đưa vào luồng điều phối.'},
  {label:'Appwrite · Thống kê', state:'Chưa tích hợp',
   detail:'Harness vẫn dùng công cụ thống kê nội bộ. Không gửi dữ liệu sang Appwrite.'},
  {label:'Fermyon · Bằng chứng và xếp hạng', state:'Chưa tích hợp',
   detail:'Harness vẫn dùng các công cụ hiện có. Không chuyển tác vụ sang Fermyon.'},
 ];
}

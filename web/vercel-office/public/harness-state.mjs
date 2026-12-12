export const RUNTIME_STATES=Object.freeze(['idle','planning','queued','waiting_approval','retrieving','researching','reading','analyzing','computing','writing','reviewing','waiting_dependency','paused','retryable_error','failed','cancelled','completed']);
const labels={idle:'Chưa có nhiệm vụ',planning:'Lập kế hoạch',queued:'Đã xếp hàng',waiting_approval:'Chờ xác nhận dữ liệu',retrieving:'Đang truy xuất',researching:'Đang nghiên cứu',reading:'Đang đọc',analyzing:'Đang phân tích',computing:'Đang tính toán',writing:'Đang tạo bản nháp',reviewing:'Đang kiểm tra',waiting_dependency:'Chờ bước phụ thuộc',paused:'Tạm dừng',retryable_error:'Cần kiểm tra trước khi chạy mới',failed:'Thất bại',cancelled:'Đã dừng',completed:'Đã ghi nhận kết quả'};
export const stateLabel=state=>labels[state]||'Chưa xác minh trạng thái';
// UX indication only. The server independently validates the exact source checkpoint.
export function missingDraftEvidence(workflow,node){
 if(workflow?.execution_policy?.mode!=='assisted'||node?.kind!=='model'||node.input?.id!=='assisted_draft'||
    !['queued','waiting_dependency','waiting_approval'].includes(node.state))return false;
 const inputs=node.input.deps.map(id=>workflow.nodes.find(n=>n.task_id===id));
 if(!inputs.length||!inputs.every(n=>n?.state==='completed'&&n.result))return false;
 return !inputs.some(n=>{
  const rows=n.tool==='native_search'?n.result.native_search?.packet?.sources:
   n.tool==='evidence'?n.result.scientific?.matches:null;
  return Array.isArray(rows)&&rows.length>0;
 });
}
export function readyNodes(wf){if(!wf||wf.control!=='queued'||!Array.isArray(wf.nodes))return [];return wf.nodes.filter(n=>['queued','waiting_dependency','waiting_approval'].includes(n.state)&&n.input.deps.every(id=>wf.nodes.some(p=>p.task_id===id&&p.state==='completed'))&&!missingDraftEvidence(wf,n)).sort((a,b)=>b.input.priority-a.input.priority||a.task_id.localeCompare(b.task_id))}
export function latestByRole(snapshot){if(snapshot?.schema!=='office.harness-overview.v1'||!Number.isSafeInteger(snapshot.as_of)||!Array.isArray(snapshot.tasks)||snapshot.tasks.length>100)return null;const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'],out={};for(const t of snapshot.tasks){if(!roles.includes(t.agent_id)||!RUNTIME_STATES.includes(t.state)||!Number.isSafeInteger(t.timestamp)||typeof t.task_id!=='string'||typeof t.workflow_id!=='string'||typeof t.goal!=='string')return null;if(!out[t.agent_id]||out[t.agent_id].timestamp<t.timestamp)out[t.agent_id]=t}return out}

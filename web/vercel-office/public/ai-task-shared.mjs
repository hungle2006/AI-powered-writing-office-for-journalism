// Shared read-only task progress and presentation; callers retain account and replay guards.
export function trackProgress(id,read,render,isCurrent,{schedule=setTimeout,cancel=clearTimeout}={}){
 let stopped=false,timer=null,count=0,lastDraft=null;
 async function tick(){
  if(stopped||!isCurrent()||++count>50)return;
  try{const {task}=await read(id);if(!stopped&&isCurrent()&&task?.request_id===id&&task.status==='reserved'&&typeof task.draft==='string'&&task.draft.trim()&&task.draft!==lastDraft){render(task.draft);lastDraft=task.draft}}catch{}
  if(!stopped&&isCurrent())timer=schedule(tick,4000);
 }
 timer=schedule(tick,4000);
 return ()=>{stopped=true;cancel(timer)};
}
export function recoveredDraft(task){
 if(!task?.draft||typeof task.draft!=='string')return '';
 return (task.status==='completed'?'BẢN NHÁP ĐÃ LƯU — CẦN DUYỆT':'NỘI DUNG ĐÃ LƯU MỘT PHẦN — CHƯA HOÀN CHỈNH, KHÔNG ĐƯỢC PHÊ DUYỆT')+'\n\n'+task.draft;
}


export function diagnosticText(data){
 const d=data?.diagnostic||data?.attempts?.at(-1)?.diagnostic;
 if(!d||typeof d!=='object')return '';
 const fields=[];
 if(Number.isInteger(d.http_status))fields.push('HTTP '+d.http_status);
 if(typeof d.code==='string')fields.push('Mã: '+d.code);
 if(typeof d.finish_reason==='string')fields.push('Finish: '+d.finish_reason);
 if(Number.isFinite(d.elapsed_ms))fields.push((d.elapsed_ms/1000).toFixed(2)+' giây');
 for(const [key,label] of [['prompt_tokens','Input'],['completion_tokens','Output'],['reasoning_tokens','Thinking']])if(Number.isInteger(d.usage?.[key]))fields.push(label+': '+d.usage[key]+' token');
 return fields.length?'\n\nChẩn đoán kỹ thuật · '+fields.join(' · '):'';
}
export function quotaHint(data){
 const q=data?.quota;
 if(!Number.isSafeInteger(q?.nextAvailableAt)||q.nextAvailableAt<=0)return '';
 return ' · Dự kiến mở lại: '+new Date(q.nextAvailableAt*1000).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'})+' (GMT+7)';
}
export function incompleteText(data){
 return (data.message||data.status||'Không hoàn tất')+(typeof data.partial_text==='string'&&data.partial_text.trim()?'\n\nNỘI DUNG MỘT PHẦN — CHƯA HOÀN CHỈNH, KHÔNG ĐƯỢC PHÊ DUYỆT\n'+data.partial_text:'')+diagnosticText(data);
}

// A soft notification, never a cancellation or a trigger for more API calls.
export const TASK_WAIT_NOTICE_SECONDS=Object.freeze({
 atlas:85,sofia:90,leo:65,oliver:70,mia:95,noah:90,
 eva:75,kai:95,emma:110,luna:105,hugo:90,iris:70,
});
export function taskWaitNotice(role,render,{schedule=setTimeout,cancel=clearTimeout}={}){
 const seconds=Object.hasOwn(TASK_WAIT_NOTICE_SECONDS,role)?TASK_WAIT_NOTICE_SECONDS[role]:null;
 if(seconds===null)return ()=>{};
 const timer=schedule(()=>render(seconds),seconds*1000);
 return ()=>cancel(timer);
}

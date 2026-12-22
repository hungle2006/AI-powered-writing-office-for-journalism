// Shared read-only task progress and presentation; callers retain account and replay guards.
// Shared pending request ID and Cloud transport. The callers retain consent and replay policy.
const pendingKey='awo-ai-account-pending-v1';
export function readPending(readStorage){
 try{const v=readStorage().getItem(pendingKey);return /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(v||'')?v:null}catch{return null}
}
export function savePending(readStorage,id){
 try{if(id)readStorage().setItem(pendingKey,id);else readStorage().removeItem(pendingKey)}catch{}
}
export async function taskRequest(fetch,url,data,{timeout,withStatus=false,fallback}){
 const controller=timeout===null?null:new AbortController(),timer=controller?setTimeout(()=>controller.abort(),timeout):null;
 try{
  const response=await fetch(url,{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:controller?.signal});
  const responseError=message=>{const e=Error(message);if(withStatus)e.status=response.status;return e};
  let result;try{result=await response.json();if(!result||typeof result!=='object'||Array.isArray(result))throw Error('Invalid response')}catch(e){if(e.name==='AbortError')throw e;throw responseError('Máy chủ chưa trả dữ liệu hợp lệ.')}
  if(!response.ok)throw responseError(result.error||fallback);return result;
 }catch(e){if(e.name==='AbortError')throw Error('Hết thời gian chờ; có thể kiểm tra trạng thái hoặc chủ động gửi lượt mới.');throw e}
 finally{if(timer!==null)clearTimeout(timer)}
}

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

// Render a small Markdown subset as inert text nodes. No HTML, links, or images
// from drafts are interpreted, and callers keep original text for copy/handoff.
export function renderDraft(target,text,document){
 const lines=text.replace(/\r\n?/g,'\n').split('\n'),nodes=[];
 let pending=[],list=null,listTag=null,inCode=false,code=[];
 const insert=(n,value)=>{
  const matches=value.matchAll(/(?<!\\)\*\*([^*\n]+)\*\*|(?<!\\)`([^`\n]+)`/g);
  let cursor=0;
  for(const m of matches){
   if(m.index>cursor)n.append(document.createTextNode(value.slice(cursor,m.index)));
   const part=document.createElement(m[1]?'strong':'code');part.textContent=m[1]||m[2];n.append(part);
   cursor=m.index+m[0].length;
  }
  if(!cursor)n.textContent=value;else if(cursor<value.length)n.append(document.createTextNode(value.slice(cursor)));
 };
 const add=(tag,value)=>{const n=document.createElement(tag);if(tag==='pre')n.textContent=value;else insert(n,value);nodes.push(n);return n};
 const flush=()=>{if(pending.length){add('p',pending.join('\n'));pending=[]}};
 const flushCode=()=>{add('pre',code.join('\n'));code=[]};
 for(const line of lines){
  if(/^\s*```/.test(line)){
   if(inCode)flushCode();else flush();
   inCode=!inCode;list=null;continue;
  }
  if(inCode){code.push(line);continue}
  if(!line.trim()){flush();list=null;continue}
  const head=line.match(/^\s{0,3}(#{1,6})[ \t]+(.+)$/);
  if(head){flush();list=null;add(head[1].length<3?'h3':'h4',head[2]);continue}
  const bullet=line.match(/^\s{0,4}([-*+]|[0-9]+[.)])[ \t]+(.+)$/);
  if(bullet){flush();const tag=/^\d/.test(bullet[1])?'ol':'ul';if(!list||listTag!==tag){list=add(tag,'');listTag=tag;if(tag==='ol')list.start=Number.parseInt(bullet[1],10)||1}
   const li=document.createElement('li');insert(li,bullet[2]);list.append(li);continue
  }
  const quote=line.match(/^\s{0,3}>[ \t]?(.*)$/);
  if(quote){flush();list=null;add('blockquote',quote[1]);continue}
  list=null;pending.push(line);
 }
 if(inCode)flushCode();flush();target.replaceChildren(...nodes);
}

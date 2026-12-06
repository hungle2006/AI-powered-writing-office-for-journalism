/** Shared render scheduling. No simulation update faster than a rendered frame. */
export function createFrameClock(){
 let last=null;
 return {
  reset(){last=null},
  step(now,low=false){
   if(!Number.isFinite(now))return null;
   if(last===null||now<last){last=now;return 0}
   const elapsed=now-last;
   if(elapsed<1000/(low?30:60)-0.6)return null;
   last=now;return Math.min(elapsed/1000,.1);
  }
 };
}
export function prefersEconomy({mobile=false,memory,cores}={}){
 return mobile||(Number.isFinite(memory)&&memory>0&&memory<=4)||(Number.isFinite(cores)&&cores>0&&cores<=4);
}
export function officeVisible(panel,body,doc=document){
 return !doc.hidden&&!panel.hidden&&body.dataset.v24View!=='dashboard';
}
/** Stops the GPU loop entirely when the office is not visible. */
export function bindOfficeLoop(renderer,frame,viewport,onTransition=()=>{}){
 const panel=document.getElementById('office-panel');
 let intersecting=true,running=false,lost=false,disposed=false;
 const reconcile=()=>{
  const next=!disposed&&!lost&&intersecting&&officeVisible(panel,document.body)&&document.body.dataset.officeNavBusy!=='true';
  if(next===running)return;
  running=next;onTransition();renderer.setAnimationLoop(next?frame:null);
 };
 const observer=new MutationObserver(reconcile);
 observer.observe(panel,{attributes:true,attributeFilter:['hidden']});
 observer.observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});
 const intersection=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{intersecting=entries.at(-1)?.isIntersecting??true;reconcile()}):null;
 intersection?.observe(viewport);
 document.addEventListener('visibilitychange',reconcile);
 const onView=()=>queueMicrotask(reconcile);
 window.addEventListener('office-view',onView);
 window.addEventListener('office-nav-motion',reconcile);
 const onLost=()=>{lost=true;reconcile()};
 renderer.domElement.addEventListener('webglcontextlost',onLost);
 reconcile();
 return ()=>{if(disposed)return;disposed=true;observer.disconnect();intersection?.disconnect();document.removeEventListener('visibilitychange',reconcile);window.removeEventListener('office-view',onView);window.removeEventListener('office-nav-motion',reconcile);renderer.domElement.removeEventListener('webglcontextlost',onLost);reconcile()};
}

/** Pause new model requests and scene integration while writing or viewing overview. */
export function waitForOfficeVisible(){
 const panel=document.getElementById('office-panel');
 if(officeVisible(panel,document.body)&&document.body.dataset.officeNavBusy!=='true')return Promise.resolve();
 return new Promise(resolve=>{
  const observer=new MutationObserver(check);
  function check(){if(!officeVisible(panel,document.body)||document.body.dataset.officeNavBusy==='true')return;observer.disconnect();document.removeEventListener('visibilitychange',check);window.removeEventListener('office-nav-motion',check);resolve()}
  observer.observe(panel,{attributes:true,attributeFilter:['hidden']});observer.observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});document.addEventListener('visibilitychange',check);window.addEventListener('office-nav-motion',check);check();
 });
}

// One reusable worker; all requests settle on worker failure. Fallback stays local.
export function createLocalWorker(path){
 let worker=null,serial=0;const pending=new Map();
 function close(error=new Error('Worker stopped')){
  worker?.terminate();worker=null;
  for(const p of pending.values())p.reject(error);pending.clear();
 }
 return {run(data,transfer=[]){return new Promise((resolve,reject)=>{
  try{
   if(!worker){
    worker=new Worker(new URL(path,location.href),{type:'module'});
    worker.onmessage=({data:m})=>{const p=pending.get(m.id);if(!p)return;pending.delete(m.id);m.error?p.reject(new Error(m.error)):p.resolve(m.value)};
    worker.onerror=()=>close(new Error('Worker unavailable'));
    worker.onmessageerror=()=>close(new Error('Worker message failed'));
   }
   const id=++serial;pending.set(id,{resolve,reject});
   try{worker.postMessage({id,...data},transfer)}catch(error){pending.delete(id);reject(error)}
  }catch(error){reject(error)}
 })},close};
}
export function waitForNavIdle(){
 if(document.body.dataset.officeNavBusy!=='true')return Promise.resolve();
 return new Promise(resolve=>{
  function check(){if(document.body.dataset.officeNavBusy==='true')return;window.removeEventListener('office-nav-motion',check);resolve()}
  window.addEventListener('office-nav-motion',check);check();
 });
}
const zstdWorker=createLocalWorker('./asset-decode-worker.mjs?v=1');
export async function decodeZstdInWorker(src,fallback){
 try{const copy=src.slice();return await zstdWorker.run({buffer:copy.buffer},[copy.buffer])}
 catch{await waitForNavIdle();return fallback(src)}
}

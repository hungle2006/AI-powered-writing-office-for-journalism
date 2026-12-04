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
 let intersecting=true,running=false,lost=false;
 const reconcile=()=>{
  const next=!lost&&intersecting&&officeVisible(panel,document.body);
  if(next===running)return;
  running=next;onTransition();renderer.setAnimationLoop(next?frame:null);
 };
 const observer=new MutationObserver(reconcile);
 observer.observe(panel,{attributes:true,attributeFilter:['hidden']});
 observer.observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});
 const intersection=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{intersecting=entries.at(-1)?.isIntersecting??true;reconcile()}):null;
 intersection?.observe(viewport);
 document.addEventListener('visibilitychange',reconcile);
 window.addEventListener('office-view',()=>queueMicrotask(reconcile));
 renderer.domElement.addEventListener('webglcontextlost',()=>{lost=true;reconcile()});
 reconcile();
 return ()=>{observer.disconnect();intersection?.disconnect();document.removeEventListener('visibilitychange',reconcile);lost=true;reconcile()};
}

/** Pause new model requests and scene integration while writing or viewing overview. */
export function waitForOfficeVisible(){
 const panel=document.getElementById('office-panel');
 if(officeVisible(panel,document.body))return Promise.resolve();
 return new Promise(resolve=>{
  const observer=new MutationObserver(check);
  function check(){if(!officeVisible(panel,document.body))return;observer.disconnect();document.removeEventListener('visibilitychange',check);resolve()}
  observer.observe(panel,{attributes:true,attributeFilter:['hidden']});observer.observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});document.addEventListener('visibilitychange',check);check();
 });
}

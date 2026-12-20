// Snap only the two-scene boundary; all content below it keeps native scrolling.
export function sceneDirection(top,height,delta){
 if(!Number.isFinite(top)||height<=0||Math.abs(delta)<4)return 0;
 if(delta>0&&top>3)return 1;
 if(delta<0&&top>=-4&&top<=3)return -1;
 return 0;
}
export function mountStartNavigation({panel,reduced,disabled=()=>false}){
 const abort=new AbortController(),signal=abort.signal;
 let locked=false,started=0,timer=0,touch=null;
 function release(){
  clearTimeout(timer);
  timer=setTimeout(()=>{locked=false},Math.max(230,680-(performance.now()-started)));
 }
 function move(direction){
  locked=true;started=performance.now();release();
  if(direction>0)panel.scrollIntoView({block:'start',behavior:reduced.matches?'instant':'smooth'});
  else window.scrollTo({top:0,behavior:reduced.matches?'instant':'smooth'});
 }
 window.addEventListener('wheel',event=>{
  if(disabled()||event.ctrlKey||event.metaKey||Math.abs(event.deltaX)>Math.abs(event.deltaY))return;
  if(locked){if(event.cancelable)event.preventDefault();release();return;}
  const unit=event.deltaMode===1?16:event.deltaMode===2?innerHeight:1;
  const direction=sceneDirection(panel.getBoundingClientRect().top,innerHeight,event.deltaY*unit);
  if(direction&&event.cancelable){event.preventDefault();move(direction);}
 },{passive:false,signal});
 window.addEventListener('touchstart',event=>{
  if(disabled()||event.touches.length!==1){touch=null;return}
  const p=event.touches[0],top=panel.getBoundingClientRect().top;
  touch={x:p.clientX,y:p.clientY,top,used:false};
 },{passive:true,signal});
 window.addEventListener('touchmove',event=>{
  if(disabled()||!touch||event.touches.length!==1)return;
  const p=event.touches[0],dy=touch.y-p.clientY,dx=touch.x-p.clientX;
  if(touch.used){if(event.cancelable)event.preventDefault();return;}
  if(Math.abs(dy)<18||Math.abs(dx)>Math.abs(dy))return;
  const direction=sceneDirection(touch.top,innerHeight,dy);
  if(direction&&event.cancelable){event.preventDefault();touch.used=true;move(direction);}
 },{passive:false,signal});
 for(const name of ['touchend','touchcancel'])window.addEventListener(name,()=>{touch=null},{passive:true,signal});
 return {dispose(){abort.abort();clearTimeout(timer)}};
}

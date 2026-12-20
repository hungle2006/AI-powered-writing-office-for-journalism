// A single, reversible cinematic scroll owns only the Genesis / office boundary.
// Native scrolling, zoom, keyboard navigation and content beyond it remain intact.
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
export const glideEase=t=>.5-.5*Math.cos(Math.PI*clamp(t));
export const glideDuration=(distance,height)=>Math.round(460+720*Math.sqrt(clamp(Math.abs(distance)/Math.max(1,height))));
const ramp=(p,a,b)=>{const t=clamp((p-a)/(b-a));return t*t*(3-2*t)};
export function sceneReveal(progress){
 const p=clamp(progress);
 return {masthead:ramp(p,.24,.65),title:ramp(p,.30,.78),description:ramp(p,.43,.88),action:ramp(p,.53,.94),architecture:ramp(p,.64,1)};
}
export function sceneDirection(top,height,delta){
 if(!Number.isFinite(top)||height<=0||Math.abs(delta)<4)return 0;
 if(delta>0&&top>3)return 1;
 if(delta<0&&top>=-4&&top<=3)return -1;
 return 0;
}
export function mountStartNavigation({panel,reduced,disabled=()=>false}){
 const abort=new AbortController(),signal=abort.signal,office=panel.parentElement;
 let animation=null,raf=0,revealRaf=0,lastReveal=-1,lockDirection=0,lockStarted=-Infinity,reverseDelta=0,touch=null;
 const top=()=>panel.getBoundingClientRect().top;
 function destination(direction){
  return direction>0?clamp(window.scrollY+top(),0,Math.max(0,document.documentElement.scrollHeight-innerHeight)):0;
 }
 function reveal(){
  const progress=reduced.matches?1:clamp(1-top()/Math.max(1,innerHeight));
  if(Math.abs(progress-lastReveal)<.0001&&progress!==1&&progress!==0)return;
  lastReveal=progress;
  for(const [name,value] of Object.entries(sceneReveal(progress)))office.style.setProperty('--enter-'+name,value.toFixed(4));
  office.dataset.sceneProgress=progress.toFixed(3);
 }
 function requestReveal(){if(!revealRaf)revealRaf=requestAnimationFrame(()=>{revealRaf=0;reveal()})}
 function cancel(){if(raf)cancelAnimationFrame(raf);raf=0;animation=null;office.dataset.sceneTravel='idle';lockDirection=0;reverseDelta=0;}
 function tick(now){
  raf=0;
  if(!animation||disabled()||document.hidden){cancel();requestReveal();return}
  const {from,direction,started,duration}=animation;
  const fraction=reduced.matches?1:clamp((now-started)/duration);
  const target=destination(direction);
  window.scrollTo({top:from+(target-from)*glideEase(fraction),behavior:'instant'});
  reveal();
  if(fraction>=1){
   animation=null;office.dataset.sceneTravel='idle';
   // Keep only the trailing inertia blocked. A deliberate opposite gesture is accepted.
   lockStarted=performance.now();
  }else raf=requestAnimationFrame(tick);
 }
 function move(direction){
  if(disabled())return;
  if(raf)cancelAnimationFrame(raf);
  raf=0;lockDirection=direction;lockStarted=performance.now();reverseDelta=0;
  const from=window.scrollY,target=destination(direction);
  if(reduced.matches||Math.abs(target-from)<2){
   window.scrollTo({top:target,behavior:'instant'});animation=null;office.dataset.sceneTravel='idle';reveal();return;
  }
  animation={from,direction,started:performance.now(),duration:glideDuration(target-from,innerHeight)};
  office.dataset.sceneTravel=direction>0?'forward':'backward';
  raf=requestAnimationFrame(tick);
 }
 office.dataset.sceneMotion='ready';office.dataset.sceneTravel='idle';reveal();
 window.addEventListener('scroll',requestReveal,{passive:true,signal});
 window.addEventListener('resize',requestReveal,{passive:true,signal});
 reduced.addEventListener('change',()=>{if(animation&&reduced.matches)move(animation.direction);else requestReveal()},{signal});
 window.addEventListener('wheel',event=>{
  if(disabled()||event.ctrlKey||event.metaKey||Math.abs(event.deltaX)>Math.abs(event.deltaY))return;
  const unit=event.deltaMode===1?16:event.deltaMode===2?innerHeight:1,delta=event.deltaY*unit;
  if(!delta)return;
  const now=performance.now(),sign=Math.sign(delta);
  if(!animation&&now-lockStarted>230){lockDirection=0;reverseDelta=0;}
  if(animation||lockDirection){
   if(event.cancelable)event.preventDefault();
   // An intentional reversed gesture can interrupt the flight; tiny rebound deltas cannot.
   if(sign!==lockDirection){
    reverseDelta+=Math.abs(delta);
    if(reverseDelta>=42&&event.cancelable){move(sign);return}
   }else reverseDelta=0;
   // Repeated wheel ticks cannot extend the fixed post-glide cooldown.
   return;
  }
  const direction=sceneDirection(top(),innerHeight,delta);
  if(direction&&event.cancelable){event.preventDefault();move(direction);}
 },{passive:false,signal});
 window.addEventListener('touchstart',event=>{
  if(disabled()||event.touches.length!==1){touch=null;return}
  const p=event.touches[0];
  touch={x:p.clientX,y:p.clientY,top:top(),used:false,dy:0};
 },{passive:true,signal});
 window.addEventListener('touchmove',event=>{
  if(disabled()||!touch||event.touches.length!==1)return;
  const p=event.touches[0],dy=touch.y-p.clientY,dx=touch.x-p.clientX;
  if(touch.used){if(event.cancelable)event.preventDefault();return}
  if(Math.abs(dy)<18||Math.abs(dx)>Math.abs(dy))return;
  touch.dy=dy;
  const direction=animation?Math.sign(dy):sceneDirection(touch.top,innerHeight,dy);
  if(direction&&event.cancelable){event.preventDefault();touch.used=true;move(direction)}
 },{passive:false,signal});
 window.addEventListener('touchend',()=>{
  if(touch&&!touch.used){const direction=sceneDirection(touch.top,innerHeight,touch.dy);if(direction)move(direction)}
  touch=null;
 },{passive:true,signal});
 window.addEventListener('touchcancel',()=>{touch=null},{passive:true,signal});
 return {go:move,cancel,dispose(){cancel();if(revealRaf)cancelAnimationFrame(revealRaf);abort.abort()}};
}

import {loadPortrait,portraitSample,portraitColor,scrubPortrait,PORTRAIT_NEUTRAL,PORTRAIT_FRAMES,PORTRAIT_TILE,PORTRAIT_DURATION} from './start-portrait.mjs';
// Original Lumen sculpt: a continuous, shaded 3D point surface, shared by
// the Genesis GPU morph and the low-power canvas fallback.
const clamp=(n,a=0,b=1)=>Math.min(b,Math.max(a,n));
const mix=(a,b,t)=>a+(b-a)*t;
const ease=t=>{t=clamp(t);return t*t*(3-2*t)};
const tau=Math.PI*2;
const gauss=(x,y,cx,cy,sx,sy)=>Math.exp(-(((x-cx)/sx)**2+((y-cy)/sy)**2));
function rng(seed){return()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}}
// y, half-width, front radius, rear radius, z center. Smooth profiles
// deliberately model the cranium, cheekbones, jaw, chin and neck separately.
const head=[
 [.085,.057,.035,.045,.058],[.12,.135,.118,.085,.075],[.18,.217,.19,.145,.045],
 [.27,.269,.218,.216,.009],[.39,.322,.244,.27,-.013],[.52,.344,.262,.31,-.019],
 [.66,.347,.29,.327,-.023],[.80,.332,.297,.318,-.029],[.94,.276,.251,.267,-.028],
 [1.045,.165,.162,.172,-.024],[1.095,.012,.012,.015,-.02]];
const body=[
 [-1.13,.91,.282,.218,-.022],[-.98,.91,.322,.252,-.025],[-.80,.89,.343,.254,-.03],
 [-.57,.83,.3,.236,-.035],[-.43,.69,.245,.211,-.025],[-.32,.46,.204,.191,-.012],
 [-.23,.255,.158,.159,-.019],[-.13,.17,.143,.151,-.012],[-.01,.165,.141,.153,-.006],
 [.15,.175,.158,.174,-.009]];
function profile(rows,y){
 let i=0;while(i<rows.length-2&&y>rows[i+1][0])i++;
 const l=rows[i],r=rows[i+1],a=rows[Math.max(0,i-1)],b=rows[Math.min(rows.length-1,i+2)];
 const dt=r[0]-l[0],t=clamp((y-l[0])/dt),t2=t*t,t3=t2*t;
 return l.slice(1).map((v,k)=>{
  k++;const m0=(r[k]-a[k])/(r[0]-a[0])*dt,m1=(b[k]-l[k])/(b[0]-l[0])*dt;
  return (2*t3-3*t2+1)*v+(t3-2*t2+t)*m0+(-2*t3+3*t2)*r[k]+(t3-t2)*m1;
 });
}
function surface(rows,y,a,isHead){
 const [rx,front,rear,zc]=profile(rows,y),c=Math.cos(a),s=Math.sin(a);
 const x=rx*s,ax=Math.abs(x),f=Math.max(0,c);
 let z=zc+(c>=0?front:rear)*c;
 if(isHead&&c>0){
  // Sharply sculpted but continuous anatomy (no separate floating facial bits).
  const brow=.054*gauss(ax,y,.143,.663,.112,.045);
  const socket=-.066*gauss(ax,y,.151,.573,.100,.061);
  const eyeY=.575+.018*(ax-.15)/.10;
  const lid=.036*gauss(ax,y,.149,eyeY+.024,.080,.014)+.025*gauss(ax,y,.15,eyeY-.019,.078,.011);
  const eye=.019*gauss(ax,y,.145,eyeY,.077,.027)-.025*gauss(ax,y,.145,eyeY,.080,.007);
  const bridge=.104*gauss(x,y,0,.535,.060,.140);
  const tip=.143*gauss(x,y,0,.414,.058,.056);
  const ala=.061*gauss(ax,y,.058,.383,.047,.039);
  const nostril=-.040*gauss(ax,y,.049,.365,.026,.014);
  const cheek=.052*gauss(ax,y,.21,.476,.085,.092)-.034*gauss(ax,y,.22,.313,.077,.075);
  const philtrum=-.017*gauss(x,y,0,.325,.024,.037);
  const bow=.008*Math.exp(-(((ax-.037)/.020)**2));
  const lips=.040*gauss(x,y,0,.287+bow,.109,.018)+.048*gauss(x,y,0,.248,.096,.023)-.026*gauss(x,y,0,.268,.112,.0075);
  const chin=.053*gauss(x,y,0,.166,.115,.056)-.020*gauss(x,y,0,.207,.11,.016);
  z+=(brow+socket+lid+eye+bridge+tip+ala+nostril+cheek+philtrum+lips+chin)*Math.pow(f,.72);
 }else if(!isHead&&c>0){
  // Sternocleidomastoid, clavicles, deltoids and pectorals in the same skin.
  const tendon=.048*gauss(ax,y,.08+.25*clamp(-y/.50),-.22,.042,.22);
  const collarY=-.35-.17*ax;
  const collar=.053*gauss(ax,y,.34,collarY,.34,.036);
  const pec=.074*gauss(ax,y,.37,-.82,.29,.21);
  const sternum=-.033*gauss(x,y,0,-.73,.071,.28);
  const delt=.047*gauss(ax,y,.70,-.58,.12,.11);
  z+=(tendon+collar+pec+sternum+delt)*Math.pow(f,.7);
 }
 return [x,y,z];
}
function normal(p,q,r){
 const a=q.map((v,i)=>v-p[i]),b=r.map((v,i)=>v-p[i]);
 const n=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],l=Math.hypot(...n)||1;
 return n.map(v=>v/l);
}
function ear(side,t,a){
 const rr=Math.sqrt(Math.max(0,1-t*t)),s=Math.sin(a),c=Math.cos(a);
 const y=.492+.119*t,x=side*(.329+.061*rr*c+.024*Math.sin(t*3));
 const z=-.030+.062*rr*s+.025*t;
 return [x,y,z];
}
export const LUMEN_SAMPLES=131072;
export function lumenPoints(amount=LUMEN_SAMPLES){
 const next=rng(443901),result=[];
 for(let i=0;i<amount;i++){
  const u=next(),a=next()*tau,s=next();let p,n;
  if(u<.028){
   const side=next()<.5?-1:1,t=next()*1.998-.999;
   p=ear(side,t,a);n=normal(p,ear(side,t,a+.001),ear(side,t+.0005,a)).map(v=>v*side);
  }else{
   const isHead=u<.56,rows=isHead?head:body;
   const lo=rows[0][0]+.0001,hi=rows.at(-1)[0]-.0001;
   // Sample bands by their circumference, oversampling the expressive face.
   let y;
   for(let j=0;j<12;j++){
    y=mix(lo,hi,next());const [w,f,r]=profile(rows,y);
    if(next()<Math.min(1,(w+(f+r)*.5)/(isHead?.57:1.13)+.12))break;
   }
   p=surface(rows,y,a,isHead);
   n=normal(p,surface(rows,y,a+.0006,isHead),surface(rows,Math.min(hi+.00005,y+.0001),a,isHead));
  }
  result.push({x:p[0],y:p[1],z:p[2],nx:n[0],ny:n[1],nz:n[2],a,s,delay:next()*.23,orbit:next()});
 }
 return result;
}
export function lumenTexture(amount=LUMEN_SAMPLES){
 const values=new Float32Array(amount*8);
 lumenPoints(amount).forEach((p,i)=>values.set([p.x,p.y,p.z,p.delay,p.nx,p.ny,p.nz,p.s],i*8));
 return values;
}
export function lumenScroll(sectionTop,viewportHeight){
 if(!Number.isFinite(sectionTop)||!Number.isFinite(viewportHeight)||viewportHeight<=0)return 0;
 return clamp((1-sectionTop/viewportHeight));
}
export function lumenGaze(x,y,box){
 if(box.width<=0||box.height<=0)return [0,0];
 return [clamp((x-box.left-box.width*.5)/Math.max(box.width*.9,250),-.57,.57),
         clamp((y-box.top-box.height*.37)/Math.max(box.height*1.4,350),-.24,.24)];
}
export function lumenPose(p,yaw,pitch){
 const follow=mix(.035,1,ease((p.y+.32)/.48)),a=yaw*follow,b=pitch*follow;
 const cy=Math.cos(a),sy=Math.sin(a),cx=Math.cos(b),sx=Math.sin(b);
 const x=p.x*cy+p.z*sy,z=p.z*cy-p.x*sy,y=p.y-.15;
 const depth=z*cx+y*sx,project=1/(1-.20*depth);
 return [x*project,(y*cx-z*sx+.15)*project,depth,p.nz*cy*cx-p.nx*sy*cx+p.ny*sx];
}
export function lumenFrame(box){
 return {x:box.left+box.width*.5,y:box.top+box.height*.5,scale:Math.max(0,Math.min(box.width/2.03,box.height/2.10))};
}
// CPU fallback uses the same sculpt and scroll geometry, only while WebGL
// is unavailable. It never overlays a live GPU scene.
export function mountLumen({canvas,stage,panel,box,core,onDescent,gpu=()=>false}){
 const ctx=canvas.getContext('2d',{alpha:true});if(!ctx)return null;
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const abort=new AbortController(),options={signal:abort.signal,passive:true};
 const frame=()=>{if(!raf&&!document.hidden&&!paused)raf=requestAnimationFrame(draw)};
 const points=lumenPoints(innerWidth<680?28000:50000),random=rng(154991);
 const samples=points.map(()=>[random(),random()]);
 const heading=panel.querySelector('h1'),accent=heading?.querySelector('span');
 const titleFirst='Write with ',titleSecond='intelligence.',title=titleFirst+titleSecond;
 let titleAt=0,titleDone=false,titleLength=-1,portrait=null,atlasPixels=null;
 let scrub=PORTRAIT_NEUTRAL,scrubTarget=scrub,previousX=null,autoplayDirection=1;
 loadPortrait().then(data=>{if(!abort.signal.aborted){portrait=data;panel.dataset.portrait='ready';frame()}}).catch(()=>{panel.dataset.portrait='sculpt-fallback'});
 function type(now,t){
  if(!heading||!accent||titleDone)return;
  if(reduced.matches){heading.firstChild.nodeValue=titleFirst;accent.textContent=titleSecond;heading.classList.remove('typing','typing-accent');titleDone=true;return}
  if(t<.35&&!titleAt)return;
  if(!titleAt)titleAt=now;
  const n=Math.floor(Math.max(0,now-titleAt-600)/38);
  if(n!==titleLength){
   titleLength=n;heading.firstChild.nodeValue=title.slice(0,Math.min(n,titleFirst.length));
   accent.textContent=title.slice(titleFirst.length,n);
   titleDone=n>=title.length;
   heading.classList.toggle('typing',!titleDone);heading.classList.toggle('typing-accent',!titleDone&&n>=titleFirst.length);
  }
  if(!titleDone)frame();
 }
 function readAtlas(){
  if(!portrait||atlasPixels)return;
  const cv=document.createElement('canvas');cv.width=portrait.image.width;cv.height=portrait.image.height;
  const context=cv.getContext('2d',{willReadFrequently:true});if(!context)return;
  context.drawImage(portrait.image,0,0);atlasPixels=context.getImageData(0,0,cv.width,cv.height).data;
 }
 function pixel(pose,uv){
  const x=pose%4*PORTRAIT_TILE+Math.min(PORTRAIT_TILE-1,Math.floor(uv[0]*PORTRAIT_TILE));
  const y=Math.floor(pose/4)*PORTRAIT_TILE+Math.min(PORTRAIT_TILE-1,Math.floor(uv[1]*PORTRAIT_TILE));
  const k=(y*PORTRAIT_TILE*4+x)*4;return [atlasPixels[k]/255,atlasPixels[k+1]/255,atlasPixels[k+2]/255,atlasPixels[k+3]/255];
 }
 let raf=0,paused=false,pointer=null,yaw=-.22,pitch=0,last=0,width=0,height=0,ratio=1,drawn=false;
 function draw(now){
  raf=0;if(document.hidden||paused)return;
  const panelBox=panel.getBoundingClientRect(),r=box.getBoundingClientRect(),w=innerWidth,h=innerHeight;
  const t=reduced.matches?1:lumenScroll(panelBox.top,h);
  const target=pointer&&!reduced.matches?lumenGaze(pointer.x,pointer.y,r):[-.22,0];
  const dt=last?Math.min(50,now-last):16;last=now;
  const follow=reduced.matches?1:1-Math.exp(-dt/100);
  const active=panelBox.top<h&&panelBox.bottom>0;
  if(reduced.matches){scrub=scrubTarget=PORTRAIT_NEUTRAL;previousX=null}
  else if(w<1024&&active&&t>.55){
   scrubTarget+=autoplayDirection*dt/(PORTRAIT_DURATION*1000);
   if(scrubTarget>=1||scrubTarget<=0){scrubTarget=clamp(scrubTarget);autoplayDirection*=-1;}
  }
  scrub+=(scrubTarget-scrub)*follow;
  type(now,t);
  yaw+=(target[0]-yaw)*follow;pitch+=(target[1]-pitch)*follow;
  onDescent(reduced.matches?0:t,yaw,pitch,scrub);
  panel.dataset.portraitTime=scrub.toFixed(4);panel.dataset.portraitTarget=scrubTarget.toFixed(4);
  panel.dataset.lumenProgress=t.toFixed(3);panel.dataset.lumenYaw=yaw.toFixed(3);panel.dataset.lumenPitch=pitch.toFixed(3);
  if(reduced.matches||!portrait&&!gpu()){
   if(drawn){ctx.clearRect(0,0,width,height);drawn=false}
   canvas.hidden=true;panel.dataset.lumen='poster';
  }else if(gpu()&&!reduced.matches){
   if(drawn){ctx.clearRect(0,0,width,height);drawn=false}
   panel.dataset.lumen='gpu';canvas.hidden=true;
  }else if(panelBox.top<h&&panelBox.bottom>0&&w>0&&h>0){
   const dpr=Math.min(devicePixelRatio||1,w<680?1.25:1.5);
   if(w!==width||h!==height||ratio!==dpr){width=w;height=h;ratio=dpr;canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0)}
   canvas.hidden=false;
   const source=core()??{x:stage.getBoundingClientRect().left+stage.clientWidth*.5,y:stage.getBoundingClientRect().top+stage.clientHeight*.40,radius:42};
   const dest=lumenFrame(r),birth=ease(t/.11);
   ctx.clearRect(0,0,w,h);ctx.globalCompositeOperation='lighter';
   readAtlas();
   const pose=scrub*(PORTRAIT_FRAMES-1),pa=Math.floor(pose),pb=Math.min(PORTRAIT_FRAMES-1,pa+1),blend=pose-pa;
   for(let i=0;i<points.length;i++){const p=points[i];
    const f=reduced.matches?1:ease((t-p.delay)/(.94-p.delay));
    let [x,y,z,n]=lumenPose(p,yaw,pitch);x*=.87;y*=.87;
    let rgb=null,mask=1;
    if(atlasPixels){
     const a=portraitSample(portrait.rows,pa,...samples[i]),b=portraitSample(portrait.rows,pb,...samples[i]);
     x=2*mix(a[0],b[0],blend)-1;y=1-2*mix(a[1],b[1],blend);
     const ca=pixel(pa,a),cb=pixel(pb,b);rgb=portraitColor(mix(ca[0],cb[0],blend),mix(ca[1],cb[1],blend),mix(ca[2],cb[2],blend));
     mask=mix(ca[3],cb[3],blend);if(mask<.01&&f>.99)continue;
    }
    const qx=dest.x+x*dest.scale,qy=dest.y-y*dest.scale;
    const span=source.radius*Math.sqrt(p.orbit),trail=Math.sin(Math.PI*f);
    const xx=mix(source.x+Math.cos(p.a)*span,qx,f)+Math.sin(p.a*2)*80*trail;
    const yy=mix(source.y+Math.sin(p.a)*span,qy,f)-45*trail;
    if(xx<-2||xx>w+2||yy<-2||yy>h+2)continue;
    const key=gauss(x,y,-.14,.59,.22,.40),edge=Math.pow(1-Math.abs(n),1.8);
    const lit=( .20+.56*Math.max(n,0)+.55*key+.28*edge)*(n<0?.14:1);
    const rose=gauss(x,y,-.08,.41,.12,.24),blue=gauss(x,y,.18,.70,.22,.42);
    ctx.globalAlpha=rgb?clamp(birth*mix(.46,mask,f)*Math.min(.98,dest.scale*dest.scale*1.7/points.length)):clamp(birth*mix(.46,lit,f));
    ctx.fillStyle=rgb?`rgb(${Math.round(rgb[0]*255)},${Math.round(rgb[1]*255)},${Math.round(rgb[2]*255)})`:rose>.52?'#ff93d4':blue>.45?'#69a9ff':edge>.55?'#e6e0ff':'#7e86d4';
    const size=rgb?(1.1+p.s*.85)*Math.max(.70,Math.min(1.6,dest.scale/240)):(1.1+p.s*1.15)*Math.max(.7,Math.min(1.5,dest.scale/200));ctx.fillRect(xx-size*.5,yy-size*.5,size,size);
   }
   ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';drawn=true;panel.dataset.lumen='rendered';
  }else if(drawn){ctx.clearRect(0,0,width,height);drawn=false}
  if(!reduced.matches&&active&&(Math.abs(target[0]-yaw)+Math.abs(target[1]-pitch)>.002||Math.abs(scrub-scrubTarget)>.0004||(w<1024&&t>.55)))frame();
 }
 // Keep delta scrubbing on the native mouse event, independently from
 // pointer enter/out across the layered title, figure and navigation.
 const scrubMouse=e=>{
  if(reduced.matches||innerWidth<1024){previousX=null;return;}
  const r=panel.getBoundingClientRect();
  if(r.top<innerHeight*.65&&r.bottom>0)scrubTarget=scrubPortrait(scrubTarget,previousX,e.clientX,innerWidth);
  previousX=e.clientX;frame();
 };
 const point=e=>{if(e.pointerType==='touch'||e.isPrimary===false||reduced.matches||innerWidth<1024)return;pointer={x:e.clientX,y:e.clientY};frame()};
 const home=()=>{pointer=null;previousX=null;frame()};
 addEventListener('scroll',frame,options);addEventListener('resize',frame,options);addEventListener('pointermove',point,options);
 addEventListener('mousemove',scrubMouse,options);addEventListener('blur',home,options);
 document.addEventListener('mouseleave',home,options);document.addEventListener('visibilitychange',frame,options);reduced.addEventListener('change',home,options);
 const ro=new ResizeObserver(frame);ro.observe(box);ro.observe(stage);frame();
 return {refresh:frame,pause(value){paused=value;if(paused){cancelAnimationFrame(raf);raf=0;ctx.clearRect(0,0,width,height);}else frame();},
         dispose(){abort.abort();ro.disconnect();cancelAnimationFrame(raf);}};
}

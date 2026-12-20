// Lumen: an original procedural bust. Scroll moves each fixed particle from the nucleus to its surface.
const clamp=(n,a=0,b=1)=>Math.min(b,Math.max(a,n));
const mix=(a,b,t)=>a+(b-a)*t;
const ease=t=>{t=clamp(t);return t*t*(3-2*t)};
const tau=Math.PI*2;
const bump=(x,y,cx,cy,sx,sy)=>Math.exp(-(((x-cx)/sx)**2+((y-cy)/sy)**2));
function rng(seed){return()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}}
export function lumenPoints(amount=7200){
 const next=rng(443901),result=[];
 for(let i=0;i<amount;i++){
  const u=next(),a=next()*tau,s=next(),c=Math.cos(a),sin=Math.sin(a);
  let x,y,z,nx,ny,nz,accent=false;
  if(u<.66){
   const t=next()*2-1,r=Math.sqrt(1-t*t);
   y=.45+.59*t;x=.43*r*sin*(.91+.15*t);
   z=.32*r*c-.02*t;nx=r*sin;ny=t;nz=r*c;
   if(c>0){
    const nose=.154*bump(x,y,0,.43,.072,.145)+.065*bump(x,y,0,.34,.105,.052);
    const sockets=.040*bump(Math.abs(x),y,.15,.57,.081,.046);
    const cheek=.035*bump(Math.abs(x),y,.21,.39,.11,.095);
    const lips=.039*bump(x,y,0,.226,.145,.026);
    const mouthLine=.022*bump(x,y,0,.215,.14,.010);
    z+=(nose+sockets*-1+cheek+lips-mouthLine)*c*c;
    accent=Math.abs(x+.10+.055*Math.sin(y*8))<.025&&y>.30&&y<.77;
   }
  }else if(u<.73){
   y=mix(-.48,.02,next());const r=.175+.053*ease((-y-.1)/.38);
   x=r*sin;z=.16*c;nx=sin;ny=.08;nz=c;
  }else{
   const t=next();y=-.30-.78*t;
   const r=.20+.62*ease(t*.95);
   x=r*sin;z=(.16+.112*t)*c;
   y-=Math.abs(sin)*.11*(1-t);nx=sin;ny=.23*(1-t);nz=c;
   accent=Math.abs(y+.55+.09*Math.cos(a*2))<.015&&c>.40;
  }
  const drift=(next()-.5)*.012;
  result.push({x:x+drift,y:y-drift,z:z+drift,nx,ny,nz,a,s,accent,delay:next()*.27,orbit:next()});
 }
 return result;
}

export function lumenScroll(sectionTop,viewportHeight){
 if(!Number.isFinite(sectionTop)||!Number.isFinite(viewportHeight)||viewportHeight<=0)return 0;
 return clamp((.95-sectionTop/viewportHeight)/.79);
}
export function lumenGaze(x,y,box){
 if(box.width<=0||box.height<=0)return [0,0];
 return [clamp((x-box.left-box.width*.5)/Math.max(box.width*.9,250),-.57,.57),
         clamp((y-box.top-box.height*.37)/Math.max(box.height*1.4,350),-.24,.24)];
}
export function lumenPose(p,yaw,pitch){
 // The neck and shoulders stay anchored while the head turns.
 const follow=mix(.13,1,ease((p.y+.43)/.48)),a=yaw*follow,b=pitch*follow;
 const cy=Math.cos(a),sy=Math.sin(a),cx=Math.cos(b),sx=Math.sin(b);
 const x=p.x*cy+p.z*sy,z=p.z*cy-p.x*sy,y=p.y-.02;
 const depth=z*cx+y*sx;
 const perspective=1/(1-.17*depth);
 return [x*perspective,(y*cx-z*sx+.02)*perspective,depth,
         p.nz*cy*cx-p.nx*sy*cx+p.ny*sx];
}
const palette=['224,241,255','113,196,255','181,150,255','255,124,207','255,206,233'];

export function mountLumen({canvas,stage,panel,box,core,onDescent}){
 const ctx=canvas.getContext('2d',{alpha:true});
 if(!ctx)return null;
 panel.dataset.lumen='ready';
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const abort=new AbortController(),options={signal:abort.signal,passive:true};
 const frame=()=>{if(!raf&&!document.hidden&&!paused)raf=requestAnimationFrame(draw)};
 const points=lumenPoints(matchMedia('(pointer: coarse)').matches||innerWidth<680?4400:7200);
 let raf=0,paused=false,pointer=null,target=[-.09,0],yaw=-.09,pitch=0,last=0,width=0,height=0,ratio=1,drawn=false;
 let progress=-1;
 function draw(now){
  raf=0;
  if(document.hidden||paused)return;
  if(last&&now-last<28){frame();return;}
  const panelBox=panel.getBoundingClientRect(),r=box.getBoundingClientRect();
  const w=innerWidth,h=innerHeight;
  const next=reduced.matches?0:lumenScroll(panelBox.top,h);
  if(Math.abs(progress-next)>.001){progress=next;onDescent(progress);}
  if(r.top>=h&&progress<=0||r.bottom<0||w<1||h<1){
   if(drawn){ctx.clearRect(0,0,width,height);drawn=false}
   return;
  }
  const dpr=Math.min(devicePixelRatio||1,w<680?1.25:1.5);
  if(w!==width||h!==height||ratio!==dpr){
   width=w;height=h;ratio=dpr;canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
   ctx.setTransform(dpr,0,0,dpr,0,0);
  }
  const t=reduced.matches?1:progress;
  if(!reduced.matches&&t<=0&&panelBox.top>=h*.95)return;
  target=pointer&&!reduced.matches?lumenGaze(pointer.x,pointer.y,r):[-.09,0];
  const dt=last?Math.min(45,now-last):16;last=now;
  const follow=reduced.matches?1:1-Math.exp(-dt/100);
  yaw+=(target[0]-yaw)*follow;pitch+=(target[1]-pitch)*follow;
  const source=core()??{x:stage.getBoundingClientRect().left+stage.clientWidth*.5,y:stage.getBoundingClientRect().top+stage.clientHeight*.40,radius:42};
  const x0=r.left+r.width*.5,y0=r.top+r.height*.50,scale=Math.min(r.width*.54,r.height*.425);
  const birth=ease((t-.02)/.16);
  ctx.clearRect(0,0,w,h);ctx.globalCompositeOperation='lighter';
  for(const p of points){
   const f=reduced.matches?1:ease((t-p.delay)/(.73-p.delay*.55));
   const [x,y,z,normal]=lumenPose(p,yaw,pitch);
   const qx=x0+x*scale,qy=y0-y*scale;
   const span=source.radius*(.15+.88*Math.sqrt(p.orbit));
   const startX=source.x+Math.cos(p.a)*span,startY=source.y+Math.sin(p.a)*span*.65;
   const trail=Math.sin(Math.PI*f)*(1-f);
   const xx=mix(startX,qx,f)+Math.sin(p.a*2+p.s*4)*Math.min(100,r.width*.18)*trail;
   const yy=mix(startY,qy,f)+Math.cos(p.a)*Math.min(74,r.height*.18)*trail;
   if(xx<-2||xx>w+2||yy<-2||yy>h+2)continue;
   const rim=Math.pow(1-Math.abs(normal),2);
   const face=clamp((normal+.08)/.76);
   const key=Math.exp(-(((x+.18)/.30)**2+((y-.62)/.38)**2));
   const rose=Math.exp(-(((x-.24)/.24)**2+((y-.08)/.72)**2));
   const collar=y<-.32 ? Math.exp(-(((y+.59)/.095)**2)) : 0;
   const lit=(.19+.44*face+.36*rim+.47*key+.23*rose+.15*collar+.26*Number(p.accent))*(z<0?.47:1);
   const color=p.accent?4:key>.69&&p.s>.40?0:rose>.63&&p.s>.24?3:x<0||p.s<.23?1:2;
   ctx.globalAlpha=clamp(birth*mix(.28+.42*p.s,lit,f));
   ctx.fillStyle='rgb('+palette[color]+')';
   const size=(.66+p.s*1.24+Number(p.accent)*.46)*mix(.95,scale/198,f);
   ctx.fillRect(xx-size*.5,yy-size*.5,size,size);
  }
  ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';
  panel.dataset.lumen='rendered';panel.dataset.lumenProgress=t.toFixed(3);
  panel.dataset.lumenYaw=yaw.toFixed(3);panel.dataset.lumenPitch=pitch.toFixed(3);
  drawn=true;
  if(!reduced.matches&&Math.abs(target[0]-yaw)+Math.abs(target[1]-pitch)>.002)frame();
 }
 const point=e=>{if(e.pointerType==='touch'||e.isPrimary===false||reduced.matches)return;pointer={x:e.clientX,y:e.clientY};frame()};
 const home=()=>{pointer=null;frame()};
 addEventListener('scroll',frame,options);addEventListener('resize',frame,options);
 addEventListener('pointermove',point,options);addEventListener('blur',home,options);
 addEventListener('pointerout',e=>{if(!e.relatedTarget)home()},options);
 document.addEventListener('visibilitychange',frame,options);reduced.addEventListener('change',home,options);
 const ro=new ResizeObserver(frame);ro.observe(box);ro.observe(stage);
 frame();
 return {pause(value){paused=value;if(paused){cancelAnimationFrame(raf);raf=0;ctx.clearRect(0,0,width,height);}else frame();},
         dispose(){abort.abort();ro.disconnect();cancelAnimationFrame(raf);}};
}

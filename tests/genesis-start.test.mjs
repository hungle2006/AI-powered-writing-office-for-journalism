import { readFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import {markEvaParticles,genesisFraming,exitPreludeMs,GENESIS_EVA_EXIT_MS} from '../web/vercel-office/public/genesis-particles.mjs';
import {lumenPoints,lumenScroll,lumenGaze,lumenPose,lumenTexture,lumenFrame,LUMEN_SAMPLES} from '../web/vercel-office/public/start-lumen.mjs';
import {portraitRows,portraitSample,portraitLookAt,portraitRig,portraitPitch,PORTRAIT_NEUTRAL,PORTRAIT_FRAMES,PORTRAIT_ROWS} from '../web/vercel-office/public/start-portrait.mjs';
import {sceneDirection,mountStartNavigation,glideEase,glideDuration,sceneReveal} from '../web/vercel-office/public/start-navigation.mjs';
import {noaPoints} from '../web/vercel-office/public/noa-point-data.mjs';
const root=new URL('../web/vercel-office/public/',import.meta.url);
const html=readFileSync(new URL('start.html',root),'utf8');
const source=html.match(/<script type="module">([\s\S]+?)<\/script>/)[1];
function fixture({reduced=false,storageError=false,scene=null}={}){
 class Element{
  constructor(){this.listeners={};this.classList={toggle(){},add(){},remove(){}};this.dataset={};this.attrs={};this.children=[];}
  addEventListener(name,fn){this.listeners[name]=fn;}
  setAttribute(name,value){this.attrs[name]=value;}
  append(child){this.children.push(child);}
 }
 const els=Object.fromEntries(['shell','start','status','scene-space','floors','scene','genesis-poster','genesis-loading','start-explore','lumen'].map(id=>[id,new Element()]));
 const nav=[],handoff=[],timers=[];
 const context={fakeScene:scene,document:{getElementById:id=>els[id],createElement:()=>new Element()},window:new Element(),matchMedia:()=>({matches:reduced}),location:{assign:url=>nav.push(url)},sessionStorage:{setItem:(key,value)=>{if(storageError)throw Error('unavailable');handoff.push([key,value]);}},setTimeout:(fn,ms)=>{timers.push({fn,ms});return timers.length;},clearTimeout(){},Date,Promise};
 // Simulate an unresolved renderer import, e.g. a slow network: Start cannot depend on it.
 vm.runInNewContext(source.replace("import('./genesis-particles.mjs?v=lumen-5')",scene?"Promise.resolve({mountGenesis:()=>({descent(){},...fakeScene})})":"new Promise(()=>{})").replace("import('./start-lumen.mjs?v=lumen-5')","new Promise(()=>{})").replace("import('./start-navigation.mjs?v=lumen-5')","new Promise(()=>{})"),context);
 return {els,nav,handoff,timers,context};
}
test('seven layers remain keyboard-accessible and toggle selection',()=>{
 const {els}=fixture();const buttons=els.floors.children;
 assert.equal(buttons.length,7);assert.ok(buttons.every(b=>b.type==='button'&&b.attrs['aria-pressed']==='false'));
 buttons[0].listeners.click();assert.equal(buttons[0].attrs['aria-pressed'],'true');assert.match(els.status.textContent,/Foundation/);
 buttons[6].listeners.click();assert.match(els.status.textContent,/Publication/);buttons[6].listeners.click();buttons[0].listeners.click();
 buttons[1].listeners.click();assert.equal(buttons[0].attrs['aria-pressed'],'false');assert.equal(buttons[1].attrs['aria-pressed'],'true');
 buttons[1].listeners.click();assert.ok(buttons.every(b=>b.attrs['aria-pressed']==='false'));
});
test('Start retains Noa handoff and dashboard route without a loaded renderer',()=>{
 const {els,nav,handoff,timers}=fixture();
 els.start.listeners.click();els.start.listeners.click();assert.equal(timers.length,1);assert.equal(timers[0].ms,1180);assert.equal(els.start.disabled,true);assert.equal(els['scene-space'].dataset.handoff,'fallback');
 timers[0].fn();assert.deepEqual(nav,['./index.html#dashboard']);assert.equal(handoff[0][0],'office-start-handoff');
});
test('reduced motion enters immediately; denied storage uses existing fallback route',()=>{
 const {els,nav,timers}=fixture({reduced:true,storageError:true});els.start.listeners.click();assert.deepEqual(nav,['./index.html?entry=start#dashboard']);assert.equal(timers.length,0);
});
test('full and mobile point samples decode as complete twelve-byte records',()=>{
 for(const [name,expected] of [['genesis-full.bin',7101036],['genesis-lite.bin',1800000]]){
  const bytes=inflateSync(readFileSync(new URL(name,root)));assert.equal(bytes.length,expected);
  for(let i=0;i<bytes.length;i+=12){assert.ok(bytes.readUInt16LE(i)<1672);assert.ok(bytes.readUInt16LE(i+2)<941);assert.ok(bytes[i+8]<=127);}
 }
});

test('animated handoff owns its duration and navigates only after EVA has formed',async()=>{
 let exits=0;const duration=exitPreludeMs(2)+GENESIS_EVA_EXIT_MS;
 const {els,nav,timers}=fixture({scene:{exit(){exits++;return duration;},reset(){}}});
 await Promise.resolve();await Promise.resolve();
 els.start.listeners.click();assert.equal(exits,1);assert.equal(timers.length,1);
 assert.equal(timers[0].ms,duration+160);assert.deepEqual(nav,[]);
 timers[0].fn();assert.deepEqual(nav,['./index.html#dashboard']);
});
test('core-only portrait indices exclude arms, energy filaments and decorative strands',()=>{
 const n=196608,buffer=new ArrayBuffer(n*20),bytes=new Uint8Array(buffer),view=new DataView(buffer);
 for(let i=0;i<n;i++){const k=i*20;bytes[k+15]=i%11===0?180:100;bytes[k+16]=i%3===0?0:255;}
 const count=markEvaParticles(buffer),mapped=new Set();let actual=0;
 for(let i=0;i<n;i++){
  const k=i*20,index=view.getUint16(k+18,true);
  const eligible=bytes[k+15]<128&&bytes[k+16]>=224&&i%71!==17&&i%113!==31&&i%167!==43;
  assert.equal(index>0,eligible);
  if(index){actual++;mapped.add((index-1)%7120);}
 }
 assert.equal(count,actual);assert.equal(mapped.size,7120,'even a lightweight tier can populate the entire EVA portrait');
 assert.equal(exitPreludeMs(9.4),0);assert.ok(exitPreludeMs(0)<=900);
});


test('Genesis keeps the opening hands and the assembled art inside their frame',()=>{
 for(const aspect of [0.72,1,1.35,1.78,2.6,4.7,7.2]){
  for(const [phase,halfWidth,halfHeight] of [[0,2.78,1.34],[9.4,1.94,1.12]]){
   const frame=genesisFraming(aspect,phase);
   assert.ok(halfWidth*frame.handFit/aspect<=.96001);
   assert.ok(halfHeight*frame.handFit<=.96001);
  }
  const fits=[2,7.8,8.4,9,9.4].map(t=>genesisFraming(aspect,t).handFit);
  assert.ok(fits.every((fit,i)=>i===0||fit>=fits[i-1]));
 }
});

test('all EVA points fit the independent centered handoff projection',()=>{
 const data=Buffer.from(noaPoints,'base64');
 for(const aspect of [0.65,1,1.2,1.78,2.7,4.7,7.2]){
  const fit=genesisFraming(aspect,9.4).portraitFit;
  let xMin=1,xMax=-1;
  for(let i=0;i<data.length;i+=5){
   const x=(data[i]-128)/118*fit/aspect;
   const y=(data[i+1]-128)/118*fit;
   assert.ok(Math.abs(x)+.003*fit/aspect<.88);
   assert.ok(Math.abs(y)+.003*fit<.88);
   xMin=Math.min(xMin,x);xMax=Math.max(xMax,x);
  }
  assert.ok(Math.abs((xMin+xMax)/2)<.005);
 }
});


test('Lumen is deterministic and each point stays finite in the bounded bust',()=>{
 const points=lumenPoints(7200);
 assert.deepEqual(points.slice(0,14),lumenPoints(14));
 assert.equal(points.length,7200);
 assert.ok(points.filter(p=>p.y>.35).length>1400);
 assert.ok(points.filter(p=>p.y<-.5).length>1300);
 assert.ok(points.every(p=>[p.x,p.y,p.z,p.nx,p.ny,p.nz,p.delay].every(Number.isFinite)
  &&Math.abs(p.x)<.95&&p.y>=-1.20&&p.y<=1.10&&Math.abs(p.z)<.64&&p.delay<.24));
});

test('native scrolling drives a reversible and bounded descent without overshoot',()=>{
 const h=800;
 const route=[h*1.15,h*.95,h*.8,h*.5,h*.22,h*.16,0,-100].map(top=>lumenScroll(top,h));
 assert.equal(route[0],0);assert.ok(route[1]>0);assert.equal(route.at(-1),1);
 assert.ok(route.every((v,i)=>i===0||v>=route[i-1]));
 assert.notEqual(route[3],0);assert.notEqual(route[3],1);
 assert.equal(lumenScroll(0,0),0);
});

test('Lumen follows both axes and the head turns more than the shoulders',()=>{
 const box={left:200,top:100,width:500,height:400};
 assert.deepEqual(lumenGaze(450,248,box),[0,0]);
 const right=lumenGaze(1600,900,box),left=lumenGaze(-400,0,box);
 assert.deepEqual(right,[.57,.24]);assert.ok(left[0]<-.5&&left[1]<0);
 const face={x:0,y:.60,z:.30,nx:0,ny:0,nz:1},body={...face,y:-.65};
 assert.ok(lumenPose(face,...right)[0]>.12);
 assert.ok(lumenPose(face,...left)[0]<-.12);
 assert.ok(Math.abs(lumenPose(body,...right)[0])<.04);
});

test('Explore scrolls inside Start history and keeps the normal modified link',()=>{
 for(const reduced of [false,true]){
  const {els,nav}=fixture({reduced});const scroll=[];let prevented=0;
  els.lumen.scrollIntoView=options=>scroll.push(options.behavior);
  const go=els['start-explore'].listeners.click;
  go({button:0,preventDefault(){prevented++}});
  go({button:0,ctrlKey:true,preventDefault(){prevented++}});
  assert.deepEqual(scroll,[reduced?'auto':'smooth']);
  assert.equal(prevented,1);
  assert.deepEqual(nav,[]);
 }
});


test('dense position and normal texture is deterministic and fits WebGL2 texture limits',()=>{
 const data=lumenTexture();assert.equal(data.length,LUMEN_SAMPLES*8);
 assert.equal(LUMEN_SAMPLES,131072);assert.ok(data.every(Number.isFinite));
 for(let i=0;i<data.length;i+=8){const n=Math.hypot(data[i+4],data[i+5],data[i+6]);assert.ok(n>.98&&n<1.02);}
});
test('fullscreen Genesis precedes the office masthead and portrait',()=>{
 const first=html.slice(html.indexOf('<section class="stage"'),html.indexOf('<section class="lumen"'));
 assert.match(first,/id="scene"/);assert.doesNotMatch(first,/<h1|<header|<button/);
 assert.match(html,/height:100svh/);assert.match(html,/position:fixed;inset:0/);
 const shader=readFileSync(new URL('genesis-particles.mjs',root),'utf8');
 assert.match(shader,/bustPoint\(uint\(gl_VertexID\),seed\)/);
 assert.match(shader,/direct=mix\(globalClip,bust.clip,descent\)/);
 assert.match(shader,/uDescent>=.999/);
 for(const [w,h] of [[320,500],[600,800],[960,800]]){
  const f=lumenFrame({left:20,top:10,width:w,height:h});
  assert.ok(f.scale*2.03<=w&&f.scale*2.10<=h+.0001);
 }
});


test('leaving via normal navigation prevents a late renderer import from mounting',async()=>{
 let descent=0;
 const {context}=fixture({scene:{descent(){descent++}}});
 context.window.listeners.pagehide({persisted:false});
 await Promise.resolve();await Promise.resolve();
 assert.equal(descent,0);
 const shader=readFileSync(new URL('genesis-particles.mjs',root),'utf8');
 assert.match(shader,/assetAbort\?\.abort\(\)/);
 assert.match(shader,/const packed=await response.arrayBuffer\(\)/);
});

test('reference motion contains valid area-quantile silhouettes and varying poses',()=>{
 const rows=portraitRows();assert.equal(rows.length,PORTRAIT_ROWS*PORTRAIT_FRAMES*4);
 for(let frame=0;frame<PORTRAIT_FRAMES;frame++){
  let prev=-1;
  for(let q=0;q<PORTRAIT_ROWS;q++){
   const [left,right,y,alpha]=rows.slice((frame*PORTRAIT_ROWS+q)*4,(frame*PORTRAIT_ROWS+q)*4+4);
   assert.ok(left>=0&&right<=1&&left<right&&y>=prev&&y<=1&&alpha===1);
   prev=y;
   const p=portraitSample(rows,frame,.4,(q+.5)/PORTRAIT_ROWS);
   assert.ok(p[0]>=left-.001&&p[0]<=right+.001);
  }
 }
 assert.notDeepEqual(portraitSample(rows,0,.5,.15),portraitSample(rows,PORTRAIT_FRAMES-1,.5,.15));
 const atlas=readFileSync(new URL('lumen-portrait.webp',root));assert.equal(atlas.toString('ascii',8,12),'WEBP');
});
test('absolute viewport gaze follows both axes, with no movement-history drift',()=>{
 const look=(x,y)=>portraitLookAt(x,y,1440,900,1080,250);
 assert.equal(look(1080,250).time,PORTRAIT_NEUTRAL);
 assert.equal(look(0,250).time,0);
 assert.equal(look(1440,250).time,1);
 assert.ok(look(100,50).yaw<-.4&&look(1400,850).yaw>.4);
 assert.ok(look(100,50).pitch<-.2&&look(100,850).pitch>.2);
 assert.equal(look(100,50).time,look(100,850).time);
 assert.equal(portraitLookAt(0,0,600,800,300,200).time,PORTRAIT_NEUTRAL);
 assert.match(html,/scene\?\.descent\(value,yaw,pitch,scrub\)/);
 assert.match(html,/lumen-particle-poster.webp/);assert.match(html,/@keyframes blink/);assert.match(html,/font-family:Inter/);
});
test('projected visor remains on the turning head, pitch leaves shoulders fixed',()=>{
 for(let f=0;f<=1;f+=.05){
  const rig=portraitRig(f),head=[rig[0],rig[1]],body=[.5,.8];
  assert.ok(rig[2]>.13&&rig[2]<.2);
  assert.ok(portraitPitch(head,-.36,rig)[1]<head[1]-.03);
  assert.ok(portraitPitch(head,.36,rig)[1]>head[1]+.03);
  assert.deepEqual(portraitPitch(body,.36,rig),body);
 }
 const shader=readFileSync(new URL('genesis-particles.mjs',root),'utf8');
 assert.match(shader,/uniform vec3 uFaceRig/);assert.match(shader,/sin\(uGaze.y\)/);
});
test('one wheel gesture snaps only at the Genesis to office boundary',()=>{
 assert.equal(sceneDirection(768,768,12),1);
 assert.equal(sceneDirection(100,768,32),1);
 assert.equal(sceneDirection(0,768,-20),-1);
 assert.equal(sceneDirection(0,768,20),0);
 assert.equal(sceneDirection(-100,768,-20),0);
 assert.equal(sceneDirection(768,768,-20),0);
 assert.equal(sceneDirection(768,768,1),0);
 assert.match(html,/class="office-screen"/);
});

test('cinematic glide is bounded, monotonic, and settles with zero edge velocity',()=>{
 assert.equal(glideEase(-1),0);assert.equal(glideEase(2),1);
 assert.ok(Math.abs(glideEase(.5)-.5)<1e-8);
 assert.ok(glideEase(.01)<.0003&&1-glideEase(.99)<.0003);
 let previous=-1;
 for(let t=0;t<=1;t+=.01){const p=glideEase(t);assert.ok(p>=previous&&p>=0&&p<=1);previous=p}
 assert.equal(glideDuration(768,768),1180);
 assert.ok(glideDuration(192,768)<glideDuration(768,768));
});
test('headline, intro, action and architecture enter in order without changing layout',()=>{
 const first=sceneReveal(0),middle=sceneReveal(.58),last=sceneReveal(1);
 assert.ok(Object.values(first).every(v=>v===0));
 assert.ok(Object.values(last).every(v=>v===1));
 assert.ok(middle.masthead>middle.title&&middle.title>middle.description&&middle.description>middle.action&&middle.action>middle.architecture);
 assert.match(html,/--enter-title/);assert.match(html,/--enter-architecture/);
 assert.match(html,/navigation\.go\(1\)/);
});

test('wheel glide can reverse without a discontinuity and leaves lower content native',()=>{
 let clock=0,scrollY=0,serial=0;
 const frames=new Map(),events={},office={dataset:{},style:{setProperty(){}}};
 const panel={parentElement:office,getBoundingClientRect:()=>({top:768-scrollY})};
 const window={get scrollY(){return scrollY},scrollTo({top}){scrollY=top},addEventListener(name,fn){events[name]=fn}};
 const context={window,innerHeight:768,document:{hidden:false,documentElement:{scrollHeight:1536}},performance:{now:()=>clock},AbortController,
  requestAnimationFrame(fn){frames.set(++serial,fn);return serial},cancelAnimationFrame(id){frames.delete(id)}};
 const source=readFileSync(new URL('start-navigation.mjs',root),'utf8').replace(/export /g,'');
 const mount=vm.runInNewContext(source+';mountStartNavigation',context);
 const controller=mount({panel,reduced:{matches:false,addEventListener(){}}});
 const wheel=delta=>{let prevented=false;events.wheel({deltaY:delta,deltaX:0,deltaMode:0,cancelable:true,preventDefault(){prevented=true}});return prevented};
 const step=ms=>{clock+=ms;const callbacks=[...frames];frames.clear();for(const [,fn] of callbacks)fn(clock)};
 assert.equal(wheel(48),true);assert.equal(office.dataset.sceneTravel,'forward');
 step(350);assert.ok(scrollY>100&&scrollY<768);
 const before=scrollY;assert.equal(wheel(-48),true);assert.equal(office.dataset.sceneTravel,'backward');assert.equal(scrollY,before);
 step(250);assert.ok(scrollY<before&&scrollY>0);
 step(1180);assert.equal(scrollY,0);assert.equal(office.dataset.sceneTravel,'idle');
 clock+=300;assert.equal(wheel(48),true);step(350);assert.equal(wheel(48),true);
 step(1180);assert.equal(scrollY,768);assert.equal(office.dataset.sceneProgress,'1.000');
 // A continuous stream of wheel ticks cannot renew the post-glide lock.
 for(let i=0;i<2;i++){clock+=100;assert.equal(wheel(48),true);}
 clock+=100;assert.equal(wheel(48),false);
 for(let i=0;i<12;i++){clock+=100;assert.equal(wheel(48),false);}
 controller.dispose();
});

import test from 'node:test';import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {runInNewContext} from 'node:vm';
import {createFrameClock,prefersEconomy,officeVisible,bindOfficeLoop} from '../web/vercel-office/public/runtime-performance.mjs';
import {createDraftPersistence} from '../web/vercel-office/public/editor-storage.mjs';
test('120Hz updates capped near 60/30Hz and bounded simulation time',()=>{for(const low of [false,true]){const clock=createFrameClock();let count=0,elapsed=0;for(let i=0;i<=120;i++){const dt=clock.step(i*1000/120,low);if(dt!==null){count++;elapsed+=dt}}assert.equal(count,low?31:61);assert.ok(Math.abs(elapsed-1)<.001);clock.reset();assert.equal(clock.step(100000,low),0);assert.equal(clock.step(105000,low),.1)}});
test('economy mode for mobile or low capability, manual quality remains possible',()=>{assert.equal(prefersEconomy({mobile:true}),true);assert.equal(prefersEconomy({memory:4,cores:8}),true);assert.equal(prefersEconomy({memory:8,cores:12}),false);assert.equal(prefersEconomy({}),false)});
test('writing dashboard and background stop office',()=>{const panel={hidden:false},body={dataset:{}},doc={hidden:false};assert.equal(officeVisible(panel,body,doc),true);panel.hidden=true;assert.equal(officeVisible(panel,body,doc),false);panel.hidden=false;body.dataset.v24View='dashboard';assert.equal(officeVisible(panel,body,doc),false);delete body.dataset.v24View;doc.hidden=true;assert.equal(officeVisible(panel,body,doc),false)});
test('batch writes, flush and explicit save',()=>{let writes=0,callback=null;const p=createDraftPersistence(()=>writes++,{schedule:fn=>{callback=fn;return 1},cancel:()=>{callback=null}});for(let i=0;i<100;i++)p.mark();assert.equal(writes,0);assert.equal(p.pending,true);p.flush();assert.equal(writes,1);assert.equal(callback,null);p.mark();callback();assert.equal(writes,2);p.save();assert.equal(writes,3)});

test('disposing office loop removes every listener and cannot restart it',()=>{
 const previous={document:globalThis.document,window:globalThis.window,MutationObserver:globalThis.MutationObserver,IntersectionObserver:globalThis.IntersectionObserver};
 const doc=new EventTarget(),win=new EventTarget(),canvas=new EventTarget(),panel={hidden:false},loops=[],observers=[];
 doc.hidden=false;doc.body={dataset:{}};doc.getElementById=()=>panel;
 const observer=class{constructor(fn){this.fn=fn;observers.push(this)}observe(){}disconnect(){this.disconnected=true}};
 try{
  Object.assign(globalThis,{document:doc,window:win,MutationObserver:observer,IntersectionObserver:observer});
  const renderer={domElement:canvas,setAnimationLoop:fn=>loops.push(fn)},frame=()=>{};
  const stop=bindOfficeLoop(renderer,frame,{});
  assert.deepEqual(loops,[frame]);
  doc.hidden=true;doc.dispatchEvent(new Event('visibilitychange'));assert.deepEqual(loops,[frame,null]);
  doc.hidden=false;doc.dispatchEvent(new Event('visibilitychange'));assert.deepEqual(loops,[frame,null,frame]);
  stop();stop();assert.deepEqual(loops,[frame,null,frame,null]);assert.ok(observers.every(o=>o.disconnected));
  win.dispatchEvent(new Event('office-view'));canvas.dispatchEvent(new Event('webglcontextlost'));doc.dispatchEvent(new Event('visibilitychange'));
  assert.deepEqual(loops,[frame,null,frame,null]);
 }finally{for(const [key,value] of Object.entries(previous)){if(value===undefined)delete globalThis[key];else globalThis[key]=value}}
});

test('overview Noa samples latest pointer geometry once per painted frame',async()=>{
 const path=new URL('../web/vercel-office/public/overview-noa.mjs',import.meta.url);
 const source=await readFile(path,'utf8');
 // Keep the real event/scheduling/render code, replacing just the point asset.
 const entry="import('./noa-point-data.mjs')";
 assert.ok(source.includes(entry));
 const frames=[],events=new Map();let reads=0,left=100,size,intersection;
 const canvas={dataset:{},getContext:()=>({setTransform(){},clearRect(){},fillRect(){}}),
  getBoundingClientRect(){reads++;return {left,top:200,width:300,height:300}}};
 runInNewContext(source.replace(entry,"Promise.resolve({noaPoints:'gICAgAA='})"),{
  document:{hidden:false,getElementById:()=>canvas,addEventListener(){}},
  window:{addEventListener:(name,fn)=>events.set(name,fn)},
  matchMedia:()=>({matches:false,addEventListener(){}}),atob,
  innerWidth:1200,innerHeight:800,devicePixelRatio:1,
  requestAnimationFrame(fn){frames.push(fn);return 1},
  ResizeObserver:class{constructor(fn){size=fn}observe(){}},
  IntersectionObserver:class{constructor(fn){intersection=fn}observe(){}}
 });
 size();intersection([{isIntersecting:true}]);await Promise.resolve();await Promise.resolve();
 assert.equal(frames.length,1);
 const frame=now=>frames.shift()(now);
 frame(100);
 const point=(x,pointerType='mouse')=>events.get('pointermove')({isPrimary:true,type:'pointermove',pointerType,clientX:x,clientY:400});
 const before=reads;
 for(let i=0;i<119;i++)point(80);
 point(900);
 assert.equal(reads,before,'pointer events must not read layout synchronously');
 frame(116);assert.equal(reads,before,'skipped animation frames must not read layout');
 frame(133);assert.equal(reads,before+1);
 assert.ok(Number(canvas.dataset.noaYaw)>-.13,'latest right-hand target, not preceding left-hand events');
 point(80,'touch');frame(166);assert.equal(reads,before+1,'touch moves do not retarget gaze');
 left=1000;events.get('scroll')();assert.equal(reads,before+1);
 const old=Number(canvas.dataset.noaYaw);frame(199);assert.equal(reads,before+2);
 assert.ok(Number(canvas.dataset.noaYaw)<old,'scroll recomputes canvas position using the last pointer');
 events.get('blur')();frame(232);assert.equal(reads,before+2,'cleared pointer does not read layout');
});

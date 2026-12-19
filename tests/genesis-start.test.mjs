import { readFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import {markEvaParticles,exitPreludeMs,GENESIS_EVA_EXIT_MS} from '../web/vercel-office/public/genesis-particles.mjs';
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
 const els=Object.fromEntries(['shell','start','status','scene-space','floors','scene','genesis-poster','genesis-loading'].map(id=>[id,new Element()]));
 const nav=[],handoff=[],timers=[];
 const context={fakeScene:scene,document:{getElementById:id=>els[id],createElement:()=>new Element()},window:new Element(),matchMedia:()=>({matches:reduced}),location:{assign:url=>nav.push(url)},sessionStorage:{setItem:(key,value)=>{if(storageError)throw Error('unavailable');handoff.push([key,value]);}},setTimeout:(fn,ms)=>{timers.push({fn,ms});return timers.length;},clearTimeout(){},Date,Promise};
 // Simulate an unresolved renderer import, e.g. a slow network: Start cannot depend on it.
 vm.runInNewContext(source.replace("import('./genesis-particles.mjs')",scene?"Promise.resolve({mountGenesis:()=>fakeScene})":"new Promise(()=>{})"),context);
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

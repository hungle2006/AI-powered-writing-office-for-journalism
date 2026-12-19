import { readFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
const root=new URL('../web/vercel-office/public/',import.meta.url);
const html=readFileSync(new URL('start.html',root),'utf8');
const source=html.match(/<script type="module">([\s\S]+?)<\/script>/)[1];
function fixture({reduced=false,storageError=false}={}){
 class Element{
  constructor(){this.listeners={};this.classList={toggle(){},add(){},remove(){}};this.dataset={};this.attrs={};this.children=[];}
  addEventListener(name,fn){this.listeners[name]=fn;}
  setAttribute(name,value){this.attrs[name]=value;}
  append(child){this.children.push(child);}
 }
 const els=Object.fromEntries(['shell','start','status','scene-space','floors','scene','genesis-poster','genesis-loading'].map(id=>[id,new Element()]));
 const nav=[],handoff=[],timers=[];
 const context={document:{getElementById:id=>els[id],createElement:()=>new Element()},window:new Element(),matchMedia:()=>({matches:reduced}),location:{assign:url=>nav.push(url)},sessionStorage:{setItem:(key,value)=>{if(storageError)throw Error('unavailable');handoff.push([key,value]);}},setTimeout:(fn,ms)=>{timers.push({fn,ms});return timers.length;},clearTimeout(){},Date,Promise};
 // Simulate an unresolved renderer import, e.g. a slow network: Start cannot depend on it.
 vm.runInNewContext(source.replace("import('./genesis-particles.mjs')","new Promise(()=>{})"),context);
 return {els,nav,handoff,timers,context};
}
test('seven layers remain keyboard-accessible and toggle selection',()=>{
 const {els}=fixture();const buttons=els.floors.children;
 assert.equal(buttons.length,7);assert.ok(buttons.every(b=>b.type==='button'&&b.attrs['aria-pressed']==='false'));
 buttons[0].listeners.click();assert.equal(buttons[0].attrs['aria-pressed'],'true');assert.match(els.status.textContent,/Publication/);
 buttons[1].listeners.click();assert.equal(buttons[0].attrs['aria-pressed'],'false');assert.equal(buttons[1].attrs['aria-pressed'],'true');
 buttons[1].listeners.click();assert.ok(buttons.every(b=>b.attrs['aria-pressed']==='false'));
});
test('Start retains Noa handoff and dashboard route without a loaded renderer',()=>{
 const {els,nav,handoff,timers}=fixture();
 els.start.listeners.click();els.start.listeners.click();assert.equal(timers.length,1);assert.equal(timers[0].ms,1180);assert.equal(els.start.disabled,true);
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

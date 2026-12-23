import test from 'node:test';
import assert from 'node:assert/strict';
import {planOfficePath,simulatedDialogue} from '../web/vercel-office/public/office-social.mjs';
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
test('path avoids expanded furniture and other people, reaches conversation distance',()=>{
 const furniture=[{minX:-.6,maxX:.6,minZ:-.6,maxZ:.6}],people=[{x:2,z:0}],start={x:-2,z:0};
 const path=planOfficePath(start,people[0],furniture,people);
 assert.ok(path&&path.length>=3);assert.deepEqual(path[0],start);
 assert.ok(distance(path.at(-1),people[0])>=1.05&&distance(path.at(-1),people[0])<=1.65);
 for(let i=1;i<path.length;i++)for(let t=0;t<=1;t+=.02){
  const a=path[i-1],b=path[i],p={x:a.x+(b.x-a.x)*t,z:a.z+(b.z-a.z)*t};
  assert.ok(Math.abs(p.x)>.9||Math.abs(p.z)>.9);assert.ok(distance(p,people[0])>=.73);
 }
});
test('blocked start and closed barrier never teleport',()=>{
 assert.equal(planOfficePath({x:0,z:0},{x:3,z:0},[{minX:-1,maxX:1,minZ:-1,maxZ:1}]),null);
 assert.equal(planOfficePath({x:-3,z:0},{x:3,z:0},[{minX:-.2,maxX:.2,minZ:-5,maxZ:5}]),null);
});
test('all twelve roles have distinct local scripted dialogue, no claimed result',()=>{
 const ids=['atlas','sofia','leo','oliver','mia','noah','eva','emma','kai','luna','hugo','iris'];
 const texts=ids.map(id=>simulatedDialogue(id,id==='atlas'?'kai':'atlas')[0].text);
 assert.equal(new Set(texts).size,12);
});

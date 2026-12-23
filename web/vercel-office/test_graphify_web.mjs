import assert from 'node:assert/strict';
import test from 'node:test';
import {indexGraph,filterGraph,contextFor,pageWindow,rangeLabel,relationPage,groupSummary,groupLabel,pushTrail,usableSnapshot,formatCreated,freshnessText,mapEdges} from './public/graphify.mjs';
const g={commit:'a'.repeat(40),nodes:[['foo','src/a.py',1,0],['bar','src/b.py',2,1]],edges:[[0,1,'INFERRED','calls']]};
test('index, filter and agent context',()=>{
const a=indexGraph(g);assert.equal(a[0][0].direction,'→');assert.equal(a[1][0].direction,'←');assert.deepEqual(filterGraph(g,'b.py'),[1]);assert.deepEqual(filterGraph(g,'','0'),[0]);assert.match(contextFor(g,0,a[0]),/INFERRED/);assert.match(contextFor(g,0,a[0]),/src\/b.py/);
});
// A hub with 130 direct relations: the list view must stay one bounded page at a time, every relation reachable, with a way back.
const hub={commit:'b'.repeat(40),nodes:[['Hub','web/hub.py',1,0]],edges:[]};
for(let i=1;i<=130;i++){hub.nodes.push(['N'+i,'web/n'+i+'.py',1,1]);hub.edges.push(i%3?[0,i,i%2?'EXTRACTED':'INFERRED','calls']:[i,0,'EXTRACTED','imports'])}
test('relation pages stay bounded and cover every relation once',()=>{
  const edges=indexGraph(hub)[0];assert.equal(edges.length,130);
  const first=relationPage(edges,'',1);assert.equal(first.items.length,12);assert.equal(first.pageCount,11);assert.equal(rangeLabel(first,'liên kết'),'1–12 / 130 liên kết');
  const seen=[];for(let p=1;p<=first.pageCount;p++){const view=relationPage(edges,'',p);assert.ok(view.items.length<=12,'page '+p+' grows past the page size');seen.push(...view.items)}
  assert.equal(seen.length,130);assert.equal(new Set(seen).size,130);
  const last=relationPage(edges,'',999);assert.equal(last.page,11);assert.equal(last.items.length,10);assert.equal(rangeLabel(last,'liên kết'),'121–130 / 130 liên kết');
  assert.equal(relationPage(edges,'',-4).page,1,'going back past the first page stays on page 1');
  const ordered=relationPage(edges,'',1,130).items;const rank=e=>(e.direction==='→'?0:2)+(e.confidence==='INFERRED'?1:0);
  assert.ok(ordered.every((e,i)=>!i||rank(ordered[i-1])<=rank(e)),'outgoing first, extracted before inferred');
  const incoming=relationPage(edges,'←',1);assert.equal(incoming.total,43);assert.ok(incoming.items.every(e=>e.direction==='←'));
  assert.equal(relationPage(edges,'→',1).total,87);assert.equal(relationPage([],'',3).items.length,0);
});
test('page window clamps and labels the range',()=>{
  assert.deepEqual(pageWindow(17,2,8),{page:2,pageCount:3,start:8,end:16,total:17});assert.equal(rangeLabel(pageWindow(17,2,8),'kết quả'),'9–16 / 17 kết quả');
  assert.deepEqual(pageWindow(0,5,8),{page:1,pageCount:1,start:0,end:0,total:0});assert.equal(rangeLabel(pageWindow(5,1,8),'kết quả'),'5 kết quả');
  assert.equal(pageWindow(17,NaN,8).page,1);
});
test('architecture groups describe real members only',()=>{
  const s=groupSummary({nodes:[['a','web/vercel-office/a.py',1,2],['b','web/vercel-office/public/b.mjs',1,2],['c','desktop/c.mjs',1,2],['d','x.py',0,-1]]});
  assert.deepEqual(s.map(x=>[x.id,x.count,x.folder,x.mixed]),[[-1,1,'thư mục gốc',false],[2,3,'web/vercel-office',true]]);
  assert.equal(groupLabel(s[1]),'Nhóm 2 · chủ yếu web/vercel-office · 3 thành phần');assert.equal(groupLabel(s[0]),'Chưa xếp nhóm · thư mục gốc · 1 thành phần');
});
test('exploration trail is bounded and can step back',()=>{
  let t=[];for(const id of [4,7,9])t=pushTrail(t,id);assert.deepEqual(t,[4,7,9]);
  assert.deepEqual(pushTrail(t,7),[4,7]);
  for(let i=10;i<20;i++)t=pushTrail(t,i);assert.equal(t.length,6);assert.deepEqual(t.slice(-1),[19]);
});
test('only a real published snapshot is shown, with its commit',()=>{
  const snap={schema:'office.graphify.web.v1',commit:'c'.repeat(40),created_at:'2026-12-14T12:05:00+00:00',nodes:[['a','a.py',1,0]],edges:[],changed:[]};
  assert.equal(usableSnapshot(snap),true);
  for(const bad of [null,{...snap,commit:'placeholder'},{...snap,schema:'demo'},{...snap,nodes:[]},{...snap,edges:undefined}])assert.equal(usableSnapshot(bad),false);
  assert.equal(formatCreated(snap.created_at),'14/12/2026 12:05 UTC');assert.equal(formatCreated('not a date'),'');assert.equal(formatCreated(undefined),'');
  assert.equal(freshnessText({freshness:'match'}),'Khớp bản đang triển khai');
  assert.equal(freshnessText({freshness:'different',deployment_commit:'d'.repeat(40)}),'Commit bản đồ khác bản đang triển khai ('+'d'.repeat(12)+')');
  assert.equal(freshnessText({freshness:'unknown'}),'Chưa xác minh commit bản đang triển khai');assert.equal(freshnessText({}),'Chưa xác minh commit bản đang triển khai');
});

// Studio diagram paths must join the outside edges, not cross the focus card.
import {edgeGeometry} from './public/graphify-diagram-enhance.mjs';
test('diagram joins card edges, distributes ports and skips stacked lanes',()=>{
  const box={left:100,top:80},focus={left:300,right:450,top:200,height:120};
  const left={left:120,right:260,top:160,height:50},right={left:490,right:630,top:290,height:50};
  const incoming=edgeGeometry(box,focus,left,true,0,3);
  assert.deepEqual([incoming.x1,incoming.x2,incoming.y1,incoming.y2],[160,200,105,150]);
  assert.equal(edgeGeometry(box,focus,left,true,2,3).y2,210);
  const outgoing=edgeGeometry(box,focus,right,false,1,3);
  assert.deepEqual([outgoing.x1,outgoing.x2,outgoing.y1,outgoing.y2],[350,390,180,235]);
  assert.match(outgoing.d,/^M350 180 C.* 390 235$/);
  assert.equal(edgeGeometry(box,focus,{...left,right:310},true,0,1),null);
});

test('confidence filter is applied before diagram lane limit and preserves direction',()=>{
 const edges=[
   ...Array.from({length:6},(_,id)=>({id,direction:'→',confidence:'EXTRACTED'})),
   {id:0,direction:'→',confidence:'INFERRED'},
   {id:7,direction:'→',confidence:'INFERRED'},
   {id:8,direction:'←',confidence:'INFERRED'}
 ];
 assert.deepEqual(mapEdges(edges,'→').slice(0,4).map(e=>e.id),[0,1,2,3]);
 assert.deepEqual(mapEdges(edges,'→','inferred').map(e=>e.id),[0,7]);
 assert.deepEqual(mapEdges(edges,'←','inferred').map(e=>e.id),[8]);
 assert.equal(mapEdges(edges,'←','extracted').length,0);
});

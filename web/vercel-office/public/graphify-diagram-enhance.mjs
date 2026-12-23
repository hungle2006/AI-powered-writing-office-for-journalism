/* Graphify v5.1: progressive enhancement of the existing read-only map. */
export function edgeGeometry(box,focus,node,incoming,index,count){
 const focusY=focus.top-box.top+focus.height*(index+1)/(count+1);
 const nodeY=node.top-box.top+node.height/2;
 const x1=(incoming?node.right:focus.right)-box.left;
 const x2=(incoming?focus.left:node.left)-box.left;
 const y1=incoming?nodeY:focusY,y2=incoming?focusY:nodeY;
 const gap=x2-x1;
 if(gap<10)return null;
 const dx=gap*.46;
 return {x1,x2,y1,y2,d:`M${x1} ${y1} C${x1+dx} ${y1} ${x2-dx} ${y2} ${x2} ${y2}`};
}
const map=globalThis.document?.getElementById('map');
const view=globalThis.document?.getElementById('map-view');
if(map&&view){
 const state={filter:'all',compact:false,zoom:100,selected:null,frame:0};
 const bar=document.createElement('div');bar.className='gf-toolbar';bar.setAttribute('aria-label','Tùy chọn hiển thị sơ đồ');
 bar.innerHTML='<fieldset><legend>Quan hệ</legend><button type="button" data-filter="all" aria-pressed="true">Tất cả</button><button type="button" data-filter="extracted" aria-pressed="false">Trích xuất</button><button type="button" data-filter="inferred" aria-pressed="false">Suy ra</button></fieldset><fieldset><legend>Hiển thị</legend><button type="button" data-density aria-pressed="false">Thu gọn</button><button type="button" data-zoom="-10" aria-label="Thu nhỏ">−</button><output aria-live="polite">100%</output><button type="button" data-zoom="10" aria-label="Phóng to">+</button></fieldset>';
 view.insertBefore(bar,map);
 map.classList.add('gf-diagram');
 const ns='http://www.w3.org/2000/svg';
 let svg=document.createElementNS(ns,'svg');svg.classList.add('gf-paths');svg.setAttribute('aria-hidden','true');
 function queue(){if(state.frame)return;state.frame=requestAnimationFrame(()=>{state.frame=0;draw()})}
 function draw(){
  if(view.hidden||!map.isConnected)return;
  const focus=map.querySelector('.map-focus');
  if(!focus)return;
  for(const node of map.querySelectorAll('.map-node')){
   node.classList.remove('gf-highlight','gf-dimmed');
  }
  map.classList.toggle('gf-compact',state.compact);
  map.style.setProperty('--gf-zoom',String(state.zoom/100));
  const old=map.querySelector(':scope > svg.gf-paths');
  if(old)old.remove();
  svg=document.createElementNS(ns,'svg');svg.classList.add('gf-paths');svg.setAttribute('aria-hidden','true');
  const box=map.getBoundingClientRect(),fr=focus.getBoundingClientRect();
  svg.setAttribute('viewBox','0 0 '+Math.max(1,map.clientWidth)+' '+Math.max(1,map.clientHeight));
  // The mobile map stacks its lanes, so the existing textual direction cues
  // remain authoritative there. On desktop connect only across the gaps.
  const marker=(x,y,inferred)=>{
   const shape=document.createElementNS(ns,inferred?'polygon':'rect');
   shape.classList.add('gf-endpoint');
   if(inferred){
    shape.setAttribute('points',`${x},${y-3.5} ${x+3.5},${y} ${x},${y+3.5} ${x-3.5},${y}`);
   }else{
    shape.setAttribute('x',x-3);shape.setAttribute('y',y-3);
    shape.setAttribute('width',6);shape.setAttribute('height',6);
   }
   return shape;
  };
  const items=[];
  for(const lane of map.querySelectorAll('.map-lane')){
   const incoming=lane.classList.contains('incoming');
   const nodes=[...lane.querySelectorAll('.map-node')];
   const rects=nodes.map(n=>n.getBoundingClientRect());
   for(let index=0;index<nodes.length;index++){
    items.push({node:nodes[index],rect:rects[index],incoming,index,total:nodes.length});
   }
  }
  const hasSelected=Boolean(state.selected&&map.contains(state.selected));
  const frag=document.createDocumentFragment();
  for(const {node,rect,incoming,index,total} of items){
   const geometry=edgeGeometry(box,fr,rect,incoming,index,total);
   if(!geometry)continue;
   const {x1,x2,y1,y2,d}=geometry,inferred=node.classList.contains('inferred');
   const link=document.createElementNS(ns,'g');
   link.classList.add('gf-link');
   link.classList.toggle('gf-inferred',inferred);
   link.dataset.nodeId=node.dataset.id||'';
   const path=document.createElementNS(ns,'path');
   path.setAttribute('d',d);
   // Offset each marker into the open gap so the opaque cards never cover it.
   link.append(path,marker(x1+4,y1,inferred),marker(x2-4,y2,inferred));
   if(hasSelected){
    const active=state.selected===node;
    link.classList.add(active?'gf-highlight':'gf-dimmed');
    node.classList.toggle('gf-highlight',active);node.classList.toggle('gf-dimmed',!active);
   }
   frag.append(link);
  }
  svg.append(frag);
  map.prepend(svg);
 }
 function applyHighlight(){
  const hasSelected=Boolean(state.selected&&map.contains(state.selected));
  for(const node of map.querySelectorAll('.map-node')){
   if(!hasSelected){node.classList.remove('gf-highlight','gf-dimmed');continue;}
   const active=state.selected===node;
   node.classList.toggle('gf-highlight',active);node.classList.toggle('gf-dimmed',!active);
  }
  const selId=hasSelected?(state.selected.dataset.id||''):'';
  for(const link of map.querySelectorAll(':scope > svg.gf-paths > g.gf-link')){
   if(!hasSelected){link.classList.remove('gf-highlight','gf-dimmed');continue;}
   const active=Boolean(selId)&&link.dataset.nodeId===selId;
   link.classList.toggle('gf-highlight',active);link.classList.toggle('gf-dimmed',!active);
  }
 }
 bar.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.filter){
   state.filter=b.dataset.filter;for(const item of bar.querySelectorAll('[data-filter]'))item.setAttribute('aria-pressed',String(item===b));
   map.dispatchEvent(new CustomEvent('graphify:confidence-filter',{detail:state.filter}));
  }else if(b.hasAttribute('data-density')){
   state.compact=!state.compact;b.setAttribute('aria-pressed',String(state.compact));
  }else if(b.dataset.zoom){
   state.zoom=Math.max(75,Math.min(125,state.zoom+Number(b.dataset.zoom)));
   bar.querySelector('output').textContent=state.zoom+'%';
   bar.querySelector('[data-zoom="-10"]').disabled=state.zoom<=75;
   bar.querySelector('[data-zoom="10"]').disabled=state.zoom>=125;
  }else return;
  state.selected=null;queue();
 });
 map.addEventListener('pointerover',e=>{const node=e.target.closest('.map-node');if(node&&node!==state.selected){state.selected=node;applyHighlight()}});
 map.addEventListener('pointerout',e=>{if(!e.relatedTarget?.closest?.('.map-node')){state.selected=null;applyHighlight()}});
 map.addEventListener('focusin',e=>{const node=e.target.closest('.map-node');if(node){state.selected=node;applyHighlight()}});
 map.addEventListener('focusout',()=>{state.selected=null;applyHighlight()});
 new MutationObserver(changes=>{if(changes.some(c=>[...c.addedNodes,...c.removedNodes].some(n=>n.nodeType===1&&!n.classList?.contains('gf-paths'))))queue()}).observe(map,{childList:true});
 if(typeof ResizeObserver!=='undefined')new ResizeObserver(queue).observe(map);
 document.getElementById('show-map')?.addEventListener('click',queue);
 window.addEventListener('resize',queue,{passive:true});
 queue();
}

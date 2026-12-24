/** Shared liquid navigation presentation; never intercept actual navigation. */
const nav=document.getElementById('office-global-nav');
if(nav){
 // Publish the actual header height; the mobile disclosure may add another row.
 const shell=nav.parentElement;
 if(document.body.classList.contains('studio-shell-v2')&&typeof ResizeObserver!=='undefined'){
  const measure=()=>document.documentElement.style.setProperty('--studio-header-height',Math.ceil(shell.getBoundingClientRect().height)+'px');
  new ResizeObserver(measure).observe(shell);
  measure();
 }
 // On the portrait dashboard, let the brand scroll away but keep the rail reachable.
 // Only its visual lift changes on scroll: no intercepted gestures or resized rows.
 if(document.body.classList.contains('editorial-studio')&&typeof ResizeObserver!=='undefined'){
  const portrait=matchMedia('(max-width: 800px) and (min-height: 501px)');
  let scrollFrame=0;
  const enabled=()=>portrait.matches&&document.body.dataset.v24View==='dashboard';
  const renderDepth=()=>{
   scrollFrame=0;
   const inset=parseFloat(getComputedStyle(shell).getPropertyValue('--studio-header-inset'))||8;
   shell.toggleAttribute('data-rail-pinned',enabled()&&!shell.hasAttribute('data-floating-manual')&&window.scrollY>0&&nav.getBoundingClientRect().top<=inset+1);
  };
  const onScroll=()=>{
   if(enabled()&&!scrollFrame)scrollFrame=requestAnimationFrame(renderDepth);
  };
  const layout=()=>{
   shell.toggleAttribute('data-portrait-rail',enabled());
   if(enabled()){
    const offset=nav.getBoundingClientRect().top-shell.getBoundingClientRect().top;
    document.documentElement.style.setProperty('--studio-rail-offset',offset+'px');
   }else document.documentElement.style.removeProperty('--studio-rail-offset');
   if(!enabled())shell.removeAttribute('data-rail-pinned');
   onScroll();
  };
  const railSize=new ResizeObserver(layout);
  railSize.observe(shell);railSize.observe(nav);
  new MutationObserver(layout).observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});
  document.addEventListener('scroll',onScroll,{passive:true});
  portrait.addEventListener('change',layout);
  window.addEventListener('pageshow',layout);
  layout();
 }
 const icons={
  'Tổng quan':['M4 4.5h6v6H4zm10 0h6v6h-6zm-10 10h6v5H4zm10 0h6v5h-6z'],
  'Văn phòng 3D':['M12 2 3 7v10l9 5 9-5V7L12 2z','m3 7 9 5 9-5M12 12v10'],
  'Bàn biên tập':['M13 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-8','m16 3 5 5M10 14l-1 4 4-1 8-8-3-3-8 8z'],
  'Cấu hình AI':['M4 6h16M4 12h16M4 18h16','M9 3v6M15 9v6M9 15v6'],
  'Agent':['M12 3v3M4 9h16a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2z','M8 13v2M16 13v2M9 17h6'],
  'Không gian tệp':['M3 7a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'],
  'Cloud':['M6.5 18A4.5 4.5 0 1 1 7 9a6 6 0 0 1 11.4 2.1A3.5 3.5 0 0 1 18 18z'],
  'Download':['M12 3v11m-4-4 4 4 4-4M5 15v4a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-4']
 };
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const activeSelector='[aria-pressed="true"],[aria-current="page"],[aria-current="location"]';
 const storageKey='office-nav-pop-v3';
 const svgNS='http://www.w3.org/2000/svg';
 let last=null, timer=null;
 function decorate(){
  for(const item of nav.querySelectorAll(':scope > :is(a,button)')){
   if(item.querySelector('.liquid-nav-icon'))continue;
   const name=item.textContent.trim(),paths=icons[name];if(!paths)continue;
   item.dataset.navLabel=name;
   const icon=document.createElement('span');icon.className='liquid-nav-icon';icon.setAttribute('aria-hidden','true');
   const svg=document.createElementNS(svgNS,'svg');for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':'1.65','stroke-linecap':'round','stroke-linejoin':'round',focusable:'false'}))svg.setAttribute(k,v);
   for(const d of paths){const p=document.createElementNS(svgNS,'path');p.setAttribute('d',d);svg.append(p)}
   icon.append(svg);const label=document.createElement('span');label.className='liquid-nav-label';label.textContent=name;const dot=document.createElement('span');dot.className='liquid-nav-dot';dot.setAttribute('aria-hidden','true');item.replaceChildren(icon,label,dot);
  }
  nav.classList.add('liquid-ready');
 }

 function setBusy(value){
  if(value)document.body.dataset.officeNavBusy='true';else delete document.body.dataset.officeNavBusy;
  window.dispatchEvent(new Event('office-nav-motion'));
 }
 function stop(){
  if(timer!==null)clearTimeout(timer);timer=null;
  last?.classList.remove('liquid-nav-pop');last=null;
  if(document.body.dataset.officeNavBusy==='true')setBusy(false);
 }
 function pop(item){
  if(reduced.matches||!item?.querySelector('.liquid-nav-icon')||last===item)return;
  if(timer!==null)clearTimeout(timer);
  last?.classList.remove('liquid-nav-pop');last=item;setBusy(true);item.classList.add('liquid-nav-pop');
  timer=setTimeout(stop,455);
 }
 // Read once on arrival, not on every ARIA mutation or local tab click.
 function restore(){
  try{
   const raw=sessionStorage.getItem(storageKey);if(!raw)return;
   sessionStorage.removeItem(storageKey);
   const data=JSON.parse(raw);
   if(!data||Date.now()-data.time>8000)return;
   const active=nav.querySelector(activeSelector);
   if(active?.dataset.navLabel!==data.label)return;
   const source=originals.find(item=>item.dataset.navLabel===data.from);
   if(source&&fullyVisible(source))alignIndicator(true,source);
   pop(active);
  }catch{}
 }
 // Keep the original controls and order on desktop. On mobile put Agent
 // among the four lead items, in both the visual order and the tab order.
 const compact=matchMedia('(max-width: 800px)');
 const plate=document.createElement('span');
 plate.className='liquid-nav-plate';
 plate.setAttribute('aria-hidden','true');
 let targetBox=null, slide=null;

 function box(item){
  if(!item?.getClientRects().length)return null;
  const container=nav.getBoundingClientRect(),rect=item.getBoundingClientRect();
  return {x:rect.left-container.left-nav.clientLeft+nav.scrollLeft,
          y:rect.top-container.top-nav.clientTop+nav.scrollTop,width:rect.width,height:rect.height};
 }
 function fullyVisible(item){
  if(!compact.matches)return true;
  const rect=box(item);
  return rect&&rect.x>=nav.scrollLeft-1&&rect.x+rect.width<=nav.scrollLeft+nav.clientWidth+1;
 }
 function focusedItem(){
  const item=document.activeElement;
  return item?.parentElement===nav?item:null;
 }
 function revealItem(item=nav.querySelector(activeSelector)){
  if(!compact.matches)return;
  const rect=box(item);
  if(!rect)return;
  const gap=5,left=nav.scrollLeft,right=left+nav.clientWidth;
  // Reveal only when necessary and only inside the rail, never scroll the page.
  if(rect.x<left)nav.scrollLeft=rect.x-gap;
  else if(rect.x+rect.width>right)nav.scrollLeft=rect.x+rect.width-nav.clientWidth+gap;
 }
 const translate=({x,y})=>`translate3d(${x}px,${y}px,0)`;
 function alignIndicator(animate,origin){
  const next=box(nav.querySelector(activeSelector));
  if(!next){
   slide?.cancel();slide=null;targetBox=null;
   nav.removeAttribute('data-nav-plate');
   return;
  }
  const unchanged=targetBox&&Object.keys(next).every(key=>Math.abs(next[key]-targetBox[key])<.25);
  if(unchanged&&!origin&&(animate||!slide||slide.playState==='finished'))return;
  let from=box(origin);
  if(!from&&targetBox&&animate){
   from=box(plate);
  }
  slide?.cancel();slide=null;targetBox=next;
  Object.assign(plate.style,{width:next.width+'px',height:next.height+'px',transform:translate(next)});
  nav.setAttribute('data-nav-plate','');
  if(!animate||!from||reduced.matches||typeof plate.animate!=='function')return;
  const distance=Math.hypot(next.x-from.x,next.y-from.y);
  if(distance<1)return;
  slide=plate.animate([{transform:translate(from)},{transform:translate(next)}],{
   duration:Math.min(350,225+distance*.23),easing:'cubic-bezier(.22,.74,.24,1)'
  });
 }
 decorate();
 const originals=[...nav.querySelectorAll(':scope > :is(a,button)[data-nav-label]')];
 const agent=originals.find(item=>item.dataset.navLabel==='Agent');
 const settings=originals.find(item=>item.dataset.navLabel==='Cấu hình AI');
 function layoutRail(){
  // Moving a focused node across the breakpoint blurs it in some browsers.
  const focused=focusedItem();
  if(agent&&settings){
   if(compact.matches)nav.insertBefore(agent,settings);
   else nav.insertBefore(settings,agent);
  }
  if(focused&&document.activeElement!==focused)focused.focus({preventScroll:true});
  revealItem(focused??undefined);
  alignIndicator(false);
 }
 nav.prepend(plate);
 layoutRail();
 restore();
 compact.addEventListener('change',layoutRail);
 new MutationObserver(()=>{
  alignIndicator(true);
  revealItem();
 }).observe(nav,{attributes:true,subtree:true,attributeFilter:['aria-current','aria-pressed']});
 if(typeof ResizeObserver!=='undefined'){
  new ResizeObserver(()=>{
   alignIndicator(true);
   const focused=focusedItem();
   if(focused)revealItem(focused);
  }).observe(nav);
 }
 // Only new direct children require decoration; never observe our own DOM writes.
 new MutationObserver(()=>{decorate();alignIndicator(true)}).observe(nav,{childList:true});
 nav.addEventListener('click',event=>{
  if(!event.isTrusted||event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
  const item=event.target.closest('a,button');if(!item||item.parentElement!==nav||!item.dataset.navLabel)return;
  const local=['dashboard-tab','office-tab','writing-tab'].includes(item.id);
  if(local){if(!item.matches(activeSelector))pop(item);return}
  // Native navigation stays immediate. Replay a short pulse on arrival.
  if(!reduced.matches)try{sessionStorage.setItem(storageKey,JSON.stringify({label:item.dataset.navLabel,from:nav.querySelector(activeSelector)?.dataset.navLabel,time:Date.now()}))}catch{}
 },{capture:true});
 reduced.addEventListener('change',()=>{if(reduced.matches){stop();alignIndicator(false)}});
 window.addEventListener('pagehide',()=>{stop();alignIndicator(false)});
}

/** Floating workspace shortcut. Keep the real navigation and route handlers in the header. */
function installFloatingNavigation(nav){
 const header=nav.closest('header'),body=document.body;
 if(!header)return;
 const host=document.createElement('div');host.id='office-floating-nav';host.hidden=true;
 const toggle=document.createElement('button');toggle.type='button';toggle.id='office-floating-toggle';
 toggle.setAttribute('aria-label','Mở điều hướng');toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-controls','office-floating-menu');
 const menu=document.createElement('div');menu.id='office-floating-menu';menu.hidden=true;menu.setAttribute('role','group');menu.setAttribute('aria-label','Điều hướng nhanh');
 const makeIcon=(paths)=>{
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
  for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':'1.8','stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true',focusable:'false'}))svg.setAttribute(k,v);
  for(const d of paths){const path=document.createElementNS(ns,'path');path.setAttribute('d',d);svg.append(path)}
  return svg;
 };
 toggle.append(makeIcon(['M4 8V4h4m8 0h4v4m0 8v4h-4m-8 0H4v-4','M9 12h6M12 9v6']));
 const restore=document.createElement('button');restore.type='button';restore.className='office-floating-restore';
 restore.title='Hiện thanh điều hướng đầy đủ';restore.setAttribute('aria-label',restore.title);
 restore.append(makeIcon(['M3 5h18v14H3z','M3 10h18M8 7.5h.01M11 7.5h.01']));
 host.append(toggle,menu);body.append(host);
 const key='office-floating-position-v1',items=new Map();
 let position={x:0,y:.32},drag=null,dragged=false,manual=false,collapsed=false,frame=0;
 try{const p=JSON.parse(localStorage.getItem(key));if(p&&Number.isFinite(p.x)&&Number.isFinite(p.y))position={x:Math.max(0,Math.min(1,p.x)),y:Math.max(0,Math.min(1,p.y))}}catch{}
 const limits=()=>({x:Math.max(0,innerWidth-toggle.offsetWidth-24),y:Math.max(0,innerHeight-toggle.offsetHeight-24)});
 const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
 function place(){
  if(host.hidden)return;
  const lim=limits(),left=12+position.x*lim.x,top=12+position.y*lim.y;
  toggle.style.left=left+'px';toggle.style.top=top+'px';
  if(menu.hidden)return;
  menu.style.removeProperty('max-height');
  const w=menu.offsetWidth,h=menu.offsetHeight,t=toggle.offsetWidth;
  const right=left+t+10,leftSide=left-w-10;
  const side=right+w<=innerWidth-12?right:leftSide>=12?leftSide:null;
  let mx=side,my=clamp(top+(t-h)/2,12,Math.max(12,innerHeight-h-12));
  if(side===null){
   mx=clamp(left+(t-w)/2,12,Math.max(12,innerWidth-w-12));
   const below=innerHeight-top-t-22,above=top-22;
   // Never cover the toggle; constrain the menu on short viewports instead.
   menu.style.maxHeight=Math.max(44,Math.max(below,above))+'px';
   const height=menu.offsetHeight;
   my=below>=above?top+t+10:top-height-10;
  }else menu.style.removeProperty('max-height');
  menu.style.left=mx+'px';menu.style.top=my+'px';
 }
 function close(focus=false){
  menu.hidden=true;toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-label','Mở điều hướng');
  if(focus&&!host.hidden)toggle.focus({preventScroll:true});
 }
 function sync(){
  const originals=[...nav.querySelectorAll(':scope > :is(a,button)')].filter(item=>item.querySelector('svg'));
  if(nav.matches('.nav-dock')){
   const home=header.querySelector('a.brand[href]');if(home?.querySelector('svg'))originals.unshift(home);
  }
  for(const [source,proxy] of items)if(!originals.includes(source)){proxy.remove();items.delete(source)}
  for(const source of originals){
   let proxy=items.get(source);
   if(!proxy){
    proxy=document.createElement(source.tagName==='A'?'a':'button');
    if(proxy.tagName==='BUTTON')proxy.type='button';
    proxy.className='office-floating-item';
    const icon=source.querySelector('.liquid-nav-icon svg,svg');if(!icon)continue;
    const copy=icon.cloneNode(true);copy.setAttribute('aria-hidden','true');proxy.append(copy);
    proxy.addEventListener('click',event=>{
     if(proxy.tagName==='BUTTON'){
      if(source.disabled||source.getAttribute('aria-disabled')==='true')return;
      close(true);source.click();return;
     }
     if(event.button===0&&!event.ctrlKey&&!event.metaKey&&!event.shiftKey&&!event.altKey)close(true);
    });
    items.set(source,proxy);
   }
   const name=source.dataset.navLabel|| (source.matches('a.brand')?'Tổng quan':source.textContent.trim());proxy.title=name;proxy.setAttribute('aria-label',name);
   if(proxy.tagName==='A'){
    proxy.href=source.href;
    for(const attr of ['target','rel','download']){if(source.hasAttribute(attr))proxy.setAttribute(attr,source.getAttribute(attr));else proxy.removeAttribute(attr)}
   }else proxy.disabled=source.disabled||source.getAttribute('aria-disabled')==='true';
   const selected=source.matches('[aria-pressed="true"],[aria-current="page"],[aria-current="location"]');
   proxy.toggleAttribute('data-current',selected);
   if(selected)proxy.setAttribute('aria-current','location');else proxy.removeAttribute('aria-current');
   menu.append(proxy);
  }
  menu.append(restore);
 }
 function depth(){
  const dash=body.dataset.v24View==='dashboard'?document.getElementById('office-panel'):null;
  return Math.max(0,window.scrollY,document.scrollingElement?.scrollTop||0,body.scrollTop,dash?.scrollTop||0,dash?.querySelector('.dashboard-overview')?.scrollTop||0);
 }
 function render(){
  frame=0;
  const amount=depth();
  if(amount<24){manual=false;header.removeAttribute('data-floating-manual')}
  const next=!manual&&amount>=(collapsed?24:Math.min(100,Math.max(64,header.offsetHeight*.7)));
  if(next===collapsed)return;
  collapsed=next;
  if(next){
   // Keep layout and original route listeners intact; only its presentation changes.
   host.hidden=false;sync();place();
   if(header.contains(document.activeElement)){
    if(document.activeElement.matches(':focus-visible'))toggle.focus({preventScroll:true});
    else document.activeElement.blur();
   }
   header.setAttribute('data-floating-collapsed','');
   if(typeof toggle.animate==='function'&&!matchMedia('(prefers-reduced-motion: reduce)').matches)toggle.animate([{opacity:0,transform:'translateY(-22px) scale(.8)'},{opacity:1,transform:'none'}],{duration:230,easing:'cubic-bezier(.2,.8,.3,1)'});
  }else{
   const wasFocused=host.contains(document.activeElement);close();header.removeAttribute('data-floating-collapsed');host.hidden=true;
   if(wasFocused)(nav.querySelector('[aria-pressed="true"],[aria-current="page"],[aria-current="location"]')||nav.querySelector('a,button'))?.focus({preventScroll:true});
  }
 }
 const schedule=()=>{if(!frame)frame=requestAnimationFrame(render)};
 toggle.addEventListener('click',event=>{
  if(dragged&&event.detail!==0){dragged=false;return}
  dragged=false;
  if(!menu.hidden){close(true);return}
  sync();menu.hidden=false;toggle.setAttribute('aria-expanded','true');toggle.setAttribute('aria-label','Đóng điều hướng');place();
  if(event.detail===0)menu.querySelector('.office-floating-item')?.focus({preventScroll:true});
 });
 function save(){try{localStorage.setItem(key,JSON.stringify(position))}catch{}}
 toggle.addEventListener('pointerdown',event=>{
  if(event.button!==0||!event.isPrimary)return;
  dragged=false;
  const rect=toggle.getBoundingClientRect();
  drag={id:event.pointerId,x:event.clientX,y:event.clientY,left:rect.left,top:rect.top};
  toggle.setPointerCapture(event.pointerId);
 });
 toggle.addEventListener('pointermove',event=>{
  if(!drag||drag.id!==event.pointerId)return;
  const dx=event.clientX-drag.x,dy=event.clientY-drag.y;
  if(!dragged&&Math.hypot(dx,dy)<6)return;
  if(!dragged){dragged=true;close();toggle.setAttribute('data-dragging','')}
  const lim=limits();
  position={x:lim.x?clamp((drag.left+dx-12)/lim.x,0,1):0,y:lim.y?clamp((drag.top+dy-12)/lim.y,0,1):0};place();
 });
 function endDrag(event){
  if(!drag||drag.id!==event.pointerId)return;
  drag=null;toggle.removeAttribute('data-dragging');if(dragged)save();
  // A cancelled gesture has no click; do not swallow a later keyboard activation.
  if(event.type==='pointercancel')dragged=false;
 }
 toggle.addEventListener('pointerup',endDrag);toggle.addEventListener('pointercancel',endDrag);
 toggle.addEventListener('keydown',event=>{
  const steps={ArrowLeft:[-24,0],ArrowRight:[24,0],ArrowUp:[0,-24],ArrowDown:[0,24]};
  if(!steps[event.key])return;
  event.preventDefault();const [dx,dy]=steps[event.key],lim=limits();
  position={x:lim.x?clamp(position.x+dx/lim.x,0,1):0,y:lim.y?clamp(position.y+dy/lim.y,0,1):0};place();save();
 });
 restore.addEventListener('click',()=>{manual=true;header.setAttribute('data-floating-manual','');header.removeAttribute('data-rail-pinned');render()});
 document.addEventListener('pointerdown',event=>{if(!menu.hidden&&!host.contains(event.target))close()},{passive:true});
 document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!menu.hidden){event.preventDefault();close(true)}});
 window.addEventListener('scroll',schedule,{passive:true});
 document.addEventListener('scroll',event=>{
  if(event.target===document||event.target===body||event.target.id==='office-panel'||event.target.classList?.contains('dashboard-overview'))schedule();
 },{capture:true,passive:true});
 window.addEventListener('resize',()=>{place();schedule()},{passive:true});
 window.addEventListener('pageshow',schedule);window.addEventListener('office-view-changed',()=>{close();schedule()});
 new MutationObserver(()=>{if(!menu.hidden){sync();place()}}).observe(nav,{childList:true,subtree:true,attributes:true,attributeFilter:['aria-pressed','aria-current','aria-disabled','disabled','href']});
 new MutationObserver(schedule).observe(body,{attributes:true,attributeFilter:['data-v24-view']});
 schedule();
}
const floatingSource=nav||document.querySelector('header.topbar nav.nav-dock');
if(floatingSource)installFloatingNavigation(floatingSource);

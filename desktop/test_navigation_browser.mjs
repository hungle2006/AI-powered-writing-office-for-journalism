import assert from 'node:assert/strict';
import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname,sep,dirname} from 'node:path';import {fileURLToPath} from 'node:url';
const {chromium}=await import('playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const server=createServer(async(req,res)=>{try{const pathname=new URL(req.url,'http://localhost').pathname;if(pathname.startsWith('/api/')){res.writeHead(401,{'Content-Type':'application/json'});res.end('{"error":"fixture"}');return}const file=resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+sep))throw Error();const data=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp'}[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
const routes=[['/index.html#dashboard','Tổng quan'],['/index.html#writing','Bàn biên tập'],['/agent.html','Agent'],['/harness.html','Agent'],['/ai-settings.html','Cấu hình AI'],['/cloud.html','Cloud'],['/hybrid.html','Không gian tệp'],['/downloads.html','Download'],['/devices.html','Không gian tệp'],['/evidence-review.html','Không gian tệp']];
const expected=['Tổng quan','Văn phòng 3D','Bàn biên tập','Cấu hình AI','Agent','Không gian tệp','Cloud','Download'];
const mobileOrder=[...expected.slice(0,3),'Agent','Cấu hình AI',...expected.slice(5)];
try{
 browser=await chromium.launch({...(process.env.OFFICE_CHROMIUM_PATH?{executablePath:process.env.OFFICE_CHROMIUM_PATH}:{channel:'msedge'}),headless:true});
 for(const viewport of [{width:1530,height:864},{width:1366,height:900},{width:1024,height:768},{width:844,height:390},{width:801,height:800},{width:800,height:800},{width:768,height:1024},{width:390,height:844},{width:360,height:800},{width:320,height:568}]){
  const page=await browser.newPage({viewport});
  await page.route('**/app.mjs?*',r=>r.fulfill({contentType:'text/javascript',body:'// no WebGL required for nav QA'}));
  if([390,801,1366].includes(viewport.width)){
   const moduleRoute='**/office-navigation-motion.mjs?*';
   let upgrade;
   const held=new Promise(resolve=>upgrade=resolve);
   await page.route(moduleRoute,async route=>{await held;await route.continue()});
   const measure=()=>page.locator('#office-global-nav').evaluate(nav=>({
    ready:nav.classList.contains('liquid-ready'),railHeight:nav.getBoundingClientRect().height,
    headerBottom:nav.parentElement.getBoundingClientRect().bottom,
    panelTop:document.getElementById('office-panel').getBoundingClientRect().top
   }));
   let before;
   try{
    await page.goto(origin+'/index.html?rail-first-paint#dashboard',{waitUntil:'commit'});
    await page.waitForFunction(()=>{
     const nav=document.getElementById('office-global-nav');
     const styles=[...document.styleSheets].some(sheet=>sheet.href&&new URL(sheet.href).pathname.endsWith('/office-navigation.css'));
     const flow=innerWidth<=800?'column':'row';
     return styles&&!!document.getElementById('office-panel')&&nav&&getComputedStyle(nav).gridAutoFlow===flow;
    });
    before=await measure();
    assert.equal(before.ready,false,'test must sample the pre-enhancement rail');
   }finally{upgrade()}
   await page.locator('#office-global-nav.liquid-ready').waitFor();
   const after=await measure();
   await page.unroute(moduleRoute);
   for(const key of ['railHeight','headerBottom','panelTop']){
    assert.ok(Math.abs(before[key]-after[key])<=1,'nav enhancement moved '+key+' '+JSON.stringify({before,after}));
   }
   console.log('NAV_FOOTPRINT PASS '+JSON.stringify({width:viewport.width,before,after}));
  }
  let sharedNav,defaultOffset;
  for(const [path,active] of routes){
   await page.goto(origin+path,{waitUntil:'load'});await page.waitForFunction(()=>document.querySelectorAll('#office-global-nav > :is(a,button) .liquid-nav-dot').length===8);
   const actual=await page.evaluate(()=>{const nav=document.getElementById('office-global-nav'),header=nav.parentElement;const items=[...nav.querySelectorAll(':scope > :is(a,button)')];const rects=items.filter(x=>x.getClientRects().length).map(x=>x.getBoundingClientRect());const bounds=nav.getBoundingClientRect(),head=header.getBoundingClientRect();return {labels:items.filter(x=>x.id!=='office-nav-more').map(x=>x.textContent.trim()),active:items.filter(x=>x.getAttribute('aria-pressed')==='true'||['page','location'].includes(x.getAttribute('aria-current'))).map(x=>x.textContent.trim()),rows:new Set(rects.map(r=>Math.round(r.top))).size,allInside:rects.every(r=>r.width>0&&r.height>0&&(innerWidth<=800||r.left>=bounds.left-1&&r.right<=bounds.right+1)&&r.top>=bounds.top-1&&r.bottom<=bounds.bottom+1),headerHeight:head.height,railOverflow:nav.scrollWidth>nav.clientWidth,scrollLeft:nav.scrollLeft,overflow:document.documentElement.scrollWidth>innerWidth+2}});
   const shell=await page.evaluate(()=>{
    if(!document.body.classList.contains('studio-shell-v2'))return null;
    const nav=document.querySelector('#office-global-nav'), header=nav.parentElement, brand=header.firstElementChild;
    const r=nav.getBoundingClientRect(), h=header.getBoundingClientRect(), css=getComputedStyle;
    return {x:r.x,y:r.y,width:r.width,height:h.height,font:css(document.body).fontFamily,
     mark:css(brand,'::before').backgroundImage,offset:css(header).top,portraitRail:header.hasAttribute('data-portrait-rail')};
   });
   if(shell){
    assert.match(shell.font,/^"Editorial Studio Sans"/,path+' inconsistent font');
    assert.match(shell.mark,/data:image\/svg/,path+' missing shared brand');
    if(sharedNav){
     for(const key of ['x','y','width','height'])assert.ok(Math.abs(shell[key]-sharedNav[key])<=1,path+' navigation jumps: '+key+' '+shell[key]+' vs '+sharedNav[key]);
     assert.equal(shell.mark,sharedNav.mark,path+' different brand');
    }else sharedNav=shell;
    // All routes must align at rest. Only the portrait dashboard has a
    // different stick point so the brand row can leave the viewport.
    if(!shell.portraitRail){
     defaultOffset??=shell.offset;
     assert.equal(shell.offset,defaultOffset,path+' different sticky offset');
    }
   }
   const alignment=await page.evaluate(()=>{
    const items=[...document.querySelectorAll('#office-global-nav > :is(a,button)')].filter(x=>x.getClientRects().length);
    const center=r=>r.left+r.width/2;
    return items.map(el=>{
     const cell=el.getBoundingClientRect(),icon=el.querySelector('.liquid-nav-icon').getBoundingClientRect(),labelEl=el.querySelector('.liquid-nav-label'),label=labelEl.getBoundingClientRect(),dotEl=el.querySelector('.liquid-nav-dot'),dot=dotEl.getBoundingClientRect();
     // The grid slot can appear separate while the wrapped text extends beyond it.
     const range=document.createRange();range.selectNodeContents(labelEl);
     const text=range.getBoundingClientRect();
     return {textAboveDot:dot.top-text.bottom,textBelowIcon:text.top-icon.bottom,width:cell.width,top:cell.top,iconTop:icon.top,labelTop:label.top,dotTop:dot.top,iconError:Math.abs(center(cell)-center(icon)),labelError:Math.abs(center(cell)-center(label)),dotError:Math.abs(center(cell)-center(dot)),dotBelow:dot.top>=label.bottom-.5,visible:getComputedStyle(dotEl).visibility==='visible',oldDot:getComputedStyle(el,'::after').display,oldIcon:getComputedStyle(el,'::before').display};
    });
   });
   assert.ok(Math.max(...alignment.map(x=>x.width))-Math.min(...alignment.map(x=>x.width))<=1.5,path+' unequal cells');
   for(const row of alignment){assert.ok(row.iconError<=1&&row.labelError<=1&&row.dotError<=1,path+' center error '+JSON.stringify(row));assert.ok(row.dotBelow,path+' indicator overlaps label');assert.equal(row.oldDot,'none');assert.equal(row.oldIcon,'none')}
   assert.equal(alignment.filter(x=>x.visible).length,1,path+' wrong visible indicator count');
   for(const row of alignment){for(const other of alignment.filter(x=>Math.abs(x.top-row.top)<1)){assert.ok(Math.abs(other.iconTop-row.iconTop)<=1&&Math.abs(other.labelTop-row.labelTop)<=1&&Math.abs(other.dotTop-row.dotTop)<=1,path+' vertical misalignment')}}
   assert.deepEqual(actual.labels,viewport.width<=800?mobileOrder:expected,path);assert.deepEqual(actual.active,[active],path);
   assert.equal(actual.rows,1,path+' nav row count');assert.equal(alignment.length,8);assert.equal(actual.allInside,true,path+' clipped nav');assert.equal(actual.overflow,false,path+' page overflow');
   if(viewport.width>=1200)assert.ok(actual.headerHeight<=100,path+' desktop header too tall: '+actual.headerHeight);
   assert.equal(await page.locator('#office-nav-more').count(),0);
   if(viewport.width<=800){
    const scrollbar=await page.locator('#office-global-nav').evaluate(nav=>{
     const css=getComputedStyle(nav);
     return {overflow:css.overflowX,hidden:CSS.supports('scrollbar-width','none')?css.scrollbarWidth==='none':
      getComputedStyle(nav,'::-webkit-scrollbar').display==='none',
      gutter:nav.offsetHeight-nav.clientHeight-parseFloat(css.borderTopWidth)-parseFloat(css.borderBottomWidth)};
    });
    assert.equal(scrollbar.overflow,'auto',path+' preserve native horizontal scrolling');
    assert.equal(scrollbar.hidden,true,path+' horizontal scrollbar must be hidden');
    assert.ok(Math.abs(scrollbar.gutter)<=1,path+' scrollbar must not reserve space');
    const activeIsVisible=await page.locator('#office-global-nav').evaluate(nav=>{
     const cell=nav.querySelector('[aria-pressed=true],[aria-current=page],[aria-current=location]');
     const box=cell.getBoundingClientRect(),rail=nav.getBoundingClientRect();
     return box.left>=rail.left-1&&box.right<=rail.right+1;
    });
    assert.ok(activeIsVisible,path+' active tab not revealed in the rail');
    if(viewport.width<=390)assert.equal(actual.railOverflow,true);
    if(active==='Tổng quan')assert.equal(actual.scrollLeft,0,path+' rail must start on the left');
    for(const cell of alignment){
     assert.ok(cell.width>=44);
     assert.ok(cell.textBelowIcon>=1&&cell.textAboveDot>=1,path+' compact label crowds icon or active dot '+JSON.stringify(cell));
    }
   }else assert.equal(actual.railOverflow,false,path+' desktop nav became scrollable');
   console.log('NAV PASS '+JSON.stringify({path,viewport:viewport.width,rows:actual.rows,height:actual.headerHeight,active}));
  }
  if(viewport.width===1366||viewport.width===390){
   await page.goto(origin+'/index.html#dashboard');
   await page.locator('#writing-tab .liquid-nav-dot').waitFor({state:'attached'});
   const item=page.locator('#writing-tab');
   const restCenter=await item.evaluate(el=>{
    const rect=el.querySelector('.liquid-nav-icon').getBoundingClientRect();
    return rect.top+rect.height/2;
   });
   await item.click();await page.locator('#writing-tab.liquid-nav-pop').waitFor();
   const motion=await item.evaluate(el=>{
    const icon=el.querySelector('.liquid-nav-icon'),a=icon.getAnimations().find(x=>x.animationName==='office-liquid-lift');
    if(!a)throw Error('Missing lift animation');
    a.pause();
    const sample=time=>{
     a.currentTime=time;
     const rect=icon.getBoundingClientRect();
     return {top:rect.top,center:rect.top+rect.height/2};
    };
    const start=sample(0),peak=sample(168),hold=sample(210),end=sample(420);
    a.play();
    return {start,peak,hold,end,duration:a.effect.getTiming().duration};
   });
   assert.equal(motion.duration,420);
   assert.ok(Math.abs(motion.start.center-restCenter)<=1);
   // The current design uses a 12px desktop lift and an 8px mobile lift.
   const expectedRise=viewport.width===390?8:12;
   const actualRise=motion.start.center-motion.peak.center;
   assert.ok(Math.abs(actualRise-expectedRise)<=1,`expected ${expectedRise}px lift, measured ${actualRise}px`);
   assert.ok(Math.abs(motion.peak.center-motion.hold.center)<=1,'missing hold at apex');
   assert.ok(Math.abs(motion.end.center-restCenter)<=1,'did not return to axis');
   assert.ok(motion.peak.top>=0,'droplet clipped at top of screen');
   await page.locator('#writing-tab.liquid-nav-pop').waitFor({state:'detached'});
   console.log('NAV_ALIGNMENT_MOTION PASS '+JSON.stringify({width:viewport.width,...motion}));
   const axis=()=>page.evaluate(()=>{
    const nav=document.querySelector('#office-global-nav'),plate=nav.querySelector('.liquid-nav-plate');
    const current=nav.querySelector('[aria-pressed=true],[aria-current=page],[aria-current=location]');
    const center=el=>{const box=el.getBoundingClientRect();return [box.x+box.width/2,box.y+box.height/2]};
    return {plate:center(plate),active:center(current),dots:[...nav.querySelectorAll('.liquid-nav-dot')].filter(
     dot=>dot.getClientRects().length&&getComputedStyle(dot).visibility==='visible'
    ).length};
   });
   await page.locator('#dashboard-tab').click();
   await page.waitForFunction(()=>document.querySelector('.liquid-nav-plate').getAnimations().length>0);
   const retarget=await page.evaluate(async()=>{
    const plate=document.querySelector('.liquid-nav-plate');
    const first=plate.getAnimations()[0];
    first.pause();
    first.currentTime=first.effect.getTiming().duration*.25;
    const before=plate.getBoundingClientRect().x;
    document.querySelector('#writing-tab').click();
    await Promise.resolve();
    const next=plate.getAnimations()[0];
    next.pause();
    next.currentTime=0;
    const after=plate.getBoundingClientRect().x;
    next.finish();
    return {before,after};
   });
   assert.ok(Math.abs(retarget.before-retarget.after)<=2,'rapid reversal jumped instead of continuing');
   const final=await axis();
   assert.ok(Math.hypot(final.plate[0]-final.active[0],final.plate[1]-final.active[1])<=1);
   assert.equal(final.dots,1,'the settled tab must own the only dot');
   console.log('NAV_RETARGET PASS '+JSON.stringify({width:viewport.width,...retarget}));

  }
  if(viewport.width===801){
   for(const [from,to,focused] of [[801,800,'Agent'],[800,801,'Cấu hình AI'],[801,800,'Download'],[800,390,'Download']]){
    await page.setViewportSize({width:from,height:viewport.height});
    await page.goto(origin+'/hybrid.html');
    const rail=page.locator('#office-global-nav.liquid-ready');
    const control=rail.getByRole('link',{name:focused,exact:true});
    await control.focus();
    await page.setViewportSize({width:to,height:viewport.height});
    await page.waitForFunction(({target,label})=>{
     const nav=document.querySelector('#office-global-nav'), item=document.activeElement;
     const names=[...nav.querySelectorAll(':scope > :is(a,button)')].map(el=>el.dataset.navLabel);
     if(names[3]!== (target<=800?'Agent':'Cấu hình AI') || item.dataset.navLabel!==label)return false;
     const a=item.getBoundingClientRect(),b=nav.getBoundingClientRect();
     return a.left>=b.left-1&&a.right<=b.right+1;
    },{target:to,label:focused},{timeout:2000});
    console.log('NAV_RESIZE_FOCUS PASS '+JSON.stringify({from,to,focused}));
   }
  }
  if(viewport.width===320){
   await page.goto(origin+'/index.html?keyboard-qa#dashboard');
   const rail=page.locator('#office-global-nav');
   await rail.locator('.liquid-nav-plate').waitFor();
   await rail.getByRole('link',{name:'Cloud',exact:true}).press('Tab');
   const focus=await rail.evaluate(nav=>{
    const item=document.activeElement,cell=item.getBoundingClientRect(),clip=nav.getBoundingClientRect();
    return {name:item.textContent.trim(),scrolled:nav.scrollLeft>0,visible:cell.left>=clip.left-1&&cell.right<=clip.right+1};
   });
   assert.deepEqual(focus,{name:'Download',scrolled:true,visible:true});
   console.log('MOBILE_RAIL_KEYBOARD PASS',focus);
  }
  if(viewport.width===1366){
   await page.goto(origin+'/index.html?motion-qa#dashboard');
   await page.locator('#dashboard-tab[aria-pressed=true] .liquid-nav-icon').waitFor();
   await page.locator('#writing-tab').click();
   await page.locator('#writing-tab.liquid-nav-pop').waitFor();
   assert.equal(await page.locator('#writing-tab').getAttribute('aria-pressed'),'true');
   assert.match(await page.locator('#writing-tab .liquid-nav-icon').evaluate(el=>getComputedStyle(el).animationName),/office-liquid-lift/);
   await page.locator('#writing-tab.liquid-nav-pop').waitFor({state:'detached'});
   await page.locator('#agent-tab').click();
   await page.waitForURL('**/agent.html');
   await page.locator('#office-global-nav a[aria-current=page].liquid-nav-pop').waitFor();
   assert.equal(await page.locator('.liquid-nav-plate').evaluate(el=>el.getAnimations().length),1,'arrival did not glide');
   await page.locator('#office-global-nav .liquid-nav-pop').waitFor({state:'detached'});
   await page.emulateMedia({reducedMotion:'reduce'});
   await page.goto(origin+'/index.html#dashboard');await page.locator('#writing-tab .liquid-nav-icon').waitFor();
   await page.locator('#writing-tab').click();
   assert.equal(await page.locator('#office-global-nav .liquid-nav-pop').count(),0);
   assert.equal(await page.locator('#writing-tab .liquid-nav-icon').evaluate(el=>getComputedStyle(el).animationName),'none');
   assert.equal(await page.locator('.liquid-nav-plate').evaluate(el=>el.getAnimations().length),0);
   console.log('LIQUID_NAV PASS local motion, native cross-page replay, reduced motion');
  }
  await page.close();
 }
 for(const [width,height] of [[390,844],[1366,768]]){
  const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
  try{
   await page.route('**/app.mjs?*',r=>r.fulfill({contentType:'text/javascript',body:'// no WebGL required for editor history QA'}));
   await page.goto(origin+'/start.html');
   await page.locator('#start').click();await page.waitForURL('**/index.html#dashboard');
   await page.locator('#start-handoff').waitFor({state:'hidden'});
   const entries=()=>page.evaluate(()=>history.length);
   const before=await entries();
   await page.locator('#dashboard-write').click();
   await page.waitForURL('**/index.html#writing');
   await page.locator('#writing-panel').waitFor();
   assert.equal(await entries(),before+1);
   await page.reload();await page.locator('#writing-panel').waitFor();
   assert.equal(await entries(),before+1,'refresh must not add a history entry');
   await page.goBack();await page.waitForURL('**/index.html#dashboard');
   await page.locator('.dashboard-heading').waitFor();
   await page.goForward();await page.waitForURL('**/index.html#writing');
   await page.locator('#writing-panel').waitFor();
   assert.equal(await entries(),before+1,'Back/Forward must not mirror history');
   await page.goBack();await page.locator('.dashboard-heading').waitFor();
   await page.goBack();await page.waitForURL('**/start.html');
   await page.locator('#start').waitFor();
   console.log('NAV_VIEW_HISTORY PASS '+JSON.stringify({width,height}));
  }finally{await page.close()}
 }
 for(const [width,height] of [[568,320],[844,390]]){
  const page=await browser.newPage({viewport:{width:height,height:width},reducedMotion:'reduce'});
  try{
   await page.route('**/app.mjs?*',r=>r.fulfill({contentType:'text/javascript',body:'// no WebGL required for disclosure QA'}));
   await page.goto(origin+'/index.html#dashboard');
   const trigger=page.locator('.about-menu > summary');
   const menu=page.locator('.about-menu > .menu-card');
   const source=menu.locator('a');
   await trigger.focus();await page.keyboard.press('Enter');await menu.waitFor();
   await page.setViewportSize({width,height});
   const before=await menu.evaluate(el=>{
    const r=el.getBoundingClientRect(),style=getComputedStyle(el);
    return {x:r.x+r.width/2,y:r.y+Math.min(30,r.height/2),gap:innerHeight-r.bottom,windowY:scrollY,
     hasScroll:el.scrollHeight>el.clientHeight,overflow:style.overflowY,scrollbar:style.scrollbarWidth};
   });
   assert.ok(before.gap>=8, 'About disclosure exits the viewport: '+JSON.stringify(before));
   assert.equal(before.overflow,'auto');assert.notEqual(before.scrollbar,'none');assert.equal(before.hasScroll,true);
   await page.mouse.move(before.x,before.y);await page.mouse.wheel(0,80);
   await page.waitForFunction(()=>document.querySelector('.about-menu > .menu-card').scrollTop>0);
   await page.keyboard.press('Tab');
   const reached=await source.evaluate(el=>{
    const r=el.getBoundingClientRect();
    return {focused:document.activeElement===el,hit:el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)),windowY:scrollY};
   });
   assert.deepEqual(reached,{focused:true,hit:true,windowY:before.windowY},'About link must be reachable without scrolling the page');
   await page.keyboard.press('Escape');await menu.waitFor({state:'hidden'});
   assert.equal(await trigger.evaluate(el=>document.activeElement===el),true);
   await trigger.click();await menu.waitFor();
   await page.mouse.click(6,height-12);await menu.waitFor({state:'hidden'});
   console.log('NAV_ABOUT_LANDSCAPE PASS '+JSON.stringify({width,height,gap:before.gap,windowY:reached.windowY}));
  }finally{await page.close()}
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}

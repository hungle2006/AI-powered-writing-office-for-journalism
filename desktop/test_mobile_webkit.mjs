import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {webkit,chromium,devices} from 'playwright-core';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const vercelConfig=JSON.parse(await readFile(resolve(root,'../vercel.json'),'utf8'));
assert.deepEqual(vercelConfig.redirects?.find(r=>r.source==='/'),{source:'/',destination:'/start.html',permanent:false});
const decisionFixture=JSON.parse(await readFile(resolve(root,'../../../tests/decision/proposal.json'),'utf8'));
const mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp','.json':'application/json'};
const server=createServer(async(req,res)=>{try{const path=new URL(req.url,'http://localhost').pathname;if(path.startsWith('/api/')){res.writeHead(401,{'Content-Type':'application/json'});res.end('{"error":"fixture"}');return}const file=resolve(root,'.'+(path==='/'?'/index.html':path));if(!file.startsWith(root+sep))throw Error('invalid path');const data=await readFile(file);res.writeHead(200,{'Content-Type':mime[extname(file)]||'application/octet-stream'});res.end(data)}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const origin='http://127.0.0.1:'+server.address().port;
const capture=process.env.OFFICE_WRITING_CAPTURE;
let browser;
try{
 browser=process.env.OFFICE_CHROMIUM_PATH?await chromium.launch({headless:true,executablePath:process.env.OFFICE_CHROMIUM_PATH,args:['--no-sandbox']}):await webkit.launch({headless:true});
 const {defaultBrowserType,...device}=devices['iPhone 13'];
 for(const viewport of [
  {width:320,height:568},{width:390,height:844},{width:768,height:1024},
  {width:844,height:390},{width:1024,height:768},{width:1366,height:768},{width:1440,height:900},{width:1920,height:1080},
 ]){
  const context=await browser.newContext({...viewport.width<1000?device:{},viewport,screen:viewport});
  try{
   const page=await context.newPage(),errors=[];let heavy=0,imports=0;
   page.on('pageerror',e=>errors.push(e.message));
   page.on('request',r=>{if(/\/(?:characters|textures|room|details)\//.test(new URL(r.url()).pathname))heavy++});
   await page.route('**/app.mjs?*',async route=>{imports++;await route.fulfill({contentType:'text/javascript',body:'window.fixtureOfficeLoaded=true;'})});
   if(!process.env.OFFICE_AGENT_READER_ONLY) {
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.goto(origin+'/start.html',{waitUntil:'load'});
    assert.equal(await page.getByRole('heading',{name:'Write with intelligence.',exact:true}).count(),1);
    assert.equal(await page.locator('.top-meta').count(),0);
    assert.deepEqual(await page.locator('.edition dd').allTextContents(),['12','7']);
    assert.equal(await page.locator('#dashboard-tab, #motion, video').count(),0);
    const floors=page.locator('#floors .floor');
    assert.equal(await floors.count(),7);
    const layerStyle=el=>{const c=getComputedStyle(el);return {surface:c.backgroundColor,accent:c.borderTopColor,accentWidth:c.borderTopWidth,cursor:c.cursor,ink:c.color}};
    const inactive=await floors.first().evaluate(layerStyle);
    assert.equal(inactive.surface,'rgba(0, 0, 0, 0)');
    assert.equal(inactive.accentWidth,'1px');
    assert.equal(inactive.cursor,'pointer');
    if(viewport.width===1440&&await page.evaluate(()=>matchMedia('(hover:hover) and (pointer:fine)').matches)){
     await floors.first().hover();
     const hover=await floors.first().evaluate(layerStyle);
     assert.equal(hover.surface,'rgba(0, 0, 0, 0)');
     assert.equal(hover.accent,'rgba(255, 255, 255, 0.4)');
    }
    await floors.first().click();
    assert.equal(await floors.first().getAttribute('aria-pressed'),'true');
    const selectedStyle=await floors.first().evaluate(layerStyle);
    assert.equal(selectedStyle.accent,'rgb(255, 255, 255)');
    assert.equal(selectedStyle.ink,'rgb(255, 255, 255)');
    await floors.nth(1).click();
    assert.equal(await floors.first().getAttribute('aria-pressed'),'false');
    assert.equal(await floors.nth(1).getAttribute('aria-pressed'),'true');
    await floors.nth(1).press('Enter');
    assert.equal(await floors.nth(1).getAttribute('aria-pressed'),'false');
    await page.locator('#scene-space[data-genesis=poster]').waitFor();
    await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));
    const start=await page.evaluate(()=>{
     const hero=document.querySelector('.hero').getBoundingClientRect();
     const panel=document.querySelector('.architecture').getBoundingClientRect();
     const lumen=document.querySelector('#lumen').getBoundingClientRect();
     const figure=document.querySelector('#lumen-figure').getBoundingClientRect();
     const masthead=document.querySelector('.top').getBoundingClientRect();
     return {
      overflow:document.documentElement.scrollWidth-innerWidth,
      desktopGap:panel.left-hero.right,
      cta:document.querySelector('#start').getBoundingClientRect().height,
      ctaColor:getComputedStyle(document.querySelector('#start')).backgroundColor,
      pink:getComputedStyle(document.querySelector('.hero h1 span')).color,
      sceneTop:document.querySelector('#scene-space').getBoundingClientRect().top,
      sceneBottom:document.querySelector('#scene-space').getBoundingClientRect().bottom,
      sceneLeft:document.querySelector('#scene-space').getBoundingClientRect().left,
      sceneRight:document.querySelector('#scene-space').getBoundingClientRect().right,
      heroRight:hero.right,panelLeft:panel.left,
      heroTop:hero.top, heroBottom:hero.bottom, panelTop:panel.top,panelBottom:panel.bottom,
      lumenTop:lumen.top,lumenBottom:lumen.bottom,
      figureLeft:figure.left,figureTop:figure.top,figureBottom:figure.bottom,mastheadTop:masthead.top,viewportHeight:innerHeight,viewportWidth:innerWidth,
      ledeTop:document.querySelector('.lede').getBoundingClientRect().top,
      renderer:window.__genesisDiagnostics?.renderer??'unavailable',
      particles:window.__genesisDiagnostics?.particles,
      maxParticles:window.__genesisDiagnostics?.maxParticles,
     };
    });
    assert.ok(start.overflow<=2&&start.cta>=(viewport.width<=680?40:44));
    assert.equal(start.pink,'rgb(241, 169, 206)');
    assert.equal(start.ctaColor,'rgb(243, 182, 210)','Start uses powder pink');
    assert.equal(await page.locator('.hero .eyebrow,.hero .micro').count(),0,'no redundant hero labels');
    const undersized=await page.evaluate(()=>[...document.querySelectorAll('.arch-title span,.floor .num,.floor strong,.floor small,.stat span,.hint,.load-ring span')].filter(el=>el.getClientRects().length&&parseFloat(getComputedStyle(el).fontSize)<11).map(el=>el.textContent));
    assert.deepEqual(undersized,[],'functional typography must be at least 11px');
    assert.ok(Math.abs(start.sceneTop)<=1&&start.sceneBottom>=start.viewportHeight-1,'first viewport contains only full height Genesis');
    assert.ok(Math.abs(start.sceneLeft)<=1&&start.sceneRight>=start.viewportWidth-1,'Genesis is full bleed');
    assert.ok(start.mastheadTop>=start.sceneBottom-1&&start.heroTop>=start.sceneBottom-1,'no product copy in first viewport');
    assert.ok(start.heroTop>=start.lumenTop&&start.heroBottom<=start.lumenBottom+1&&start.figureBottom<=start.lumenBottom+1&&start.lumenBottom<=start.panelTop+1,'portrait, existing copy and layer strip fit their intended sections');
    if(viewport.width>=1024){
     assert.ok(start.heroRight<=start.figureLeft+1,'portrait does not cover the copy or START');
     assert.ok(start.panelBottom-start.lumenTop<=start.viewportHeight+1,'the full second screen, including seven layers, fits on laptop');
    }
    assert.equal(start.renderer,'Poster','reduced motion uses the static Genesis image');
    assert.equal(start.particles,0,'reduced motion does not allocate the particles');
    assert.equal(start.maxParticles,2359296);
    assert.ok(await page.locator('#genesis-poster').evaluate(el=>el.complete&&el.naturalWidth>0),'poster is loaded');
    await page.locator('.scroll-cue').focus();
    await page.locator('.scroll-cue').press('Enter');
    assert.equal(new URL(page.url()).hash,'','scroll cue must not append a browser history entry');
    await page.waitForFunction(()=>document.querySelector('#lumen')?.dataset.lumenProgress==='1.000');
    assert.equal(await page.locator('#lumen').getAttribute('data-lumen-yaw'),'-0.220','reduced-motion portrait stays neutral');
    await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));
    let animated=false;
    if(viewport.width===1440){
     await page.emulateMedia({reducedMotion:'no-preference'});
     await page.waitForFunction(()=>['WebGL2','Poster'].includes(window.__genesisDiagnostics?.renderer)
      &&document.querySelector('#scene-space').dataset.genesisAttempted==='true'
      &&document.querySelector('#scene-space').dataset.genesis!=='loading',{},{timeout:60000});
     const genesis=await page.evaluate(()=>window.__genesisDiagnostics);
     if(genesis.renderer==='WebGL2'){
      assert.ok(genesis.particles>=196608&&genesis.particles<=2359296);
      await page.waitForFunction(()=>window.__genesisDiagnostics?.phase>.1&&window.__genesisDiagnostics?.noaReady,{},{timeout:30000});
      assert.ok(await page.locator('#scene').isVisible());
      animated=true;
     }else{
      assert.equal(genesis.particles,0);
      assert.ok(await page.locator('#genesis-poster').isVisible(),'WebGL failure retains artwork');
     }
     await page.mouse.move(400,420);
     // Record actual intermediate viewport positions, not a synthetic end-only jump.
     await page.evaluate(()=>{window.__startGlideTrace=[];const track=()=>{const s=document.querySelector('.office-screen');if(s)window.__startGlideTrace.push({p:Number(s.dataset.sceneProgress),state:s.dataset.sceneTravel,y:scrollY})};window.addEventListener('scroll',track,{passive:true});});
     await page.mouse.wheel(0,48);
     await page.waitForFunction(()=>Math.abs(document.querySelector('#lumen').getBoundingClientRect().top)<=2,{},{timeout:15000});
     await page.waitForFunction(()=>document.querySelector('.office-screen')?.dataset.sceneTravel==='idle');
     const glide=await page.evaluate(()=>({trace:window.__startGlideTrace,progress:document.querySelector('.office-screen').dataset.sceneProgress,opacity:getComputedStyle(document.querySelector('.hero h1')).opacity}));
     assert.ok(glide.trace.some(s=>s.y>4&&s.y<viewport.height-4),'one wheel passes through intermediate positions');
     assert.equal(glide.progress,'1.000');assert.equal(glide.opacity,'1');
     await page.waitForFunction(()=>document.querySelector('#lumen')?.dataset.lumenProgress==='1.000');
     assert.ok(await page.evaluate(()=>document.querySelector('.architecture').getBoundingClientRect().bottom<=innerHeight+1),'one small scroll lands on all seven layers');
     // Absolute look-at, independent of movement history.
     await page.waitForFunction(()=>document.querySelector('#lumen')?.dataset.portrait==='ready');
     await page.mouse.move(40,420);
     await page.mouse.move(1420,420);
     await page.waitForFunction(()=>Number(document.querySelector('#lumen')?.dataset.lumenYaw)>.18,{},{timeout:15000});
     await page.waitForFunction(()=>Number(document.querySelector('#lumen')?.dataset.portraitTime)>.65);
     const right=Number(await page.locator('#lumen').getAttribute('data-portrait-time'));
     await page.mouse.move(100,420);
     await page.waitForFunction(before=>Number(document.querySelector('#lumen')?.dataset.portraitTime)<before-.35,right);
     const left=Number(await page.locator('#lumen').getAttribute('data-portrait-time'));
     await page.mouse.move(1400,420);
     await page.waitForFunction(before=>Number(document.querySelector('#lumen')?.dataset.portraitTime)>before+.35,left);
     await page.mouse.move(1400,25);
     await page.waitForFunction(()=>Number(document.querySelector('#lumen')?.dataset.lumenPitch)<-.20);
     await page.mouse.move(1400,875);
     await page.waitForFunction(()=>Number(document.querySelector('#lumen')?.dataset.lumenPitch)>.20);
     if(animated)await page.waitForFunction(()=>window.__genesisDiagnostics?.portraitReady===true&&window.__genesisDiagnostics?.portraitTime>.8&&window.__genesisDiagnostics?.gaze[1]>.2);

     if(animated)await page.waitForFunction(()=>window.__genesisDiagnostics?.descent>=.999&&document.querySelector('#lumen')?.dataset.lumen==='gpu');
     await page.waitForTimeout(780);
     await page.mouse.wheel(0,-48);
     await page.waitForFunction(()=>Number(document.querySelector('#lumen')?.dataset.lumenProgress)===0);
    }
    if(capture)await page.screenshot({path:resolve(capture,`start-${viewport.width}.png`)});
    let unlock;
    const gate=new Promise(resolve=>{unlock=resolve});
    const holdDashboard=async route=>{await gate;await route.continue()};
    await page.route('**/glassy-ui.mjs?*',holdDashboard);
    try{
     await page.evaluate(()=>document.querySelector('#lumen').scrollIntoView({behavior:'instant'}));
     await page.locator('#start').click({noWaitAfter:true});
     if(viewport.width===1440&&animated){
      await page.waitForFunction(()=>getComputedStyle(document.querySelector('#start')).animationName==='start-zoom');
      assert.equal(await page.locator('#scene-space').getAttribute('data-handoff'),'animated');
     }
     await page.waitForURL('**/index.html#dashboard',{waitUntil:'commit'});
     await page.locator('#start-handoff[data-state=loading]').waitFor({state:'visible'});
     assert.equal(await page.locator('#dashboard-tab').count(),0,'entry must wait for delayed dashboard initialization');
     assert.equal(await page.locator('#entry-portrait #overview-noa').count(),1);
     await page.locator('#entry-portrait #overview-noa[data-noa=ready]').waitFor({timeout:15000});
     assert.equal(await page.locator('#start-handoff').getAttribute('data-state'),'loading','EVA stays visible while dashboard is delayed');
     assert.ok(await page.locator('#office-panel').evaluate(el=>el.inert),'dashboard interaction blocked while loading');
    }finally{unlock()}
    await page.unroute('**/glassy-ui.mjs?*',holdDashboard);
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.locator('#start-handoff').waitFor({state:'hidden',timeout:20000});
    assert.equal(await page.locator('#office-panel #overview-noa').count(),1,'portrait returns to dashboard');
    assert.equal(await page.locator('#office-panel').evaluate(el=>el.inert),false);
    await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
    assert.equal(await page.locator('.dashboard-heading .eyebrow,.editorial-shortcuts-heading .eyebrow').count(),0,'no redundant dashboard kickers');
    const overviewTypography=await page.evaluate(()=>({
     sizes:[...document.querySelectorAll('.dashboard-stats article > small')].map(el=>parseFloat(getComputedStyle(el).fontSize)),
     background:getComputedStyle(document.body).backgroundImage
    }));
    assert.equal(overviewTypography.sizes.length,4);
    assert.ok(overviewTypography.sizes.every(n=>n>=13),'readable stats descriptions');
    assert.match(overviewTypography.background,/linear-gradient/);
    assert.doesNotMatch(overviewTypography.background,/radial-gradient/);
    const surfaceHierarchy=await page.evaluate(()=>{
     const read=selector=>[...document.querySelectorAll(selector)].map(el=>{const c=getComputedStyle(el);return {fill:c.backgroundColor,image:c.backgroundImage,border:c.borderTopColor,color:c.color};});
     return {quiet:read('.editorial-shortcuts a'),shortcuts:read('.dashboard-quick-links .dashboard-shortcut'),stats:read('.dashboard-stats article'),support:read('.today-card')[0],hero:read('.welcome-card')[0],primary:read('#dashboard-write')[0],secondary:read('#dashboard-explore')[0],date:read('.calendar-week .is-today')[0]};
    });
    assert.equal(surfaceHierarchy.shortcuts.length,2);
    assert.equal(surfaceHierarchy.stats.length,4);
    assert.ok(surfaceHierarchy.quiet.length>0);
    for(const card of [...surfaceHierarchy.shortcuts,...surfaceHierarchy.stats]){
     assert.equal(card.fill,surfaceHierarchy.quiet[0].fill,'match quiet shortcut surfaces');
     assert.equal(card.border,surfaceHierarchy.quiet[0].border,'match quiet shortcut borders');
     assert.equal(card.image,'none');
    }
    assert.equal(surfaceHierarchy.support.fill,'rgb(28, 40, 56)');
    assert.match(surfaceHierarchy.hero.image,/linear-gradient/);
    assert.match(surfaceHierarchy.hero.image,/rgb\(31, 44, 69\)/,'neutral navy raised surface');
    assert.match(surfaceHierarchy.hero.image,/rgb\(27, 39, 64\)/,'neutral navy lower surface');
    assert.equal(surfaceHierarchy.primary.fill,'rgb(255, 255, 255)');
    assert.equal(surfaceHierarchy.primary.color,'rgb(20, 27, 40)');
    assert.equal(surfaceHierarchy.secondary.fill,'rgba(0, 0, 0, 0)','secondary action is transparent with a hairline');
    assert.equal(surfaceHierarchy.secondary.image,'none');
    assert.ok(surfaceHierarchy.date&&surfaceHierarchy.date.fill!==surfaceHierarchy.support.fill,'preserve distinct active date');
    assert.equal(await page.locator('.about-menu > .menu-card').isVisible(),false,'closed help content hidden');
    await page.locator('.about-menu > summary').click();
    assert.equal(await page.getByRole('heading',{name:'Về Writing Studio'}).isVisible(),true);
    await page.locator('.about-menu > summary').click();
    assert.equal(imports,0);
    const noa=page.locator('#overview-noa');
    await noa.scrollIntoViewIfNeeded();
    await noa.and(page.locator('[data-noa=ready]')).waitFor();
    assert.ok(await noa.evaluate(el=>el.width>0 && el.height>0));
    if(viewport.width===1440){
     await page.emulateMedia({reducedMotion:'no-preference'});
     const portrait=await noa.boundingBox();
     const y=Math.min(viewport.height-10,portrait.y+portrait.height*.38);
     await page.mouse.move(12,y);
     await page.waitForFunction(()=>Number(document.querySelector('#overview-noa').dataset.noaYaw)<-.3);
     await page.mouse.move(viewport.width-12,y);
     await page.waitForFunction(()=>Number(document.querySelector('#overview-noa').dataset.noaYaw)>.2);
     await page.mouse.move(portrait.x+portrait.width*.5,8);
     await page.waitForFunction(()=>Number(document.querySelector('#overview-noa').dataset.noaPitch)<-.12);
     await page.mouse.move(portrait.x+portrait.width*.5,viewport.height-8);
     await page.waitForFunction(()=>Number(document.querySelector('#overview-noa').dataset.noaPitch)>.1);
     await page.emulateMedia({reducedMotion:'reduce'});
     await page.waitForFunction(()=>Math.abs(Number(document.querySelector('#overview-noa').dataset.noaYaw)+.13)<.01);
    }
    await page.goBack();
    await page.waitForURL('**/start.html');
    assert.equal(await page.locator('#start').isEnabled(),true,'native Back restores usable Start');
    await page.locator('#start').click();
    await page.waitForURL('**/index.html#dashboard');
    await page.locator('#start-handoff').waitFor({state:'hidden',timeout:20000});
    const startLink=page.getByRole('link',{name:'Về trang Start'});
    assert.equal(await startLink.count(),1,'single Start link');
    assert.equal(await startLink.innerText(),'','home icon has no visible text');
    assert.equal(await page.locator('#project-indicator').isVisible(),false,'local status hidden visually');
    assert.equal(await page.locator('header .topright #header-start').count(),1,'Start next to local status');
    assert.equal(await page.locator('.welcome-card a[href="./start.html"]').count(),0);
    const startBox=await startLink.boundingBox();
    assert.ok(startBox&&startBox.width>=44&&startBox.height>=44&&startBox.x+startBox.width<=viewport.width+1,'Start target fits viewport');
    const helpBox=await page.locator('header .topright .about-menu > summary').boundingBox();
    assert.ok(helpBox&&Math.abs(helpBox.height-startBox.height)<=1&&Math.abs(helpBox.y-startBox.y)<=1,'Start and help aligned');
    assert.ok(startBox.x+startBox.width<=helpBox.x+1,'Start and help do not overlap');
    await startLink.click();
    await page.waitForURL('**/start.html');
    await page.emulateMedia({reducedMotion:null});
   }
   if(viewport.width>=1024 && !process.env.OFFICE_AGENT_READER_ONLY){
    await page.setViewportSize({width:viewport.width,height:680});
    await page.goto(origin+'/',{waitUntil:'load'});
    await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
    const panel=page.locator('#office-panel');
    const scroll=await panel.evaluate(el=>({
     overflow:getComputedStyle(el).overflowY,
     hidden:getComputedStyle(el).scrollbarWidth==='none'||getComputedStyle(el,'::-webkit-scrollbar').display==='none',
     extent:el.scrollHeight-el.clientHeight,
     gutter:el.offsetWidth-el.clientWidth,
    }));
    assert.equal(scroll.overflow,'auto');
    assert.equal(scroll.hidden,true,'dashboard should not paint a scrollbar');
    assert.equal(scroll.gutter,0,'hidden scrollbar should not reserve a gutter');
    assert.ok(scroll.extent>20,'fixture must have content below the fold');
    await panel.focus();
    assert.equal(await panel.evaluate(el=>el===document.activeElement),true);
    await page.keyboard.press('PageDown');
    // PageDown need only move one viewport; it does not guarantee the end.
    await page.waitForFunction(()=>document.getElementById('office-panel').scrollTop>20);
    await page.keyboard.press('Home');
    await page.waitForFunction(()=>document.getElementById('office-panel').scrollTop<1);
    await page.locator('.editorial-shortcuts li').last().scrollIntoViewIfNeeded();
    assert.ok(await panel.evaluate(el=>el.scrollTop>20),'last shortcut can be reached');
    await page.setViewportSize(viewport);
    if(capture)await page.screenshot({path:resolve(capture,`dashboard-${viewport.width}.png`)});
    console.log('DASHBOARD_SCROLL PASS hidden track, keyboard up/down, last shortcut reachable');
   }
   if(viewport.width<1000 && !process.env.OFFICE_AGENT_READER_ONLY){
   await page.goto(origin+'/',{waitUntil:'load'});
   await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
   await page.locator('#office-global-nav.liquid-ready').waitFor();
   await page.waitForTimeout(500);
   assert.equal(imports,0);assert.equal(heavy,0);assert.equal(await page.locator('.stage').isVisible(),false);
   const layout=await page.evaluate(()=>{const nav=[...document.querySelectorAll('#office-global-nav > :is(a,button)')].filter(el=>el.getClientRects().length);const cards=[...document.querySelectorAll('.dashboard-stats article')];const center=r=>r.left+r.width/2;return {width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth+2,panel:getComputedStyle(document.getElementById('office-panel')).overflowY,overview:getComputedStyle(document.querySelector('.dashboard-overview')).overflowY,blur:cards.map(c=>getComputedStyle(c).backdropFilter||getComputedStyle(c).webkitBackdropFilter),nav:nav.map(el=>({height:el.getBoundingClientRect().height,dotError:Math.abs(center(el.getBoundingClientRect())-center(el.querySelector('.liquid-nav-dot').getBoundingClientRect()))}))}});
   assert.equal(layout.width,viewport.width);assert.equal(layout.overflow,false);assert.equal(layout.panel,'visible');assert.equal(layout.overview,'visible');
   assert.equal(layout.nav.length,8);assert.ok(layout.nav.every(x=>x.height>=44&&x.dotError<=1.5));assert.ok(layout.blur.every(x=>x==='none'));
   assert.equal(await page.locator('meta[name="theme-color"]').getAttribute('content'),'#10182A');
   if(viewport.width<=800){
    const railScrollbar=await page.locator('#office-global-nav').evaluate(nav=>{
     const css=getComputedStyle(nav);
     return {overflow:css.overflowX,hidden:CSS.supports('scrollbar-width','none')?css.scrollbarWidth==='none':
      getComputedStyle(nav,'::-webkit-scrollbar').display==='none'};
    });
    assert.deepEqual(railScrollbar,{overflow:'auto',hidden:true},'mobile nav scrolls natively without a visible track');
    const polish=await page.evaluate(()=>{
     const rect=sel=>document.querySelector(sel).getBoundingClientRect();
     const header=rect('header.office-global-header'),heading=rect('.dashboard-heading'),hero=rect('.welcome-card'),stats=rect('.dashboard-stats');
     const title=rect('.dashboard-heading h2'),today=rect('.today-card');
     const actions=[...document.querySelectorAll('.hero-actions button')].map(el=>el.getBoundingClientRect());
     return {header:header.left,heading:heading.left,hero:hero.left,stats:stats.left,title:title.left,heroHeight:hero.height,heroBottom:hero.bottom,statsTop:stats.top,todayHeight:today.height,actions:actions.map(r=>({h:r.height,w:r.width,top:r.top}))};
    });
    assert.ok(Math.abs(polish.header-polish.hero)<=2&&Math.abs(polish.heading-polish.hero)<=2&&Math.abs(polish.stats-polish.hero)<=2,'dashboard edge mismatch '+JSON.stringify(polish));
    assert.ok(Math.abs(polish.title-polish.hero)<=4,'heading text inset mismatch');
    assert.ok(polish.heroHeight<=240&&polish.todayHeight>0,'hero too tall or calendar missing');
    assert.ok(polish.statsTop>=polish.heroBottom-1&&polish.statsTop-polish.heroBottom<=14,'hero/stats gap');
    assert.equal(polish.actions.length,2);assert.ok(polish.actions.every(r=>r.h>=44&&r.w>=100));assert.ok(Math.abs(polish.actions[0].top-polish.actions[1].top)<=1);
    const statsIcons=page.locator('.dashboard-stats .stat-icon svg.studio-icon');
    assert.equal(await statsIcons.count(),4);
    assert.ok(await statsIcons.evaluateAll(icons=>icons.every(i=>i.getAttribute('aria-hidden')==='true'&&i.getBoundingClientRect().width>=15)));
    assert.equal(await page.getByRole('button',{name:'Bắt đầu viết',exact:true}).count(),1);
    const links=page.getByRole('region',{name:'Tiếp tục công việc'}).getByRole('link');
    assert.deepEqual(await links.evaluateAll(els=>els.map(el=>el.getAttribute('href'))),['./agent.html','./hybrid.html','./cloud.html']);
    assert.ok(await links.evaluateAll(els=>els.every(el=>el.getBoundingClientRect().height>=44)));
    assert.ok(await page.getByRole('region',{name:'Tiếp tục công việc'}).evaluate(el=>
      el.getBoundingClientRect().top>=document.querySelector('.today-card').getBoundingClientRect().bottom-1
    ),'shortcuts interrupt the main dashboard flow');
    assert.equal(await page.locator('#office-nav-more').count(),0);
    const rail=page.locator('#office-global-nav');
    assert.ok(await rail.evaluate(el=>el.scrollLeft===0&&el.scrollWidth>el.clientWidth));
    if(viewport.width<=390){
     const header=page.locator('header.office-global-header[data-portrait-rail]');
     const navMetrics=()=>page.evaluate(()=>{
      const rail=document.getElementById('office-global-nav'),header=rail.parentElement;
      return {top:rail.getBoundingClientRect().top,head:header.getBoundingClientRect().height,
       content:document.querySelector('.welcome-card').getBoundingClientRect().top+scrollY,
       y:scrollY,railX:rail.scrollLeft,shadow:getComputedStyle(rail).boxShadow};
     });
     await header.waitFor();
     const scrollPadding=()=>page.evaluate(()=>parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop));
     const fullPadding=await scrollPadding();
     const start=await navMetrics();
     const stats=await page.locator('.dashboard-stats').evaluate(el=>{
      const rows=[...el.children].map(card=>card.getBoundingClientRect().height);
      return {rows,auto:getComputedStyle(el).gridAutoRows,cta:getComputedStyle(el.querySelector('#dashboard-empty-cta')).gridRowStart};
     });
     assert.equal(stats.auto,'auto','compact rows should size to their own content');
     assert.equal(stats.cta,'4','first-draft action should not add an empty row');
     assert.ok(stats.rows[2]<stats.rows[0]-10,'second stats row should not copy the first row height');
     if(process.env.OFFICE_CHROMIUM_PATH){
      // Chromium's device input exercises the native gesture path, not a synthetic DOM event.
      const input=await context.newCDPSession(page);
      const x=Math.floor(viewport.width/2),y=Math.floor(viewport.height*.83);
      await input.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
      for(let delta=36;delta<=324;delta+=36){
       await input.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x,y:y-delta}]});
      }
      await input.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
      await input.detach();
     }else{
      await page.evaluate(()=>window.scrollTo(0,350));
     }
     await page.locator('header[data-rail-pinned]').waitFor();
     const pinned=await navMetrics();
     assert.ok(pinned.y>=180&&pinned.top>=0&&pinned.top<=10,'rail did not stay in the portrait viewport');
     assert.ok(Math.abs(pinned.content-start.content)<=1&&Math.abs(pinned.head-start.head)<=1,'scroll shifted content layout');
     assert.equal(pinned.railX,start.railX,'vertical scroll shifted horizontal rail');
     assert.notEqual(pinned.shadow,start.shadow,'pinned header has no depth cue');
     const pinnedPadding=await scrollPadding();
     assert.ok(pinnedPadding>=pinned.top+60&&pinnedPadding<fullPadding-40,'focus offset must follow the visible rail');
     await page.waitForFunction(()=>getComputedStyle(document.querySelector('header[data-rail-pinned]'),'::before').opacity==='1');
     assert.equal(await header.evaluate(el=>getComputedStyle(el,'::before').pointerEvents),'none','top shade may not intercept navigation or gestures');
     assert.equal(await header.locator('.topright').evaluate(el=>getComputedStyle(el).opacity),'0');
     const help=header.locator('.topright summary');
     await page.keyboard.press('Tab');
     await help.focus();
     await page.waitForFunction(()=>document.querySelector('header.office-global-header .topright summary').matches(':focus-visible'));
     assert.equal(await header.locator('.topright').evaluate(el=>getComputedStyle(el).opacity),'1');
     await help.evaluate(el=>el.blur());
     await page.evaluate(()=>window.scrollTo(0,350));
     await page.locator('header[data-rail-pinned]').waitFor();
     if(capture)await page.screenshot({path:resolve(capture,`dashboard-pinned-${viewport.width}.png`)});
     await page.evaluate(()=>window.scrollTo(0,0));
     await page.waitForFunction(()=>scrollY===0&&!document.querySelector('header[data-rail-pinned]'));
     const returned=await navMetrics();
     assert.ok(Math.abs(returned.top-start.top)<=1,'rail did not return to normal layout');
     await page.emulateMedia({reducedMotion:'reduce'});
     assert.equal(await rail.evaluate(el=>getComputedStyle(el).transitionDuration),'0s');
     assert.equal(await header.evaluate(el=>getComputedStyle(el,'::before').transitionDuration),'0s');
     await page.emulateMedia({reducedMotion:'no-preference'});
    }
    if(viewport.width===390){
     const tab=page.locator('#writing-tab');
     await tab.tap();
     await page.locator('#dashboard-tab').tap();
     await tab.tap();
     await page.waitForFunction(()=>{
      const plate=document.querySelector('.liquid-nav-plate'),active=document.querySelector('#writing-tab[aria-pressed=true]');
      return active&&Math.abs(plate.getBoundingClientRect().left-active.getBoundingClientRect().left)<=1;
     });
     await rail.getByRole('link',{name:'Download',exact:true}).tap();
     await page.waitForURL('**/downloads.html');
     await page.waitForFunction(()=>{
      const nav=document.querySelector('#office-global-nav'),a=nav.querySelector('.liquid-nav-plate');
      const b=nav.querySelector('a[aria-current=page]');
      if(!a?.getClientRects().length||!b?.getClientRects().length)return false;
      const r=a.getBoundingClientRect(),s=b.getBoundingClientRect(),clip=nav.getBoundingClientRect();
      return nav.scrollLeft>0&&s.right<=clip.right+1&&Math.abs(r.left-s.left)<=1&&Math.abs(r.top-s.top)<=1;
     });
     await page.goto(origin+'/',{waitUntil:'load'});
     await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
     console.log('MOBILE_NAV_RAIL PASS touch, direct Download and exact landing');
    }
    console.log('DASHBOARD_POLISH PASS '+JSON.stringify({viewport,polish}));
   }
   await page.locator('.dashboard-stats article').last().scrollIntoViewIfNeeded();const last=await page.locator('.dashboard-stats article').last().boundingBox();assert.ok(last&&last.y>=-2&&last.y+last.height<=viewport.height+2,'last card unreachable');
   if(capture)await page.screenshot({path:resolve(capture,`dashboard-${viewport.width}.png`),fullPage:true});
   await page.locator('#dashboard-write').click();await page.locator('#writing-panel').waitFor({state:'visible'});
   assert.equal(imports,0);assert.equal(heavy,0);
   await page.locator('#topic').fill('WebKit fixture');
   const font=await page.locator('#topic').evaluate(el=>parseFloat(getComputedStyle(el).fontSize));assert.ok(font>=16,'input font risks iOS auto-zoom');
   await page.locator('#dashboard-tab').click();await page.locator('#dashboard-tab[aria-pressed=true]').waitFor();
   await page.locator('#office-tab').click();await page.waitForFunction(()=>window.fixtureOfficeLoaded===true);
   assert.equal(imports,1);assert.deepEqual(errors,[]);
   console.log('MOBILE_WEBKIT PASS '+JSON.stringify({viewport,layout,inputFont:font,imports,heavy}));
   }
   if(!process.env.OFFICE_AGENT_READER_ONLY){
    let editorialRequests=0;
    await page.route('**/api/editorial',async route=>{
     editorialRequests++;
     const body=route.request().postDataJSON();assert.equal(body.topic,'Lịch đọc thử ở thư viện');assert.equal(body.sources.length,1);
     await route.fulfill({json:{draft:'# Lịch đọc thử ở thư viện\n\n> Có chương trình đọc sách. [S1]\n\n'+('Bản kiểm thử nội bộ. '.repeat(70))+'\n\nDòng cuối.',notes:[],checks:[],status:'draft',stats:{sources:1,excerpts:1}}});
    });
    await page.goto(origin+'/#writing',{waitUntil:'load'});
    await page.locator('#writing-panel').waitFor({state:'visible'});
    assert.match(await page.locator('#writing-source-help').innerText(),/không mở liên kết/);
    await page.getByRole('group',{name:'Nội dung chuẩn bị',exact:true}).getByRole('textbox',{name:'Chủ đề',exact:true}).waitFor({state:'visible'});
    assert.equal(await page.locator('#writing-panel .writing-kicker').count(),0);
    const polish=await page.evaluate(()=>{
     const css=id=>getComputedStyle(document.querySelector(id));
     const panel=css('#project-sidebar'),source=css('.source-card'),review=css('#writing-review'),modes=css('.read-edit');
     return {panelTop:panel.borderTopWidth,panelLeft:panel.borderLeftWidth,newShadow:css('#new-project').boxShadow,runShadow:css('#editor-run').boxShadow,sourceFill:source.backgroundColor,reviewLeft:review.borderLeftWidth,modeFill:modes.backgroundColor,paperFill:css('.paper').backgroundColor,paperBorder:css('.paper').borderTopWidth,selectedShadow:css('.project-entry[aria-pressed=true]').boxShadow,statusSize:parseFloat(css('#editor-status').fontSize),body:getComputedStyle(document.body).backgroundImage};
    });
    assert.equal(polish.panelTop,polish.panelLeft,'no colored edge stripe');
    assert.equal(polish.newShadow,'none');assert.equal(polish.runShadow,'none');
    assert.equal(polish.sourceFill,'rgba(0, 0, 0, 0)');
    assert.equal(polish.reviewLeft,'0px');assert.equal(polish.modeFill,'rgba(0, 0, 0, 0)');
    assert.equal(polish.paperFill,'rgba(0, 0, 0, 0)');assert.equal(polish.paperBorder,'0px');
    assert.equal(polish.selectedShadow,'none','selected project has no inset stripe');
    assert.ok(polish.statusSize>=13);assert.doesNotMatch(polish.body,/radial-gradient/);
    await page.locator('#topic').fill('Lịch đọc thử ở thư viện');
    const paneNav=page.locator('.compact-editor-nav');
    if(viewport.width<=1050){
     await paneNav.getByRole('button',{name:'Bản thảo',exact:true}).click();
     await page.locator('#draft-preview .empty-draft strong').waitFor({state:'visible'});
     await paneNav.getByRole('button',{name:'Chuẩn bị',exact:true}).click();
    }
    await page.locator('#add-source').click();
    assert.equal((await page.locator('#writing-source-count').innerText()).trim(),'2 / 12 nguồn');
    assert.equal(await page.getByRole('textbox',{name:'Tên nguồn 2',exact:true}).evaluate(el=>document.activeElement===el),true);
    await page.getByRole('button',{name:'Xóa nguồn 2',exact:true}).click();
    assert.equal((await page.locator('#writing-source-count').innerText()).trim(),'1 / 12 nguồn');
    await page.getByRole('textbox',{name:'Tên nguồn 1',exact:true}).fill('Thông báo thử');
    await page.getByRole('textbox',{name:/Nội dung tài liệu.* 1$/}).fill('Dữ liệu giả lập: Có chương trình đọc sách tại thư viện vào thứ Bảy.');
    await page.locator('#editor-run').click();
    await page.locator('#editor-status').filter({hasText:'Đã xử lý'}).waitFor({state:'visible'});
    if(viewport.width<=1050)await paneNav.getByRole('button',{name:'Bản thảo',exact:true}).click();
    await page.locator('#draft-preview blockquote').waitFor({state:'visible'});
    assert.match(await page.locator('#draft-preview blockquote').innerText(),/\[S1\]/);
    await page.getByRole('group',{name:'Bản thảo đọc',exact:true}).locator('blockquote').waitFor({state:'visible'});
    assert.equal(await page.locator('#export-draft-html').isDisabled(),true);
    assert.equal(await page.locator('#approve-draft').isVisible(),false);
    page.once('dialog',d=>d.accept());
    await page.locator('#request-draft-review').click();
    assert.equal(await page.locator('#approve-draft').isVisible(),true);
    page.once('dialog',d=>d.accept());
    await page.locator('#approve-draft').click();
    assert.equal(await page.locator('#export-draft-html').isEnabled(),true);
    assert.equal(await page.locator('#approve-draft').isVisible(),false);
    const fit=await page.evaluate(()=>{
     const pane=document.querySelector('.draft-pane'),paper=pane.querySelector('.paper');
     const buttons=[...pane.querySelectorAll('.draft-toolbar button')];
     return {overflow:document.documentElement.scrollWidth>innerWidth+2||pane.scrollWidth>pane.clientWidth+2,
      paper:paper.getBoundingClientRect().height,controls:buttons.map(b=>b.getBoundingClientRect().height)};
    });
    assert.equal(fit.overflow,false);
    assert.ok(fit.paper>=100,JSON.stringify(fit));
    if(viewport.width<=1050)assert.ok(fit.controls.every(h=>h>=44),JSON.stringify(fit));
    if(capture&&viewport.height>400)await page.screenshot({path:resolve(capture,`desk-${viewport.width}.png`)});
    await page.locator('#draft-edit').click();
    await page.getByRole('group',{name:'Bản thảo đọc',exact:true}).waitFor({state:'hidden'});
    await page.locator('#draft').fill('# Nội dung đã sửa');
    assert.equal(await page.locator('#export-draft-html').isDisabled(),true);
    assert.equal(editorialRequests,1);
    await page.unroute('**/api/editorial');
    assert.deepEqual(errors,[]);
    console.log('WRITING_DESK PASS '+JSON.stringify({viewport,fit}));
   }
   const roleNames=['atlas','sofia','leo','noah','oliver','kai','mia','eva','emma','luna','hugo','iris'];
   const taskId='bbbbbbbb-1111-1111-1111-111111111111',workflowId='cccccccc-1111-1111-1111-111111111111', owner='fixture';
   const slot={provider:'Groq',model:'fixture-model',connection:'fixture',has_key:true,approved_until:Math.floor(Date.now()/1000)+86400};
   const draft='## Bản nháp tiếng Việt\n\n- Dữ kiện thứ nhất.\n- Không tự công bố.\n\n'+('Dòng văn bản dài để kiểm tra xuống dòng trên màn hình nhỏ. '.repeat(65))+'\n\nDòng cuối để kiểm tra cuộn.';
   const task={request_id:taskId,title:'Nhiệm vụ kiểm thử',role:'iris',status:'completed',draft,provider:'Groq',model:'fixture-model',review_sha256:'a'.repeat(64)};
   const workflow={workflow_id:workflowId,goal:'Quy trình kiểm thử',stages:[{role:'iris',request_id:taskId,status:'completed',has_draft:true,primary:slot}]};
   let requestedAI=0,singleDecision=false;
   const singleFixture=structuredClone(decisionFixture);singleFixture.roles=['emma'];singleFixture.intelligence.lead='emma';singleFixture.intelligence.intent.roles=['emma'];singleFixture.intelligence.plan.steps=singleFixture.intelligence.plan.steps.filter(x=>x.role==='emma');singleFixture.intelligence.plan.steps[0].position=1;singleFixture.intelligence.plan.steps[0].dependsOn=[];
   await page.goto(origin+'/agent.html',{waitUntil:'load'});
   const gate=page.locator('#agent-auth');
   await gate.waitFor();
   assert.equal(await gate.locator('.back-link svg[data-studio-icon="arrow-left"]').count(),1);
   const google=gate.getByRole('link',{name:'Tiếp tục với Google'});
   const harnessLink=gate.getByRole('link',{name:/Điều phối Harness/});
   assert.equal(await google.getAttribute('href'),'./cloud.html');
   assert.equal(await harnessLink.getAttribute('href'),'./harness.html');
   assert.equal(await page.locator('#agent-workspace').isVisible(),false);
   const entry=await page.evaluate(()=>{
    const rect=selector=>document.querySelector(selector).getBoundingClientRect();
    const login=rect('.agent-access-card'),board=rect('.agent-mode-board'),button=rect('.google-link');
    return {stacked:login.bottom<=board.top,sideBySide:login.right<=board.left,height:button.height,
     overflow:document.documentElement.scrollWidth>innerWidth+1,buttonBottom:button.bottom};
   });
   assert.ok(entry.height>=44&&!entry.overflow,JSON.stringify(entry));
   assert.equal(viewport.width<=800?entry.stacked:entry.sideBySide,true);
   if(viewport.height>=568)assert.ok(entry.buttonBottom<=viewport.height+1,JSON.stringify(entry));
   else {
    await google.scrollIntoViewIfNeeded();
    const button=await google.boundingBox();
    assert.ok(button&&button.y>=0&&button.y+button.height<=viewport.height+1,'landscape sign-in unreachable');
    await harnessLink.scrollIntoViewIfNeeded();
    assert.ok(await harnessLink.isVisible(),'landscape Harness link unreachable');
   }
   console.log('AGENT_ENTRY PASS '+JSON.stringify({viewport,entry}));
   await page.route('**/api/cloud',async route=>{
    const {action}=route.request().postDataJSON();
    if(action==='ai_account_run'||action==='ai_account_workflow_step')requestedAI++;
    const body={
     ai_account_decision_status:{localEnabled:true,jevEnabled:false,clefEnabled:false,modalEnabled:false},
     ai_account_decision:singleDecision?singleFixture:decisionFixture,
     status:{user:{id:owner}},ai_account_status:{enabled:true,freeOnly:true,code:'ready',remainingRequests:10,approvedConnections:[slot]},
     ai_account_history:{tasks:[task]},ai_account_task:{task},agent_list:{tasks:[]},
     ai_account_workflow_list:{enabled:true,owner_id:owner,workflows:[workflow]},
     ai_account_workflow_get:{workflow},ai_account_vault_list:{enabled:true,owner_id:owner,providers:['Groq'],roles:roleNames.map(role=>({role,primary:slot,revision:1}))}
    }[action]||{};
    await route.fulfill({json:body});
   });
   await page.goto(origin+'/agent.html',{waitUntil:'load'});
   await page.locator('#agent-status').filter({hasText:'Free Only'}).waitFor({timeout:8000});
   assert.equal(await gate.isVisible(),false);
   assert.equal(await page.locator('.coordination-nav').isVisible(),true);
   const agentPolish=await page.evaluate(()=>{
    const css=s=>getComputedStyle(document.querySelector(s));
    return {kickers:document.querySelectorAll('.agent-heading .eyebrow,#agent-workspace .panel-heading .eyebrow').length,
     panes:['#pane-compose','#pane-history','#pane-result'].map(s=>({top:css(s).borderTopWidth,left:css(s).borderLeftWidth})),
     objective:css('.agent-objective').backgroundColor, paper:css('#result-paper').backgroundColor,paperBorder:css('#result-paper').borderTopWidth};
   });
   assert.equal(agentPolish.kickers,0);
   assert.ok(agentPolish.panes.every(p=>p.top===p.left),'uniform pane borders');
   assert.equal(agentPolish.objective,'rgba(0, 0, 0, 0)');
   assert.equal(agentPolish.paper,'rgba(0, 0, 0, 0)');assert.equal(agentPolish.paperBorder,'0px');
   const tracks=await page.evaluate(()=>{
    const selectors=['html','.agent-shell','#pane-compose','#pane-history','#pane-result','#workflow-input'];
    return selectors.map(selector=>{
     const pane=document.querySelector(selector),style=getComputedStyle(pane);
     return {selector,overflow:style.overflowY,
      hidden:style.scrollbarWidth==='none'||getComputedStyle(pane,'::-webkit-scrollbar').display==='none'};
    });
   });
   for(const track of tracks){
    const shouldScroll=track.selector==='#workflow-input'||(viewport.width<=800?track.selector==='.agent-shell':['#pane-history','#pane-result'].includes(track.selector));
    if(shouldScroll)assert.ok(['auto','scroll'].includes(track.overflow),track.selector);
    assert.ok(track.hidden,track.selector);
   }
   if(viewport.width>800){
    const compose=page.locator('#pane-compose');
    assert.equal(await compose.evaluate(el=>getComputedStyle(el).overflowY),'visible');
    for(const selector of ['label[for="agent-consent"]','#submit-task']){
     const control=page.locator(selector);
     await control.evaluate(el=>el.scrollIntoView({block:'center'}));
     const r=await control.boundingBox();
     assert.ok(r&&r.y>=0&&r.y+r.height<=viewport.height+1,'Compose control reachable: '+selector);
    }
   }
   console.log('AGENT_SCROLLBARS PASS '+JSON.stringify({viewport,tracks}));
   const workflowSurface=await page.locator('#workflow-panel').evaluate(el=>{const s=getComputedStyle(el);return {fill:s.backgroundColor,radius:s.borderRadius,left:s.borderLeftWidth,shadow:s.boxShadow};});
   assert.equal(workflowSurface.fill,'rgba(0, 0, 0, 0)');
   assert.equal(workflowSurface.radius,'0px');assert.equal(workflowSurface.left,'0px');assert.equal(workflowSurface.shadow,'none');
   assert.equal(await page.locator('#pane-compose > .panel-heading > p').textContent(),'Giao việc cho một trong 12 nhân sự hoặc điều phối cả nhóm.');
   await page.getByText('Điều phối nhiều Agent · RC3.4',{exact:true}).click();
   await page.getByText(/Cấu hình đã tải/).waitFor();
   const suggestions=page.locator('.workflow-advice > summary');
   await suggestions.click();
   assert.equal(await page.locator('#decision-jev, #decision-jev-consent').count(),0);
   assert.equal(await page.locator('#decision-clef').isDisabled(),true);
   assert.equal(await page.locator('#decision-modal').isDisabled(),true);
   assert.equal(await page.locator('#decision-modal-consent').isDisabled(),true);
   await page.locator('#workflow-goal').fill('Dịch đoạn văn sang tiếng Anh');
   await page.locator('#decision-local').click();
   await page.locator('#decision-center').waitFor({state:'visible'});
   assert.match(await page.locator('#decision-summary').innerText(),/Dịch thuật/);
   assert.equal(await page.locator('#decision-plan > li').count(),2);
   assert.equal(await page.locator('#decision-audit > li').count(),1);
   const decisionLayout=await page.locator('#decision-center').evaluate(el=>({overflow:el.scrollWidth>el.clientWidth+2||document.documentElement.scrollWidth>innerWidth+2,width:el.getBoundingClientRect().width}));
   assert.equal(decisionLayout.overflow,false);assert.ok(decisionLayout.width>0);
   singleDecision=true;await page.locator('#workflow-goal').fill('Dịch lời mời sang tiếng Anh');
   await page.locator('#decision-local').click();await page.locator('#decision-single').waitFor({state:'visible'});
   await page.locator('#decision-single').click();assert.equal(await page.locator('#agent-role').inputValue(),'emma');assert.equal(await page.locator('#prompt').inputValue(),'Dịch lời mời sang tiếng Anh');assert.equal(requestedAI,0);
   console.log('DECISION_SINGLE_HANDOFF_FIXTURE PASS '+JSON.stringify({viewport}));
   await page.locator('#workflow-goal').fill('Mục tiêu đã đổi');
   assert.equal(await page.locator('#decision-center').isVisible(),false);
   assert.equal(requestedAI,0);
   console.log('DECISION_CENTER_FIXTURE PASS '+JSON.stringify({viewport,decisionLayout}));
   await suggestions.click();
   await page.emulateMedia({reducedMotion:'reduce'});
   assert.equal(await page.locator('#workflow-panel > summary').evaluate(el=>getComputedStyle(el,'::after').transitionDuration),'0s');
   await page.locator('#workflow-list').selectOption(workflowId);
   const draftButton=page.getByRole('button',{name:'Xem bản nháp',exact:true});
   assert.ok((await draftButton.boundingBox()).height>=44);
   assert.equal(await page.locator('#workflow-progress-text').textContent(),'1 / 1 bước đã có bản nháp');
   await draftButton.click();
   await page.getByRole('heading',{name:'Bản nháp tiếng Việt',exact:true}).waitFor();
   assert.equal(await page.locator('#agent-workspace').getAttribute('data-pane'),'result');
   assert.equal(await page.locator('#result-context').textContent(),'Iris · Groq · fixture-model');
   assert.equal(await page.locator('#task-output li').count(),2);
   assert.equal(await page.locator('#review-approve').isDisabled(),true);
   assert.equal(await page.locator('#copy').isEnabled(),true);
   assert.equal(await page.locator('#result-paper').getAttribute('aria-busy'),'false');
   assert.equal(await page.locator('#task-list button[aria-current="true"]').count(),1);
   assert.equal(await page.evaluate(()=>document.activeElement.id),'result-heading');
   if(viewport.width<=800)await page.getByRole('button',{name:'Nhiệm vụ',exact:true}).click();
   await page.getByRole('button',{name:/Nhiệm vụ kiểm thử/}).press('Enter');
   await page.getByRole('heading',{name:'Bản nháp tiếng Việt',exact:true}).waitFor();
   assert.equal(await page.evaluate(()=>document.activeElement.id),'result-heading');
   assert.equal(requestedAI,0);
   const reading=await page.evaluate(()=>{
    const panel=document.querySelector('#pane-result'),reader=document.querySelector('#task-output');
    const buttons=[...panel.querySelectorAll('.result-toolbar :is(button,a)')].filter(n=>!n.hidden);
    return {overflow:panel.scrollWidth>panel.clientWidth+2||document.documentElement.scrollWidth>innerWidth+2,
     nestedScroll:['scroll','auto'].includes(getComputedStyle(reader).overflowY),font:parseFloat(getComputedStyle(reader).fontSize),
     actions:buttons.map(n=>n.getBoundingClientRect().height),tail:reader.lastElementChild.textContent};
   });
   assert.equal(reading.overflow,false);assert.equal(reading.nestedScroll,false);assert.ok(reading.font>=15);
   assert.ok(reading.actions.length>=2&&reading.actions.every(h=>h>=44));assert.match(reading.tail,/Dòng cuối/);
   const tail=page.locator('#task-output p').last();
   await tail.scrollIntoViewIfNeeded();
   assert.ok(await tail.evaluate(el=>{
    const r=el.getBoundingClientRect();
    return r.bottom>0&&r.top<innerHeight;
   }));
   if(capture)await page.screenshot({path:resolve(capture,`agent-result-${viewport.width}.png`)});
   assert.deepEqual(errors,[]);
   console.log('AGENT_READER PASS '+JSON.stringify({viewport,reading}));
  }finally{await context.close()}
 }
}finally{await browser?.close();await new Promise(r=>server.close(r))}

// Exercise the signed-in Cloud toolbar, including keyboard disclosure and query consent.
if(!process.env.OFFICE_AGENT_READER_ONLY)await import('./test_cloud_tools_browser.mjs');

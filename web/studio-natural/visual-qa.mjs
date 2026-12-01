import {chromium} from 'playwright';import {mkdir,writeFile} from 'node:fs/promises';
const dir='build/natural-qa';await mkdir(dir,{recursive:true});const browser=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']});
const report=[];
try{for(const [name,viewport] of [['desktop',{width:1280,height:800}],['mobile',{width:390,height:844}]]){
 const p=await browser.newPage({viewport,reducedMotion:'no-preference',recordVideo:{dir,size:viewport}}),errors=[];p.on('pageerror',e=>errors.push(e.message));const row={name,errors};report.push(row);
 try{await p.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});await p.waitForSelector('#status[data-state="ready"]',{timeout:240000});
 const initial=await p.evaluate(()=>window.officeBehaviorDiagnostics());row.initial=initial;if(initial.agents.length!==12||initial.agents.some(a=>!a.state||!Number.isFinite(a.pitch)))throw Error('Initialization incomplete: '+JSON.stringify(initial));
 await p.waitForFunction(t=>window.officeBehaviorDiagnostics().time>t+.02,initial.time,{timeout:30000});
 const states={};for(let i=0;i<8;i++){const d=await p.evaluate(()=>window.officeBehaviorDiagnostics());if(d.agents.length!==12||d.agents.some(a=>!a.state||!Number.isFinite(a.pitch)))throw Error('Bad behavior diagnostics: '+JSON.stringify(d));for(const a of d.agents)(states[a.id]??=new Set()).add(a.state);await p.waitForTimeout(500)}
 row.states=Object.fromEntries(Object.entries(states).map(([k,v])=>[k,[...v]]));const d=await p.evaluate(()=>window.officeBehaviorDiagnostics());row.facialUnits=d.agents.map(a=>({id:a.id,count:a.facialUnits}));
 await p.locator('#motion-toggle').click();const before=await p.evaluate(()=>window.officeBehaviorDiagnostics());await p.waitForTimeout(500);const after=await p.evaluate(()=>window.officeBehaviorDiagnostics());if(before.time!==after.time)throw Error('Pause does not freeze behavior');await p.locator('#motion-toggle').click();
 await p.locator('#natural-toggle').click();if(await p.locator('#natural-toggle').getAttribute('aria-pressed')!=='false')throw Error('Toggle failed');await p.locator('#natural-toggle').click();
 for(const id of ['atlas','mia','sofia','kai']){await p.locator('#agents [data-id="'+id+'"]').click();await p.locator('#face-view').click();await p.waitForTimeout(350);await p.screenshot({path:dir+'/'+name+'-'+id+'.png',timeout:120000});await p.waitForTimeout(900)}
 if(errors.length)throw Error(errors.join('; '));row.status='pass'
 }catch(e){row.status='fail';row.error=e.message;throw e}finally{await writeFile(dir+'/report.json',JSON.stringify(report,null,2));await p.close()}
}
 const p=await browser.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});const row={name:'reduced-motion'};report.push(row);try{await p.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});await p.waitForSelector('#status[data-state="ready"]',{timeout:240000});const before=await p.evaluate(()=>window.officeBehaviorDiagnostics());await p.waitForTimeout(400);const after=await p.evaluate(()=>window.officeBehaviorDiagnostics());if(!before.reducedMotion||before.agents.length!==12||before.agents.some(a=>!a.state||!Number.isFinite(a.pitch))||before.time!==after.time)throw Error('Reduced motion initialization/freeze failed: '+JSON.stringify(after));row.status='pass';row.initial=before}catch(e){row.status='fail';row.error=e.message;throw e}finally{await writeFile(dir+'/report.json',JSON.stringify(report,null,2));await p.close()}
}finally{await browser.close()}

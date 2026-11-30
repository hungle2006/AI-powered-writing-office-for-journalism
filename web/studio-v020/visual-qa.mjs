import { chromium } from 'playwright';import { mkdir,writeFile } from 'node:fs/promises';
const out='build/visual-qa';await mkdir(out,{recursive:true});
const browser=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']});
const report=[];
async function capture(page,name){await page.screenshot({path:out+'/'+name+'.png',timeout:120000,animations:'disabled'});}
try{for(const [name,viewport] of [['desktop',{width:1280,height:800}],['mobile',{width:390,height:844}]]){
 const page=await browser.newPage({viewport,deviceScaleFactor:1,reducedMotion:'reduce'});const errors=[];const entry={name,ok:false,errors,steps:[]};report.push(entry);page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
 try{
  await page.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded',timeout:90000});
  await page.waitForSelector('#status[data-state="ready"]',{timeout:180000});await page.waitForSelector('#viewport[data-rendered="true"][data-agents="12"]');if(!(await page.locator('#rig-summary').textContent()).includes('loại chuyển động'))throw Error('Motion manifest missing');entry.steps.push('WebGL frame rendered');
  await capture(page,name+'-office');entry.steps.push('overview screenshot');
  if(await page.locator('#agents button').count()!==12)throw Error('Agent list mismatch');
  await page.locator('[data-id="atlas"]').click();if(!(await page.locator('#detail').textContent()).includes('Atlas'))throw Error('Selection failed');
  await page.waitForTimeout(1000);await capture(page,name+'-atlas');entry.steps.push('Atlas screenshot');
  await page.locator('#reset').click();await page.locator('#light').click();if(await page.locator('#light').getAttribute('aria-pressed')!=='true')throw Error('Night control failed');
  await page.waitForTimeout(1000);await capture(page,name+'-night');entry.steps.push('night screenshot');await page.locator('#motion-toggle').click();if(await page.locator('#motion-toggle').getAttribute('aria-pressed')!=='true')throw Error('Pause toggle failed');await page.locator('#motion-toggle').click();if(await page.locator('#motion-toggle').getAttribute('aria-pressed')!=='false')throw Error('Resume toggle failed');entry.steps.push('Motion control');
  await page.locator('#writing-tab').click();await page.locator('#topic').fill('Bài viết kiểm thử');await page.locator('[aria-label="Tên nguồn 1"]').fill('Tài liệu mẫu');await page.locator('[aria-label="Nội dung tài liệu (ít nhất 20 ký tự) 1"]').fill('Đây là tài liệu mẫu được cung cấp cho kiểm thử.');await page.locator('#editor-run').click();await page.waitForFunction(()=>document.querySelector('#editor-events').children.length===12,{timeout:60000});await page.locator('#view-replay').click();await page.waitForFunction(()=>document.querySelector('#replay-text').textContent.includes('ATLAS'));await page.locator('#replay-pause').click();if(!(await page.locator('#replay-pause').textContent()).includes('Tiếp tục'))throw Error('Replay pause failed');await page.locator('#replay-reset').click();await page.locator('#writing-tab').click();await page.locator('#approve-draft').click();if(await page.locator('#export-draft').isDisabled())throw Error('Approval not enabled');await capture(page,name+'-editor');entry.steps.push('12 editorial stages and approval');if(errors.length)throw Error(errors.join('; '));entry.ok=true;
 }catch(e){entry.error=e.message;console.error(name+' QA failed:',e.message,errors);try{await capture(page,name+'-failure')}catch(s){entry.screenshotError=s.message}}
 finally{await writeFile(out+'/report.json',JSON.stringify(report,null,2));await page.close()}
}}finally{await browser.close()}if(report.some(r=>!r.ok))process.exit(1);

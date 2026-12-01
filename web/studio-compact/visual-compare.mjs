import {chromium} from 'playwright';import {mkdir,writeFile} from 'node:fs/promises';
const dir='build/compact-qa';await mkdir(dir,{recursive:true});const browser=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']});
const report=[];
try{for(const [name,viewport] of [['desktop',{width:1280,height:800}],['mobile',{width:390,height:844}]]){
 for(const [variant,url] of [['before','http://127.0.0.1:8766/'],['after','http://127.0.0.1:8765/']]){
  const page=await browser.newPage({viewport,deviceScaleFactor:1,reducedMotion:'reduce'});const errors=[];page.on('pageerror',e=>errors.push(e.message));const row={name,variant,errors};report.push(row);
  try{
   await page.goto(url,{waitUntil:'domcontentloaded'});await page.waitForSelector('#status[data-state="ready"]',{timeout:240000});
   await page.waitForTimeout(1000);
   const shot=async id=>{await page.waitForTimeout(500);await page.locator('#viewport canvas').screenshot({path:dir+'/'+name+'-'+id+'-'+variant+'.png',timeout:120000})};
   await shot('office');
   for(const id of ['atlas','sofia','mia','luna','kai','noah','emma','iris','leo','oliver','eva','hugo']){
    await page.locator('#agents [data-id="'+id+'"]').click();await page.locator('#face-view').click();await shot(id)
   }
   await page.locator('#reset').click();await page.locator('#light').click();await shot('night');
   row.diagnostics=await page.evaluate(()=>window.officeDiagnostics());
   if(errors.length)throw Error(errors.join('; '));row.status='pass'
  }catch(e){row.status='fail';row.error=e.message;throw e}finally{await writeFile(dir+'/capture-report.json',JSON.stringify(report,null,2));await page.close()}
 }
}}finally{await browser.close()}

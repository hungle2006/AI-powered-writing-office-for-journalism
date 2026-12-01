import {chromium} from 'playwright';import {mkdir,writeFile} from 'node:fs/promises';
const dir='build/surface-qa';await mkdir(dir,{recursive:true});
const browser=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']});
const report=[];
try{
 for(const [name,viewport] of [['desktop',{width:1280,height:800}],['mobile',{width:390,height:844}]]){
  const page=await browser.newPage({viewport,recordVideo:{dir,size:viewport}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  const row={name,samples:[],errors};report.push(row);
  try{
   await page.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});
   await page.waitForSelector('#status[data-state="ready"]',{timeout:240000});
   for(let i=0;i<8;i++){
    const diagnostics=await page.evaluate(()=>window.officeSurfaceDiagnostics());
    if(diagnostics.length!==12)throw Error('Missing agents');
    for(const a of diagnostics){
     if(a.meshes.length!==9||!a.meshes.some(m=>m.type==='Hair'||/short|long|bob|braid|hair/i.test(m.name)))throw Error('Missing skin/hair '+a.id);
     if(a.meshes.some(m=>!m.visible||m.culled||!m.depth||!m.finite||!m.map||m.joints!==53))throw Error('Bad surface '+a.id+' '+JSON.stringify(a.meshes));
    }
    row.samples.push({index:i,agents:diagnostics.length,meshes:diagnostics.reduce((n,a)=>n+a.meshes.length,0)});await page.waitForTimeout(350);
   }
   for(const id of ['atlas','sofia','mia','luna','noah','emma','kai','iris','leo','oliver','eva','hugo']){
    await page.locator('#agents [data-id="'+id+'"]').click();await page.locator('#face-view').click();
    await page.waitForTimeout(300);await page.screenshot({path:dir+'/'+name+'-'+id+'-a.png',timeout:120000});
    await page.waitForTimeout(800);await page.screenshot({path:dir+'/'+name+'-'+id+'-b.png',timeout:120000});
   }
   if(errors.length)throw Error(errors.join('; '));row.status='pass';
  }catch(e){row.status='fail';row.error=e.message;throw e}
  finally{await writeFile(dir+'/report.json',JSON.stringify(report,null,2));await page.close()}
 }
}finally{await browser.close()}

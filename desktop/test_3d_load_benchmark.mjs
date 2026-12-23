/** Same-runner cold-cache comparison. Fixed 160 ms response latency, not a physical device or bandwidth benchmark. */
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,dirname,sep,extname} from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium}=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const baseline=await readFile(resolve(process.env.OFFICE_3D_BASELINE_PATH));
const candidate=await readFile(resolve(root,'app.mjs'));
if(baseline.equals(candidate)){console.log('OFFICE_3D_COLD_BENCHMARK SKIP: pinned renderer unchanged');process.exit(0)}
const config=JSON.parse(await readFile(resolve(root,'../vercel.json'),'utf8'));
const csp=config.headers.find(r=>r.source==='/(.*)').headers.find(h=>h.key==='Content-Security-Policy').value;
const mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp','.glb':'model/gltf-binary','.json':'application/json'};
let mode='baseline';
const server=createServer(async(req,res)=>{try{
 const path=new URL(req.url,'http://localhost').pathname;
 const file=resolve(root,'.'+path);
 if(!file.startsWith(root+sep))throw Error('Invalid path');
 const data=path==='/app.mjs'?(mode==='baseline'?baseline:candidate):await readFile(file);
 if(/^\/(characters|details|room|textures)\//.test(path))await new Promise(r=>setTimeout(r,160));
 res.writeHead(200,{'Content-Type':mime[extname(file)]||'application/octet-stream','Content-Security-Policy':csp,'Cache-Control':'no-store'});
 res.end(data);
}catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'];
let browser;
try{
 browser=await chromium.launch(process.env.OFFICE_BROWSER_PATH?{executablePath:process.env.OFFICE_BROWSER_PATH,headless:true,args:[...args,'--no-sandbox']}:{channel:'msedge',headless:true,args});
 const results=[];
 for(const variant of ['baseline','candidate','candidate','baseline']){
  mode=variant;
  const context=await browser.newContext({viewport:{width:1024,height:700},deviceScaleFactor:1});
  try{
   const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.goto('http://127.0.0.1:'+server.address().port+'/index.html#office',{waitUntil:'domcontentloaded'});
   await page.waitForFunction(()=>['ready','error'].includes(document.getElementById('status').dataset.state),{},{timeout:180000});
   assert.equal(await page.locator('#status').getAttribute('data-state'),'ready',await page.locator('#loading-text').textContent());
   assert.equal(await page.locator('#viewport').getAttribute('data-agents'),'12');
   assert.equal(await page.locator('#agents [data-tailoring=error]').count(),0);
   assert.deepEqual(errors,[]);
   const d=await page.evaluate(()=>window.officeDiagnostics());
   results.push({variant,roomMs:Math.round(d.startedAt+d.roomReadyMs),allMs:Math.round(d.startedAt+d.allAgentsReadyMs)});
  }finally{await context.close()}
 }
 const mean=(variant,key)=>results.filter(x=>x.variant===variant).reduce((sum,x)=>sum+x[key],0)/2;
 console.log('OFFICE_3D_COLD_BENCHMARK '+JSON.stringify({latencyMs:160,results,baseline:{roomMs:mean('baseline','roomMs'),allMs:mean('baseline','allMs')},candidate:{roomMs:mean('candidate','roomMs'),allMs:mean('candidate','allMs')}}));
}finally{await browser?.close();await new Promise(r=>server.close(r))}

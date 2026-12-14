import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,dirname,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {webkit} from 'playwright-core';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../web/vercel-office/public');
const snapshot={schema:'office.graphify.web.v1',commit:'a'.repeat(40),created_at:'2026-12-14T12:00:00Z',graphify_version:'0.9.130',total_nodes:2,total_edges:1,nodes:[['Harness','web/vercel-office/harness.py',1,0],['Evidence','web/vercel-office/evidence.py',2,1]],edges:[[0,1,'INFERRED','calls']],changed:['web/vercel-office/harness.py']};
let mode='anonymous';const calls=[],errors=[],external=[];
const server=createServer(async(req,res)=>{try{
 if(req.url==='/api/cloud'){let body='';for await(const c of req)body+=c;calls.push(JSON.parse(body));res.setHeader('Content-Type','application/json');if(mode==='anonymous'){res.writeHead(401);return res.end('{"error":"Cần đăng nhập"}')}if(mode==='error'){res.writeHead(503);return res.end('{"error":"GitHub chưa sẵn sàng"}')}return res.end(JSON.stringify({snapshot,freshness:'match',deployment_commit:snapshot.commit}))}
 const p=resolve(root,'.'+new URL(req.url,'http://localhost').pathname);if(!p.startsWith(root+sep))throw Error('path');res.setHeader('Content-Type',{'.html':'text/html','.css':'text/css','.mjs':'text/javascript'}[extname(p)]||'application/octet-stream');res.end(await readFile(p))
 }catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
let browser;try{
 browser=await webkit.launch({headless:true});const page=await browser.newPage({viewport:{width:1366,height:900}});page.on('pageerror',e=>errors.push(e.message));await page.route('**/*',route=>{if(!route.request().url().startsWith(origin+'/')){external.push(route.request().url());return route.abort()}return route.continue()});
 await page.goto(origin+'/graphify.html');await page.locator('#auth').waitFor({state:'visible'});assert.equal(await page.locator('#workspace').isVisible(),false);
 mode='authenticated';await page.locator('#reload').click();await page.locator('#workspace').waitFor({state:'visible'});assert.match(await page.locator('#freshness').innerText(),/Khớp/);await page.locator('#search').fill('Evidence');assert.equal(await page.locator('.result').count(),1);await page.locator('.result').click();assert.match(await page.locator('#context').inputValue(),/INFERRED/);assert.match(await page.locator('#context').inputValue(),/Harness/);assert.match(await page.locator('#selected a').getAttribute('href'),/evidence.py#L2$/);
 assert.equal(await page.locator('.sidebar nav a').count(),6);await page.locator('#expand').click();assert.equal(await page.locator('#expand').getAttribute('aria-pressed'),'true');await page.keyboard.press('Escape');assert.equal(await page.locator('#expand').getAttribute('aria-pressed'),'false');await page.locator('#nav-symbols').click();assert.equal(await page.locator('#search').evaluate(e=>e===document.activeElement),true);await page.locator('#nav-clusters').click();assert.equal(await page.locator('#group').evaluate(e=>e===document.activeElement),true);
 for(const width of [320,390,768,1366,1920]){await page.setViewportSize({width,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Graphify overflow at '+width)}
 mode='error';await page.locator('#reload').click();await page.locator('#status').filter({hasText:'GitHub chưa sẵn sàng'}).waitFor();assert.equal(await page.locator('#workspace').isVisible(),false);mode='anonymous';await page.locator('#reload').click();await page.locator('#auth').waitFor({state:'visible'});assert.equal(await page.locator('#workspace').isVisible(),false);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.ok(calls.every(x=>JSON.stringify(x)==='{"action":"graphify_snapshot"}'));console.log('Graphify WebKit PASS: owner gate, graph search, dependency context, source link, mobile widths, error and revoked session')
}finally{await browser?.close();await new Promise(r=>server.close(r))}

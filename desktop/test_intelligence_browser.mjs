import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve,dirname,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {chromium,webkit} from 'playwright-core';
const base=resolve(dirname(fileURLToPath(import.meta.url)),'..'),root=resolve(base,'web/vercel-office/public');
const profiles=JSON.parse(execFileSync('python',['-c','import json; from agent_workspaces import profiles; print(json.dumps(profiles()))'],{env:{...process.env,PYTHONPATH:resolve(base,'web/vercel-office')},encoding:'utf8'}));
const tasks=[{agent_id:'leo',workflow_id:'fixture-only',task_id:'stats',state:'completed',version:2,goal:'<img src=x onerror=alert(1)>',usage:{prompt_tokens:0,completion_tokens:0,total_tokens:0}}, {agent_id:'sofia',workflow_id:'fixture-only',task_id:'search',state:'retryable_error',version:3,goal:'Search fixture',error_code:'outcome_unknown'}];
for(let i=0;i<8;i++)tasks.push({agent_id:'atlas',workflow_id:'fixture-only',task_id:'atlas-'+i,state:'completed',version:1,goal:'Fixture plan '+i});
const snapshot={schema:'office.agent-intelligence.v1',as_of:1797264000,profiles,tasks,learning:{skill_lifecycle:'not_implemented'},tools:profiles.flatMap(p=>p.tool_permissions.map(tool_id=>({tool_id,available:true})))};
let mode='anonymous';const calls=[],errors=[],external=[];
const server=createServer(async(req,res)=>{try{
 if(req.url==='/api/cloud'){let body='';for await(const c of req)body+=c;calls.push(JSON.parse(body));res.setHeader('Content-Type','application/json');if(mode==='anonymous'){res.writeHead(401);return res.end('{"error":"Cần đăng nhập"}')}if(mode==='error'){res.writeHead(503);return res.end('{"error":"D1 unavailable"}')}return res.end(JSON.stringify(snapshot))}
 const path=resolve(root,'.'+new URL(req.url,'http://localhost').pathname);if(!path.startsWith(root+sep))throw Error('path');res.setHeader('Content-Type',{'.html':'text/html','.css':'text/css','.mjs':'text/javascript'}[extname(path)]||'application/octet-stream');res.end(await readFile(path));
 }catch{res.writeHead(404);res.end()}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
let browser;try{
 browser=process.env.OFFICE_CHROMIUM_PATH?await chromium.launch({headless:true,executablePath:process.env.OFFICE_CHROMIUM_PATH,args:['--no-sandbox']}):await webkit.launch({headless:true});
 const page=await browser.newPage({viewport:{width:1366,height:900}});page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',route=>{if(!route.request().url().startsWith(origin+'/')){external.push(route.request().url());return route.abort()}return route.continue()});
 await page.goto(origin+'/intelligence.html');await page.locator('#auth').waitFor({state:'visible'});assert.equal(await page.locator('#workspace').isVisible(),false);
 mode='ok';await page.locator('#refresh').click();await page.locator('#workspace').waitFor({state:'visible'});assert.equal(await page.locator('#roster button').count(),12);assert.equal(await page.locator('#view-overview').isVisible(),true);assert.equal(await page.locator('#view-work').isVisible(),false);await page.locator('#go-work').click();assert.equal(await page.locator('#tasks article').count(),6);await page.locator('#next').click();assert.equal(await page.locator('#tasks article').count(),2);await page.locator('#prev').click();assert.equal(await page.locator('#tasks article').count(),6);
 await page.locator('#roster button').filter({hasText:'Leo'}).click();assert.equal(await page.locator('#tasks article').count(),1);await page.locator('#tasks summary').click();assert.match(await page.locator('#tasks').innerText(),/total_tokens: 0/);assert.equal(await page.locator('#tasks img').count(),0);
 await page.locator('#state').selectOption('retryable_error');assert.equal(await page.locator('#tasks article').count(),0);await page.locator('#roster button').filter({hasText:'Sofia'}).click();assert.match(await page.locator('#tasks').innerText(),/outcome_unknown/);
 await page.locator('#filter').fill('iris');assert.equal(await page.locator('#roster button').count(),1);await page.locator('#filter').fill('');
 await page.locator('[data-view=tools]').click();assert.equal(await page.locator('#view-tools').isVisible(),true);assert.equal(await page.locator('#view-work').isVisible(),false);await page.locator('[data-view=learning]').click();assert.match(await page.locator('#learning-status').innerText(),/Chưa triển khai/);await page.locator('[data-view=overview]').click();
 for(const width of [1366,768,390,320]){await page.setViewportSize({width,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);await page.locator('#roster button').filter({hasText:'Iris'}).click();assert.equal(await page.locator('#agent-name').innerText(),'Iris');}
 mode='error';await page.locator('#refresh').click();await page.locator('#status').filter({hasText:'D1 unavailable'}).waitFor();assert.equal(await page.locator('#workspace').isVisible(),false);
 mode='anonymous';await page.locator('#refresh').click();await page.locator('#auth').waitFor({state:'visible'});assert.equal(await page.locator('#tasks article').count(),0);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert(calls.every(c=>c.action==='ai_account_harness_intelligence'));console.log('Agent workspace browser fixture passed: auth, 12 profiles, scoped tasks, literal text, zero usage, filters, responsive, failure clearing; no live acceptance.');
}finally{await browser?.close();await new Promise(r=>server.close(r));}

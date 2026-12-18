import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve, extname, sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium, webkit} from 'playwright-core';

const root = fileURLToPath(new URL('../web/vercel-office/public', import.meta.url));
const mime = {'.html':'text/html; charset=utf-8','.mjs':'text/javascript','.css':'text/css'};
const id = '11111111-1111-4111-8111-111111111111';
const owner = {id:'22222222-2222-4222-8222-222222222222',email:'fixture@example.invalid'};
const project = {id:'44444444-4444-4444-8444-444444444444',topic:'Fixture project',revision:1,sources:[]};
const missing = '33333333-3333-4333-8333-333333333333';
const calls = [];
const server = createServer(async (req, res) => {
 const {pathname, searchParams} = new URL(req.url,'http://127.0.0.1');
 if (pathname === '/api/cloud') {
  if (req.method === 'GET' && searchParams.get('google') === 'start') {
   // Mirror the real same-tab callback: plain Cloud URL, with no return parameter.
   res.writeHead(302, {Location:'/cloud.html', 'Set-Cookie':'test-owner=yes; Path=/; HttpOnly; SameSite=Lax'});
   return res.end();
  }
  const signedIn = req.headers.cookie?.includes('test-owner=yes');
  let raw = '';
  for await (const chunk of req) raw += chunk;
  const d = JSON.parse(raw);
  calls.push({action:d.action,workflow:d.workflow_id,signedIn:!!signedIn});
  const reply = (status,value,headers={})=>res.writeHead(status,{'Content-Type':'application/json',...headers}).end(JSON.stringify(value));
  if (d.action === 'status') return reply(200,{configured:true,user:signedIn?owner:null});
  if (!signedIn) return reply(401,{error:'Cần đăng nhập'});
  if (d.action === 'logout') return reply(200,{}, {'Set-Cookie':'test-owner=; Path=/; Max-Age=0'});
  if (d.action === 'list') return reply(200,{projects:[project]});
  if (d.action === 'get' && d.id === project.id) return reply(200,{project});
  if (d.action === 'ai_account_harness_memory_list') return reply(200,{memories:[]});
  if (d.action === 'ai_account_decision_status') return reply(200,{});
  if (d.action === 'ai_account_harness_list') return reply(200,{workflows:[{workflow_id:id,goal:'Workflow fixture 17:00',control:'completed',priority:0}]});
  if (d.action === 'ai_account_harness_catalog') return reply(200,{enabled:true,render_arxiv:true,roles:[],tools:[]});
  if (d.action === 'ai_account_harness_get' && d.workflow_id === id)
   return reply(200,{workflow:{workflow_id:id,project_id:project.id,project_revision:1,goal:'Workflow fixture 17:00',state:'completed',
    control:'completed',priority:0,progress:{completed:0,total:0},nodes:[],events:[]}});
  if (d.action === 'ai_account_harness_get') return reply(404,{error:'Workflow không khả dụng'});
  return reply(422,{error:'Unexpected non-read action'});
 }
 const file = resolve(root,'.'+pathname);
 try {
  if (!file.startsWith(root+sep)) throw Error('bad path');
  const bytes = await readFile(file);
  res.writeHead(200,{'Content-Type':mime[extname(file)]??'application/octet-stream'}).end(bytes);
 } catch { res.writeHead(404).end(); }
});
await new Promise(done=>server.listen(0,'127.0.0.1',done));
const origin = 'http://127.0.0.1:'+server.address().port;

let browser;
try {
 const executablePath = process.env.OFFICE_CHROMIUM_PATH;
 browser = await (executablePath?chromium:webkit).launch({headless:true,executablePath});
 const ctx = await browser.newContext({viewport:{width:390,height:844}});
 await ctx.route('**/*',route=>route.request().url().startsWith(origin+'/')?route.continue():route.abort());
 const page = await ctx.newPage();
 page.setDefaultTimeout(5000);
 const entry = page.locator('#hr-login');
 const resume = page.locator('#cloud-workflow-return');
 const login = async () => {
  await page.locator('#google-login').click();
  await page.waitForURL(origin+'/cloud.html');
  await page.locator('#account').filter({hasText:owner.email}).waitFor({state:'visible'});
 };
 await page.goto(origin+'/harness.html?workflow='+id);
 await entry.waitFor({state:'visible'});
 assert.equal(await page.locator('#hr-free-runtime').isVisible(),false);
 assert.equal(await entry.getAttribute('href'),'./cloud.html#resume-workflow='+id);
 await entry.click();
 await page.locator('#google-login').waitFor({state:'visible'});
 assert.equal(await resume.isVisible(),false);
 assert.equal(calls.filter(c=>c.action==='ai_account_harness_get').length,0);
 await login();
 await resume.waitFor({state:'visible'});
 await page.reload();
 await resume.waitFor({state:'visible'});
 assert.equal(await resume.getAttribute('href'),'./harness.html?workflow='+id);
 const otherTab=await ctx.newPage();
 await otherTab.goto(origin+'/cloud.html');
 await otherTab.locator('#account').filter({hasText:owner.email}).waitFor({state:'visible'});
 assert.equal(await otherTab.locator('#cloud-workflow-return').isVisible(),false);
 await otherTab.close();
 await Promise.all([page.waitForResponse(r=>r.url()===origin+'/api/cloud'&&r.request().postDataJSON()?.action==='ai_account_harness_get'),resume.click()]);
 assert.equal(new URL(page.url()).searchParams.get('workflow'),id);
 assert.equal(calls.filter(c=>c.action==='ai_account_harness_get'&&c.workflow===id&&c.signedIn).length,1);
 await page.locator('#hr-progress').filter({hasText:'Workflow fixture 17:00'}).waitFor({state:'visible'});
 await page.getByRole('button',{name:'Lập kế hoạch',exact:true}).click();
 await page.locator('#hr-free-runtime > summary').click();
 assert.match(await page.locator('#hr-free-runtime-rows').innerText(),/Render Free.*Đã cấu hình tìm arXiv/s);
 assert.equal(await page.locator('#hr-free-runtime-rows').locator('a,button').count(),0);
 // Also recover a workflow chosen from the list, not just an existing
 // URL containing a workflow ID.
 await page.goto(origin+'/harness.html');
 await page.locator('#hr-status').filter({hasText:'Đã đăng nhập · Các bước AI dùng Free Only.'}).waitFor();
 await page.getByRole('button',{name:'Theo dõi',exact:true}).click();
 await page.locator('#hr-list').selectOption(id);
 await page.locator('#hr-progress').filter({hasText:'Workflow fixture 17:00'}).waitFor({state:'visible'});
 assert.equal(new URL(page.url()).searchParams.has('workflow'),false);
 // Synthetic lifecycle events exercise the persisted-page handler regardless
 // of the browser/runner's own back-forward-cache eligibility settings.
 let beforeRestore=calls.length;
 assert.equal(await page.evaluate(() => {
  dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}));
  return document.querySelector('#hr-workspace').hidden
    &&!document.querySelector('#hr-run-consent').checked;
 }),true,'A restored history entry must not expose stale workflow UI');
 await Promise.all([page.waitForNavigation(),page.evaluate(() =>
  dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})))]);
 await page.locator('#hr-progress').filter({hasText:'Workflow fixture 17:00'}).waitFor({state:'visible'});
 await page.locator('#hr-status').filter({hasText:'Đã đăng nhập · Các bước AI dùng Free Only.'}).waitFor();
 assert.equal(new URL(page.url()).searchParams.get('workflow'),id);
 const returned=calls.slice(beforeRestore);
 assert.equal(returned[0].action,'status');
 assert.equal(returned.filter(c=>c.action==='ai_account_harness_get'&&c.workflow===id&&c.signedIn).length,1);

 // Revocation while the previous page is held in history cannot reuse its
 // cached owner or inspect any workflow before a fresh session check.
 await ctx.clearCookies();
 beforeRestore=calls.length;
 const loggedOut=page.waitForNavigation();
 await page.evaluate(() => {
  dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}));
  dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}));
 });
 await loggedOut;
 await entry.waitFor({state:'visible'});
 assert.equal(await page.locator('#hr-workspace').isVisible(),false);
 assert.deepEqual(calls.slice(beforeRestore).map(c=>[c.action,c.signedIn]),[['status',false]]);
 await ctx.addCookies([{name:'test-owner',value:'yes',url:origin,httpOnly:true,sameSite:'Lax'}]);
 await page.goto(origin+'/cloud.html');
 assert.equal(await resume.isVisible(),false);
 await page.goto(origin+'/cloud.html#resume-workflow=https://example.invalid/');
 assert.equal(await resume.isVisible(),false);
 const rejected = page.waitForResponse(r=>r.status()===404&&r.request().postDataJSON()?.workflow_id===missing);
 await page.goto(origin+'/harness.html?workflow='+missing);
 await rejected;
 await page.getByText('Workflow không khả dụng',{exact:true}).waitFor({state:'visible'});
 await page.goto(origin+'/cloud.html#resume-workflow='+id);
 await resume.waitFor({state:'visible'});
 await page.locator('#logout').click();
 await page.locator('#google-login').waitFor({state:'visible'});
 await login();
 assert.equal(await resume.isVisible(),false);
 assert.ok(calls.every(c=>['status','list','get','logout','ai_account_harness_memory_list','ai_account_decision_status','ai_account_harness_catalog',
  'ai_account_harness_list','ai_account_harness_get'].includes(c.action)));
 await ctx.close();
 console.log('Harness return fixture PASS: auth callback, reload, exact id, invalid target, inaccessible workflow, no dispatch');
} finally {
 await browser?.close();
 await new Promise(done=>server.close(done));
}

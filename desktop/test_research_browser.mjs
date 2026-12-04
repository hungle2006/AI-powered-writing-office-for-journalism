import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {validatePack} from '../web/vercel-office/public/evidence-review-core.mjs';
import {resolve,extname,sep} from 'node:path';
const root=resolve('dist'),fixture=resolve('fixtures/Research');
const server=createServer(async(req,res)=>{
 try{
  const path=resolve(root,'.'+new URL(req.url,'http://localhost').pathname);
  if(!path.startsWith(root+sep))throw Error();
  const bytes=await readFile(path);const types={'.html':'text/html','.mjs':'text/javascript','.css':'text/css'};
  res.writeHead(200,{'Content-Type':types[extname(path)]||'application/octet-stream','Content-Security-Policy':"default-src 'self';script-src 'self';style-src 'self';worker-src 'self' blob:;connect-src 'none';object-src 'none';base-uri 'none';form-action 'none'"});res.end(bytes);
 }catch{res.writeHead(404);res.end()}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
let browser;
try{
 browser=await chromium.launch({channel:'msedge',headless:true});
 const page=await browser.newPage({viewport:{width:1366,height:768}});
 const external=[];await page.route('**/*',route=>{if(!route.request().url().startsWith(origin+'/')&&!route.request().url().startsWith('blob:')){external.push(route.request().url());return route.abort()}return route.continue()});
 await page.goto(origin+'/index.html');
 await page.locator('#research-folder').setInputFiles(fixture);
 await page.waitForFunction(()=>document.getElementById('research-status').textContent.startsWith('Đã lập chỉ mục'),{},{timeout:90000});
 async function find(q,expected){await page.locator('#research-query').fill(q);const text=await page.locator('#research-results').innerText();assert.ok(text.includes(expected),q+': '+text)}
 await find('do chinh xac yolo','nested/notes.txt');
 await find('wordunique','paper.docx');await find('excelunique','metrics.xlsx');await find('pdfunique','study.pdf');
 await find('secretsentinel','Không có kết quả');await find('malicioussentinel','Không có kết quả');await find('999999','Không có kết quả');
 await find('wordunique','paper.docx');await page.locator('#research-results input[type=checkbox]').first().check();await page.locator('#research-draft').click();assert.match(await page.locator('#research-output').inputValue(),/Wordunique/);assert.match(await page.locator('#research-output').inputValue(),/SHA256/);
 await find('excelunique','metrics.xlsx');await page.locator('#research-results input[type=checkbox]').first().check();
 await page.locator('summary').filter({hasText:'Chuyển bằng chứng sang website'}).click();
 await page.locator('#research-pack-preview').click();await page.locator('#research-pack-json').waitFor({state:'visible'});
 const pack=JSON.parse(await page.locator('#research-pack-json').inputValue());assert.equal(pack.packs.length,2);assert.equal(validatePack(pack).length,2);
 assert.equal(await page.locator('#research-pack-export').isDisabled(),true);
 await page.locator('#research-pack-consent').check();
 const saved=page.waitForEvent('download');await page.locator('#research-pack-export').click();const download=await saved;assert.equal(download.suggestedFilename(),'office-evidence-bundle.json');assert.deepEqual(JSON.parse(await readFile(await download.path(),'utf8')),pack);
 assert.equal(await page.locator('#research-pack-export').isDisabled(),true);
 await page.locator('#research-pack-consent').check();
 await page.locator('#research-selected button').first().click();
 assert.equal(await page.locator('#research-pack-json').inputValue(),'');assert.equal(await page.locator('#research-pack-export').isDisabled(),true);
 await page.screenshot({path:'research-preview.png',fullPage:true});
 await page.locator('#research-clear').click();await find('wordunique','Không có kết quả');assert.equal(await page.locator('#research-output').inputValue(),'');assert.deepEqual(external,[]);
 console.log('Windows Edge folder fixture: text, nested path, DOCX, XLSX, PDF, secrets, malformed XML, formula skip, draft, revoke, no external requests passed');
}finally{await browser?.close();await new Promise(r=>server.close(r))}

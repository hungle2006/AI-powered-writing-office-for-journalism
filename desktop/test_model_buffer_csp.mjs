/** Decode-to-blob fetch transport under the exact deployed CSP; no GPU needed. */
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
const engines=await import(process.env.OFFICE_PLAYWRIGHT_MODULE||'playwright-core');
const engine=process.argv[2]||'chromium';
assert.ok(['chromium','firefox','webkit'].includes(engine));
const config=JSON.parse(await readFile(fileURLToPath(new URL('../web/vercel-office/vercel.json',import.meta.url)),'utf8'));
const policy=config.headers.find(rule=>rule.source==='/(.*)').headers.find(header=>header.key==='Content-Security-Policy').value;
const connect=policy.split(';').map(s=>s.trim().split(/\s+/)).find(s=>s[0]==='connect-src');
assert.deepEqual(connect,['connect-src',"'self'",'blob:'],'Allow only application resources and decoded blob buffers');
const probe=`const expected=new Uint8Array([0,1,2,3,127,128,254,255]);
const url=URL.createObjectURL(new Blob([expected],{type:'application/octet-stream'}));
window.violations=[];
document.addEventListener('securitypolicyviolation',e=>window.violations.push({directive:e.effectiveDirective,blocked:e.blockedURI}));
try{const response=await fetch(url);const actual=new Uint8Array(await response.arrayBuffer());window.result={ok:response.ok,bytes:[...actual]};}
catch(error){window.result={ok:false};}
finally{URL.revokeObjectURL(url);}`;
const server=createServer((req,res)=>{
 const denied=req.url==='/denied';
 const effective=denied?policy.replace(/connect-src[^;]*/,"connect-src 'none'"):req.url==='/baseline'?policy.replace("connect-src 'self' blob:","connect-src 'self'"):policy;
 res.setHeader('Content-Security-Policy',effective);
 if(req.url==='/probe.mjs'){res.writeHead(200,{'Content-Type':'text/javascript'});res.end(probe);return;}
 res.writeHead(200,{'Content-Type':'text/html'});res.end('<!doctype html><script type="module" src="/probe.mjs"></script>');
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
let browser;
try{
 const launch={headless:true};
 if(engine==='chromium'&&process.env.OFFICE_BROWSER_PATH)Object.assign(launch,{executablePath:process.env.OFFICE_BROWSER_PATH,args:['--no-sandbox']});
 browser=await engines[engine].launch(launch);
 const origin='http://127.0.0.1:'+server.address().port;
 const allowed=await browser.newPage();await allowed.goto(origin+'/allowed');
 await allowed.waitForFunction(()=>window.result);
 assert.deepEqual(await allowed.evaluate(()=>window.result),{ok:true,bytes:[0,1,2,3,127,128,254,255]});
 assert.deepEqual(await allowed.evaluate(()=>window.violations),[]);
 const baseline=await browser.newPage();await baseline.goto(origin+'/baseline');
 await baseline.waitForFunction(()=>window.result);
 console.log('MODEL_BUFFER_CSP_BASELINE '+engine+' '+JSON.stringify(await baseline.evaluate(()=>window.result)));
 // Negative control proves the browser enforces the served CSP.
 const denied=await browser.newPage();await denied.goto(origin+'/denied');
 await denied.waitForFunction(()=>window.result&&window.violations.length);
 assert.equal(await denied.evaluate(()=>window.result.ok),false);
 assert.equal(await denied.evaluate(()=>window.violations[0].directive),'connect-src');
 console.log('MODEL_BUFFER_CSP PASS '+engine+': decoded bytes readable; negative control blocked');
}finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}

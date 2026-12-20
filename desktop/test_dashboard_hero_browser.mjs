/** Post-Start overview regression: decorative Noa never overlaps hero actions. */
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const { chromium } = await import(process.env.OFFICE_PLAYWRIGHT_MODULE || 'playwright-core');
const root = process.env.OFFICE_PUBLIC_ROOT || fileURLToPath(new URL('../web/vercel-office/public', import.meta.url));
const sizes = [
  [320, 568], [360, 640], [375, 667], [390, 844], [414, 896], [430, 932],
  [480, 900], [560, 900], [561, 900], [768, 1024], [799, 900], [800, 900], [801, 900], [1024, 768], [1440, 900],
];
const mime = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.mjs': 'text/javascript',
  '.js': 'text/javascript', '.woff2': 'font/woff2', '.webp': 'image/webp', '.json': 'application/json' };
const server = createServer(async (request, response) => {
  const path = new URL(request.url, 'http://127.0.0.1').pathname;
  if (path.startsWith('/api/')) {
    response.writeHead(401, { 'Content-Type': 'application/json' }).end('{"error":"signed-out fixture"}');
    return;
  }
  const file = resolve(root, '.' + path);
  if (request.method !== 'GET' || !file.startsWith(root + sep)) return response.writeHead(404).end();
  try {
    const content = await readFile(file);
    response.writeHead(200, { 'Content-Type': mime[extname(file)] ?? 'application/octet-stream' }).end(content);
  } catch { response.writeHead(404).end(); }
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const origin = 'http://127.0.0.1:' + server.address().port;
let browser;
try {
  browser = await chromium.launch({ headless: true });
  for (const [width, height] of sizes) {
    const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce', serviceWorkers: 'block' });
    try {
      await context.route('**/*', (route) => route.request().url().startsWith(origin + '/') ? route.continue() : route.abort());
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', (error) => errors.push(error.message));
      const response = await page.goto(origin + '/index.html#dashboard', { waitUntil: 'load' });
      assert.equal(response?.status(), 200);
      await page.locator('#overview-noa[data-noa="ready"]').waitFor();
      assert.equal(await page.getByRole('group', { name: 'Công cụ nhanh' }).count(), 1);
      assert.equal(await page.getByRole('group', { name: 'Tổng quan bản thảo cục bộ' }).count(), 1);
      const result = await page.evaluate(async () => {
        await document.fonts.ready;
        const rect = (selector) => document.querySelector(selector).getBoundingClientRect();
        const art = rect('.overview-illustration'), actions = rect('.hero-actions'), card = rect('.welcome-card');
        const overlap = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1
          && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
        return {
          collisions: ['.welcome-card h3', '.welcome-card p', '.hero-actions'].filter((selector) => overlap(art, rect(selector))),
          artWithinCard: art.width > 0 && art.height > 0 && art.left >= card.left && art.right <= card.right
            && art.top >= card.top && art.bottom <= card.bottom,
          actionsWithinCard: actions.left >= card.left && actions.right <= card.right && actions.bottom <= card.bottom,
          heroHeight: card.height, calendarHeight: rect('.today-card').height,
          actionsReachable: ['#dashboard-write', '#dashboard-explore'].every((s) => { const r = rect(s); return r.width >= 44 && r.height >= 44; }),
        };
      });
      assert.deepEqual(result.collisions, [], `${width}×${height}: Noa must not overlap copy or actions`);
      assert.ok(result.artWithinCard && result.actionsWithinCard && result.actionsReachable, `${width}×${height}: hero geometry`);
      if (width <= 800) assert.ok(result.heroHeight <= 240 && result.calendarHeight > 0, `${width}×${height}: compact hero/calendar rhythm (${result.heroHeight}px)`);
      assert.deepEqual(errors, []);
      if (process.env.OFFICE_DASHBOARD_CAPTURE && [320, 390, 801].includes(width)) {
        await page.screenshot({ path: `${process.env.OFFICE_DASHBOARD_CAPTURE}/overview-${width}.png`, animations: 'disabled' });
      }
      if (width === 390) {
        let blockedPortrait = 0;
        await page.route('**/noa-point-data.mjs', (route) => {
          blockedPortrait++;
          return route.abort();
        });
        await page.goto(origin + '/index.html?entry=start#dashboard', { waitUntil: 'domcontentloaded' });
        await page.waitForFunction(() => {
          return Boolean(document.querySelector('#dashboard-date')?.textContent.trim()
            && typeof document.querySelector('#dashboard-write')?.onclick === 'function'
            && typeof document.querySelector('#new-project')?.onclick === 'function');
        });
        await page.locator('#start-handoff').waitFor({ state: 'hidden', timeout: 6000 });
        assert.ok(blockedPortrait > 0, 'only the decorative portrait data is blocked');
        assert.equal(await page.locator('#office-panel').evaluate((el) => el.inert), false);
        assert.equal(await page.locator('#office-panel #overview-noa').count(), 1);
        assert.deepEqual(errors, []);
        if (process.env.OFFICE_DASHBOARD_CAPTURE) {
          await page.screenshot({ path: `${process.env.OFFICE_DASHBOARD_CAPTURE}/handoff-without-portrait.png` });
        }
      }
    } finally { await context.close(); }
  }
  for (const [width,height] of [[390,844],[1366,768]]) {
    const context = await browser.newContext({ viewport:{width,height}, reducedMotion:'no-preference',serviceWorkers:'block' });
    try {
      await context.route('**/*',(route)=>route.request().url().startsWith(origin+'/')?route.continue():route.abort());
      const page=await context.newPage();
      await page.addInitScript(()=>{
        const observer=new MutationObserver(()=>{
          const overlay=document.querySelector('#start-handoff[data-state=ready]');
          if(!overlay||overlay.hidden)return;
          const button=document.querySelector('#dashboard-write'),r=button.getBoundingClientRect();
          const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
          window.__officeFadeInput={inert:button.closest('main').inert,overlayHit:overlay.contains(hit),registeredDisabled:button.disabled};
          observer.disconnect();
        });
        observer.observe(document,{childList:true,subtree:true,attributes:true,attributeFilter:['data-state']});
      });
      await page.goto(origin+'/index.html?entry=start#dashboard',{waitUntil:'domcontentloaded'});
      await page.locator('#start-handoff').waitFor({state:'hidden',timeout:6000});
      assert.deepEqual(await page.evaluate(()=>window.__officeFadeInput),{inert:true,overlayHit:true,registeredDisabled:true},
        'the handoff must capture pointers and expose the CTA as disabled until Dashboard unlocks');
      assert.equal(await page.locator('#dashboard-write').isEnabled(),true);
      await page.locator('#dashboard-write').click();
      await page.locator('#writing-panel').waitFor();
      console.log('HANDOFF_POINTER PASS '+JSON.stringify({width,height}));
    } finally { await context.close(); }
  }
  console.log(`Dashboard hero: Chromium ${browser.version()} ${sizes.length}/${sizes.length} viewports`);
} finally {
  await browser?.close();
  await new Promise((done) => server.close(done));
}

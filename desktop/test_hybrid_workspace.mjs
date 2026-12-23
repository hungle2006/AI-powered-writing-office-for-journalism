import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, webkit, devices } from 'playwright-core';

const root = fileURLToPath(new URL('../web/vercel-office/public', import.meta.url));
const mime = { '.html': 'text/html', '.mjs': 'text/javascript', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2' };
const server = createServer(async (req, res) => {
  try {
    const path = new URL(req.url, 'http://localhost').pathname;
    const file = resolve(root, '.' + path);
    assert.ok(file.startsWith(root + sep));
    const data = await readFile(file);
    res.writeHead(200, { 'Content-Type': mime[extname(file)] || 'application/octet-stream' });
    res.end(data);
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = 'http://127.0.0.1:' + server.address().port;
const { defaultBrowserType, ...phone } = devices['iPhone 13'];
const viewports = [[320,568], [390,844], [844,390], [1024,600], [1440,900]];
const upload = (name, text) => ({ name, mimeType: 'text/plain', buffer: Buffer.from(text) });
let browser;
try {
  browser = process.env.OFFICE_CHROMIUM_PATH
    ? await chromium.launch({ headless: true, executablePath: process.env.OFFICE_CHROMIUM_PATH, args: ['--no-sandbox'] })
    : await webkit.launch();
  for (const [width, height] of viewports) {
    const compact = width < 1024;
    const viewport = { width, height };
    const context = await browser.newContext({ ...(width < 900 ? phone : {}), viewport, screen: viewport });
    try {
      const page = await context.newPage();
      const errors = [], unexpected = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('request', request => {
        const url = new URL(request.url());
        if (url.origin !== origin || url.pathname.startsWith('/api/')) unexpected.push(url.pathname);
      });
      await page.addInitScript(() => {
        Object.defineProperty(navigator, 'clipboard', { value: { writeText: async () => { throw Error('Denied'); } } });
      });
      await page.goto(origin + '/hybrid.html');
      await page.locator('body[data-desk-ready]').waitFor();
      const el = selector => page.locator(selector);
      const fit = () => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
      assert.equal(await fit(), true);
      assert.equal(await el('#clear').isDisabled(), true);
      assert.equal(await el('#export').isDisabled(), true);
      // The select must retain its readable chevron despite the dense desk shorthand.
      const typeStyle=await el('#type').evaluate(e=>{const s=getComputedStyle(e);return {appearance:s.appearance,arrow:s.backgroundImage,paddingRight:parseFloat(s.paddingRight)};});
      assert.equal(typeStyle.appearance,'none');assert.match(typeStyle.arrow,/data:image\/svg\+xml/);assert.ok(typeStyle.paddingRight>=36);
      for(const id of ['clear','analyze','export','copy']){
        const control=await el('#'+id).evaluate(e=>({disabled:e.disabled,opacity:getComputedStyle(e).opacity}));
        assert.equal(control.disabled,true);assert.equal(control.opacity,'1');
      }
      assert.equal(await el('.desk-tabs').isVisible(), compact);
      assert.equal(await el('#desk-results').isVisible(), !compact);
      await el('.privacy-info summary').click();
      assert.equal(await el('.privacy-info').getAttribute('open'), '');
      await el('.privacy-info summary').click();
      if (compact) {
        await el('#desk-tab-files').focus();
        await page.keyboard.press('End');
        assert.equal(await el('#desk-tab-results').getAttribute('aria-selected'), 'true');
        await page.keyboard.press('Home');
        assert.equal(await el('#desk-tab-files').getAttribute('aria-selected'), 'true');
      }
      await el('#files').setInputFiles([
        upload('Đề cương — ' + 'tên-tệp-rất-dài-'.repeat(10) + '.txt', 'Dữ liệu mẫu, không phải tài liệu thật.'),
        upload('thongke.csv', 'Mẫu,Số ca\nA,10\nB,14\n'),
        upload('loi.json', 'DO_NOT_LEAK_JSON_INPUT'),
        upload('tailieu.pdf', 'metadata'),
        upload('.env', 'excluded'),
      ]);
      assert.equal(await el('#total').textContent(), '5');
      assert.equal(await el('#selected-count').textContent(), '3');
      assert.equal(await el('.file').nth(3).locator('input').isDisabled(), true);
      assert.equal(await el('.file').nth(4).locator('input').isDisabled(), true);
      await el('#filter').fill('de cuong');
      assert.equal(await el('.file').count(), 1);
      assert.match(await el('#file-count').textContent(), /^1 tệp/);
      await el('#filter').fill('không khớp');
      assert.match(await el('#fileList').innerText(), /Không tìm thấy/);
      await el('#filter').fill('');
      assert.equal(await fit(), true);
      if (compact) {
        await el('#desk-next').click();
        assert.equal(await el('#desk-tab-task').getAttribute('aria-selected'), 'true');
        assert.equal(await page.evaluate(() => document.activeElement.id), 'desk-tab-task');
      }
      await el('#task').fill('Nhiệm vụ mẫu tại máy');
      await el('#analyze').click();
      await el('#processed-badge').waitFor({ state: 'visible' });
      if (compact) assert.equal(await el('#desk-tab-results').getAttribute('aria-selected'), 'true');
      assert.equal(await el('#processed').textContent(), '2');
      assert.equal(await el('#output article[data-tone=warning]').count(), 1);
      assert.equal(await el('#output pre').count(), 0);
      assert.equal(await el('#output table thead th').count(), 6);
      assert.equal(await fit(), true);
      await el('#copy').click();
      assert.match(await el('#export-status').innerText(), /có thể xuất tệp JSON/);
      const downloadEvent = page.waitForEvent('download');
      await el('#export').click();
      const download = await downloadEvent;
      const pack = JSON.parse(await readFile(await download.path(), 'utf8'));
      assert.equal(download.suggestedFilename(), 'ai-office-evidence.json');
      assert.equal(pack.schema, 'awo-evidence-v1');
      assert.equal(pack.containsExcerpts, false);
      assert.equal(pack.files.length, 3);
      assert.match(pack.files.find(file => file.path === 'loi.json').error, /JSON không hợp lệ/);
      assert.ok(!JSON.stringify(pack).includes('DO_NOT_LEAK_JSON_INPUT'));
      assert.ok(!(await el('#output').innerText()).includes('DO_NOT_LEAK_JSON_INPUT'));
      if (compact) await el('#desk-tab-task').click();
      await el('#excerpt').check();
      assert.equal(await el('#export').isDisabled(), true);
      await el('#analyze').click();
      await el('#output pre').waitFor({ state: 'visible' });
      assert.match(await el('#export-status').innerText(), /Gói xuất có trích đoạn/);
      if (compact) await el('#desk-tab-files').click();
      await el('#filter').fill('loi');
      await el('#clear').click();
      assert.equal(await el('#filter').inputValue(), '');
      assert.equal(await el('#analyze').isDisabled(), true);
      assert.equal(await el('#export').isDisabled(), true);
      await el('#files').setInputFiles(upload('hong.json', '{ broken'));
      if (compact) await el('#desk-next').click();
      await el('#analyze').click();
      await el('#output article[data-tone=warning]').waitFor();
      assert.equal(await el('#processed').textContent(), '0');
      assert.equal(await el('#export').isDisabled(), true);
      assert.deepEqual(errors, []);
      assert.deepEqual(unexpected, []);
      console.log('HYBRID_DESK PASS ' + JSON.stringify({ width, height, compact, externalRequests: 0 }));
    } finally {
      await context.close();
    }
  }
} finally {
  await browser?.close();
  await new Promise(resolve => server.close(resolve));
}

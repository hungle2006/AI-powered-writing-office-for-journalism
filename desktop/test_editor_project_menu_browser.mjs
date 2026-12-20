/** Local editor menu geometry and focus around the native delete confirmation. */
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
const engines = await import(process.env.OFFICE_PLAYWRIGHT_MODULE || 'playwright-core');
const engine = process.argv[2] ?? 'chromium';
assert.ok(['chromium', 'firefox', 'webkit'].includes(engine));
const publicRoot = process.env.OFFICE_PUBLIC_ROOT || fileURLToPath(new URL('../web/vercel-office/public', import.meta.url));
const mime = { '.html': 'text/html; charset=utf-8', '.mjs': 'text/javascript', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.woff2': 'font/woff2', '.webp': 'image/webp' };
const server = createServer(async (request, response) => {
  const path = new URL(request.url, 'http://127.0.0.1').pathname;
  if (path.startsWith('/api/')) return response.writeHead(401, { 'Content-Type': 'application/json' }).end('{}');
  const file = resolve(publicRoot, '.' + path);
  if (request.method !== 'GET' || !file.startsWith(publicRoot + sep)) return response.writeHead(404).end();
  try {
    const content = await readFile(file);
    return response.writeHead(200, { 'Content-Type': mime[extname(file)] ?? 'application/octet-stream' }).end(content);
  } catch { response.writeHead(404).end(); }
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const origin = 'http://127.0.0.1:' + server.address().port;
const sizes = [[320, 568], [390, 844], [844, 390], [1050, 700], [1051, 700], [1366, 768]];
let browser;
try {
  browser = await engines[engine].launch({ headless: true });
  for (const [width, height] of sizes) {
    const context = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce', serviceWorkers: 'block' });
    try {
      await context.route('**/*', (route) => route.request().url().startsWith(origin + '/') ? route.continue() : route.abort());
      await context.addInitScript(() => {
        const project = (id, topic, draft) => ({
          id, topic, draft, kind: 'academic', sources: [{ title: 'Mẫu', url: '', text: 'Nguồn thử' }], notes: [], checks: [], status: 'draft', updated: 1,
        });
        localStorage.setItem('ai-office-projects-v018', JSON.stringify([
          project('fixture-a', 'Dự án kiểm thử', '# Bản thảo\n\n' + 'Dữ liệu giả lập dài '.repeat(650)),
          project('fixture-b', 'Bản dự phòng', 'Nội dung mẫu'),
        ]));
      });
      const page = await context.newPage(), errors = [];
      page.on('pageerror', (error) => errors.push(error.message));
      await page.goto(origin + '/index.html#writing', { waitUntil: 'load' });
      await page.locator('#writing-panel').waitFor();
      await page.evaluate(() => document.fonts.ready);
      if (width <= 1050) await page.locator('.compact-editor-nav [data-pane=draft]').click();
      const menu = page.locator('.draft-menu'), summary = menu.locator('summary'), remove = menu.locator('#delete-project');
      const active = (element) => element.evaluate((node) => document.activeElement === node);
      const ids = () => page.evaluate(() => JSON.parse(localStorage.getItem('ai-office-projects-v018') || '[]').map((p) => p.id));
      const label = `${engine} ${width}×${height}`;
      const open = async () => {
        await summary.focus();
        await page.keyboard.press('Enter');
        assert.equal(await menu.evaluate((el) => el.open), true, label + ' opened');
        await page.keyboard.press('Tab');
        assert.ok(await active(remove), label + ' first action gets keyboard focus');
        assert.ok(await remove.evaluate((node) => {
          const r = node.getBoundingClientRect();
          return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight + 1
            && node.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2));
        }), label + ' delete action fully visible and hit-testable');
      };
      const closed = async (action) => {
        assert.equal(await menu.evaluate((el) => el.open), false, label + ' closes after ' + action);
        assert.ok(await active(summary), label + ' returns focus after ' + action);
      };
      await open();
      await page.keyboard.press('Escape');
      await closed('Escape');
      if (width === 1051) {
        await open();
        await page.setViewportSize({ width: 844, height: 390 });
        await page.waitForFunction(() =>
          document.querySelector('.draft-menu').open && document.querySelector('.draft-menu').getClientRects().length
            && document.querySelector('.draft-menu').contains(document.activeElement)
        , {}, { timeout: 2500 });
        assert.equal(await page.locator('.editor-shell').getAttribute('data-compact-pane'), 'draft', label + ' resize keeps the active Draft visible');
        await page.setViewportSize({ width, height });
        assert.ok(await menu.evaluate((el) => el.open && el.contains(document.activeElement)), label + ' menu and focus survive returning to desktop');
        await page.keyboard.press('Escape');
        await closed('Escape after resize');
      }

      for (const [action, expected] of [['dismiss', ['fixture-a', 'fixture-b']], ['accept', ['fixture-b']]]) {
        await open();
        const handled = page.waitForEvent('dialog', { predicate: (dialog) => dialog.type() === 'confirm' }).then((dialog) => dialog[action]());
        await Promise.all([handled, page.keyboard.press('Enter')]);
        await page.waitForFunction(() => !document.querySelector('.draft-menu').open);
        await closed(action);
        assert.deepEqual(await ids(), expected, label + ' confirmed local storage behavior');
        assert.equal(await page.locator('#editor-title').textContent(), action === 'dismiss' ? 'Dự án kiểm thử' : 'Bản dự phòng');
      }
      await open();
      const lastConfirmation = page.waitForEvent('dialog', { predicate: (dialog) => dialog.type() === 'confirm' }).then((dialog) => dialog.accept());
      await Promise.all([lastConfirmation, page.keyboard.press('Enter')]);
      await page.waitForFunction(() => !document.querySelector('.draft-menu').open);
      await closed('deleting the last project');
      const remaining = await ids();
      assert.equal(remaining.length, 1, label + ' one new blank project');
      assert.ok(!remaining[0].startsWith('fixture-'));
      assert.equal(await page.locator('#editor-title').textContent(), 'Bản thảo mới');
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  }
  console.log(`Editor project menu: ${engine} ${browser.version()} ${sizes.length}/${sizes.length} viewports`);
} finally {
  await browser?.close();
  await new Promise((done) => server.close(done));
}

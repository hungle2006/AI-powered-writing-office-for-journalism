import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, firefox, webkit } from 'playwright-core';

const engines = new Map(Object.entries({ chromium, firefox, webkit }));
const engine = process.argv[2];
assert.ok(engines.has(engine), 'Specify chromium, firefox, or webkit');
const root = fileURLToPath(new URL('../web/vercel-office/public', import.meta.url));
const pages = [
  'start', 'index', 'agent', 'ai-settings', 'cloud', 'devices', 'downloads',
  'evidence-review', 'graphify', 'harness', 'hybrid', 'intelligence',
];
const sizes = [[320, 568], [390, 844], [768, 1024], [844, 390],
  [1024, 768], [1440, 900], [1920, 1080]];
const mime = new Map(Object.entries({
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.mjs': 'text/javascript',
  '.js': 'text/javascript', '.woff2': 'font/woff2', '.svg': 'image/svg+xml',
  '.webp': 'image/webp', '.png': 'image/png', '.json': 'application/json',
}));

// Only checked-in public assets are served; account and provider requests cannot escape.
const server = createServer(async (request, response) => {
  const path = new URL(request.url, 'http://127.0.0.1').pathname;
  if (path.startsWith('/api/')) {
    response.writeHead(401, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
    response.end('{"error":"sign-in required (test fixture)"}');
    return;
  }
  const file = resolve(root, '.' + path);
  if (request.method !== 'GET' || !file.startsWith(root + sep)) {
    response.writeHead(404).end();
    return;
  }
  try {
    const content = await readFile(file);
    response.writeHead(200, { 'Content-Type': mime.get(extname(file)) ?? 'application/octet-stream' });
    response.end(content);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const origin = 'http://127.0.0.1:' + server.address().port;
let browser;
try {
  const localChromiumPath = engine === 'chromium' ? process.env.OFFICE_CHROMIUM_PATH : undefined;
  browser = await engines.get(engine).launch({ headless: true, executablePath: localChromiumPath });
  let passed = 0;
  for (const [width, height] of sizes) {
    const viewport = { width, height };
    const context = await browser.newContext({
      viewport, screen: viewport, reducedMotion: 'reduce', serviceWorkers: 'block',
    });
    try {
      await context.route('**/*', (route) => route.request().url().startsWith(origin + '/')
        ? route.continue() : route.abort());
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', (error) => errors.push(error.message));
      for (const name of pages) {
        errors.length = 0;
        const label = `${engine} ${name} ${width}×${height}`;
        const response = await page.goto(`${origin}/${name}.html`, { waitUntil: 'load', timeout: 20_000 });
        assert.equal(response?.status(), 200, label);
        const layout = await page.evaluate(async () => {
          await Promise.race([document.fonts.ready, new Promise((done) => setTimeout(done, 500))]);
          return {
            title: document.title,
            height: document.body.getBoundingClientRect().height,
            scrollWidth: document.documentElement.scrollWidth,
          };
        });
        assert.ok(layout.title && layout.height > 0, `${label}: visible document`);
        assert.ok(layout.scrollWidth <= width + 2, `${label}: overflow (${layout.scrollWidth}px)`);
        assert.deepEqual(errors, [], `${label}: uncaught page errors`);
        passed++;
      }
    } finally {
      await context.close();
    }
  }
  console.log(`Public signed-out layout: ${engine} ${browser.version()} ${passed}/${pages.length * sizes.length}`);
} finally {
  await browser?.close();
  await new Promise((done) => server.close(done));
}

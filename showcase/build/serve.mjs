// The viewer in a headless browser, for the scripts here. `local`: a folder holding three@0.170.0, for when there is no network.
import { createRequire } from 'module'; import fs from 'fs'; import http from 'http'; import path from 'path'; import { fileURLToPath } from 'url';
const { chromium } = createRequire('/opt/node22/lib/node_modules/')('playwright');
export const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../site');
const TYPE = { '.js': 'text/javascript', '.html': 'text/html', '.webp': 'image/webp', '.glb': 'model/gltf-binary' };
export async function open(size, query = '?still', local = process.argv[2], onError = (m) => console.log(m)) {
  const server = http.createServer((q, r) => { const f = path.join(SITE, path.normalize('/' + q.url.split('?')[0]).replace(/\/$/, '/index.html')); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': TYPE[path.extname(f)] ?? 'text/plain' }); fs.createReadStream(f).pipe(r); }).listen(0);
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] }), page = await browser.newPage({ viewport: size, deviceScaleFactor: 1 });
  page.on('pageerror', (e) => onError('page error: ' + e.message)); page.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|GL Driver|fonts\.g|ERR_/.test(m.text())) onError(m.type() + ': ' + m.text().slice(0, 400)); });
  if (local) await page.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', (r) => r.fulfill({ body: fs.readFileSync(path.join(local, r.request().url().split('three@0.170.0/')[1])), contentType: 'text/javascript', headers: { 'access-control-allow-origin': '*' } }));
  await page.goto(`http://localhost:${server.address().port}/${query}`); await page.waitForFunction('window.cass?.ready', null, { timeout: 60000 });
  return { page, close: async () => { await browser.close(); server.close(); } };
}

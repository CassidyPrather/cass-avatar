// Photographs every expression for the viewer's buttons.
//   node build/thumbs.mjs [folder that holds three@0.170.0, when there is no network]
import { createRequire } from 'module'; import fs from 'fs'; import http from 'http'; import path from 'path'; import { fileURLToPath } from 'url';
const require = createRequire('/opt/node22/lib/node_modules/'), { chromium } = require('playwright');
const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../site'), local = process.argv[2], CELL = 152, COLS = 6;
const TYPE = { '.js': 'text/javascript', '.html': 'text/html', '.webp': 'image/webp', '.glb': 'model/gltf-binary' };
const server = http.createServer((q, r) => { const f = path.join(SITE, path.normalize('/' + q.url.split('?')[0]).replace(/\/$/, '/index.html')); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': TYPE[path.extname(f)] ?? 'text/plain' }); fs.createReadStream(f).pipe(r); }).listen(0);
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: CELL * 2, height: CELL * 2 }, deviceScaleFactor: 1 });
if (local) await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', (r) => r.fulfill({ body: fs.readFileSync(path.join(local, r.request().url().split('three@0.170.0/')[1])), contentType: 'text/javascript', headers: { 'access-control-allow-origin': '*' } }));
await p.goto(`http://localhost:${server.address().port}/?still`); await p.waitForFunction('window.cass?.ready');
const url = await p.evaluate(async ([CELL, COLS]) => {
  const { cass } = window, n = cass.EXPRESSIONS.length, c = document.createElement('canvas'); c.width = CELL * COLS; c.height = CELL * Math.ceil(n / COLS); const g = c.getContext('2d');
  cass.stage.group.visible = false; cass.renderer.setClearColor(0xffd2b0); cass.view(.06, 1.60, .90, 0, 1.605, 0); cass.life.rig.snap('stand');
  for (let i = 0; i < n; i++) { cass.face(cass.EXPRESSIONS[i].id); g.drawImage(cass.renderer.domElement, (i % COLS) * CELL, Math.floor(i / COLS) * CELL, CELL, CELL); }
  return c.toDataURL('image/webp', .86);
}, [CELL, COLS]);
fs.writeFileSync(path.join(SITE, 'faces.webp'), Buffer.from(url.split(',')[1], 'base64')); await b.close(); server.close();

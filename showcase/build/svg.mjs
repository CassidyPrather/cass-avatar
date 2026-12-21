// Draws an SVG to PNG or WebP with Chromium: node svg.mjs in.svg out.webp [quality]
import { createRequire } from 'module'; import fs from 'fs';
const require = createRequire('/opt/node22/lib/node_modules/'); const { chromium } = require('playwright');
const [, , src, out, q = '0.92'] = process.argv; const svg = fs.readFileSync(src, 'utf8');
const [, w, h] = svg.match(/width="(\d+)" height="(\d+)"/).map(Number);
const b = await chromium.launch(); const p = await b.newPage();
const url = await p.evaluate(async ([svg, w, h, type, q]) => { const i = new Image(); i.src = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' })); await i.decode();
  const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').drawImage(i, 0, 0, w, h); return c.toDataURL(type, q); }, [svg, w, h, out.endsWith('webp') ? 'image/webp' : 'image/png', +q]);
fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64')); await b.close();

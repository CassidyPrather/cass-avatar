// Photographs every expression for the viewer's buttons.
//   node build/thumbs.mjs [folder that holds three@0.170.0, when there is no network]
import fs from 'fs'; import path from 'path'; import { open, SITE } from './serve.mjs';
const CELL = 152, COLS = 6, { page: p, close } = await open({ width: CELL * 2, height: CELL * 2 });
const url = await p.evaluate(async ([CELL, COLS]) => {
  const { cass } = window, n = cass.EXPRESSIONS.length, c = document.createElement('canvas'); c.width = CELL * COLS; c.height = CELL * Math.ceil(n / COLS); const g = c.getContext('2d');
  cass.stage.group.visible = false; cass.renderer.setClearColor(0xffd2b0); cass.view(.06, 1.60, .90, 0, 1.605, 0); cass.life.rig.snap('stand');
  for (let i = 0; i < n; i++) { cass.face(cass.EXPRESSIONS[i].id); g.drawImage(cass.renderer.domElement, (i % COLS) * CELL, Math.floor(i / COLS) * CELL, CELL, CELL); }
  return c.toDataURL('image/webp', .86);
}, [CELL, COLS]);
fs.writeFileSync(path.join(SITE, 'faces.webp'), Buffer.from(url.split(',')[1], 'base64')); await close();

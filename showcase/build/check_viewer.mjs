// Runs the viewer hard and fails on anything that goes wrong: node build/check_viewer.mjs [folder that holds three@0.170.0]
import { open } from './serve.mjs';
const bad = [], { page, close } = await open({ width: 200, height: 360 }, '?still', process.argv[2], (m) => bad.push(m));
const r = await page.evaluate(() => {
  const { cass } = window, { life, avatar, EXPRESSIONS } = cass, said = [], out = { problems: [] }; cass.renderer.render = () => {};
  let ms = 1000; const run = (s) => { for (let i = 0; i < s * 60; i++) cass.tick(ms += 1000 / 60); };
  const sane = (what) => {
    for (const [n, b] of Object.entries(avatar.bones)) if (!b.matrixWorld.elements.every(Number.isFinite)) { out.problems.push(`${what}: ${n} is nowhere`); break; }
    for (const m of Object.values(avatar.meshes)) for (const [n, i] of Object.entries(m.morphTargetDictionary ?? {})) { const v = m.morphTargetInfluences[i]; if (!(v >= -.02 && v < 1.9)) { out.problems.push(`${what}: ${n} = ${v}`); break; } }
    // no skirt bone inside a leg
    for (const l of life.springs.links) if (l.group === 'hem') for (const c of life.springs.body.slice(0, 2)) { const f = c.q.clone().sub(c.p), t = Math.min(1, Math.max(0, l.now.clone().sub(c.p).dot(f) / f.lengthSq())), d = l.now.distanceTo(c.p.clone().addScaledVector(f, t)); if (d < c.r0 * .55 && t > .15 && t < .95) out.problems.push(`${what}: ${l.bone.name} is in a leg by ${(c.r0 - d).toFixed(3)}`); }
  };
  // every expression while talking, every pose with every move
  for (const e of EXPRESSIONS) { life.face(e.id); life.say('Well, who took my big fancy hat?'); run(1.4); sane(e.id); }
  for (const p of ['stand', 'hips', 'howdy', 'wave', 'peace', 'curtsy', 'present', 'bunny']) { life.pose(p); run(1.2); sane(p); life.twirl(); run(.9); sane(p + ' in a twirl'); life.hop(); run(1.1); sane(p + ' after a hop'); }
  const t0 = life.t; let i = -1; cass.play(); for (let n = 0; n < 60 * 150 && cass.playing(); n++) { cass.tick(ms += 1000 / 60); const p = cass.playing(); if (p && p.i !== i) { i = p.i; said.push(life.id); } }
  if (cass.playing()) out.problems.push('the show does not end'); out.show = +(life.t - t0).toFixed(1); out.steps = said.length; return out;
});
bad.push(...r.problems); await close();
console.log(`The show takes ${r.show} s in ${r.steps} steps. ${bad.length ? bad.length + ' problems:' : 'Nothing went wrong.'}`); for (const b of bad.slice(0, 20)) console.log('  ' + b); process.exit(bad.length ? 1 : 0);

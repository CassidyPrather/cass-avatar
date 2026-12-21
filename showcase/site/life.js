// What keeps her alive: expressions easing in, blinking, looking at you, ears with opinions, and talking over all of it.
import * as THREE from 'three';
import { EXPRESSIONS, byId, VISEMES } from './expressions.js';
import { read, Voice } from './speech.js';
import { Rig, Springs } from './motion.js';

const { sin, cos, min, max, exp } = Math, clamp = THREE.MathUtils.clamp;
const LIDS = ['happy', 'half', 'squint', 'wide', 'angry', 'sad', 'smug'];
const DRAWN = ['heart', 'star', 'swirl', 'cross', 'dot', 'ex'];
// While she speaks, a mouth that is already wide open gives way a little, so that both can be read.
const YIELD = { mouth_laugh: .55, mouth_happy: .5, mouth_shout: .5, mouth_gasp: .45, mouth_grin: .6, mouth_grit: .5, mouth_wavy: .55, mouth_cat: .6, mouth_flat: .5, mouth_pout: .6, mouth_tongue: 0 };
const WIDE = { mouth_laugh: 1, mouth_shout: .9, mouth_gasp: .7, mouth_happy: .6, mouth_grin: .4 };
// Ears: turns for the root, middle and tip of her left ear; the right one mirrors it unless given.
const EARS = {
  rest: { L: [[0, 0, -4], [0, 0, 0], [0, 0, 0]] },
  up: { L: [[7, 0, 3], [2, 0, 0], [2, 0, 0]] },
  back: { L: [[-46, 0, -16], [-14, 0, -4], [-8, 0, 0]] },
  tilt: { L: [[4, 0, 0], [0, 0, 0], [0, 0, 0]], R: [[8, 0, -14], [36, 0, -10], [40, 0, 0]] },
  droop: { L: [[-10, 0, -46], [6, 0, -38], [8, 0, -26]] },
};
// How she sounds in each mood
const MOOD = { deadpan: [255, .25], sad: [285, .6], sleepy: [262, .4], evil: [270, 1.2], smug: [300, 1.1], smirk: [290, 1], angry: [300, 1.5], gasp: [390, 1.6], happy: [360, 1.4], laugh: [370, 1.6], starry: [380, 1.6], love: [370, 1.3], blank: [320, .15], shy: [350, .8], cry: [360, 1.7], squeeze: [400, 1.8], ko: [280, .7] };

export class Life {
  constructor(avatar, marks, calm) {
    this.a = avatar; this.marks = marks; this.calm = calm; this.rig = new Rig(avatar); this.springs = new Springs(avatar); this.voice = new Voice();
    this.names = Object.keys(avatar.shapes); this.cur = Object.fromEntries(this.names.map((n) => [n, 0])); this.vis = Object.fromEntries(VISEMES.map((v) => [v, 0]));
    this.look = { yaw: 0, pitch: 0, x: 0, y: 0 }; this.ear = { L: [[0, 0, 0], [0, 0, 0], [0, 0, 0]], R: [[0, 0, 0], [0, 0, 0], [0, 0, 0]] };
    this.t = 0; this.blinkAt = 2; this.dart = { x: 0, y: 0, at: 0 }; this.talk = 0; this.speech = null; this.spin = null; this.jump = null; this.bounce = 0;
    this.head = new THREE.Vector3(); this.was = null; this.push = new THREE.Vector3(); this.face('rest');
    for (const id of EXPRESSIONS) for (const s of Object.keys(id.shapes)) if (!(s in this.cur)) console.warn('no such shape', s);
  }

  face(id) { this.id = id; this.mood = byId[id]; this.marks.show(this.mood.marks ?? [], this.t); }
  pose(name, s) { this.rig.go(name, s ?? (this.calm ? .35 : .75)); }

  say(text, { sound = false } = {}) {
    const [pitch, lift] = MOOD[this.id] ?? [330, 1], line = read(text, this.id === 'sleepy' || this.id === 'sad' ? .78 : this.id === 'shy' ? .9 : 1);
    this.speech = { line, text, at: this.t + .04, i: 0 }; if (sound) this.voice.say(line, { pitch, lift, ask: /\?\s*$/.test(text) }); return line.length;
  }
  quiet() { this.speech = null; this.voice.hush(); }

  twirl() { if (!this.spin) this.spin = { t: 0, span: 1.5 }; }
  hop() { if (!this.jump) this.jump = { t: 0, span: .62 }; }

  shapes(dt) {
    const { mood, cur, t } = this, target = mood.shapes, ease = (r) => 1 - exp(-dt * r);
    // the line she is saying
    let on = null; const sp = this.speech;
    if (sp) { const at = t - sp.at; if (at > sp.line.length + .12) this.speech = null; else on = sp.line.beats.find((b) => at >= b.from && at < b.to) ?? null; this.said = on?.char ?? this.said; if (on?.vowel && sp.last !== on) { sp.last = on; this.bounce = 1; } }
    this.talk += ((this.speech ? 1 : 0) - this.talk) * ease(this.speech ? 16 : 7);
    for (const v of VISEMES) this.vis[v] += ((on?.shape === v ? on.size : 0) - this.vis[v]) * ease(on?.shape === v ? 30 : 20);
    let open = 0; for (const n in WIDE) open += (cur[n] ?? 0) * WIDE[n];
    const loud = 1 - .5 * min(1, open);
    for (const n of this.names) if (!n.startsWith('vrc.')) cur[n] += ((target[n] ?? 0) - cur[n]) * ease(n.startsWith('eye_') ? 16 : n.startsWith('mark_') ? 6 : 12);
    // blinking, for an eye that is open to begin with
    if (t > this.blinkAt) { this.blinkAt = t + (Math.random() < .16 ? .24 : 1.8 + Math.random() * 3.6); this.blinkFrom = t; }
    const b = (t - (this.blinkFrom ?? -9)) / .17, blink = b >= 0 && b < 1 ? sin(b * Math.PI) ** .7 : 0, out = {};
    for (const n of this.names) out[n] = n.startsWith('vrc.v_') ? this.vis[n.slice(6)] * loud : cur[n] * (n in YIELD ? 1 - (1 - YIELD[n]) * this.talk : 1);
    for (const s of ['L', 'R']) {
      const shut = max(cur['eye_happy_' + s], cur['eye_blink_' + s], ...DRAWN.map((d) => cur[`eye_${d}_${s}`])), k = blink * (1 - min(1, shut * 1.6));
      for (const l of LIDS) out[`eye_${l}_${s}`] *= 1 - k; out['eye_blink_' + s] = max(out['eye_blink_' + s], k);
      if (this.speech) out['brow_up_' + s] += .22 * this.bounce;
    }
    const { x, y } = this.look; out.look_L += max(0, x); out.look_R += max(0, -x); out.look_U += max(0, y); out.look_D += max(0, -y);
    if (mood.wobble && !this.calm) { out.mouth_wavy *= 1 + .25 * sin(t * 13); out.mark_well *= 1 + .12 * sin(t * 3); }
    for (const n of this.names) this.a.shape(n, out[n]);
  }

  body(dt, eye) {
    const { rig, t, mood } = this, ease = (r) => 1 - exp(-dt * r), q = this.calm ? .25 : 1; rig.step(dt);
    const now = rig.now, w = now.sway * q, br = sin(t * 1.55);
    rig.add('Hips', .3 * br * q, 1.0 * sin(t * .52) * w, .7 * sin(t * .41) * w); rig.add('Spine', .5 * br * q, 0, -.5 * sin(t * .41 - .3) * w); rig.add('Chest', -1.1 * br * q, .6 * sin(t * .47) * w, -.3 * sin(t * .41 - .6) * w);
    for (const [s, m] of [['L', 1], ['R', -1]]) { rig.add('Shoulder.' + s, 0, 0, (.8 + .8 * br) * m * q); rig.add('UpperArm.' + s, 0, 0, (.7 * sin(t * .8 + m)) * w); rig.add('LowerArm.' + s, 0, .8 * sin(t * .67 + m) * w, 0); }
    if (rig.to.swing && rig.t > .5) { const s = rig.to.swing, k = sin(t * 9) * min(1, (rig.t - .5) * 2) * (sin(t * .9) > -.55 ? 1 : 0); this.wag = (this.wag ?? 0) + (k - (this.wag ?? 0)) * ease(14); rig.add('LowerArm.' + s, 0, 0, 13 * this.wag * (s === 'L' ? 1 : -1)); rig.add('Hand.' + s, 0, 0, 9 * this.wag * (s === 'L' ? 1 : -1)); }
    // turn to whoever is looking
    const root = this.a.root; this.a.bones.Head.getWorldPosition(this.head); this.head.y += .05;
    const v = this.v ??= new THREE.Vector3(); v.copy(eye).sub(this.head).applyAxisAngle(THREE.Object3D.DEFAULT_UP, -root.rotation.y);
    let yaw = Math.atan2(v.x, v.z), pitch = Math.atan2(v.y, Math.hypot(v.x, v.z)); if (Math.abs(yaw) > 1.9) yaw = pitch = 0; yaw = clamp(yaw, -1.1, 1.1); pitch = clamp(pitch, -.6, .6);
    const away = (mood.shapes.look_L ?? 0) + (mood.shapes.look_R ?? 0) + (mood.shapes.look_D ?? 0) > 0 || mood.nod || mood.spin, L = this.look, turn = away ? .35 : .62;
    L.yaw += (yaw * turn - L.yaw) * ease(4.5); L.pitch += (pitch * .55 - L.pitch) * ease(4.5);
    if (t > this.dart.at) this.dart = { x: (Math.random() - .5) * .13, y: (Math.random() - .5) * .08, at: t + .5 + Math.random() * 1.8 };
    const free = away ? 0 : 1; L.x += (clamp((yaw - L.yaw) * 1.25 * free + this.dart.x * free, -.8, .8) - L.x) * ease(22); L.y += (clamp((pitch - L.pitch) * 1.2 * free + this.dart.y * free, -.6, .6) - L.y) * ease(22);
    const D = 180 / Math.PI, talk = this.talk * q; this.bounce *= exp(-dt * 9);
    let nx = -L.pitch * D + 1.8 * this.bounce * talk, ny = L.yaw * D, nz = 1.6 * sin(t * 2.3) * talk + .9 * sin(t * .63) * q;
    if (mood.shake) { const k = mood.shake * q; nx += -4 * k + 2.2 * k * sin(t * 15); rig.add('Chest', 1.1 * k * sin(t * 15 - .5), 0, 0); }
    if (mood.wobble) nz += .7 * sin(t * 17) * q; if (mood.nod) { const k = (t * .23) % 1; nx += 7 + 15 * k ** 3 - (k > .93 ? 22 * (k - .93) / .07 : 0); }
    if (mood.sway) { nx += 5 * cos(t * 2.1) * q; nz += 7 * sin(t * 2.1) * q; rig.add('Spine', 1.6 * cos(t * 2.1) * q, 0, 2.6 * sin(t * 2.1 - .5) * q); }
    rig.add('Neck', nx * .4, ny * .4, nz * .4); rig.add('Head', nx * .6, ny * .6, nz * .6);
    // whole-body moves
    let lift = 0; if (this.spin) { const s = this.spin; s.t += dt / s.span; const k = min(1, s.t); root.rotation.y = 2 * Math.PI * (k < .5 ? 2 * k * k : 1 - 2 * (1 - k) ** 2); lift = .012 * sin(k * Math.PI); if (k === 1) { root.rotation.y = 0; this.spin = null; } }
    if (this.jump) { const s = this.jump; s.t += dt / s.span; const k = min(1, s.t); lift = .17 * 4 * k * (1 - k); if (k === 1) this.jump = null; }
    this.up = (this.up ?? 0) + (lift - (this.up ?? 0)) * ease(40); root.position.y = this.up;
  }

  ears(dt) {
    const e = EARS[this.mood.ears ?? 'rest'], k = 1 - exp(-dt * 9), S = this.springs, flick = this.calm ? 0 : max(0, sin(this.t * .83)) ** 60 * 16;
    for (const s of ['L', 'R']) for (let j = 0; j < 3; j++) {
      const own = e[s]?.[j], src = own ?? [e.L[j][0], -e.L[j][1], -e.L[j][2]], c = this.ear[s][j];
      for (let i = 0; i < 3; i++) c[i] += (src[i] - c[i]) * k; S.lean(`Ear${j + 1}.${s}`, c[0], c[1], c[2] + (s === 'R' && j ? flick : 0));
    }
    const h = this.rig.now.hem; if (h !== this.hem) { this.hem = h; for (const [n, d] of [['02', .6], ['03', 1], ['04', .6], ['08', -.6], ['09', -1], ['10', -.6]]) S.lean(`Hem${n}_1`, 0, 0, 38 * h * d); }
  }

  step(dt, eye) {
    this.t += dt; this.shapes(dt); this.body(dt, eye); this.ears(dt);
    this.a.root.updateMatrixWorld(true);
    // a light evening breeze, and what her own moving does to the fringe
    const p = this.p ??= new THREE.Vector3(), g = this.calm ? 0 : .5 + .5 * sin(this.t * .37); this.a.bones.Chest.getWorldPosition(p); this.was ??= p.clone();
    if (dt > 0) this.push.lerp(this.was.sub(p).divideScalar(dt).multiplyScalar(.35).clampLength(0, .7), 1 - exp(-dt * 8)); this.was.copy(p);
    this.springs.wind.set(.22 * g + .10 * sin(this.t * 1.7) * g, 0, .07 * sin(this.t * 1.1) * g); this.springs.step(dt);
    for (const s of Object.values(this.a.sways)) s.copy(this.push).addScaledVector(this.springs.wind, .35);
    this.a.bones.Head.getWorldPosition(this.head); this.head.y += .075; this.marks.step(this.calm ? this.marks.since + 1.2 : this.t, this.head, this.a.root.rotation.y + this.look.yaw * .8);
  }

  /** Straight to a look, for a still picture. */
  settle(eye, seconds = 1.6) { for (let i = 0; i < seconds * 60; i++) { this.blinkAt = this.t + 9; this.step(1 / 60, eye); } }
}

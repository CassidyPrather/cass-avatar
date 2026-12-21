// How she stands and moves: poses worked out from where the hands go, springs for all that hangs, and the small movements of being alive.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, y, z), Q = () => new THREE.Quaternion(), RAD = Math.PI / 180;
const turn = ([x, y, z]) => Q().setFromEuler(new THREE.Euler(x * RAD, y * RAD, z * RAD, 'YXZ'));
const mirrored = ([x, y, z]) => [x, -y, -z];

/** A turn that takes the axes (a, b) to (c, d): a to c exactly, b as near d as it can be. */
function aim(a, b, c, d) {
  const basis = (p, q) => { const x = p.clone().normalize(), z = p.clone().cross(q).normalize(); return new THREE.Matrix4().makeBasis(x, z.clone().cross(x), z); };
  return Q().setFromRotationMatrix(basis(c, d).multiply(basis(a, b).transpose()));
}

// Fingers: how far each closes, from flat (0) to a fist (1): thumb, index, middle, ring, little; then how far they spread.
const HANDS = {
  soft: [.25, .22, .30, .36, .42, .1], flat: [0, .02, .02, .03, .05, .3], open: [-.1, 0, .04, .06, .05, .9], fist: [.9, 1, 1, 1, 1, 0],
  peace: [1, 0, 0, 1, 1, 2.2], point: [.9, 0, 1, 1, 1, 0], hip: [.1, .30, .32, .36, .40, .2], pinch: [.55, .55, .50, .35, .22, .5], paw: [1.0, .60, .64, .64, .60, .1], thumb: [-.35, 1, 1, 1, 1, 0],
};

/* A pose. Angles are in degrees about her own left, up and front. An arm is given by where the wrist goes (`at`,
   measured from the bone `on`), which way the elbow points, and the ways the fingers and the palm face. */
const REST_ARM = { on: 'Chest', at: [.235, -.245, .035], elbow: [.6, -.2, -1], fingers: [.16, -1, .10], palm: [-1, -.1, .1], hand: 'soft' };
export const POSES = {
  stand: { hips: [0, 0, 0, .012, 0, 0], spine: [2, 0, 1], chest: [-2, 0, 1], neck: [0, 0, 0], legL: [0, 6, 1], legR: [0, -8, -2], armL: REST_ARM, armR: REST_ARM },
  hips: {
    hips: [0, -6, -5, .035, -.004, 0], spine: [0, 2, 5], chest: [-3, 3, 3], neck: [2, 2, -4], legL: [-1, 8, 6], legR: [-6, -16, -3, 10], sway: 1.2,
    armL: { on: 'Hips', at: [.245, .135, .065], elbow: [1, .1, -.55], fingers: [-.75, -.55, .35], palm: [-.6, -.1, -.9], hand: 'hip' },
    armR: { on: 'Hips', at: [.245, .135, .065], elbow: [1, .1, -.55], fingers: [-.75, -.55, .35], palm: [-.6, -.1, -.9], hand: 'hip' },
  },
  howdy: {
    hips: [0, 6, 5, -.030, -.004, 0], spine: [0, -2, -5], chest: [-2, -4, -3], neck: [2, -2, 8], legL: [-8, 18, 4, 12], legR: [0, -6, -5],
    armL: { on: 'Head', at: [.165, .165, .105], elbow: [1, -.45, .15], fingers: [-.75, .45, .10], palm: [-.35, -.6, -.6], hand: 'pinch' },
    armR: { on: 'Hips', at: [.245, .135, .065], elbow: [1, .1, -.55], fingers: [-.75, -.55, .35], palm: [-.6, -.1, -.9], hand: 'hip' },
  },
  wave: {
    hips: [0, 0, 3, -.018, -.002, 0], spine: [0, 0, -3], chest: [-2, 0, -3], neck: [0, 0, 6], legL: [-5, 10, 3, 8], legR: [0, -6, -3], swing: 'R',
    armL: { ...REST_ARM, at: [.215, -.235, .075], fingers: [0, -1, .3] },
    armR: { on: 'Chest', at: [.330, .300, .130], elbow: [1, -.8, .1], fingers: [.15, 1, .05], palm: [0, 0, 1], hand: 'open' },
  },
  peace: {
    hips: [0, -8, -4, .026, -.004, .01], spine: [4, 2, 4], chest: [2, 4, 3], neck: [-4, 2, -10], legL: [0, 6, 5], legR: [-10, -14, -2, 22],
    armL: { on: 'Head', at: [.170, -.055, .145], elbow: [1, -1, .2], fingers: [-.05, 1, .15], palm: [.05, -.1, 1], hand: 'peace' },
    armR: { on: 'Hips', at: [.245, .135, .065], elbow: [1, .1, -.55], fingers: [-.75, -.55, .35], palm: [-.6, -.1, -.9], hand: 'hip' },
  },
  curtsy: {
    hips: [6, 0, 0, 0, -.055, -.02], spine: [6, 0, 0], chest: [2, 0, 0], neck: [6, 0, 5], legL: [-26, 10, 2, 38], legR: [8, -14, -8, 34, 34], hem: .55,
    armL: { on: 'Hips', at: [.375, -.085, .070], elbow: [.6, .1, -1], fingers: [.25, -1, .1], palm: [-.3, -.1, -1], hand: 'pinch' },
    armR: { on: 'Hips', at: [.375, -.085, .070], elbow: [.6, .1, -1], fingers: [.25, -1, .1], palm: [-.3, -.1, -1], hand: 'pinch' },
  },
  present: {
    hips: [0, 0, 0, 0, 0, 0], spine: [-2, 0, 0], chest: [-6, 0, 0], neck: [-2, 0, 0], legL: [0, 8, 3], legR: [0, -8, -3],
    armL: { on: 'Chest', at: [.415, .055, .120], elbow: [.3, -1, -.6], fingers: [1, .35, .2], palm: [-.1, .7, .7], hand: 'open' },
    armR: { on: 'Chest', at: [.415, .055, .120], elbow: [.3, -1, -.6], fingers: [1, .35, .2], palm: [-.1, .7, .7], hand: 'open' },
  },
  bunny: {
    hips: [4, 0, 0, 0, -.018, -.01], spine: [6, 0, 0], chest: [2, 0, 0], neck: [-6, 0, 8], legL: [-10, -8, -2, 20], legR: [-10, 8, 2, 20], hop: 1,
    armL: { on: 'Chest', at: [.120, .085, .225], elbow: [1, -1.2, -.2], fingers: [-.05, -.10, 1], palm: [-.1, -1, -.1], hand: 'paw' },
    armR: { on: 'Chest', at: [.120, .085, .225], elbow: [1, -1.2, -.2], fingers: [-.05, -.10, 1], palm: [-.1, -1, -.1], hand: 'paw' },
  },
};

export class Rig {
  constructor(avatar) {
    this.a = avatar; this.b = avatar.bones; this.rest = avatar.rest;
    this.world = {}; // where each bone begins in the rest pose
    avatar.root.updateMatrixWorld(true);
    for (const [n, b] of Object.entries(this.b)) this.world[n] = b.getWorldPosition(V(0, 0, 0));
    this.joints = Object.keys(this.b).filter((n) => !/^(Hem|Hair|Ear|Tail|Eye)/.test(n));
    this.solved = {}; for (const [n, p] of Object.entries(POSES)) this.solved[n] = this.solve(p);
    this.now = { q: {}, p: V(0, 0, 0), hem: 0, sway: 0 };
    for (const n of this.joints) this.now.q[n] = Q();
    this.from = null; this.to = this.solved.stand; this.t = 1; this.name = 'stand'; this.last = 'stand';
    this.snap('stand');
  }

  /** Joint turns for a pose, each relative to its parent. */
  solve(p) {
    const q = {}, abs = {}; for (const n of this.joints) q[n] = Q();
    const h = p.hips ?? [0, 0, 0, 0, 0, 0];
    q.Hips = turn(h); q.Spine = turn(p.spine ?? [0, 0, 0]); q.Chest = turn(p.chest ?? [0, 0, 0]);
    const neck = p.neck ?? [0, 0, 0]; q.Neck = turn(neck.map((x) => x * .4)); q.Head = turn(neck.map((x) => x * .6));
    const shift = V(h[3] ?? 0, h[4] ?? 0, h[5] ?? 0);
    for (const s of ['L', 'R']) {
      const m = s === 'L' ? 1 : -1, leg = p['leg' + s] ?? [0, 0, 0], arm = p['arm' + s];
      // The foot is put where the leg's own angles would have it with level hips, then kept flat.
      const hipInv = q.Hips.clone().invert();
      const thigh = turn(leg), knee = turn([leg[3] ?? 0, 0, 0]);
      q['UpperLeg.' + s] = hipInv.clone().multiply(thigh); q['LowerLeg.' + s] = knee;
      const sole = turn([0, leg[1], 0]).multiply(turn([leg[4] ?? 0, 0, 0])); // up on the toes, if it says so
      q['Foot.' + s] = thigh.clone().multiply(knee).invert().multiply(sole);
      if (!arm) continue;
      const pos = {}, at = (n) => this.place(n, q, abs, pos, shift);
      q['Shoulder.' + s] = Q();
      const base = at(arm.on), goal = V(arm.at[0] * m, arm.at[1], arm.at[2]);
      const target = goal.applyQuaternion(abs[arm.on]).add(base);
      // the shoulder goes some of the way with a raised arm
      const first = at('UpperArm.' + s), rise = THREE.MathUtils.clamp((target.y - first.y + .15) * 45, -4, 22);
      q['Shoulder.' + s] = turn([0, 0, rise * m]);
      for (const k in pos) delete pos[k]; for (const k in abs) delete abs[k];
      const root = at('UpperArm.' + s), chest = abs['Shoulder.' + s].clone();
      const l1 = this.world['LowerArm.' + s].distanceTo(this.world['UpperArm.' + s]), l2 = this.world['Hand.' + s].distanceTo(this.world['LowerArm.' + s]);
      const dir = target.clone().sub(root), d = Math.min(dir.length(), (l1 + l2) * .998); dir.normalize();
      const body = abs.Chest, pole = V(arm.elbow[0] * m, arm.elbow[1], arm.elbow[2]).applyQuaternion(body);
      pole.addScaledVector(dir, -pole.dot(dir)).normalize();
      const cos = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), sin = Math.sqrt(Math.max(0, 1 - cos * cos));
      const elbow = root.clone().addScaledVector(dir, l1 * cos).addScaledVector(pole, l1 * sin), wrist = root.clone().addScaledVector(dir, d);
      const out = V(m, 0, 0), front = V(0, 0, 1);
      const upper = elbow.clone().sub(root), lower = wrist.clone().sub(elbow);
      // the crook of the elbow faces the way the forearm goes
      const crook = lower.clone().addScaledVector(upper, -lower.dot(upper) / upper.lengthSq()).normalize();
      const Aup = aim(out, front, upper, crook), low0 = aim(out, front, lower, crook.clone().addScaledVector(lower, -crook.dot(lower) / lower.lengthSq()));
      const sayf = V(arm.fingers[0] * m, arm.fingers[1], arm.fingers[2]).applyQuaternion(body), sayp = V(arm.palm[0] * m, arm.palm[1], arm.palm[2]).applyQuaternion(body);
      const hand = aim(out, V(0, -1, 0), sayf, sayp);
      // the forearm takes half the hand's twist about its own length
      const rel = low0.clone().invert().multiply(hand), tw = Q().set(rel.x, 0, 0, rel.w).normalize(); if (tw.w < 0) tw.set(-tw.x, 0, 0, -tw.w);
      const half = Q().slerp(tw, .5), Alow = low0.clone().multiply(half);
      q['UpperArm.' + s] = chest.clone().invert().multiply(Aup);
      q['LowerArm.' + s] = Aup.clone().invert().multiply(Alow);
      q['LowerArmTwist.' + s] = Q().slerp(tw, .25);
      q['Hand.' + s] = Alow.clone().invert().multiply(hand);
      const c = HANDS[arm.hand ?? 'soft'];
      ['Index', 'Middle', 'Ring', 'Little'].forEach((f, i) => {
        const k = c[i + 1], fan = [-6, -1, 4, 9][i] * c[5];
        q[f + '1.' + s] = turn([0, fan * m, 0]).multiply(turn([0, 0, -k * 78 * m]));
        q[f + '2.' + s] = turn([0, 0, -k * 98 * m]); q[f + '3.' + s] = turn([0, 0, -k * 62 * m]);
      });
      const t = c[0];
      q['Thumb1.' + s] = turn([0, t * 38 * m, -t * 26 * m]); q['Thumb2.' + s] = turn([0, t * 34 * m, 0]); q['Thumb3.' + s] = turn([0, t * 46 * m, 0]);
    }
    // stand on the lower of the two feet
    const feet = ['L', 'R'].map((s) => { const abs = {}, pos = {}; this.place('Foot.' + s, q, abs, pos, shift); return pos['Foot.' + s].y - this.world['Foot.' + s].y; });
    shift.y -= Math.min(...feet);
    return { q, p: shift, hem: p.hem ?? 0, sway: p.sway ?? 1, swing: p.swing, hop: p.hop ?? 0 };
  }

  place(n, q, abs, pos, shift) {
    if (pos[n]) return pos[n];
    const parent = this.b[n].parent;
    if (n === 'Hips' || !parent?.isBone) { abs[n] = q[n].clone(); return pos[n] = this.world[n].clone().add(shift); }
    const p = this.place(parent.name, q, abs, pos, shift);
    abs[n] = abs[parent.name].clone().multiply(q[n] ?? Q());
    return pos[n] = this.rest[n].clone().applyQuaternion(abs[parent.name]).add(p);
  }

  go(name, seconds = .7) {
    if (!this.solved[name]) return;
    this.from = { q: Object.fromEntries(this.joints.map((n) => [n, this.now.q[n].clone()])), p: this.now.p.clone(), hem: this.now.hem, sway: this.now.sway };
    this.to = this.solved[name]; this.t = 0; this.span = seconds; this.name = name;
  }

  snap(name) { this.go(name, .001); this.step(.01); }

  /** Eases between poses. Everything done on top (breath, gaze) is applied to the bones afterwards. */
  step(dt) {
    if (this.t < 1) {
      this.t = Math.min(1, this.t + dt / this.span);
      const e = this.t < .5 ? 4 * this.t ** 3 : 1 - (-2 * this.t + 2) ** 3 / 2;
      for (const n of this.joints) this.now.q[n].slerpQuaternions(this.from.q[n], this.to.q[n], e);
      this.now.p.lerpVectors(this.from.p, this.to.p, e); this.now.hem = THREE.MathUtils.lerp(this.from.hem, this.to.hem, e); this.now.sway = THREE.MathUtils.lerp(this.from.sway, this.to.sway, e);
    }
    for (const n of this.joints) this.b[n].quaternion.copy(this.now.q[n]);
    this.b.Hips.position.copy(this.rest.Hips).add(this.now.p);
  }

  add(bone, x, y, z) { this.b[bone].quaternion.multiply(turn([x, y, z])); }
}

// --- springs -------------------------------------------------------------
/** Chains of bones that lag, swing and settle, and are kept out of a few capsules. After the VRM spring bone. */
export class Springs {
  constructor(avatar) {
    this.a = avatar; const b = avatar.bones;
    this.body = [];
    const cap = (from, to, r0, r1, end) => this.body.push({ a: b[from], b: b[to], r0, r1, end, p: V(0, 0, 0), q: V(0, 0, 0) });
    this.links = [];
    const chain = (names, o) => names.forEach((n, i) => {
      if (!b[n]) return; const next = b[names[i + 1]];
      const tail = next ? avatar.rest[names[i + 1]].clone() : avatar.rest[n].clone().multiplyScalar(o.tip ?? .9);
      this.links.push({ bone: b[n], dir: tail.clone().normalize(), len: tail.length(), now: V(0, 0, 0), was: V(0, 0, 0), ...o, stiff: o.stiff * (1 - i * (o.ease ?? .12)), lead: Q() });
    });
    for (const s of ['.L', '.R']) {
      cap('UpperLeg' + s, 'LowerLeg' + s, .098, .070); cap('LowerLeg' + s, 'Foot' + s, .070, .05);
      for (const h of ['Front', 'Side', 'Back']) chain([1, 2, 3].map((i) => `Hair${h}${i}${s}`), { group: 'hair', stiff: 2.6, drag: .30, weight: .10, hit: .012 });
      chain([1, 2, 3].map((i) => `Ear${i}${s}`), { group: 'ear', stiff: 9, drag: .32, weight: .0, hit: 0, tip: 2.2 });
    }
    cap('Neck', 'Head', .05, .05); cap('Shoulder.L', 'UpperArm.L', .055, .052); cap('Shoulder.R', 'UpperArm.R', .055, .052); cap('Chest', 'Neck', .095, .07);
    chain(['Tail1', 'Tail2'], { group: 'tail', stiff: 10, drag: .3, weight: 0, hit: 0 });
    for (let k = 0; k < 12; k++) chain([1, 2, 3].map((i) => `Hem${String(k).padStart(2, '0')}_${i}`), { group: 'hem', stiff: 1.9, drag: .22, weight: .09, hit: .012, ease: .10, tip: 1 });
    this.wind = V(0, 0, 0); this.reset();
  }

  reset() {
    this.a.root.updateMatrixWorld(true);
    for (const l of this.links) { l.bone.quaternion.identity(); }
    this.a.root.updateMatrixWorld(true);
    for (const l of this.links) { l.now.copy(l.dir).multiplyScalar(l.len).applyMatrix4(l.bone.matrixWorld); l.was.copy(l.now); }
    this.owed = 0;
  }

  step(dt) {
    // Fixed steps, so it settles the same at any frame rate.
    this.owed = Math.min(this.owed + dt, .05);
    const h = 1 / 90; let n = 0;
    while (this.owed >= h) { this.owed -= h; n++; }
    for (const c of this.body) { c.p.setFromMatrixPosition(c.a.matrixWorld); c.q.setFromMatrixPosition(c.b.matrixWorld); }
    for (let i = 0; i < Math.max(n, 0); i++) this.pass(h, i === n - 1);
    if (!n) this.pass(0, true);
  }

  pass(h) {
    const at = Springs.t0 ??= V(0, 0, 0), aim = Springs.t1 ??= V(0, 0, 0), next = Springs.t2 ??= V(0, 0, 0), up = Springs.q0 ??= Q(), e = Springs.t3 ??= V(0, 0, 0), f = Springs.t4 ??= V(0, 0, 0);
    for (const l of this.links) {
      const parent = l.bone.parent;
      at.copy(l.bone.position).applyMatrix4(parent.matrixWorld);
      parent.getWorldQuaternion(up).multiply(l.lead);
      aim.copy(l.dir).applyQuaternion(up);
      if (h) {
        next.copy(l.now).addScaledVector(e.subVectors(l.now, l.was), 1 - l.drag * h * 60 * .5);
        next.addScaledVector(aim, l.stiff * h * l.len * 6 * h * 60).addScaledVector(this.wind, h * h * 60 * l.weight * 4); next.y -= l.weight * h * h * 60 * .8;
        e.subVectors(next, at).normalize();
        // no further from its rest than cloth or an ear would go
        const c = e.dot(aim), lim = l.group === 'ear' ? .80 : .35; if (c < lim) e.lerp(aim, Math.min(1, (lim - c) * .8)).normalize();
        next.copy(at).addScaledVector(e, l.len);
        if (l.hit) for (const b of this.body) {
          f.subVectors(b.q, b.p); const t = THREE.MathUtils.clamp(e.subVectors(next, b.p).dot(f) / f.lengthSq(), 0, 1), r = b.r0 + (b.r1 - b.r0) * t + l.hit;
          f.multiplyScalar(t).add(b.p); e.subVectors(next, f); const d = e.length();
          if (d < r) { next.copy(f).addScaledVector(e, r / d); e.subVectors(next, at).normalize(); next.copy(at).addScaledVector(e, l.len); }
        }
        l.was.copy(l.now); l.now.copy(next);
      }
      e.subVectors(l.now, at).normalize();
      parent.getWorldQuaternion(up).invert(); e.applyQuaternion(up);
      f.copy(l.dir).applyQuaternion(l.lead);
      l.bone.quaternion.setFromUnitVectors(f, e).multiply(l.lead);
      l.bone.updateWorldMatrix(false, false);
    }
  }

  /** Leans a group's rest direction: ears up or back, and so on. */
  lean(name, x, y, z) { for (const l of this.links) if (l.bone.name.startsWith(name)) l.lead.copy(turn([x, y, z])); }
}

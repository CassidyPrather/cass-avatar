// Lines of text into mouth shapes, and a small made-up voice to go with them.
const PAIRS = { th: 'th', ch: 'ch', sh: 'ch', ph: 'ff', wh: 'ou', qu: 'kk', ck: 'kk', ng: 'nn', ee: 'ih', ea: 'ih', oo: 'ou', ou: 'ou', ow: 'ou', ai: 'e', ay: 'e', oa: 'oh', au: 'oh', aw: 'oh', ie: 'ih', ey: 'e', igh: 'aa' };
const ONE = { a: 'aa', e: 'e', i: 'ih', o: 'oh', u: 'ou', y: 'ih', w: 'ou', p: 'pp', b: 'pp', m: 'pp', f: 'ff', v: 'ff', t: 'dd', d: 'dd', l: 'nn', n: 'nn', k: 'kk', g: 'kk', c: 'kk', q: 'kk', x: 'kk', j: 'ch', s: 'ss', z: 'ss', r: 'rr', h: 'aa' };
const VOWEL = new Set(['aa', 'e', 'ih', 'oh', 'ou']);
const LONG = { aa: 1.15, oh: 1.15, ou: 1.05, e: 1, ih: 1 };

/** [{ shape, from, to, size, char }] in seconds, and how long the whole line takes. */
export function read(line, pace = 1) {
  const s = line.toLowerCase(), out = []; let t = 0;
  for (let i = 0; i < s.length;) {
    const c = s[i], three = PAIRS[s.slice(i, i + 3)], two = PAIRS[s.slice(i, i + 2)];
    const shape = three ?? two ?? (c === s[i - 1] ? undefined : ONE[c]), n = three ? 3 : two ? 2 : 1;
    // the e at the end of "dance" is not said
    const silent = c === 'e' && n === 1 && !/[a-z]/.test(s[i + 1] ?? ' ') && /[a-z][^aeiou\W]$/.test(s.slice(Math.max(0, i - 2), i));
    if (shape && !silent) {
      const d = (VOWEL.has(shape) ? .105 * LONG[shape] : shape === 'pp' ? .072 : .058) / pace;
      out.push({ shape, from: t, to: t + d, size: VOWEL.has(shape) ? 1 : shape === 'pp' ? 1 : .75, char: i + n, vowel: VOWEL.has(shape) }); t += d;
    } else t += (/[.!?]/.test(c) ? .30 : /[,;:\u2014]/.test(c) ? .20 : c === ' ' ? .045 : /\d/.test(c) ? .12 : 0) / pace;
    if (/\d/.test(c)) out.push({ shape: ['oh', 'nn', 'ou', 'ih', 'oh', 'aa', 'ih', 'e', 'e', 'aa'][+c], from: t - .12 / pace, to: t, size: 1, char: i + 1, vowel: true });
    i += n;
  }
  return { beats: out, length: t };
}

const FORMANTS = { aa: [850, 1500], e: [560, 2050], ih: [360, 2500], oh: [520, 950], ou: [370, 850], pp: [260, 800], ff: [400, 1500], th: [400, 1600], dd: [400, 1800], kk: [380, 1700], ch: [360, 2100], ss: [360, 2300], nn: [300, 1300], rr: [420, 1250] };

export class Voice {
  /** Browsers only let sound begin from a tap, so this is called from one. */
  wake() {
    if (!this.ctx) {
      const C = window.AudioContext ?? window.webkitAudioContext; if (!C) return;
      this.ctx = new C(); this.out = this.ctx.createGain(); this.out.gain.value = .5;
      const soft = this.ctx.createDynamicsCompressor(); this.out.connect(soft).connect(this.ctx.destination);
    }
    this.ctx.resume?.();
  }

  hush() { if (this.now) { const g = this.now.gain, t = this.ctx.currentTime; g.cancelScheduledValues(t); g.setTargetAtTime(0, t, .02); this.now = null; } }

  /** pitch in hertz; lift: how much the tune rises and falls. */
  say(line, { pitch = 330, lift = 1, ask = false } = {}) {
    this.hush(); if (!this.ctx) return;
    const { ctx } = this, start = ctx.currentTime + .03, bus = ctx.createGain(); bus.connect(this.out); this.now = bus;
    const osc = ctx.createOscillator(); osc.type = 'sawtooth'; const warm = ctx.createOscillator(); warm.type = 'triangle'; const env = ctx.createGain(); env.gain.value = 0;
    const f1 = ctx.createBiquadFilter(), f2 = ctx.createBiquadFilter(), g1 = ctx.createGain(), g2 = ctx.createGain(), gw = ctx.createGain();
    f1.type = f2.type = 'bandpass'; f1.Q.value = 5; f2.Q.value = 8; g1.gain.value = .9; g2.gain.value = .42; gw.gain.value = .16;
    osc.connect(f1).connect(g1).connect(env); osc.connect(f2).connect(g2).connect(env); warm.connect(gw).connect(env); env.connect(bus);
    const { beats, length } = line; let k = 0;
    for (const b of beats) {
      const t = start + b.from, d = b.to - b.from, [a, c] = FORMANTS[b.shape], late = b.from / Math.max(.01, length);
      const tune = pitch * (1 + lift * (.10 * Math.sin(k * 1.9) + .06 * Math.sin(k * .73 + 1)) - .10 * late * lift + (ask && late > .7 ? (late - .7) * 1.4 : 0));
      if (b.vowel) k++;
      for (const o of [osc, warm]) { o.frequency.setTargetAtTime(tune, t, .018); }
      f1.frequency.setTargetAtTime(a, t, .014); f2.frequency.setTargetAtTime(c, t, .014);
      env.gain.setTargetAtTime(b.vowel ? .85 : b.shape === 'pp' ? .03 : b.shape === 'nn' || b.shape === 'rr' ? .35 : .12, t, .010); env.gain.setTargetAtTime(b.vowel ? .45 : .15, t + d * .7, .02);
    }
    env.gain.setTargetAtTime(0, start + length, .04);
    osc.start(start); warm.start(start); osc.stop(start + length + .4); warm.stop(start + length + .4);
  }
}

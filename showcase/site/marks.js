// Symbols that hang in the air about her head: hearts, stars, a bulb, a drop of sweat.
import * as THREE from 'three';
const CELL = { spark: 0, bulb: 1, hearts: 2, stars: 3, sweat: 4, steam: 5, vein: 6, bang: 7, query: 8, zzz: 9, notes: 10 };
const COUNT = { spark: 3, hearts: 6, stars: 5, steam: 4, zzz: 3, notes: 4 };
const { sin, cos, PI } = Math, frac = (x) => x - Math.floor(x), pop = (t) => { const x = Math.min(1, t / .35); return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2; }, fade = (x) => Math.min(1, x * 6, (1 - x) * 3);

/* Where each one is, from the middle of the head: [x, y, z, size, turn, opacity]; t is seconds since it came, k which of them. */
const PATH = {
  spark: (t, k) => { const p = [[.155, .055, .13], [.200, -.005, .10], [.175, .115, .08]][k], s = .5 + .5 * sin(t * 5 + k * 2.1); return [...p, (.062 - k * .013) * (.65 + .45 * s) * pop(t - k * .08), .15 * sin(t * 3 + k), 1]; },
  bulb: (t) => [-.16, .205 + .006 * sin(t * 3), .06, .105 * pop(t), .10 * sin(t * 2.2), 1],
  hearts: (t, k) => { const x = frac(t * .33 + k / 6), a = k * 2.4; return [.20 * sin(a) + .02 * sin(t * 2 + k), -.06 + x * .36, .07 + .08 * cos(a), (.034 + .022 * frac(k * .37)) * pop(x * 3), .25 * sin(t * 2 + k * 2), fade(x)]; },
  stars: (t, k) => { const a = t * 2.6 + k * PI * .4; return [.185 * sin(a), .150 + .018 * sin(a + .6), .185 * cos(a), .046 * pop(t), t * 1.5 + k, 1]; },
  sweat: (t) => { const x = frac(t * .45); return [-.158, .085 - .05 * x * x, .105, .050 * pop(x * 3), -.25, fade(x)]; },
  steam: (t, k) => { const x = frac(t * .9 + (k % 2) * .5), m = k < 2 ? 1 : -1; return [m * (.125 + .13 * x), .075 + .06 * x, .05, .035 + .042 * x, m * .3 * x, fade(x) * .95]; },
  vein: (t) => [-.105, .115, .135, .056 * pop(t) * (1 + .13 * Math.max(0, sin(t * 7)) ** 3), .15, 1],
  bang: (t) => [-.155, .180 + .03 * Math.exp(-t * 4) * sin(t * 22), .06, .105 * pop(t), .16, 1],
  query: (t) => [-.160, .190, .06, .100 * pop(t), .22 * sin(t * 2.4), 1],
  zzz: (t, k) => { const x = frac(t * .28 + k / 3); return [-.09 - .13 * x + .012 * sin(t * 2 + k), .10 + .24 * x, .08, .026 + .042 * x, -.15 + .15 * sin(t * 1.6 + k), fade(x)]; },
  notes: (t, k) => { const x = frac(t * .3 + k / 4), m = k % 2 ? 1 : -1; return [m * (.15 + .06 * sin(t * 2 + k)), -.04 + .28 * x, .08, .05 * pop(x * 3), .25 * sin(t * 3 + k), fade(x)]; },
};

export class Marks {
  constructor(scene, texture) {
    this.all = {}; this.on = null; this.group = new THREE.Group(); scene.add(this.group);
    for (const [name, cell] of Object.entries(CELL)) {
      const map = texture.clone(); map.repeat.set(1 / 4, -1 / 3); map.offset.set((cell % 4) / 4, (Math.floor(cell / 4) + 1) / 3); map.needsUpdate = true;
      this.all[name] = Array.from({ length: COUNT[name] ?? 1 }, () => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map, transparent: true, depthWrite: false })); s.renderOrder = 20; s.visible = false; s.scale.set(0, 0, 0); this.group.add(s); return s; });
    }
  }

  show(names, t) { this.names = names; this.since = t; for (const [n, list] of Object.entries(this.all)) for (const s of list) s.visible = names.includes(n); }

  step(t, head, turn) {
    if (!this.names?.length) return;
    this.group.position.copy(head); this.group.rotation.y = turn;
    for (const n of this.names) this.all[n].forEach((s, k) => {
      const [x, y, z, size, spin, a] = PATH[n](Math.max(0, t - this.since), k);
      s.position.set(x, y, z); s.scale.set(size, size, 1); s.material.rotation = spin; s.material.opacity = a;
    });
  }
}

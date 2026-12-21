// Where she stands: a painted boardwalk in the desert at moonrise. Everything here is made in code but the deck's boards.
import * as THREE from 'three';
import { toon, light } from './toon.js';

const hex = (h) => new THREE.Color().setHex(h, THREE.LinearSRGBColorSpace);
export const SKY = { top: 0x2b478f, high: 0x5d83c2, low: 0xf3ab8e, line: 0xffd9a6 };

function sky() {
  const m = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    uniforms: { uTop: { value: hex(SKY.top) }, uHigh: { value: hex(SKY.high) }, uLow: { value: hex(SKY.low) }, uLine: { value: hex(SKY.line) }, uTime: light.uTime, uMoon: { value: new THREE.Vector3(-.165, .082, -1).normalize() } },
    vertexShader: 'varying vec3 vD; void main() { vD = position; vec4 p = projectionMatrix * mat4(mat3(modelViewMatrix)) * vec4(position, 1.0); gl_Position = p.xyww; }',
    fragmentShader: /* glsl */`
      varying vec3 vD; uniform vec3 uTop, uHigh, uLow, uLine, uMoon; uniform float uTime;
      float h(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
      float n(vec2 p, float per) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); float a = mod(i.x, per), b = mod(i.x + 1.0, per); return mix(mix(h(vec3(a, i.y, 1.)), h(vec3(b, i.y, 1.)), f.x), mix(h(vec3(a, i.y + 1.0, 1.)), h(vec3(b, i.y + 1.0, 1.)), f.x), f.y); }
      void main() {
        vec3 d = normalize(vD); float y = d.y;
        vec3 c = mix(uLine, uLow, smoothstep(-.01, .035, y)); c = mix(c, uHigh, smoothstep(.02, .115, y)); c = mix(c, uTop, smoothstep(.09, .34, y));
        // long flat clouds, lit from under
        float a = atan(d.x, d.z) / 6.2831853 + .5;   // goes round without a seam
        float band = n(vec2(a * 32.0, y * 70.0), 32.0) * .6 + n(vec2(a * 80.0, y * 150.0), 80.0) * .4;
        float cl = smoothstep(.56, .62, band) * smoothstep(.015, .04, y) * smoothstep(.22, .12, y);
        c = mix(c, mix(vec3(1.0, .80, .70), vec3(.74, .72, .90), smoothstep(.03, .14, y)), cl * .55);
        // the moon: a plain disc with a few soft seas, and a halo
        float r = acos(clamp(dot(d, uMoon), -1.0, 1.0)); float R = .064;
        c += vec3(.42, .36, .36) * exp(-max(r - R, 0.0) * 12.0) * .5;
        vec3 X = normalize(cross(vec3(0, 1, 0), uMoon)), Y = cross(uMoon, X); vec2 q = vec2(dot(d, X), dot(d, Y)) / R;
        float sea = 0.0; sea = max(sea, smoothstep(.34, .31, length(q - vec2(-.32, .30)))); sea = max(sea, smoothstep(.22, .19, length(q - vec2(.12, .52)))); sea = max(sea, smoothstep(.27, .24, length(q - vec2(.36, -.10)))); sea = max(sea, smoothstep(.15, .12, length(q - vec2(-.10, -.42)))); sea = max(sea, smoothstep(.12, .09, length(q - vec2(-.55, -.25))));
        vec3 moon = mix(vec3(1.0, .965, .86), vec3(.97, .88, .75), sea); moon = mix(moon, vec3(1.0, .80, .66), smoothstep(.15, -1.0, q.y) * .55);
        c = mix(c, moon, smoothstep(R, R - .0014, r));
        // stars, out where the sky is dark enough
        vec3 g = floor(d * 90.0); float s = h(g); vec3 o = (vec3(h(g + 1.7), h(g + 5.1), h(g + 9.3)) - .5) * .5; float dd = length(fract(d * 90.0) - .5 - o);
        c += vec3(1.0, .96, .88) * step(.965, s) * smoothstep(.17, .0, dd) * smoothstep(.07, .20, y) * smoothstep(R, R + .05, r) * (.65 + .35 * sin(uTime * 2.0 + s * 900.0));
        gl_FragColor = vec4(c, 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 24), m); mesh.renderOrder = -10; mesh.frustumCulled = false; return mesh;
}

const rand = (seed) => () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };

/** One ring of far-off rock: flat-topped, stepped, with a lit face and a shaded one. */
function mesas(radius, height, count, seed, lit, shade, foot) {
  const r = rand(seed), P = [], C = [], quad = (a, b, y0, y1, c0, c1) => {
    const p = (t, y) => [Math.sin(t) * radius, y, Math.cos(t) * radius]; const v = [p(a[0], y0), p(b[0], y0), p(b[1], y1), p(a[1], y1)];
    for (const i of [0, 1, 2, 0, 2, 3]) { P.push(...v[i]); const c = i < 2 ? c0 : c1; C.push(c.r, c.g, c.b); }
  };
  const L = hex(lit), S = hex(shade), F = hex(foot);
  for (let k = 0; k < count; k++) {
    const at = (k + .2 + r() * .6) / count * Math.PI * 2, w = (.35 + r() * .75) * Math.PI / count, h = height * (.45 + .55 * r()), cut = .3 + r() * .4;
    const steps = [[1.55, 0], [1.05, .42], [.98, .46], [.90, .93], [.84, 1]]; // half width and height up the side
    for (let i = 0; i < steps.length - 1; i++) {
      const [w0, y0] = steps[i], [w1, y1] = steps[i + 1], mid0 = at + w * (cut - .5) * w0, mid1 = at + w * (cut - .5) * w1 + (i % 2 ? .01 : 0);
      const mix = (c, y) => F.clone().lerp(c, Math.min(1, .25 + y * 1.1)), band = i % 2 ? .93 : 1;
      quad([at - w * w0, at - w * w1], [mid0, mid1], y0 * h, y1 * h, mix(L, y0).multiplyScalar(band), mix(L, y1).multiplyScalar(band));
      quad([mid0, mid1], [at + w * w0, at + w * w1], y0 * h, y1 * h, mix(S, y0).multiplyScalar(band), mix(S, y1).multiplyScalar(band));
    }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(C, 3));
  return new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide }));
}

function merge(list) { // [geometry, colour]
  const P = [], N = [], C = [], U = [];
  for (const [g0, colour] of list) {
    const g = g0.index ? g0.toNonIndexed() : g0, c = colour === undefined ? null : hex(colour), n = g.attributes.position.count;
    P.push(...g.attributes.position.array); N.push(...g.attributes.normal.array); U.push(...(g.attributes.uv?.array ?? new Float32Array(n * 2)));
    for (let i = 0; i < n; i++) C.push(c?.r ?? 1, c?.g ?? 1, c?.b ?? 1, 1);
  }
  const g = new THREE.BufferGeometry();
  for (const [k, a, s] of [['position', P, 3], ['normal', N, 3], ['uv', U, 2], ['color', C, 4]]) g.setAttribute(k, new THREE.Float32BufferAttribute(a, s));
  return g;
}

function rope(points, r, sides = 6, seg = 40) { return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), seg, r, sides, false); }
const v = (x, y, z) => new THREE.Vector3(x, y, z);

function saguaro(height, seed) {
  const r = rand(seed), out = [], ribbed = (pts, rad) => {
    const curve = new THREE.CatmullRomCurve3(pts), g = new THREE.TubeGeometry(curve, 18, rad, 20, false), p = g.attributes.position, n = g.attributes.normal;
    for (let i = 0; i < p.count; i++) { // ribs, and a rounded top
      const ring = Math.floor(i / 21), t = ring / 18, k = 1 - .13 * Math.abs(Math.sin((i % 21) / 20 * Math.PI * 8)), top = Math.sqrt(Math.max(0, 1 - Math.max(0, (t - .86) / .14) ** 2)), c = curve.getPointAt(Math.min(t, 1));
      const q = v(p.getX(i), p.getY(i), p.getZ(i)).sub(c).multiplyScalar(k * top).add(c); p.setXYZ(i, q.x, q.y, q.z);
    }
    return [g, 0x3f9d7c];
  };
  const R = height * .075; out.push(ribbed([v(0, -.1, 0), v(0, height * .5, 0), v(0, height, 0)], R));
  for (const m of [1, -1]) { const y = height * (.32 + r() * .2), w = height * (.18 + r() * .06), up = height * (.62 + r() * .22); out.push(ribbed([v(0, y, 0), v(m * w * .7, y - .01, 0), v(m * w, y + height * .07, 0), v(m * w, up, 0)], R * .68)); }
  for (let i = 0; i < 5; i++) { const a = i * 1.26, f = new THREE.SphereGeometry(R * .22, 6, 5); f.translate(Math.cos(a) * R * .45, height * 1.0 - R * .1, Math.sin(a) * R * .45); out.push([f, i % 2 ? 0xff8f7a : 0xffd0c0]); }
  return merge(out);
}

export class Stage {
  constructor(scene, deck, marks) {
    this.group = new THREE.Group(); scene.add(this.group); const add = (o) => (this.group.add(o), o);
    add(sky());
    add(mesas(30, 2.3, 9, 41, 0xd98f8f, 0x9b7fb0, 0xf6bd9c)); add(mesas(22, 1.35, 8, 977, 0xd8735f, 0x8c5c92, 0xeba287));
    // sand: near colour to far, so that it melts into the horizon
    const sand = new THREE.CircleGeometry(30, 64, 0, Math.PI * 2); sand.rotateX(-Math.PI / 2); sand.translate(0, -.34, 0);
    const ground = add(new THREE.Mesh(sand, new THREE.ShaderMaterial({
      vertexShader: 'varying vec3 p; void main() { p = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'varying vec3 p; void main() { float r = length(p.xz); float w = sin(p.z * 2.6 + sin(p.x * .7) * 2.2 + sin(p.x * 1.9) * .4) * .5 + .5; vec3 c = mix(vec3(.93, .60, .47), vec3(.96, .74, .61), smoothstep(2.0, 20.0, r)); c *= 1.0 - .07 * smoothstep(.72, .80, w) * smoothstep(24.0, 8.0, r); c *= mix(.62, 1.0, smoothstep(1.15, 1.9, length(p.xz - vec2(.35, -.35)))); gl_FragColor = vec4(c, 1.0); }',
    }))); ground.position.y = 0;
    // the deck
    const R = 1.2, top = new THREE.CircleGeometry(R, 72); top.rotateX(-Math.PI / 2);
    const board = add(new THREE.Mesh(top, toon({ map: deck, shade: 0xa58ab8, deep: 0x8a70a8, edge: .4, rim: 0, receive: 1 }, top))); board.receiveShadow = true;
    const parts = [], side = new THREE.CylinderGeometry(R, R, .30, 72, 1, true); side.translate(0, -.15, 0); parts.push([side, 0x8f4f38]);
    const lip = new THREE.TorusGeometry(R, .028, 8, 72); lip.rotateX(Math.PI / 2); lip.translate(0, -.012, 0); parts.push([lip, 0xf3c67a]);
    const foot = new THREE.TorusGeometry(R, .02, 6, 72); foot.rotateX(Math.PI / 2); foot.translate(0, -.29, 0); parts.push([foot, 0xf3c67a]);
    for (let i = 0; i < 24; i++) { const a = i / 24 * Math.PI * 2, b = new THREE.SphereGeometry(.026, 8, 6); b.translate(Math.sin(a) * (R + .004), -.15, Math.cos(a) * (R + .004)); parts.push([b, i % 2 ? 0xfff0cf : 0xe2574a]); }
    const base = parts.length;
    // posts with a string of lights between them, round the back
    const posts = [-2.05, -1.2, 1.2, 2.05].map((a) => a + Math.PI), H = 2.66, D = 2.1, at = posts.map((a) => v(Math.sin(a) * D, 0, Math.cos(a) * D)); this.bulbs = [];
    for (const p of at) { const g = new THREE.CylinderGeometry(.032, .042, H + .35, 10); g.translate(p.x, (H + .35) / 2 - .35, p.z); parts.push([g, 0x8a4c3a]); const k = new THREE.SphereGeometry(.06, 12, 8); k.translate(p.x, H + .03, p.z); parts.push([k, 0xf3c67a]); }
    const spans = [[at[0], at[1], .34], [at[1], at[2], .42], [at[2], at[3], .34]];
    for (const [a, b, sag] of spans) {
      const line = (t) => a.clone().lerp(b, t).add(v(0, H - .06 - sag * 4 * t * (1 - t), 0)); const n = Math.round(a.distanceTo(b) / .24);
      parts.push([rope(Array.from({ length: 13 }, (_, i) => line(i / 12)), .006, 5, 36), 0x5a3348]);
      for (let i = 1; i < n; i++) { const p = line(i / n), s = new THREE.CylinderGeometry(.012, .016, .03, 8); s.translate(p.x, p.y - .016, p.z); parts.push([s, 0x5a3348]); this.bulbs.push(p.add(v(0, -.055, 0))); }
    }
    const wood = merge(parts.slice(0, base)), poles = merge(parts.slice(base)), solid = add(new THREE.Mesh(wood, toon({ shade: 0xb58fae, deep: 0x94749e, edge: .45, rim: .3 }, wood))); solid.castShadow = false; solid.receiveShadow = true;
    this.rig = add(new THREE.Group()); this.rig.add(new THREE.Mesh(poles, toon({ shade: 0xb58fae, deep: 0x94749e, edge: .45, rim: .3 }, poles)));
    // the bulbs, and the glow round each
    const bulb = new THREE.InstancedMesh(new THREE.SphereGeometry(.030, 10, 8), new THREE.MeshBasicMaterial({ color: hex(0xfff3cf) }), this.bulbs.length), M = new THREE.Matrix4();
    this.bulbs.forEach((p, i) => bulb.setMatrixAt(i, M.makeTranslation(p.x, p.y, p.z))); this.rig.add(bulb);
    const g = new THREE.BufferGeometry().setFromPoints(this.bulbs); g.setAttribute('k', new THREE.Float32BufferAttribute(this.bulbs.map((_, i) => i), 1));
    this.glow = new THREE.Points(g, new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uTime: light.uTime, uView: { value: toon.view }, uH: { value: 800 } },
      vertexShader: 'attribute float k; varying float w; uniform float uTime, uH; void main() { w = .75 + .25 * sin(uTime * 1.3 + k * 2.4); vec4 p = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * p; gl_PointSize = uH * .62 / -p.z; }',
      fragmentShader: 'varying float w; void main() { float r = length(gl_PointCoord - .5) * 2.0; float a = pow(max(0.0, 1.0 - r), 2.4); gl_FragColor = vec4(vec3(1.0, .72, .36) * a * w * .75, 1.0); }',
    })); this.rig.add(this.glow);
    const shade = new THREE.MeshBasicMaterial({ color: hex(0xb0605a), transparent: true, opacity: .45, depthWrite: false });
    for (const [x, z, h, s] of [[-3.6, -4.4, 2.5, 7], [4.4, -5.2, 3.0, 31], [-7.5, -6.0, 3.2, 99], [6.8, 2.2, 2.6, 5], [-5.6, 3.8, 2.2, 63], [3.9, 7.6, 2.8, 12], [8.8, -8.5, 3.4, 28]]) {
      const c = saguaro(h, s), m = add(new THREE.Mesh(c, toon({ shade: 0x8d86c0, deep: 0x7468ac, edge: .5, rim: .6 }, c))); m.position.set(x, -.34, z); m.rotation.y = s;
      const d = new THREE.CircleGeometry(h * .13, 24); d.rotateX(-Math.PI / 2); d.scale(2.6, 1, 1); d.rotateY(.55); d.translate(h * .22, 0, -h * .13); const b = add(new THREE.Mesh(d, shade)); b.position.set(x, -.33, z);
    }
    // motes of dust in the light
    const N = 70, r = rand(77), pos = new Float32Array(N * 3); for (let i = 0; i < N; i++) pos.set([(r() - .5) * 5, r() * 2.6, (r() - .5) * 5], i * 3);
    const mg = new THREE.BufferGeometry(); mg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    this.dust = add(new THREE.Points(mg, new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uTime: light.uTime, uH: { value: 800 } },
      vertexShader: 'uniform float uTime, uH; varying float w; void main() { vec3 q = position; q.x += sin(uTime * .21 + position.y * 5.0) * .35; q.y = mod(q.y + uTime * .035, 2.6); q.z += cos(uTime * .17 + position.x * 4.0) * .35; w = (.5 + .5 * sin(uTime * 1.4 + position.x * 30.0)) * smoothstep(0.0, .3, q.y) * smoothstep(2.6, 2.2, q.y); vec4 p = modelViewMatrix * vec4(q, 1.0); gl_Position = projectionMatrix * p; gl_PointSize = uH * .018 / -p.z; }',
      fragmentShader: 'varying float w; void main() { float r = length(gl_PointCoord - .5) * 2.0; gl_FragColor = vec4(vec3(1.0, .85, .6) * smoothstep(1.0, .2, r) * w * .7, 1.0); }',
    })));
    this.group.traverse((o) => { o.frustumCulled = false; });
  }

  /** The lights stand behind her. Seen from behind they would be in the way, so they sink out of it. */
  step(dt, eye) { const up = eye.z > -.35 * Math.hypot(eye.x, eye.z) || Math.hypot(eye.x, eye.z) < 1.9 ? 1 : 0; this.up = (this.up ?? 1) + (up - (this.up ?? 1)) * Math.min(1, dt * 7); this.rig.position.y = -3.4 * (1 - this.up); this.rig.visible = this.up > .02; }

  size(h) { this.glow.material.uniforms.uH.value = this.dust.material.uniforms.uH.value = h; }
}

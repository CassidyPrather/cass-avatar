import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { Avatar, loadTexture } from './avatar.js';
import { toon, light } from './toon.js';
import { Stage } from './stage.js';
import { Marks } from './marks.js';
import { Life } from './life.js';
import { EXPRESSIONS, byId } from './expressions.js';

const $ = (id) => document.getElementById(id), still = new URLSearchParams(location.search).has('still');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
THREE.ColorManagement.enabled = false; // colours are painted, and shown as painted

// --- the picture ---------------------------------------------------------
let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true, stencil: true, powerPreference: 'high-performance', preserveDrawingBuffer: still }); }
catch { $('note').textContent = 'This browser can’t draw 3D (WebGL is off or missing), so she can’t come out. Try another browser.'; $('bar').remove(); throw new Error('no WebGL'); }
renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(24, 1, .05, 80);
light.uSunColour.value.setRGB(1.03, 1.0, .955); light.uAmbient.value.setRGB(.985, .955, 1.03); light.uRim.value.setRGB(1, .86, .70);
const sun = new THREE.DirectionalLight(0xffffff, 1); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0012; sun.shadow.normalBias = .006; sun.shadow.radius = 2;
Object.assign(sun.shadow.camera, { left: -1.05, right: 1.05, top: 1.15, bottom: -1.15, near: .5, far: 6 }); sun.target.position.set(0, .98, 0); sun.position.copy(sun.target.position).addScaledVector(light.uSun.value, 3); scene.add(sun, sun.target);
const orbit = new OrbitControls(camera, $('view')); Object.assign(orbit, { enableDamping: true, dampingFactor: .08, minDistance: .55, maxDistance: 9, maxPolarAngle: 1.66, minPolarAngle: .5, rotateSpeed: .75, zoomSpeed: .8, panSpeed: .7 });
orbit.keys = { LEFT: 'x', UP: 'x', RIGHT: 'x', BOTTOM: 'x' };

let ratio = Math.min(devicePixelRatio, 2), W = 1, H = 1, dock = { x: 0, y: 0 };
function measure() {
  W = innerWidth; H = innerHeight; const bare = document.body.classList.contains('bare'), r = $('dock').getBoundingClientRect(), side = W >= 860;
  dock = bare || still ? { x: 0, y: 0 } : side ? { x: 390, y: 0 } : { x: 0, y: r.height };
  document.documentElement.style.setProperty('--dock', (side || bare ? 20 : r.height) + 'px');
  renderer.setPixelRatio(ratio); renderer.setSize(W, H, false); camera.aspect = W / H;
  camera.setViewOffset(W, H, dock.x / 2, dock.y / 2, W, H); // the middle of the picture is the middle of what the controls leave free
  toon.view.set(W * ratio, H * ratio).divideScalar(Math.max(1, Math.min(H * ratio, 1800) / 820)); stage?.size(H * ratio);
}
let stage = null;

// --- cameras -------------------------------------------------------------
// Where to look, from which side (degrees round, degrees up), and how much must fit: height and width in metres.
const VIEWS = {
  whole: ['Head to toe', [0, .955, 0], 8, 3, 2.14, 1.02], bust: ['Portrait', [0, 1.52, 0], 6, 1, .80, .62], face: ['Face', [0, 1.615, 0], 4, 0, .47, .44], hat: ['Hat', [.055, 1.76, 0], 24, 12, .27, .27],
  jacket: ['Bolero and bolo tie', [0, 1.33, .05], -14, 3, .42, .46], buckle: ['Buckle', [0, 1.155, .13], 3, 2, .17, .19], skirt: ['Skirt', [0, .93, 0], 10, 4, .60, .70],
  boots: ['Boots', [0, .235, 0], 48, 9, .56, .50], fringe: ['Fringe', [-.12, 1.22, 0], 222, 6, .62, .62], bow: ['Bow and tail', [0, 1.02, -.1], 176, 6, .62, .60], back: ['From behind', [0, .955, 0], 188, 5, 2.14, 1.02],
};
const spot = (name) => {
  const [, t, az, el, h, w] = VIEWS[name], k = Math.tan(camera.fov * Math.PI / 360), fh = 1 - dock.y / H, fw = 1 - dock.x / W, d = Math.max(h / (2 * k * fh * .94), w / (2 * k * camera.aspect * fw * .94));
  const a = az * Math.PI / 180, e = el * Math.PI / 180, target = new THREE.Vector3(...t); return { target, d, a, e, eye: new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).multiplyScalar(d).add(target) };
};
let move = null, at = 'whole';
function goto(name, seconds = 1.1) {
  at = name; const to = spot(name), rel = camera.position.clone().sub(orbit.target), s = new THREE.Spherical().setFromVector3(rel), az = s.theta; let da = ((to.a - az + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
  if (seconds <= 0 || calm) { move = null; camera.position.copy(to.eye); orbit.target.copy(to.target); orbit.update(); return; }
  move = { t: 0, span: seconds, target: orbit.target.clone(), toTarget: to.target, a: az, da, e: Math.PI / 2 - s.phi, de: to.e - (Math.PI / 2 - s.phi), d: s.radius, dd: to.d };
  for (const b of document.querySelectorAll('#views button')) b.setAttribute('aria-pressed', b.dataset.id === name);
}
orbit.addEventListener('start', () => { move = null; at = null; for (const b of document.querySelectorAll('#views button')) b.setAttribute('aria-pressed', false); });
$('view').addEventListener('keydown', (e) => {
  const s = new THREE.Spherical().setFromVector3(camera.position.clone().sub(orbit.target)), k = { ArrowLeft: [-.16, 0], ArrowRight: [.16, 0], ArrowUp: [0, -.1], ArrowDown: [0, .1] }[e.key]; if (!k) return;
  e.preventDefault(); move = null; s.theta += k[0]; s.phi = Math.min(1.66, Math.max(.5, s.phi + k[1])); camera.position.setFromSpherical(s).add(orbit.target);
});

// --- her -----------------------------------------------------------------
const kind = (e) => { $('note').textContent = 'She couldn’t be loaded. Check the connection and open the page again.'; $('bar').remove(); throw e; };
const size = 6.5e6; // for a server that does not say how long the file is
const [avatar, deck, marksMap] = await Promise.all([
  Avatar.load('cass.glb', (e) => { const n = e.loaded / (e.lengthComputable && e.total >= e.loaded ? e.total : size); $('bar').value = Math.min(.98, n); $('note').textContent = n < .35 ? 'Pulling her boots on…' : n < .7 ? 'Doing up the buckle…' : 'Finding the hat…'; }),
  loadTexture('deck.webp'), loadTexture('marks.webp'),
]).catch(kind);
scene.add(avatar.root); stage = new Stage(scene, deck); const life = new Life(avatar, new Marks(scene, marksMap), calm);
measure(); goto('whole', 0); const refit = () => { measure(); if (!playing && at) goto(at, .4); };
addEventListener('resize', refit);

// --- controls ------------------------------------------------------------
let sound = true, playing = null;
const press = (box, id) => { for (const b of $(box).querySelectorAll('button')) { const on = b.dataset.id === id; b.setAttribute('aria-pressed', on); if (on && playing) b.scrollIntoView({ block: 'nearest', inline: 'center', behavior: calm ? 'auto' : 'smooth' }); } };
const setFace = (id) => { life.face(id); press('faces', id); };
const setPose = (id) => { life.pose(id); press('poses', id); };
let bubbleOff = 0;
function speak(text) { bubbleOff = 0; $('bubble').classList.remove('gone'); $('bubble').replaceChildren(document.createTextNode(text)); return life.say(text, { sound }); }

let group = ''; EXPRESSIONS.forEach((e, i) => {
  if (e.group !== group) { const h = document.createElement('h2'); h.textContent = group = e.group; $('faces').append(h); }
  const b = document.createElement('button'), s = document.createElement('span'); b.className = 'face'; b.dataset.id = e.id; b.setAttribute('aria-pressed', i === 0);
  s.style.backgroundPosition = `${-(i % 6) * 76}px ${-Math.floor(i / 6) * 76}px`; b.append(s, e.name); b.onclick = () => { stop(); setFace(e.id); }; $('faces').append(b);
});
const word = (box, id, name, act) => { const b = document.createElement('button'); b.className = 'word'; b.dataset.id = id; b.textContent = name; b.setAttribute('aria-pressed', false); b.onclick = () => { stop(); act(); }; $(box).append(b); };
for (const [id, name] of [['stand', 'At ease'], ['hips', 'Hands on hips'], ['howdy', 'Tip of the hat'], ['wave', 'Wave'], ['peace', 'Peace'], ['curtsy', 'Curtsy'], ['present', 'Ta-da'], ['bunny', 'Bunny']]) word('poses', id, name, () => setPose(id));
word('poses', '', 'Twirl', () => life.twirl()); word('poses', '', 'Hop', () => life.hop());
for (const [id, [name]] of Object.entries(VIEWS)) word('views', id, name, () => goto(id));
const tabs = [...document.querySelectorAll('[role=tab]')];
for (const t of tabs) { t.onclick = () => { for (const o of tabs) { const on = o === t; o.setAttribute('aria-selected', on); o.tabIndex = on ? 0 : -1; $(o.getAttribute('aria-controls')).hidden = !on; } }; t.onkeydown = (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { const n = tabs[(tabs.indexOf(t) + d + tabs.length) % tabs.length]; n.focus(); n.click(); } }; }
$('talk').onsubmit = (e) => { e.preventDefault(); stop(); life.voice.wake(); const text = $('line').value.trim() || 'Well howdy there! I can talk and pull faces at the same time.'; speak(text); $('line').blur(); };
const icon = () => { $('sound').setAttribute('aria-pressed', sound); $('sound').querySelector('.on').style.display = sound ? '' : 'none'; $('sound').querySelector('.off').style.display = sound ? 'none' : ''; }; icon();
$('sound').onclick = () => { sound = !sound; icon(); if (sound) life.voice.wake(); else life.voice.hush(); };
$('bare').onclick = () => { const on = document.body.classList.toggle('bare'); $('bare').setAttribute('aria-pressed', on); $('bare').setAttribute('aria-label', on ? 'Show the controls' : 'Hide the controls'); $('dock').inert = on; measure(); if (at) goto(at, .6); };
if (!still) { let was = $('dock').offsetHeight; new ResizeObserver(() => { const h = $('dock').offsetHeight; if (Math.abs(h - was) > 3) { was = h; refit(); } }).observe($('dock')); }

// --- the show ------------------------------------------------------------
const SHOW = [
  { cam: 'whole', pose: 'howdy', face: 'wink', say: 'Howdy! I’m Cass.', wait: .7 },
  { cam: 'bust', pose: 'hips', face: 'grin', say: 'They gave me a brand new face, and it can do two things at once.', wait: .4 },
  { cam: 'face', face: 'angry', say: 'I can be furious and still get every word out!', wait: .3 },
  { face: 'smug', say: 'Or terribly pleased with myself.', wait: .3 },
  { face: 'cry', say: 'I can bawl my eyes out and keep talking the whole time!', wait: .3 },
  { face: 'laugh', say: 'Ha ha ha! Got you.', wait: .5 },
  { cam: 'bust', pose: 'bunny', face: 'starry', say: 'And there are drawn ones, too!', wait: .3 }, { face: 'love', wait: 1.3 }, { pose: 'stand', face: 'dizzy', wait: 1.6 }, { face: 'shock', wait: 1.4 }, { face: 'blank', wait: 1.1 },
  { cam: 'skirt', pose: 'present', face: 'happy', say: 'Now look at this skirt. Rabbits over the moon!', wait: 1.2 },
  { cam: 'buckle', face: 'smirk', say: 'First prize, naturally.', wait: 1.2 },
  { cam: 'boots', pose: 'curtsy', wait: 2.2 },
  { cam: 'fringe', pose: 'hips', face: 'tease', say: 'It isn’t a rodeo without fringe.', wait: 1.2 },
  { cam: 'whole', pose: 'stand', face: 'happy', act: 'twirl', wait: 2.2 },
  { pose: 'wave', face: 'grin', say: 'That’s all of it. Your turn!', wait: 1.6 },
];
const label = (t, d) => { $('show').lastElementChild.textContent = t; $('show').querySelector('path').setAttribute('d', d); $('show').setAttribute('aria-label', t === 'Stop' ? 'Stop the show' : 'Play the show'); };
function stop() { if (!playing) return; playing = null; label('Show', 'M6 4l14 8-14 8z'); life.quiet(); $('bubble').classList.add('gone'); }
function play() { life.voice.wake(); playing = { i: -1, until: 0 }; label('Stop', 'M6 6h12v12H6z'); }
$('show').onclick = () => (playing ? stop() : play());
function direct() {
  if (!playing || life.t < playing.until) return; const s = SHOW[++playing.i]; if (!s) { stop(); return; }
  if (s.cam) goto(s.cam, 1.3); if (s.pose) setPose(s.pose); if (s.face) setFace(s.face); if (s.act) life[s.act](); playing.until = life.t + (s.say ? speak(s.say) : 0) + s.wait;
  if (!s.say) bubbleOff = life.t + .01;
}

// --- each frame ----------------------------------------------------------
let last = 0, slow = 0, frames = 0;
function tick(ms) {
  const dt = Math.min(.12, (ms - last) / 1000 || .016); last = ms; light.uTime.value += dt; direct();
  if (move) {
    move.t = Math.min(1, move.t + dt / move.span); const k = move.t < .5 ? 4 * move.t ** 3 : 1 - (-2 * move.t + 2) ** 3 / 2, a = move.a + move.da * k, e = move.e + move.de * k, d = move.d * (move.dd / move.d) ** k;
    orbit.target.lerpVectors(move.target, move.toTarget, k); camera.position.set(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).multiplyScalar(d).add(orbit.target); if (move.t === 1) move = null;
  }
  orbit.target.clamp(low, high); orbit.update(dt); life.step(dt, camera.position); stage.step(dt, camera.position);
  if (!life.speech && !bubbleOff && $('bubble').textContent) bubbleOff = life.t + 1.1; if (bubbleOff && life.t > bubbleOff) { $('bubble').classList.add('gone'); bubbleOff = 0; if (!life.speech) $('bubble').textContent = ''; }
  renderer.render(scene, camera);
  // a phone that cannot keep up gets a coarser picture rather than a jerky one
  frames++; slow += dt > .026 ? 1 : 0; if (frames === 90) { if (slow > 55 && ratio > 1) { ratio = Math.max(1, ratio - .35); if (sun.shadow.mapSize.x > 1024) { sun.shadow.mapSize.set(1024, 1024); sun.shadow.map?.dispose(); sun.shadow.map = null; } measure(); } frames = slow = 0; }
  if (!still) requestAnimationFrame(tick);
}
const low = new THREE.Vector3(-.6, .05, -.6), high = new THREE.Vector3(.6, 1.95, .6);

if (still) {
  // For taking pictures of: nothing moves unless it is asked to.
  document.body.classList.add('bare'); for (const s of ['header', '#dock', '#wait', '#bubble']) document.querySelector(s).remove;
  $('wait').remove(); document.querySelector('header').remove(); $('dock').style.display = 'none'; measure();
  const frame = () => { orbit.update(); stage.step(9, camera.position); renderer.render(scene, camera); };
  window.cass = { ready: true, avatar, life, stage, scene, camera, renderer, orbit, light, EXPRESSIONS, byId, VIEWS, frame, tick, play, playing: () => playing,
    view(x, y, z, tx, ty, tz) { camera.position.set(x, y, z); orbit.target.set(tx, ty, tz); }, spot(n) { goto(n, 0); }, pose(n) { life.rig.snap(n); life.springs.reset(); life.settle(camera.position); frame(); },
    face(id) { life.face(id); life.settle(camera.position); frame(); } };
  frame();
} else {
  $('bar').value = 1; life.settle(camera.position, .5); setPose('howdy'); setFace('wink');
  requestAnimationFrame((t) => { last = t; tick(t); $('wait').classList.add('done'); setTimeout(() => $('wait').remove(), 600); });
  setTimeout(() => { if (!playing && !life.speech && life.id === 'wink') speak('Howdy! I’m Cass.'); }, 1100);
  setTimeout(() => { if (!playing && life.id === 'wink') { setPose('hips'); setFace('smile'); } }, 4200);
  window.cass = { ready: true, life, camera, orbit, renderer, goto };
}

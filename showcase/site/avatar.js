// Loads the model and dresses it in the toon materials. Shapes are set by name on every mesh at once.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { toon } from './toon.js';

const INK = 0x7a4a52;
// What each material of the model looks like. `outline` is the line's thickness; order is when it is drawn.
const LOOKS = {
  skin: { shade: 0xf6b8a4, deep: 0xe89a92, edge: 0.46, soft: 0.08, rim: 0.25, outline: 1.0, line: 0xa85f55, receive: 0.85 },
  hair: { map: 'hair.webp', shade: 0xe3a88c, deep: 0xc98579, edge: 0.46, soft: 0.03, rim: 0.5, outline: 1.0, line: 0x9a5a48, stencil: 1, receive: 0.8 },
  bangs: { shade: 0xe3a88c, deep: 0xc98579, edge: 0.46, soft: 0.03, rim: 0.5, outline: 1.0, line: 0x9a5a48, stencil: 1, receive: 0.8 },
  line: { flat: true, lift: 0.00006 },
  brow: { flat: true, lift: 0.00006, overHair: true },
  mouth: { flat: true },
  iris: { flat: true, map: 'iris.webp', cut: true },
  eyewhite: { flat: true },
  shine: { flat: true, lift: 0.00002 },
  // the costume
  skirt: { map: 'skirt.webp', detail: 'skirt-detail.webp', shade: 0x9a92d2, deep: 0x7a6cb8, edge: 0.45, rim: 0.4, outline: 1.0, back: 0x8a7ab0 },
  jacket: { map: 'jacket.webp', detail: 'jacket-detail.webp', shade: 0x9a92d2, deep: 0x7a6cb8, edge: 0.45, rim: 0.4, outline: 1.0, back: 0x8a7ab0 },
  felt: { shade: 0x9a92d2, deep: 0x7a6cb8, rim: 0.4, outline: 0.9 },
  belt: { map: 'belt.webp', detail: 'belt-detail.webp', shade: 0xb48a9a, deep: 0x96707f, rim: 0.3, gloss: 0.25, outline: 0.9 },
  boot: { map: 'boot.webp', detail: 'boot-detail.webp', shade: 0xb87a98, deep: 0x96608a, rim: 0.35, gloss: 0.25, outline: 1.0 },
  leather: { shade: 0xb48a9a, deep: 0x96707f, rim: 0.3, gloss: 0.2, outline: 0.8 },
  cream: { shade: 0xdcc3d6, deep: 0xbfa2c4, edge: 0.44, soft: 0.05, rim: 0.3, outline: 0.9, line: 0xa08088 },
  satin: { shade: 0xc98ba6, deep: 0xa86b92, rim: 0.45, gloss: 0.35, outline: 0.9 },
  petal: { shade: 0xd096ae, deep: 0xb07aa0, rim: 0.3, outline: 0.7 },
  fringe: { shade: 0xcf9aa4, deep: 0xb07f98, rim: 0.2, outline: 0.55, line: 0x8a5a50 },
  gem: { shade: 0x9aa8d8, deep: 0x7a80c0, rim: 0.8, gloss: 1.2, outline: 0.6 },
  gold: { metal: 0, cast: false },
  buckle: { map: 'buckle.webp', detail: 'buckle-detail.webp', shade: 0xc9a0b0, deep: 0xa07a98, gloss: 0.4, cast: false },
  stocking: { map: 'stocking.webp', shade: 0xdcc3d6, deep: 0xbfa2c4, edge: 0.44, soft: 0.05, rim: 0.3, outline: 0.9, line: 0xa08088 },
  fluff: { shade: 0xe8c4c4, deep: 0xc9a0b8, rim: 0.4, outline: 0.7, line: 0xb08a80 },
  alpha: { flat: true, transparent: true, order: 5, lift: 0.00005 },
};

export async function loadTexture(url, repeat) {
  const t = await new THREE.TextureLoader().loadAsync(url);
  t.colorSpace = THREE.NoColorSpace; t.flipY = false; t.anisotropy = 4;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

export class Avatar {
  static async load(url, onProgress, looks = {}) {
    const all = { ...LOOKS, ...looks };
    const names = new Set(Object.values(all).flatMap((l) => [l.map, l.detail]).filter(Boolean));
    const maps = {};
    const [gltf] = await Promise.all([new GLTFLoader().loadAsync(url, onProgress), ...[...names].map(async (n) => { maps[n] = await loadTexture(n, true); })]);
    return new Avatar(gltf, all, maps);
  }

  constructor(gltf, looks, maps) {
    this.root = gltf.scene; this.meshes = {}; this.bones = {}; this.shapes = {}; this.sways = {};
    const found = [];
    this.root.traverse((o) => { if (o.isBone) this.bones[o.name = o.userData.name ?? o.name] = o; if (o.isSkinnedMesh) found.push(o); });
    for (const mesh of found) {
      const name = mesh.name, look = looks[mesh.material.name] ?? {};
      const o = { ...look, map: maps[look.map], detail: maps[look.detail] };
      if (mesh.geometry.attributes._sway || mesh.geometry.attributes._hang) o.sway = this.sways[look.sway ?? 'body'] ??= new THREE.Vector3();
      mesh.material = toon(o, mesh.geometry);
      mesh.frustumCulled = false; mesh.renderOrder = look.order ?? 0;
      mesh.castShadow = !look.flat && look.cast !== false; mesh.receiveShadow = !look.flat;
      mesh.userData.look = look;
      this.meshes[name] = mesh;
      Object.assign(mesh.material, { stencilWrite: true, stencilRef: look.stencil ?? 0, stencilZPass: THREE.ReplaceStencilOp });
      for (const [shape, i] of Object.entries(mesh.morphTargetDictionary ?? {})) (this.shapes[shape] ??= []).push([mesh, i]);
      if (look.outline && mesh.geometry.attributes._line) {
        const line = this.copy(mesh, toon({ ...o, width: look.outline, line: look.line ?? INK }, mesh.geometry, true));
        line.name = name + 'Line'; line.castShadow = line.receiveShadow = false;
        line.material.stencilWrite = true; line.material.stencilRef = look.stencil ?? 0; line.material.stencilZPass = THREE.ReplaceStencilOp;
      }
      if (look.overHair) {
        // Drawn again, faintly, wherever hair is what covers it.
        const again = this.copy(mesh, toon({ ...o, transparent: true, opacity: 0.55, solid: true, side: THREE.FrontSide }, mesh.geometry));
        Object.assign(again.material, { depthFunc: THREE.GreaterDepth, stencilWrite: true, stencilRef: 1, stencilFunc: THREE.EqualStencilFunc, stencilZPass: THREE.KeepStencilOp, depthWrite: false });
        again.renderOrder = 8; again.castShadow = again.receiveShadow = false;
      }
    }
    this.rest = {};
    for (const [n, b] of Object.entries(this.bones)) this.rest[n] = b.position.clone();
  }

  copy(mesh, material) {
    const c = new THREE.SkinnedMesh(mesh.geometry, material);
    c.bind(mesh.skeleton, mesh.bindMatrix);
    c.frustumCulled = false; c.morphTargetInfluences = mesh.morphTargetInfluences; c.morphTargetDictionary = mesh.morphTargetDictionary;
    mesh.parent.add(c);
    return c;
  }

  /** Sets one shape. Weights are kept by the caller; this only writes them. */
  shape(name, value) { for (const [mesh, i] of this.shapes[name] ?? []) mesh.morphTargetInfluences[i] = value; }
}

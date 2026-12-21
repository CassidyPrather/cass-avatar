// The look: two flat steps of shade with a soft edge, a rim of light, drawn outlines, and metal and stones that glitter.
import * as THREE from 'three';

export const light = {
  uSun: { value: new THREE.Vector3(-0.45, 0.62, 0.72).normalize() }, // towards the light, in the world
  uSunColour: { value: new THREE.Color(1, 1, 1) },
  uAmbient: { value: new THREE.Color(1, 1, 1) },
  uRim: { value: new THREE.Color(1, 0.9, 0.8) },
  uTime: { value: 0 },
};

const VERT = /* glsl */`
#include <common>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#ifdef HAS_COLOUR
attribute vec4 color;
#endif
#ifdef HAS_SWAY
attribute vec4 _sway;   // how far it swings, its own phase, and two spare
uniform vec3 uSway;
#endif
#ifdef HAS_HANG
attribute vec4 _hang;   // where this point is from the root of its strand, and the strand's own phase
uniform vec3 uSway;
#endif
#ifdef OUTLINE
attribute vec3 _line;
uniform float uLine; uniform vec2 uView;
#endif
uniform float uTime;
varying vec4 vCol; varying vec2 vUv; varying vec3 vN; varying vec3 vP;
void main() {
  vUv = uv;
  #ifdef HAS_COLOUR
  vCol = color;
  #else
  vCol = vec4(1.0);
  #endif
  #include <beginnormal_vertex>
  #ifdef OUTLINE
  objectNormal = _line;
  #endif
  #include <skinbase_vertex>
  #include <skinnormal_vertex>
  #include <defaultnormal_vertex>
  #include <begin_vertex>
  #include <morphtarget_vertex>
  #include <skinning_vertex>
  vec4 worldPosition = modelMatrix * vec4(transformed, 1.0);
  #ifdef HAS_SWAY
  float k = _sway.x;
  vec3 push = uSway + vec3(sin(uTime * 1.7 + _sway.y * 6.28), 0.0, cos(uTime * 1.3 + _sway.y * 9.0)) * 0.05;
  worldPosition.xyz += push * k * (0.8 + 0.4 * fract(_sway.y * 7.3));
  worldPosition.y += dot(push, push) * k * 0.6;
  #endif
  #ifdef HAS_HANG
  // Fringe hangs from its root whichever way the arm or the body has turned.
  vec3 at0 = (modelMatrix * vec4((bindMatrixInverse * (skinMatrix * bindMatrix * vec4(position - _hang.xyz, 1.0))).xyz, 1.0)).xyz;
  vec3 arm = worldPosition.xyz - at0; float len = length(_hang.xyz);
  float drift = sin(uTime * 1.6 + _hang.w * 6.28 + at0.x * 9.0) * 0.05;
  vec3 fall = normalize(vec3(0.0, -1.0, 0.0) + (uSway * (0.8 + 0.5 * _hang.w) + vec3(drift, 0.0, drift * 0.6)));
  vec3 along = normalize(arm + 1e-5) ;
  vec3 dir = normalize(mix(along, fall, 0.86) + normalize(transformedNormal) * 0.0);
  worldPosition.xyz = at0 + dir * len;
  #endif
  vN = normalize((vec4(transformedNormal, 0.0) * viewMatrix).xyz);
  vP = worldPosition.xyz;
  gl_Position = projectionMatrix * viewMatrix * worldPosition;
  #ifdef OUTLINE
  vec4 nc = projectionMatrix * viewMatrix * vec4(vN, 0.0);
  float wide = uLine;
  #ifdef LINE_BY_ALPHA
  wide *= vCol.a;
  #endif
  // as thick on the screen from far as from near, up to a point
  gl_Position.xy += normalize(nc.xy + 1e-6) * wide * clamp(gl_Position.w, 0.35, 2.6) / uView * 2.0;
  gl_Position.z += 0.00004 * gl_Position.w;
  #endif
  #ifdef LIFT
  gl_Position.z -= LIFT * gl_Position.w;
  #endif
  #if defined(USE_SHADOWMAP) && !defined(OUTLINE)
  #include <shadowmap_vertex>
  #endif
}`;

const FRAG = /* glsl */`
#include <common>
#include <packing>
#include <lights_pars_begin>
#include <shadowmap_pars_fragment>
#include <shadowmask_pars_fragment>
uniform vec3 uColour, uShade, uDeep, uSun, uSunColour, uAmbient, uRim, uLineColour, uBack;
uniform float uEdge, uSoft, uRimPower, uGloss, uOpacity, uTime, uReceive;
#ifdef HAS_MAP
uniform sampler2D uMap;
#endif
#ifdef HAS_DETAIL
uniform sampler2D uDetail;   // r: height of the needlework, g: gold, b: rhinestone, a: shade painted in
uniform vec2 uDetailSize;
#endif
varying vec4 vCol; varying vec2 vUv; varying vec3 vN; varying vec3 vP;
float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
void main() {
  vec4 tex = vec4(1.0);
  #ifdef HAS_MAP
  tex = texture2D(uMap, vUv);
  #ifdef CUT
  if (tex.a < 0.5) discard;
  #endif
  #endif
  vec3 base = tex.rgb * vCol.rgb * uColour;
  #ifndef OUTLINE
  if (!gl_FrontFacing) base *= uBack;
  #endif
  #ifdef OUTLINE
  vec3 c = base * base * uLineColour;
  gl_FragColor = vec4(c * uAmbient, 1.0);
  #else
  vec3 V = normalize(cameraPosition - vP);
  vec3 N = normalize(vN);
  #ifdef TWO_SIDED
  if (dot(N, V) < 0.0 && !gl_FrontFacing) N = -N;
  #endif
  float gold = 0.0, stone = 0.0, ao = 1.0;
  #ifdef METAL
  gold = 1.0;
  #endif
  #ifdef HAS_DETAIL
  vec4 d = texture2D(uDetail, vUv);
  gold = d.g; stone = d.b; ao = d.a;
  // the needlework stands up: tilt the normal by the slope of its height
  vec2 px = 1.0 / uDetailSize;
  float hx = texture2D(uDetail, vUv + vec2(px.x, 0.0)).r - texture2D(uDetail, vUv - vec2(px.x, 0.0)).r;
  float hy = texture2D(uDetail, vUv + vec2(0.0, px.y)).r - texture2D(uDetail, vUv - vec2(0.0, px.y)).r;
  vec3 dpx = dFdx(vP), dpy = dFdy(vP); vec2 dux = dFdx(vUv), duy = dFdy(vUv);
  vec3 T = dpx * duy.y - dpy * dux.y, B = dpy * dux.x - dpx * duy.x;
  float s = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-20));
  vec3 Nn = normalize(N - (T * hx + B * hy) * s * 1.1);
  #else
  vec3 Nn = N;
  #endif
  #ifdef FLAT
  vec3 c = base;
  #else
  float nl = dot(N, uSun) * 0.5 + 0.5;
  float fine = dot(Nn, uSun) * 0.5 + 0.5;
  float sh = 1.0;
  #ifdef USE_SHADOWMAP
  sh = mix(1.0, getShadowMask(), uReceive);
  #endif
  float lit = smoothstep(uEdge - uSoft, uEdge + uSoft, nl + (ao - 1.0) * 0.5) * sh;
  float deep = smoothstep(uEdge - 0.30, uEdge - 0.30 + uSoft * 2.0, nl + (ao - 1.0) * 0.5);
  vec3 c = base * mix(mix(uDeep, uShade, deep), vec3(1.0), lit) * mix(0.90, 1.0, ao);
  c *= 1.0 + (fine - nl) * 1.5;
  c *= mix(uAmbient, uSunColour, lit);
  float nv = max(dot(N, V), 0.0);
  vec3 H = normalize(uSun + V);
  // gold: bands of a made-up room, light above, warm dark under the horizon
  if (gold > 0.02) {
    vec3 R = reflect(-V, Nn);
    float y = R.y * 0.75 + R.x * 0.18;
    vec3 m = mix(vec3(0.30, 0.13, 0.05), vec3(0.86, 0.50, 0.14), smoothstep(-0.55, 0.0, y));
    m = mix(m, vec3(1.0, 0.82, 0.38), smoothstep(0.02, 0.22, y));
    m = mix(m, vec3(1.0, 0.97, 0.80), smoothstep(0.48, 0.60, y) * (1.0 - smoothstep(0.74, 0.90, y)));
    m *= mix(0.62, 1.0, max(lit, 0.35));
    m += pow(max(dot(Nn, H), 0.0), 60.0) * vec3(1.0, 0.95, 0.8);
    #ifdef METAL
    m *= mix(vec3(1.0), base * 1.25, METAL);
    #endif
    c = mix(c, m, gold);
  }
  // stones: each facet lights up from its own direction, so they twinkle as anything moves
  if (stone > 0.05) {
    vec2 g = floor(gl_FragCoord.xy / 2.5);
    vec3 f = normalize(Nn + (vec3(hash(floor(vUv * 900.0)), hash(floor(vUv * 900.0) + 7.0), hash(floor(vUv * 900.0) + 3.0)) - 0.5) * 1.3);
    float t = pow(max(dot(f, H), 0.0), 18.0) + 0.35 * pow(max(dot(reflect(-V, f), vec3(0.3, 0.8, 0.5)), 0.0), 8.0);
    c = mix(c, mix(base * 0.9 + vec3(0.18, 0.22, 0.28), vec3(1.0), clamp(t * 1.6, 0.0, 1.0)), stone);
  }
  c += base * uGloss * smoothstep(0.80, 0.86, pow(max(dot(Nn, H), 0.0), 6.0)) * lit;
  float rim = pow(1.0 - nv, 3.0) * smoothstep(-0.2, 0.6, dot(N, uSun) + 0.35);
  c += uRim * smoothstep(0.35, 0.60, rim) * uRimPower * (0.35 + 0.65 * base) * sh;
  #endif
  gl_FragColor = vec4(c, uOpacity * vCol.a * tex.a);
  #ifdef SOLID
  gl_FragColor.a = uOpacity;
  #endif
  #endif
  #include <colorspace_fragment>
}`;

const hex = (h) => new THREE.Color().setHex(h, THREE.LinearSRGBColorSpace); // colours are painted, and stay as painted

/** One toon material. `o`: colour, shade, deep, edge, soft, rim, gloss, map, detail, line, plus shader switches. */
export function toon(o = {}, geometry, isLine = false) {
  const defines = {};
  if (geometry.attributes.color) defines.HAS_COLOUR = '';
  if (geometry.attributes._sway) defines.HAS_SWAY = '';
  if (geometry.attributes._hang) defines.HAS_HANG = '';
  if (o.map) defines.HAS_MAP = '';
  if (o.detail && !isLine) defines.HAS_DETAIL = '';
  if (o.flat) defines.FLAT = '';
  if (o.cut) defines.CUT = '';
  if (o.metal !== undefined) defines.METAL = o.metal.toFixed(2);
  if (o.lift) defines.LIFT = o.lift.toFixed(6);
  if (o.solid) defines.SOLID = '';
  if (o.lineByAlpha) defines.LINE_BY_ALPHA = '';
  if (o.twoSided !== false) defines.TWO_SIDED = '';
  if (isLine) defines.OUTLINE = '';
  const m = new THREE.ShaderMaterial({
    defines, vertexShader: VERT, fragmentShader: FRAG, lights: !isLine && !o.flat,
    side: isLine ? THREE.BackSide : o.side ?? THREE.DoubleSide,
    transparent: !!o.transparent && !isLine, depthWrite: !o.transparent || isLine,
    uniforms: {
      ...(isLine || o.flat ? {} : THREE.UniformsUtils.clone(THREE.UniformsLib.lights)),
      uColour: { value: hex(o.colour ?? 0xffffff) }, uShade: { value: hex(o.shade ?? 0xc9b4d8) }, uDeep: { value: hex(o.deep ?? 0xa287bd) },
      uLineColour: { value: hex(o.line ?? 0x80505a) }, uEdge: { value: o.edge ?? 0.5 }, uSoft: { value: o.soft ?? 0.03 },
      uBack: { value: hex(o.back ?? 0xffffff) }, uRimPower: { value: o.rim ?? 0.35 }, uGloss: { value: o.gloss ?? 0 }, uOpacity: { value: o.opacity ?? 1 }, uReceive: { value: o.receive ?? 1 },
      uMap: { value: o.map ?? null }, uDetail: { value: o.detail ?? null }, uDetailSize: { value: new THREE.Vector2(o.detail?.image?.width ?? 1, o.detail?.image?.height ?? 1) },
      uLine: { value: o.width ?? 1.0 }, uView: { value: toon.view }, uSway: { value: o.sway ?? new THREE.Vector3() },
      ...light,
    },
  });
  // Clones of the light block would come apart from it: share the values themselves.
  for (const k of Object.keys(light)) m.uniforms[k] = light[k];
  m.uniforms.uView = { value: toon.view };
  return m;
}
toon.view = new THREE.Vector2(1, 1); // the drawing buffer's size over the thickness of a line in it

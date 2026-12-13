// Gökyüzü ve günün saati: ucuz gradyan kubbe (güneş diski, parıltı, gece yıldızları), güneş/ay yönü,
// renk ve şiddet anahtar kareleri (güneş yüksekliğine göre), sis, pozlama ve gökyüzünden ortam haritası.
// Yönler dünya-yereli çerçevede hesaplanır; dünya araca göre döndüğü için sahneye world.quaternion ile çevrilir.
import * as THREE from 'three';
import { smoothstep } from './noise.js';

const VERT = /* glsl */`
varying vec3 vDir;
void main() {
  vDir = position;
  vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  gl_Position = p.xyww;            // her zaman uzak düzlemde
}`;
const FRAG = /* glsl */`
uniform vec3 uZenith, uHorizon, uGround, uSunDir, uSunCol;
uniform float uSunDisc, uGlow, uStars;
uniform mat3 uRot;
varying vec3 vDir;
void main() {
  vec3 d = normalize(uRot * vDir);
  float e = d.y;
  vec3 col = mix(uHorizon, uZenith, pow(clamp(e, 0.0, 1.0), 0.45));
  col = mix(col, uGround, smoothstep(0.0, -0.12, e));
  float s = max(dot(d, uSunDir), 0.0);
  col += uSunCol * (pow(s, 2200.0) * 30.0 * uSunDisc + pow(s, 14.0) * 0.32 * uGlow + pow(s, 3.0) * 0.06 * uGlow);
  if (uStars > 0.0 && e > 0.0) {
    vec3 q = floor(d * 380.0);
    float h = fract(sin(dot(q, vec3(12.9898, 78.233, 37.719))) * 43758.5453);
    col += vec3(0.9, 0.95, 1.0) * step(0.9978, h) * uStars * smoothstep(0.02, 0.25, e) * (0.4 + 0.6 * fract(h * 97.0));
  }
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// güneş yüksekliği (°) → renkler ve şiddetler
const KEYS = [
  { el: -18, zen: 0x03060f, hor: 0x0b1222, gnd: 0x07090d, sun: 0x8aa4d6, sunI: 0.32, hemiS: 0x31436a, hemiG: 0x0a0b0e, hemiI: 0.32, fogN: 40, fogF: 430, exp: 1.05, env: 0.6 },
  { el: -6, zen: 0x0b1530, hor: 0x3a3852, gnd: 0x101218, sun: 0x8aa4d6, sunI: 0.3, hemiS: 0x3a4a72, hemiG: 0x101014, hemiI: 0.36, fogN: 60, fogF: 520, exp: 1.0, env: 0.7 },
  { el: -1, zen: 0x22345e, hor: 0xb86a4c, gnd: 0x2a2224, sun: 0xff8a50, sunI: 0.7, hemiS: 0x6a6a90, hemiG: 0x2a2020, hemiI: 0.45, fogN: 90, fogF: 700, exp: 0.95, env: 0.8 },
  { el: 4, zen: 0x3c5f9e, hor: 0xf0a070, gnd: 0x5a4a40, sun: 0xffb070, sunI: 1.9, hemiS: 0x9ab0d8, hemiG: 0x4a3c30, hemiI: 0.6, fogN: 130, fogF: 850, exp: 0.9, env: 0.9 },
  { el: 15, zen: 0x3f6fb8, hor: 0xc8d8ea, gnd: 0x6a6a5a, sun: 0xffe6c4, sunI: 2.7, hemiS: 0xbcd0f0, hemiG: 0x50503c, hemiI: 0.75, fogN: 170, fogF: 1000, exp: 0.9, env: 1.0 },
  { el: 60, zen: 0x2f66c4, hor: 0xb4cfee, gnd: 0x707060, sun: 0xfff6ea, sunI: 3.1, hemiS: 0xc8dcf8, hemiG: 0x55553f, hemiI: 0.8, fogN: 200, fogF: 1100, exp: 0.88, env: 1.0 },
];
const _ca = new THREE.Color(), _cb = new THREE.Color();
function lerpKey(el) {
  let i = 0;
  while (i < KEYS.length - 2 && el > KEYS[i + 1].el) i++;
  const a = KEYS[i], b = KEYS[i + 1];
  const t = Math.min(1, Math.max(0, (el - a.el) / (b.el - a.el)));
  const col = (k) => new THREE.Color().copy(_ca.setHex(a[k])).lerp(_cb.setHex(b[k]), t);
  const num = (k) => a[k] + (b[k] - a[k]) * t;
  return { zen: col('zen'), hor: col('hor'), gnd: col('gnd'), sun: col('sun'), sunI: num('sunI'), hemiS: col('hemiS'), hemiG: col('hemiG'), hemiI: num('hemiI'), fogN: num('fogN'), fogF: num('fogF'), exp: num('exp'), env: num('env') };
}

/** Saat (0–24) → güneş yönü (dünya-yereli: +X doğu, -Z kuzey), yükseklik ° — doğuş 6:00, batış 20:00 */
export function sunAt(hour) {
  const day = (hour - 6) / 14;                                     // 0..1 gündüz
  let el;
  if (day >= 0 && day <= 1) el = Math.sin(day * Math.PI) * 58;
  else { const n = day < 0 ? (hour + 4) / 10 : (hour - 20) / 10; el = -Math.sin(Math.min(1, Math.max(0, n)) * Math.PI) * 30; }
  const az = THREE.MathUtils.degToRad(75 + 210 * Math.min(1, Math.max(0, day)));   // doğu → güney → batı
  const e = THREE.MathUtils.degToRad(el);
  const dir = new THREE.Vector3(Math.sin(az) * Math.cos(e), Math.sin(e), -Math.cos(az) * Math.cos(e)).normalize();
  return { dir, el };
}

export const TIME_PRESETS = [{ h: 7.5, label: 'Sabah' }, { h: 13, label: 'Öğle' }, { h: 19.6, label: 'Akşam' }, { h: 23, label: 'Gece' }];

export class SkySystem {
  constructor(viewer) {
    this.viewer = viewer;
    this.uniforms = {
      uZenith: { value: new THREE.Color() }, uHorizon: { value: new THREE.Color() }, uGround: { value: new THREE.Color() },
      uSunDir: { value: new THREE.Vector3(0, 1, 0) }, uSunCol: { value: new THREE.Color() },
      uSunDisc: { value: 1 }, uGlow: { value: 1 }, uStars: { value: 0 }, uRot: { value: new THREE.Matrix3() },
    };
    this.mat = new THREE.ShaderMaterial({ uniforms: this.uniforms, vertexShader: VERT, fragmentShader: FRAG, side: THREE.BackSide, depthWrite: false, fog: false });
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(800, 32, 16), this.mat);
    this.dome.name = '__sky';
    this.dome.frustumCulled = false;
    this.dome.renderOrder = -10;
    this.dome.raycast = () => {};
    // ortam haritası için küçük kubbe (ayrı sahne, güneş diski yok → sapma dönüşünden bağımsız)
    this.bakeMat = this.mat.clone();
    this.bakeScene = new THREE.Scene();
    this.bakeScene.add(new THREE.Mesh(new THREE.SphereGeometry(20, 24, 12), this.bakeMat));
    this.env = null;
    this.state = null;
    this.moonDir = new THREE.Vector3(0.35, 0.72, 0.6).normalize();   // güneydoğu, yüksek
  }

  /** saat → durum (renkler, ışık yönü, gece katsayısı) */
  compute(hour) {
    const { dir, el } = sunAt(hour);
    const k = lerpKey(el);
    const dayW = smoothstep(-5, -1, el);
    const sunL = dir.clone();
    if (sunL.y < 0.06) { sunL.y = 0.06; sunL.normalize(); }
    const light = this.moonDir.clone().lerp(sunL, dayW).normalize();
    const night = 1 - smoothstep(-3, 6, el);
    this.state = { hour, el, sunDir: dir, lightDir: light, night, ...k };
    const U = this.uniforms;
    U.uZenith.value.copy(k.zen); U.uHorizon.value.copy(k.hor); U.uGround.value.copy(k.gnd);
    U.uSunDir.value.copy(dir); U.uSunCol.value.copy(k.sun).multiplyScalar(el > -2 ? 1 : 0);
    U.uSunDisc.value = smoothstep(-1.5, 0.5, el); U.uGlow.value = smoothstep(-8, 2, el);
    U.uStars.value = smoothstep(-2, -10, el);
    return this.state;
  }

  /** gökyüzünden PMREM ortam haritası (saat değişince) */
  bakeEnv(pmrem) {
    const B = this.bakeMat.uniforms, U = this.uniforms;
    for (const k of ['uZenith', 'uHorizon', 'uGround', 'uSunCol']) B[k].value.copy(U[k].value);
    B.uSunDir.value.copy(U.uSunDir.value);
    B.uSunDisc.value = 0; B.uGlow.value = U.uGlow.value * 0.6; B.uStars.value = 0;
    B.uRot.value.identity();
    const rt = pmrem.fromScene(this.bakeScene, 0.02, 0.1, 100);
    this.env?.dispose();
    this.env = rt;
    return rt.texture;
  }

  dispose() {
    this.env?.dispose();
    this.dome.geometry.dispose(); this.mat.dispose();
    this.bakeScene.traverse((o) => { o.geometry?.dispose(); });
    this.bakeMat.dispose();
  }
}

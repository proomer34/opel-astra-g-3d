// İki tuval dokusu (her biri 1024², 4×4 karo, karo başına 256 px: 224 px çekirdek + 16 px sarmal kenar):
//  - zemin atlası: asfalt, kaldırım taşı, çim, toprak, otopark asfaltı, çakıl, kaya, bordür, ışık havuzu, su
//  - cephe atlası: blok/şehir evi/ev/dükkân pencere karoları, gece maskeleri, kiremit, sac, düz çatı, sıva, kilise
// Karolar parça başına tekrarlanır: köşe niteliği aTile hangi karonun kullanılacağını söyler ve gölgelendirici
// fract(uv) + textureGrad ile karo içinde tekrar eder (mipmap dikişi olmadan). Dış indirme yok.
import * as THREE from 'three';
import { rng } from './noise.js';

export const ATLAS = { SIZE: 1024, CELL: 256, PAD: 16, CORE: 224 };
export const GT = { asphalt: 0, pavers: 1, grass: 2, dirt: 3, lot: 4, gravel: 5, rock: 6, kerb: 7, pool: 8, water: 9 };
export const FT = { panel: 0, townWin: 1, houseWin: 2, shop: 3, roofTiles: 8, roofTin: 9, roofFlat: 10, plaster: 11, church: 12, none: -1 };
// maske karosu = pencere karosu + 4 (0..3 → 4..7), kilise 12 → 13

/** core (224²) içeriğini çizer, 3×3 sarmal kopya ile karo hücresine yerleştirir */
function makeTile(g, cell, draw) {
  const { CELL, PAD, CORE } = ATLAS;
  const c = document.createElement('canvas');
  c.width = c.height = CORE;
  const cg = c.getContext('2d');
  draw(cg, CORE);
  const cx = (cell % 4) * CELL, cy = Math.floor(cell / 4) * CELL;
  g.save();
  g.beginPath(); g.rect(cx, cy, CELL, CELL); g.clip();
  for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) g.drawImage(c, cx + PAD + dx * CORE, cy + PAD + dy * CORE);
  g.restore();
}

function noiseFill(g, S, base, amp, rand, grain = 1) {
  g.fillStyle = base; g.fillRect(0, 0, S, S);
  const img = g.getImageData(0, 0, S, S), d = img.data;
  for (let y = 0; y < S; y += grain) {
    for (let x = 0; x < S; x += grain) {
      const n = (rand() - 0.5) * amp;
      for (let yy = 0; yy < grain; yy++) for (let xx = 0; xx < grain; xx++) {
        const i = ((y + yy) * S + x + xx) * 4;
        d[i] += n; d[i + 1] += n; d[i + 2] += n;
      }
    }
  }
  g.putImageData(img, 0, 0);
}

/** sarmal (wrap) çizim: kenara taşan şekiller karşı kenarda devam eder */
function wrapDraw(S, fn) { for (const dx of [-S, 0, S]) for (const dy of [-S, 0, S]) fn(dx, dy); }

export function makeGroundAtlas() {
  const cv = document.createElement('canvas');
  cv.width = cv.height = ATLAS.SIZE;
  const g = cv.getContext('2d');
  const rand = rng(11);
  // 0 asfalt
  makeTile(g, GT.asphalt, (t, S) => {
    noiseFill(t, S, '#3a3d42', 26, rand);
    for (let k = 0; k < 40; k++) { t.fillStyle = `rgba(${rand() < 0.5 ? '20,22,25' : '90,92,96'},0.25)`; const x = rand() * S, y = rand() * S; wrapDraw(S, (dx, dy) => t.fillRect(x + dx, y + dy, 1 + rand() * 2, 1 + rand() * 2)); }
    t.strokeStyle = 'rgba(15,16,18,0.35)'; t.lineWidth = 1;
    for (let k = 0; k < 3; k++) { let x = rand() * S, y = rand() * S; t.beginPath(); t.moveTo(x, y); for (let s = 0; s < 8; s++) { x += (rand() - 0.5) * 30; y += (rand() - 0.5) * 30; t.lineTo(x, y); } t.stroke(); }
  });
  // 1 kaldırım taşı (karo = 2 m → 4×4 taş)
  makeTile(g, GT.pavers, (t, S) => {
    noiseFill(t, S, '#9a9890', 18, rand);
    const n = 4, w = S / n;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      const v = 140 + rand() * 30 | 0;
      t.fillStyle = `rgba(${v},${v - 4},${v - 10},0.35)`;
      t.fillRect(i * w + 2, j * w + 2, w - 4, w - 4);
    }
    t.strokeStyle = 'rgba(60,58,54,0.8)'; t.lineWidth = 2;
    for (let i = 0; i <= n; i++) { t.beginPath(); t.moveTo(i * w, 0); t.lineTo(i * w, S); t.stroke(); t.beginPath(); t.moveTo(0, i * w); t.lineTo(S, i * w); t.stroke(); }
  });
  // 2 çim
  makeTile(g, GT.grass, (t, S) => {
    noiseFill(t, S, '#5a7a3a', 30, rand, 2);
    for (let k = 0; k < 900; k++) {
      const x = rand() * S, y = rand() * S, l = 3 + rand() * 5;
      t.strokeStyle = rand() < 0.5 ? 'rgba(120,160,70,0.5)' : 'rgba(40,70,25,0.45)';
      wrapDraw(S, (dx, dy) => { t.beginPath(); t.moveTo(x + dx, y + dy); t.lineTo(x + dx + (rand() - 0.5) * 2, y + dy - l); t.stroke(); });
    }
  });
  // 3 toprak / çakıllı yol
  makeTile(g, GT.dirt, (t, S) => {
    noiseFill(t, S, '#8a7558', 34, rand, 2);
    for (let k = 0; k < 500; k++) { const x = rand() * S, y = rand() * S, r = 0.8 + rand() * 2.2; const v = 120 + rand() * 80 | 0; t.fillStyle = `rgb(${v},${v - 10},${v - 25})`; wrapDraw(S, (dx, dy) => { t.beginPath(); t.arc(x + dx, y + dy, r, 0, 7); t.fill(); }); }
    t.strokeStyle = 'rgba(70,55,40,0.35)'; t.lineWidth = 9;
    for (const x of [S * 0.28, S * 0.72]) { t.beginPath(); t.moveTo(x, 0); t.lineTo(x, S); t.stroke(); }   // teker izleri
  });
  // 4 otopark asfaltı (daha açık, yamalı)
  makeTile(g, GT.lot, (t, S) => {
    noiseFill(t, S, '#46484c', 22, rand);
    for (let k = 0; k < 4; k++) { t.fillStyle = 'rgba(30,31,34,0.35)'; const x = rand() * S, y = rand() * S, w = 30 + rand() * 50, h = 20 + rand() * 40; wrapDraw(S, (dx, dy) => t.fillRect(x + dx, y + dy, w, h)); }
  });
  // 5 park yolu çakılı
  makeTile(g, GT.gravel, (t, S) => {
    noiseFill(t, S, '#b8a888', 30, rand, 2);
    for (let k = 0; k < 700; k++) { const x = rand() * S, y = rand() * S; const v = 150 + rand() * 90 | 0; t.fillStyle = `rgb(${v},${v - 8},${v - 25})`; wrapDraw(S, (dx, dy) => t.fillRect(x + dx, y + dy, 2, 2)); }
  });
  // 6 kaya
  makeTile(g, GT.rock, (t, S) => {
    noiseFill(t, S, '#7d776c', 40, rand, 3);
    t.strokeStyle = 'rgba(40,38,34,0.5)'; t.lineWidth = 2;
    for (let k = 0; k < 14; k++) { let x = rand() * S, y = rand() * S; t.beginPath(); t.moveTo(x, y); for (let s = 0; s < 5; s++) { x += (rand() - 0.5) * 50; y += rand() * 20; t.lineTo(x, y); } t.stroke(); }
  });
  // 7 bordür granit (karo = 1 m)
  makeTile(g, GT.kerb, (t, S) => {
    noiseFill(t, S, '#b4b2aa', 24, rand);
    t.fillStyle = 'rgba(50,50,48,0.7)'; t.fillRect(0, 0, 3, S);
  });
  // 8 ışık havuzu (doğrudan UV; sarmal değil)
  {
    const cx = (GT.pool % 4) * 256 + 128, cy = Math.floor(GT.pool / 4) * 256 + 128;
    const gr = g.createRadialGradient(cx, cy, 0, cx, cy, 124);
    gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.35, 'rgba(170,170,170,1)'); gr.addColorStop(0.75, 'rgba(40,40,40,1)'); gr.addColorStop(1, 'rgba(0,0,0,1)');
    g.fillStyle = '#000'; g.fillRect(cx - 128, cy - 128, 256, 256);
    g.fillStyle = gr; g.fillRect(cx - 128, cy - 128, 256, 256);
  }
  // 9 su
  makeTile(g, GT.water, (t, S) => {
    noiseFill(t, S, '#3c6a80', 20, rand, 4);
    t.strokeStyle = 'rgba(200,230,240,0.25)'; t.lineWidth = 2;
    for (let k = 0; k < 30; k++) { const x = rand() * S, y = rand() * S; wrapDraw(S, (dx, dy) => { t.beginPath(); t.arc(x + dx, y + dy, 6 + rand() * 14, 0.2, 1.4); t.stroke(); }); }
  });
  return finish(cv);
}

// ----------------------------------------------------------------------------- cephe
function windowTile(t, S, { wall, win, frameW = 5, x0, y0, x1, y1, shutters = false, lintel = false, balcony = false, mullion = true, arch = false }) {
  // duvar (açık renk: köşe rengiyle tonlanır)
  noiseFill(t, S, wall, 14, Math.random);
  if (balcony) { t.fillStyle = 'rgba(0,0,0,0.12)'; t.fillRect(0, S - 18, S, 18); t.fillStyle = '#d8d8d0'; t.fillRect(8, y1 + 6, S - 16, 10); }
  if (lintel) { t.fillStyle = 'rgba(255,255,255,0.7)'; t.fillRect(x0 - 10, y0 - 16, x1 - x0 + 20, 9); t.fillRect(x0 - 6, y1 + 2, x1 - x0 + 12, 6); }
  if (shutters) { t.fillStyle = '#5b6b4a'; t.fillRect(x0 - 26, y0, 22, y1 - y0); t.fillRect(x1 + 4, y0, 22, y1 - y0); }
  t.fillStyle = '#f2f0ea';
  if (arch) { t.beginPath(); t.moveTo(x0 - frameW, y1 + frameW); t.lineTo(x0 - frameW, y0 + 20); t.arc((x0 + x1) / 2, y0 + 20, (x1 - x0) / 2 + frameW, Math.PI, 0); t.lineTo(x1 + frameW, y1 + frameW); t.fill(); }
  else t.fillRect(x0 - frameW, y0 - frameW, x1 - x0 + frameW * 2, y1 - y0 + frameW * 2);
  const gr = t.createLinearGradient(0, y0, 0, y1);
  gr.addColorStop(0, win[0]); gr.addColorStop(1, win[1]);
  t.fillStyle = gr;
  if (arch) { t.beginPath(); t.moveTo(x0, y1); t.lineTo(x0, y0 + 20); t.arc((x0 + x1) / 2, y0 + 20, (x1 - x0) / 2, Math.PI, 0); t.lineTo(x1, y1); t.fill(); }
  else t.fillRect(x0, y0, x1 - x0, y1 - y0);
  if (mullion) { t.fillStyle = '#e8e6e0'; t.fillRect((x0 + x1) / 2 - 2, y0, 4, y1 - y0); t.fillRect(x0, y0 + (y1 - y0) * 0.33 - 2, x1 - x0, 4); }
}
function maskTile(t, S, { x0, y0, x1, y1, arch = false }) {
  t.fillStyle = '#000'; t.fillRect(0, 0, S, S);
  t.fillStyle = '#fff';
  if (arch) { t.beginPath(); t.moveTo(x0, y1); t.lineTo(x0, y0 + 20); t.arc((x0 + x1) / 2, y0 + 20, (x1 - x0) / 2, Math.PI, 0); t.lineTo(x1, y1); t.fill(); }
  else t.fillRect(x0, y0, x1 - x0, y1 - y0);
}

export function makeFacadeAtlas() {
  const cv = document.createElement('canvas');
  cv.width = cv.height = ATLAS.SIZE;
  const g = cv.getContext('2d');
  const rand = rng(23);
  const glass = ['#4a5a6a', '#1c242c'];
  const W0 = { x0: 52, y0: 58, x1: 172, y1: 150 };                           // panel blok penceresi
  const W1 = { x0: 74, y0: 40, x1: 150, y1: 160 };                           // şehir evi (uzun)
  const W2 = { x0: 70, y0: 66, x1: 154, y1: 150 };                           // ev
  const W3 = { x0: 14, y0: 70, x1: 210, y1: 218 };                           // dükkân vitrini
  const W4 = { x0: 80, y0: 30, x1: 144, y1: 170, arch: true };               // kilise
  makeTile(g, 0, (t, S) => {
    windowTile(t, S, { wall: '#e4e2dc', win: glass, ...W0, balcony: true });
    t.strokeStyle = 'rgba(80,80,80,0.45)'; t.lineWidth = 2; t.strokeRect(1, 1, S - 2, S - 2);   // panel derzleri
  });
  makeTile(g, 1, (t, S) => windowTile(t, S, { wall: '#f4f0e8', win: glass, ...W1, lintel: true, shutters: rand() < 2 }));
  makeTile(g, 2, (t, S) => windowTile(t, S, { wall: '#f6f2ea', win: glass, ...W2, frameW: 7 }));
  makeTile(g, 3, (t, S) => {
    windowTile(t, S, { wall: '#d8d4cc', win: ['#7a8a96', '#2a323a'], ...W3, mullion: false, frameW: 4 });
    t.fillStyle = '#7a2a22'; t.fillRect(0, 18, S, 34);   // tabela bandı
    t.fillStyle = 'rgba(255,240,200,0.85)'; for (let k = 0; k < 5; k++) t.fillRect(20 + k * 38, 28, 26, 14);
    t.fillStyle = '#3a2a20'; t.fillRect(S - 70, 90, 48, 128);   // kapı
  });
  for (const [i, w] of [[4, W0], [5, W1], [6, W2], [7, W3]]) makeTile(g, i, (t, S) => maskTile(t, S, w));
  // 8 kiremit
  makeTile(g, 8, (t, S) => {
    noiseFill(t, S, '#a24a2c', 20, rand);
    const rows = 7, cols = 7, h = S / rows, w = S / cols;
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const x = c * w + (r % 2 ? w / 2 : 0), y = r * h;
      const gr = t.createLinearGradient(0, y, 0, y + h);
      gr.addColorStop(0, 'rgba(255,170,130,0.25)'); gr.addColorStop(1, 'rgba(40,10,0,0.45)');
      t.fillStyle = gr;
      wrapDraw(S, (dx, dy) => { t.beginPath(); t.ellipse(x + w / 2 + dx, y + h * 0.55 + dy, w / 2 - 1, h * 0.55, 0, 0, Math.PI); t.fill(); });
    }
  });
  // 9 sac çatı (dikey nervürler)
  makeTile(g, 9, (t, S) => {
    noiseFill(t, S, '#9aa0a4', 12, rand);
    for (let x = 0; x < S; x += S / 8) { t.fillStyle = 'rgba(255,255,255,0.35)'; t.fillRect(x, 0, 3, S); t.fillStyle = 'rgba(0,0,0,0.25)'; t.fillRect(x + 3, 0, 3, S); }
  });
  // 10 düz çatı (bitüm + çakıl)
  makeTile(g, 10, (t, S) => noiseFill(t, S, '#5a5a58', 40, rand, 2));
  // 11 düz sıva
  makeTile(g, 11, (t, S) => noiseFill(t, S, '#efebe4', 12, rand, 2));
  // 12 kilise penceresi, 13 maskesi
  makeTile(g, 12, (t, S) => windowTile(t, S, { wall: '#f8f6f0', win: ['#5a6aa0', '#2a2a50'], ...W4, mullion: false, frameW: 8 }));
  makeTile(g, 13, (t, S) => maskTile(t, S, W4));
  // 14 kapı (ahşap)
  makeTile(g, 14, (t, S) => { noiseFill(t, S, '#efebe4', 12, rand, 2); t.fillStyle = '#5a3a24'; t.fillRect(70, 60, 84, 164); t.fillStyle = '#c8b070'; t.fillRect(136, 140, 8, 8); });
  // 15 boş maske
  makeTile(g, 15, (t, S) => { t.fillStyle = '#000'; t.fillRect(0, 0, S, S); });
  return finish(cv);
}

function finish(cv) {
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.flipY = false;
  t.anisotropy = 8;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.needsUpdate = true;
  return t;
}

/** atlasta karo uv dikdörtgeni (flipY=false: v aşağı) — doğrudan UV için */
export function tileRect(idx) {
  const { SIZE, CELL, PAD, CORE } = ATLAS;
  const cx = (idx % 4) * CELL + PAD, cy = Math.floor(idx / 4) * CELL + PAD;
  return [cx / SIZE, cy / SIZE, CORE / SIZE, CORE / SIZE];
}

// ----------------------------------------------------------------------------- gölgelendirici yamaları
const ATLAS_GLSL = /* glsl */`
attribute_placeholder
vec4 atlasTex(sampler2D t, float idx, vec2 uv, vec2 dx, vec2 dy, bool flipV) {
  vec2 cell = vec2(mod(idx, 4.0), floor(idx / 4.0 + 0.001));
  vec2 f = fract(uv);
  if (flipV) f.y = 1.0 - f.y;
  vec2 auv = (cell * ${ATLAS.CELL.toFixed(1)} + ${ATLAS.PAD.toFixed(1)} + f * ${ATLAS.CORE.toFixed(1)}) / ${ATLAS.SIZE.toFixed(1)};
  float k = ${(ATLAS.CORE / ATLAS.SIZE).toFixed(6)};
  return textureGrad(t, auv, dx * k, dy * k);
}
`;

/**
 * Zemin malzemesi: aTile = (karoA, karoB, karışım, -) — renk = mix(A, B, karışım) × köşe rengi.
 */
export function groundMaterial(tex, opts = {}) {
  const m = new THREE.MeshStandardMaterial({ map: tex, vertexColors: true, roughness: 0.95, metalness: 0, ...opts });
  m.onBeforeCompile = (sh) => {
    sh.vertexShader = 'attribute vec4 aTile;\nvarying vec4 vTile;\n' + sh.vertexShader.replace('#include <uv_vertex>', '#include <uv_vertex>\n vTile = aTile;');
    sh.fragmentShader = 'varying vec4 vTile;\n' + sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + ATLAS_GLSL.replace('attribute_placeholder', ''))
      .replace('#include <map_fragment>', `
      #ifdef USE_MAP
        vec2 gdx = dFdx(vMapUv), gdy = dFdy(vMapUv);
        vec4 tA = atlasTex(map, vTile.x, vMapUv, gdx, gdy, false);
        if (vTile.z > 0.001) tA = mix(tA, atlasTex(map, vTile.y, vMapUv, gdx, gdy, false), vTile.z);
        diffuseColor *= tA;
      #endif`);
  };
  m.customProgramCacheKey = () => 'astra-ground';
  return m;
}

/**
 * Cephe malzemesi: aTile = (cephe karosu, maske karosu|-1, tohum, -), aTint = duvar tonu.
 * Pencere (maske) tonlanmaz, daha parlak yansır ve gece rastgele yanar (uNight).
 */
export function facadeMaterial(tex, uniforms) {
  const m = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.9, metalness: 0 });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uNight = uniforms.uNight;
    sh.vertexShader = 'attribute vec4 aTile;\nattribute vec3 aTint;\nvarying vec4 vTile;\nvarying vec3 vTint;\n' + sh.vertexShader.replace('#include <uv_vertex>', '#include <uv_vertex>\n vTile = aTile; vTint = aTint;');
    sh.fragmentShader = 'varying vec4 vTile;\nvarying vec3 vTint;\nuniform float uNight;\n' + sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + ATLAS_GLSL.replace('attribute_placeholder', '') + `
      float winHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }`)
      .replace('#include <map_fragment>', `
        float winMask = 0.0;
      #ifdef USE_MAP
        vec2 gdx = dFdx(vMapUv), gdy = dFdy(vMapUv);
        vec4 tA = atlasTex(map, vTile.x, vMapUv, gdx, gdy, true);
        if (vTile.y >= 0.0) winMask = atlasTex(map, vTile.y, vMapUv, gdx, gdy, true).r;
        diffuseColor.rgb *= tA.rgb * mix(vTint, vec3(1.0), winMask);
      #endif`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = mix(roughnessFactor, 0.18, winMask);')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        float lit = step(0.58, winHash(floor(vMapUv) + vTile.z));
        totalEmissiveRadiance += winMask * lit * uNight * vec3(1.0, 0.72, 0.42) * 1.4;`);
  };
  m.customProgramCacheKey = () => 'astra-facade';
  return m;
}

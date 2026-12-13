// Şehir ve arazi yerleşimi (saf veri; three.js kullanmaz).
// Koordinatlar dünya-yereli three.js düzleminde: +X doğu, +Z güney, ileri (kuzey) = -Z, yükseklik +Y (metre).
// Araç (0,0)'da, otoparkta, kuzeye (-Z) bakarak başlar.
//
// İçerik:
//  - kasaba: ~640×640 m, 6×6 cadde ızgarası, 7×7 ada, bir göbekli kavşak, otopark, park, kilise
//  - arazi: 257×257 köşeli yükseklik alanı (5 m), kasaba dışında tepeler; batıda tepeye çıkan toprak yol
//  - zemin sorgusu groundAt(x,z): teker temas noktaları için (kaldırım, rampa, kasis, çukur dahil)
//  - çarpışma: uzamsal karma (spatial hash) ile kutu/daire engeller
import { rng, fbm, smoothstep, clamp } from './noise.js';

export const W = {
  SIZE: 1280, N: 257, CELL: 5,          // arazi ızgarası (en fazla 257×257 köşe)
  TOWN: 320,                            // kasaba yarı genişliği
  SLOPE: -0.012,                        // kasaba düzlemi: batıya doğru hafif yokuş (%1,2)
  ROADS: [-225, -135, -45, 45, 135, 225],
  ROAD_HW: 3.5,                         // asfalt yarı genişliği (2 şerit × 3,5 m)
  WALK: 3,                              // kaldırım genişliği
  KERB: 0.15,                           // bordür yüksekliği
  RB: { x: 135, z: -135, island: 9, ring: 17, mark: 13, chamfer: 26 },   // göbekli kavşak
  BUMPY: { z: 45, x0: -131.5, x1: -48.5 },                               // kasis ve çukurlu cadde
  DIRT_HW: 3.2,                         // toprak yol yarı genişliği
  DIRT_LIFT: 0.06,                      // toprak yol şeridinin araziden yüksekliği
  EDGE: 625,                            // dünyanın sınırı (çarpışma)
  CAR: { hl: 2.15, hw: 0.86, cz: -0.02 },   // araç izdüşümü (yarı uzunluk/genişlik, merkez z)
};

// --------------------------------------------------------------------------------------------
// Adalar
// --------------------------------------------------------------------------------------------
const EDGES = [-W.TOWN, ...W.ROADS, W.TOWN];

function blockKind(i, j) {
  if (i === 3 && j === 3) return 'lot';
  if (i === 2 && j === 3) return 'park';
  if (i === 3 && j === 2) return 'church';
  const r = Math.max(Math.abs(i - 3), Math.abs(j - 3));
  return r === 1 ? 'bloc' : r === 2 ? 'town' : 'house';
}

export function makeBlocks() {
  const blocks = [];
  for (let i = 0; i < 7; i++) {
    for (let j = 0; j < 7; j++) {
      const x0 = EDGES[i] + (i > 0 ? W.ROAD_HW : 0), x1 = EDGES[i + 1] - (i < 6 ? W.ROAD_HW : 0);
      const z0 = EDGES[j] + (j > 0 ? W.ROAD_HW : 0), z1 = EDGES[j + 1] - (j < 6 ? W.ROAD_HW : 0);
      const b = { i, j, x0, x1, z0, z1, kind: blockKind(i, j), chamfer: null, driveways: [] };
      if ((i === 4 || i === 5) && (j === 1 || j === 2)) b.chamfer = { x: W.RB.x, z: W.RB.z, c: W.RB.chamfer };
      if (b.kind === 'lot') {
        // kuzey ve güney kenarında rampalı giriş (bordür alçaltılmış)
        b.driveways.push({ edge: 'N', a: -6, b: 6, len: 2.2 }, { edge: 'S', a: -6, b: 6, len: 2.2 });
      }
      blocks.push(b);
    }
  }
  return blocks;
}

/** Adanın dış çokgeni (saat yönünün tersi, x-z düzleminde), pah ve giriş çentikleri dahil */
export function blockPolygon(b, inset = 0) {
  const x0 = b.x0 + inset, x1 = b.x1 - inset, z0 = b.z0 + inset, z1 = b.z1 - inset;
  let pts = [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
  if (b.chamfer) {
    // köşeyi L1 mesafesi c(+inset) çizgisiyle kes
    const { x: cx, z: cz } = b.chamfer, c = b.chamfer.c + inset * Math.SQRT2;
    const out = [];
    for (let k = 0; k < 4; k++) {
      const p = pts[k], q = pts[(k + 1) % 4];
      const inP = Math.abs(p[0] - cx) + Math.abs(p[1] - cz) < c;
      if (!inP) out.push(p);
      // kenar boyunca kesişim
      const f = (t) => Math.abs(p[0] + (q[0] - p[0]) * t - cx) + Math.abs(p[1] + (q[1] - p[1]) * t - cz) - c;
      const fp = f(0), fq = f(1);
      if ((fp < 0) !== (fq < 0)) {
        let lo = 0, hi = 1;
        for (let n = 0; n < 40; n++) { const m = (lo + hi) / 2; if ((f(m) < 0) === (fp < 0)) lo = m; else hi = m; }
        const t = (lo + hi) / 2;
        out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]);
      }
    }
    pts = out;
  }
  return pts;
}

function inChamfer(b, x, z, extra = 0) {
  return b.chamfer && Math.abs(x - b.chamfer.x) + Math.abs(z - b.chamfer.z) < b.chamfer.c + extra;
}

/** Giriş rampası dikdörtgeni ve yükseklik fonksiyonu */
export function drivewayRect(b, d) {
  if (d.edge === 'N') return { x0: d.a, x1: d.b, z0: b.z0, z1: b.z0 + W.WALK, ramp: (x, z) => W.KERB * clamp((z - b.z0) / d.len, 0, 1) };
  if (d.edge === 'S') return { x0: d.a, x1: d.b, z0: b.z1 - W.WALK, z1: b.z1, ramp: (x, z) => W.KERB * clamp((b.z1 - z) / d.len, 0, 1) };
  return null;
}

// --------------------------------------------------------------------------------------------
// Binalar
// --------------------------------------------------------------------------------------------
const TINT_WARM = [[0.96, 0.86, 0.62], [0.93, 0.76, 0.66], [0.98, 0.93, 0.78], [0.82, 0.88, 0.70], [0.95, 0.80, 0.55], [0.99, 0.97, 0.92], [0.90, 0.70, 0.60]];
const TINT_COOL = [[0.80, 0.82, 0.84], [0.74, 0.80, 0.86], [0.88, 0.86, 0.80], [0.70, 0.72, 0.74], [0.84, 0.88, 0.90], [0.92, 0.90, 0.86]];
const KIND = {
  bloc: { d: [11, 13], w: [24, 40], fl: [4, 5], sb: [3, 6], gap: [8, 14], style: 0, roof: ['flat'], shop: 0.5, tints: TINT_COOL, reserve: 20 },
  town: { d: [10, 13], w: [9, 16], fl: [2, 3], sb: [0, 0.5], gap: [0, 1.5], style: 1, roof: ['hip', 'gable', 'gable'], shop: 0.3, tints: TINT_WARM, reserve: 15 },
  house: { d: [8, 10], w: [8, 12], fl: [1, 2], sb: [4, 7], gap: [7, 14], style: 2, roof: ['gable', 'hip'], shop: 0, tints: TINT_WARM, reserve: 18 },
};

export function makeBuildings(blocks, rand) {
  const out = [];
  const R = (a) => a[0] + (a[1] - a[0]) * rand();
  const pick = (a) => a[Math.floor(rand() * a.length)];
  for (const b of blocks) {
    const P = KIND[b.kind];
    if (!P) continue;
    const ix0 = b.x0 + W.WALK, ix1 = b.x1 - W.WALK, iz0 = b.z0 + W.WALK, iz1 = b.z1 - W.WALK;
    const placed = [];
    const ok = (r) => {
      if (r.x0 < ix0 - 1e-6 || r.x1 > ix1 + 1e-6 || r.z0 < iz0 - 1e-6 || r.z1 > iz1 + 1e-6) return false;
      for (const [x, z] of [[r.x0, r.z0], [r.x1, r.z0], [r.x0, r.z1], [r.x1, r.z1]]) if (inChamfer(b, x, z, 6)) return false;
      for (const q of placed) if (r.x0 < q.x1 - 0.05 && r.x1 > q.x0 + 0.05 && r.z0 < q.z1 - 0.05 && r.z1 > q.z0 + 0.05) return false;
      return true;
    };
    const add = (r, front) => {
      if (!ok(r)) return false;
      const floors = Math.round(R(P.fl));
      const bld = {
        ...r, front, floors, fh: 3.0, style: P.style,
        roof: pick(P.roof), roofTile: rand() < 0.75 ? 'tiles' : 'tin',
        tint: pick(P.tints), shop: rand() < P.shop && (b.kind !== 'house'), seed: rand() * 1000, kind: b.kind,
      };
      if (bld.roof === 'flat') bld.roofTile = 'flat';
      placed.push(bld); out.push(bld);
      return true;
    };
    // kuzey/güney cepheleri boyunca
    for (const edge of ['N', 'S', 'W', 'E']) {
      const along = edge === 'N' || edge === 'S';
      const lo = along ? ix0 : iz0 + P.reserve, hi = along ? ix1 : iz1 - P.reserve;
      let t = lo + rand() * 2;
      while (t < hi - P.w[0] * 0.8) {
        let w = R(P.w);
        if (t + w > hi) w = hi - t;
        if (w < P.w[0] * 0.75) break;
        const d = R(P.d), sb = R(P.sb);
        let r;
        if (edge === 'N') r = { x0: t, x1: t + w, z0: iz0 + sb, z1: iz0 + sb + d };
        else if (edge === 'S') r = { x0: t, x1: t + w, z0: iz1 - sb - d, z1: iz1 - sb };
        else if (edge === 'W') r = { x0: ix0 + sb, x1: ix0 + sb + d, z0: t, z1: t + w };
        else r = { x0: ix1 - sb - d, x1: ix1 - sb, z0: t, z1: t + w };
        add(r, edge);
        t += w + R(P.gap);
      }
    }
    b.buildings = placed;
  }
  return out;
}

// --------------------------------------------------------------------------------------------
// Toprak yol (batıdaki tepeye çıkan döngü): kasabadan z=-135'te çıkar, z=-225'ten döner
// --------------------------------------------------------------------------------------------
export const HILL = { x: -470, z: -300, h: 32, s: 95 };
const DIRT_PTS = [
  [-318, -135], [-360, -131], [-410, -127], [-460, -140], [-505, -170], [-545, -215], [-565, -270], [-555, -330],
  [-520, -375], [-470, -388], [-430, -366], [-405, -330], [-394, -290], [-375, -256], [-346, -233], [-318, -225],
];

function catmull(pts, step) {
  const out = [];
  const P = (i) => pts[clamp(i, 0, pts.length - 1)];
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2);
    const len = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
    const n = Math.max(2, Math.ceil(len / step));
    for (let k = 0; k < n; k++) {
      const t = k / n, t2 = t * t, t3 = t2 * t;
      const f = (a, b, c, d) => 0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3);
      out.push([f(p0[0], p1[0], p2[0], p3[0]), f(p0[1], p1[1], p2[1], p3[1])]);
    }
  }
  out.push(pts[pts.length - 1]);
  return out;
}

// --------------------------------------------------------------------------------------------
// Arazi yüksekliği
// --------------------------------------------------------------------------------------------
/** kasaba dışı ham arazi (yol düzleştirmesi öncesi) */
export function rawTerrain(x, z) {
  const base = W.SLOPE * x;
  const dx = Math.max(Math.abs(x) - W.TOWN, 0), dz = Math.max(Math.abs(z) - W.TOWN, 0);
  const d = Math.hypot(dx, dz);
  if (d <= 0) return base;
  const t = smoothstep(0, 140, d);
  const n = fbm(x / 260, z / 260, { oct: 4, seed: 3 }) * 22 + fbm(x / 55, z / 55, { oct: 3, seed: 9 }) * 2.2;
  const hill = HILL.h * Math.exp(-((x - HILL.x) ** 2 + (z - HILL.z) ** 2) / (2 * HILL.s * HILL.s)) * smoothstep(0, 90, d);
  const rim = 34 * smoothstep(520, 640, Math.max(Math.abs(x), Math.abs(z)));
  return base + t * (n + 9 * t) + hill + rim;
}

// --------------------------------------------------------------------------------------------
// Dünya: tüm yerleşim ve sorgular
// --------------------------------------------------------------------------------------------
export class Layout {
  constructor(seed = 2003) {
    const rand = (this.rand = rng(seed));
    this.blocks = makeBlocks();
    this.buildings = makeBuildings(this.blocks, rand);
    this._dirtRoad();
    this._terrain();
    this._props(rand);
    this._colliders();
  }

  // ---------------------------------------------------------------- toprak yol
  _dirtRoad() {
    const pts = catmull(DIRT_PTS, 2);
    const n = pts.length;
    const s = new Float32Array(n), h = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      if (i) s[i] = s[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
      h[i] = rawTerrain(pts[i][0], pts[i][1]);
    }
    // profil yumuşatma (uçlar kasaba düzlemine bağlı kalır)
    const a = Float32Array.from(h);
    for (let pass = 0; pass < 6; pass++) {
      const b = Float32Array.from(a);
      for (let i = 1; i < n - 1; i++) {
        let sum = 0, cnt = 0;
        for (let k = -6; k <= 6; k++) { const j = clamp(i + k, 0, n - 1); sum += a[j]; cnt++; }
        b[i] = sum / cnt;
      }
      b[0] = h[0]; b[n - 1] = h[n - 1];
      a.set(b);
    }
    // eğim sınırı (yarma/dolgu): |eğim| ≤ %11
    const g = 0.11;
    for (let it = 0; it < 4; it++) {
      a[0] = h[0]; a[n - 1] = h[n - 1];
      for (let i = 1; i < n - 1; i++) { const ds = s[i] - s[i - 1]; a[i] = clamp(a[i], a[i - 1] - g * ds, a[i - 1] + g * ds); }
      for (let i = n - 2; i >= 1; i--) { const ds = s[i + 1] - s[i]; a[i] = clamp(a[i], a[i + 1] - g * ds, a[i + 1] + g * ds); }
    }
    for (let pass = 0; pass < 2; pass++) {
      const b = Float32Array.from(a);
      for (let i = 2; i < n - 2; i++) b[i] = (a[i - 2] + a[i - 1] + a[i] + a[i + 1] + a[i + 2]) / 5;
      a.set(b);
    }
    this.dirt = { pts, s, h: a, len: s[n - 1] };
    // parça karması (20 m hücre)
    const H = new Map();
    const C = 20;
    for (let i = 0; i < n - 1; i++) {
      const [x0, z0] = pts[i], [x1, z1] = pts[i + 1];
      const r = 20;
      for (let cx = Math.floor((Math.min(x0, x1) - r) / C); cx <= Math.floor((Math.max(x0, x1) + r) / C); cx++) {
        for (let cz = Math.floor((Math.min(z0, z1) - r) / C); cz <= Math.floor((Math.max(z0, z1) + r) / C); cz++) {
          const k = cx * 4096 + cz;
          if (!H.has(k)) H.set(k, []);
          H.get(k).push(i);
        }
      }
    }
    this.dirt.hash = H;
    this.dirt.C = C;
  }

  /** toprak yola en yakın nokta: {dist, h, s, i} (20 m'den uzaksa null) */
  dirtNearest(x, z) {
    const D = this.dirt;
    const segs = D.hash.get(Math.floor(x / D.C) * 4096 + Math.floor(z / D.C));
    if (!segs) return null;
    let best = null;
    for (const i of segs) {
      const [x0, z0] = D.pts[i], [x1, z1] = D.pts[i + 1];
      const ex = x1 - x0, ez = z1 - z0, L2 = ex * ex + ez * ez || 1;
      const t = clamp(((x - x0) * ex + (z - z0) * ez) / L2, 0, 1);
      const px = x0 + ex * t, pz = z0 + ez * t;
      const d = Math.hypot(x - px, z - pz);
      if (!best || d < best.dist) best = { dist: d, h: D.h[i] + (D.h[i + 1] - D.h[i]) * t, s: D.s[i] + (D.s[i + 1] - D.s[i]) * t, i };
    }
    return best;
  }

  // ---------------------------------------------------------------- arazi ızgarası
  _terrain() {
    const { N, SIZE, CELL, TOWN, SLOPE } = W;
    const H = (this.heights = new Float32Array(N * N));
    const half = SIZE / 2;
    for (let j = 0; j < N; j++) {
      const z = -half + j * CELL;
      for (let i = 0; i < N; i++) {
        const x = -half + i * CELL;
        const ax = Math.abs(x), az = Math.abs(z);
        let y;
        if (ax < TOWN - 1e-6 && az < TOWN - 1e-6) y = SLOPE * x - 0.4;           // kasaba düzleminin altında
        else if (ax <= TOWN + 1e-6 && az <= TOWN + 1e-6) y = SLOPE * x;           // kenar: düzleme eşit
        else {
          y = rawTerrain(x, z);
          const r = this.dirtNearest(x, z);
          if (r) {
            const w = 1 - smoothstep(W.DIRT_HW + 2.5, W.DIRT_HW + 13, r.dist);
            y += (r.h - y) * w;
          }
        }
        H[j * N + i] = y;
      }
    }
  }

  /** ızgara yüksekliği (mesh üçgenleriyle aynı enterpolasyon) */
  terrainAt(x, z) {
    const { N, SIZE, CELL } = W;
    const half = SIZE / 2;
    const gx = clamp((x + half) / CELL, 0, N - 1.0001), gz = clamp((z + half) / CELL, 0, N - 1.0001);
    const i = Math.floor(gx), j = Math.floor(gz), fx = gx - i, fz = gz - j;
    const H = this.heights;
    const a = H[j * N + i], c = H[j * N + i + 1], b = H[(j + 1) * N + i], d = H[(j + 1) * N + i + 1];
    if (fx + fz <= 1) return a + (c - a) * fx + (b - a) * fz;
    return d + (b - d) * (1 - fx) + (c - d) * (1 - fz);
  }

  // ---------------------------------------------------------------- kasaba zemini
  blockAt(x, z) {
    const find = (v) => {
      for (let i = 0; i < 7; i++) {
        const lo = EDGES[i] + (i > 0 ? W.ROAD_HW : 0), hi = EDGES[i + 1] - (i < 6 ? W.ROAD_HW : 0);
        if (v >= lo && v <= hi) return i;
      }
      return -1;
    };
    const i = find(x), j = find(z);
    if (i < 0 || j < 0) return null;
    const b = this.blocks[i * 7 + j];
    if (inChamfer(b, x, z)) return null;
    return b;
  }

  /** kasaba düzlemi üzerindeki yerel yükseklik (asfalt = 0) */
  townY(x, z) {
    const RB = W.RB;
    const rr = Math.hypot(x - RB.x, z - RB.z);
    if (rr < RB.island) return 0.22;
    const b = this.blockAt(x, z);
    if (b) {
      for (const d of b.driveways) {
        const r = drivewayRect(b, d);
        if (x >= r.x0 && x <= r.x1 && z >= r.z0 && z <= r.z1) return r.ramp(x, z);
      }
      return W.KERB;
    }
    let y = 0;
    const B = W.BUMPY;
    if (Math.abs(z - B.z) < W.ROAD_HW && x > B.x0 && x < B.x1) {
      for (const bx of this.bumps) { const u = Math.abs(x - bx); if (u < 1.5) y += 0.075 * Math.cos((u / 1.5) * Math.PI / 2) ** 2; }
      for (const p of this.potholes) {
        const d = Math.hypot(x - p.x, z - p.z);
        if (d < p.r) y -= p.depth * Math.cos((d / p.r) * Math.PI / 2) ** 2;
      }
    }
    return y;
  }

  /** teker temas yüksekliği (dünya) */
  groundAt(x, z) {
    if (Math.abs(x) <= W.TOWN && Math.abs(z) <= W.TOWN) return W.SLOPE * x + this.townY(x, z);
    const r = this.dirtNearest(x, z);
    if (r && r.dist < W.DIRT_HW + 0.2) return r.h + W.DIRT_LIFT;
    return this.terrainAt(x, z);
  }

  /** zemin türü (ses/toz yok; yalnız gösterge için) */
  surfaceAt(x, z) {
    if (Math.abs(x) <= W.TOWN && Math.abs(z) <= W.TOWN) return this.blockAt(x, z) ? 'kaldırım' : 'asfalt';
    const r = this.dirtNearest(x, z);
    return r && r.dist < W.DIRT_HW + 0.2 ? 'toprak yol' : 'arazi';
  }

  // ---------------------------------------------------------------- donatılar
  _props(rand) {
    const R = (a, b) => a + (b - a) * rand();
    const nearRoadCross = (v, m) => W.ROADS.some((r) => Math.abs(v - r) < m);
    const nearRB = (x, z, m) => Math.hypot(x - W.RB.x, z - W.RB.z) < m;
    const inBuilding = (x, z, m = 0) => this.buildings.some((b) => x > b.x0 - m && x < b.x1 + m && z > b.z0 - m && z < b.z1 + m);
    const nearDriveway = (x, z) => this.blocks.some((b) => b.driveways.some((d) => { const r = drivewayRect(b, d); return x > r.x0 - 3 && x < r.x1 + 3 && z > r.z0 - 3 && z < r.z1 + 3; }));

    // --- sokak lambaları: her cadde boyunca 32 m'de bir, karşılıklı kaydırmalı
    const lamps = (this.lamps = []);
    const off = W.ROAD_HW + 0.55;
    for (const r of W.ROADS) {
      for (let k = 0, t = -W.TOWN + 12; t < W.TOWN - 8; t += 32, k++) {
        if (nearRoadCross(t, 10)) continue;
        const side = k % 2 ? 1 : -1;
        // doğu-batı caddesi (z = r)
        let x = t, z = r + side * off;
        if (!nearRB(x, z, 24) && !nearDriveway(x, z)) lamps.push({ x, z, ax: 0, az: -side });
        // kuzey-güney caddesi (x = r)
        x = r + side * off; z = t + 16;
        if (z < W.TOWN - 8 && !nearRoadCross(z, 10) && !nearRB(x, z, 24) && !nearDriveway(x, z)) lamps.push({ x, z, ax: -side, az: 0 });
      }
    }
    // göbekli kavşak çevresi
    for (let k = 0; k < 4; k++) {
      const a = Math.PI / 4 + k * Math.PI / 2, rr = W.RB.ring + 4.5;
      lamps.push({ x: W.RB.x + Math.cos(a) * rr, z: W.RB.z + Math.sin(a) * rr, ax: -Math.cos(a), az: -Math.sin(a) });
    }

    // --- ağaçlar
    const trees = (this.trees = []);
    const tree = (x, z, s = 1, type = 0) => trees.push({ x, z, s, type, hue: rand() });
    // cadde ağaçları (iç halka caddeleri ve 135'ler boyunca), lamba aralarına
    for (const r of [-135, -45, 45, 135]) {
      for (let t = -W.TOWN + 28; t < W.TOWN - 10; t += 16) {
        if (nearRoadCross(t, 12)) continue;
        for (const side of [-1, 1]) {
          const o = W.ROAD_HW + 1.9;
          const pts = [[t, r + side * o], [r + side * o, t]];
          for (const [x, z] of pts) {
            if (nearRB(x, z, 26) || nearDriveway(x, z) || lamps.some((l) => Math.hypot(l.x - x, l.z - z) < 5)) continue;
            if (Math.abs(z - W.BUMPY.z) < 6 && x > W.BUMPY.x0 && x < W.BUMPY.x1 && rand() < 0.5) continue;
            if (rand() < 0.72) tree(x, z, R(0.8, 1.1), 0);
          }
        }
      }
    }
    // ada içleri
    for (const b of this.blocks) {
      const ix0 = b.x0 + W.WALK + 2, ix1 = b.x1 - W.WALK - 2, iz0 = b.z0 + W.WALK + 2, iz1 = b.z1 - W.WALK - 2;
      const n = { bloc: 10, town: 6, house: 12, park: 0, lot: 0, church: 8 }[b.kind] || 0;
      for (let k = 0, tries = 0; k < n && tries < n * 8; tries++) {
        const x = R(ix0, ix1), z = R(iz0, iz1);
        if (inBuilding(x, z, 2.5) || inChamfer(b, x, z, 4)) continue;
        if (b.kind === 'church' && Math.abs(x) < 12 && z > -110 && z < -72) continue;
        tree(x, z, R(0.8, 1.3), b.kind === 'house' && rand() < 0.3 ? 1 : 0); k++;
      }
    }
    // park: patikalar (artı biçimli) dışında sık ağaç, ortada çeşme
    this.church = { x: 0, z: -94, nave: [10, 20, 9], tower: [6, 6, 15] };
    this.church.towerZ = this.church.z + this.church.nave[1] / 2 + this.church.tower[1] / 2 - 0.5;
    const park = this.blocks.find((b) => b.kind === 'park');
    this.park = { cx: (park.x0 + park.x1) / 2, cz: (park.z0 + park.z1) / 2, b: park, fountainR: 4.2 };
    for (let k = 0, tries = 0; k < 46 && tries < 600; tries++) {
      const x = R(park.x0 + 5, park.x1 - 5), z = R(park.z0 + 5, park.z1 - 5);
      const dx = x - this.park.cx, dz = z - this.park.cz;
      if (Math.abs(dx) < 4.5 || Math.abs(dz) < 4.5 || Math.hypot(dx, dz) < 13) continue;
      if (trees.some((t) => Math.hypot(t.x - x, t.z - z) < 5)) continue;
      tree(x, z, R(0.9, 1.5), rand() < 0.25 ? 1 : 0); k++;
    }
    // otopark kenarları
    for (let z = -32; z <= 32; z += 8) for (const x of [-33, 33]) tree(x, z, R(0.8, 1.0), 0);
    // kasaba dışı: tepelerde seyrek ağaçlar (çoğu iğne yapraklı), toprak yoldan uzak
    for (let k = 0, tries = 0; k < 900 && tries < 6000; tries++) {
      const x = R(-610, 610), z = R(-610, 610);
      const d = Math.max(Math.abs(x), Math.abs(z)) - W.TOWN;
      if (d < 14) continue;
      const dn = this.dirtNearest(x, z);
      if (dn && dn.dist < W.DIRT_HW + 5) continue;
      if (fbm(x / 90, z / 90, { oct: 2, seed: 41 }) < -0.05) continue;   // açıklıklar
      if (W.ROADS.some((r) => Math.abs(z - r) < 8 && Math.abs(x) < W.TOWN + 40) || W.ROADS.some((r) => Math.abs(x - r) < 8 && Math.abs(z) < W.TOWN + 40)) continue;
      tree(x, z, R(0.9, 1.6), rand() < 0.65 ? 1 : 0); k++;
    }

    // --- park edilmiş araçlar: otopark cepleri (%40) ve bahçeler
    const cars = (this.cars = []);
    for (const [xa, xb, faceX] of [[-11, -6, 1], [-16, -11, -1], [6, 11, -1], [11, 16, 1]]) {
      for (let z = -27.5; z <= 27.5; z += 2.6) {
        if (rand() < 0.42) cars.push({ x: (xa + xb) / 2, z, yaw: faceX > 0 ? -Math.PI / 2 : Math.PI / 2, hue: rand(), lot: true });
      }
    }
    this.stalls = [];
    for (const xa of [-16, -11, -6, 6, 11, 16]) this.stalls.push({ x: xa, z0: -28.8, z1: 28.8, along: 'z' });
    for (const [xa, xb] of [[-16, -6], [6, 16]]) for (let z = -28.8; z <= 28.9; z += 2.6) this.stalls.push({ x0: xa, x1: xb, z, along: 'x' });
    for (const b of this.blocks) {
      if (b.kind !== 'house') continue;
      for (const bl of b.buildings || []) {
        if (rand() > 0.22) continue;
        // evin yanında, bahçe yolunda
        const x = bl.x1 + 2.6, yaw = 0;
        const z = bl.front === 'N' ? bl.z0 + 1.2 : bl.front === 'S' ? bl.z1 - 1.2 : NaN;
        if (!Number.isFinite(z) || x + 1.2 > b.x1 - W.WALK || z - 2.4 < b.z0 + W.WALK || z + 2.4 > b.z1 - W.WALK) continue;
        if ([[-1, -1], [1, -1], [-1, 1], [1, 1], [0, 0]].some(([u, v]) => inBuilding(x + u * 1.0, z + v * 2.3, 0.3))) continue;
        if (trees.some((t) => Math.abs(t.x - x) < 1.6 && Math.abs(t.z - z) < 3)) continue;
        cars.push({ x, z, yaw, hue: rand() });
      }
    }

    // --- trafik işaretleri: ara yol kollarında DUR / YOL VER, kavşakta ada işareti, otoparkta P
    const signs = (this.signs = []);
    for (const rx of W.ROADS) {
      for (const rz of W.ROADS) {
        if (rx === W.RB.x && rz === W.RB.z) continue;
        const type = Math.abs(rx) + Math.abs(rz) < 200 ? 'stop' : 'yield';
        // kuzey-güney caddesinden gelen araçlar için (sağ taraf)
        signs.push({ x: rx - (W.ROAD_HW + 0.9), z: rz - 9, type, fx: 0, fz: -1 });
        signs.push({ x: rx + (W.ROAD_HW + 0.9), z: rz + 9, type, fx: 0, fz: 1 });
      }
    }
    for (const [dx, dz] of [[0, -1], [0, 1], [-1, 0], [1, 0]]) {
      // göbekli kavşağa yaklaşan kol (merkezden d yönünde); araç -d yönünde gelir, sağı = (dz, -dx)
      const o = W.RB.ring + 9, sd = W.ROAD_HW + 0.9;
      signs.push({ x: W.RB.x + dx * o + dz * sd, z: W.RB.z + dz * o - dx * sd, type: 'roundabout', fx: dx, fz: dz });
    }
    signs.push({ x: 8.2, z: -40, type: 'parking', fx: 0, fz: -1 }, { x: -8.2, z: 40, type: 'parking', fx: 0, fz: 1 });

    // --- kasis ve çukurlar
    this.bumps = [-112, -70];
    this.potholes = [];
    for (let k = 0; k < 16; k++) {
      const x = R(W.BUMPY.x0 + 6, W.BUMPY.x1 - 6);
      if (this.bumps.some((b) => Math.abs(b - x) < 4)) continue;
      this.potholes.push({ x, z: W.BUMPY.z + R(-2.6, 2.6), r: R(0.45, 0.95), depth: R(0.05, 0.1) });
    }
  }

  // ---------------------------------------------------------------- çarpışma
  _colliders() {
    const hash = (this.hash = new SpatialHash(16));
    for (const b of this.buildings) hash.add(boxObs((b.x0 + b.x1) / 2, (b.z0 + b.z1) / 2, (b.x1 - b.x0) / 2, (b.z1 - b.z0) / 2, 0, 'bina'));
    for (const t of this.trees) hash.add({ t: 'c', x: t.x, z: t.z, r: 0.32 * t.s + 0.1, what: 'ağaç' });
    for (const l of this.lamps) hash.add({ t: 'c', x: l.x, z: l.z, r: 0.16, what: 'sokak lambası' });
    for (const s of this.signs) hash.add({ t: 'c', x: s.x, z: s.z, r: 0.09, what: 'trafik işareti' });
    for (const c of this.cars) hash.add(boxObs(c.x, c.z, 0.86, 2.12, c.yaw, 'park etmiş araç'));
    hash.add({ t: 'c', x: this.park.cx, z: this.park.cz, r: this.park.fountainR, what: 'çeşme' });
    hash.add({ t: 'c', x: W.RB.x, z: W.RB.z, r: 2.3, what: 'anıt' });
    // kilise: nef (kuzey-güney) ve güneyde, otoparka bakan çan kulesi
    const C = this.church;
    hash.add(boxObs(C.x, C.z, C.nave[0] / 2, C.nave[1] / 2, 0, 'kilise'));
    hash.add(boxObs(C.x, C.towerZ, C.tower[0] / 2, C.tower[1] / 2, 0, 'kilise kulesi'));
  }

  /**
   * Araç izdüşümü (merkez px,pz; yön h — drivetrain heading: ileri = (-sin h, -cos h)) engellere değiyor mu?
   * Değiyorsa engel kaydı, değmiyorsa null.
   */
  collideCar(px, pz, h) {
    const { hl, hw, cz } = W.CAR;
    const c = Math.cos(h), s = Math.sin(h);
    // araç yerel z ekseni (geri) dünyada (s, c); sağ (c, -s)
    const cx = px + cz * s, czw = pz + cz * c;
    if (Math.abs(cx) > W.EDGE || Math.abs(czw) > W.EDGE) return { what: 'dünyanın sınırı' };
    const car = { t: 'b', x: cx, z: czw, hx: hw, hz: hl, ux: c, uz: -s, vx: s, vz: c };
    const r = Math.hypot(hl, hw);
    return this.hash.query(cx - r, czw - r, cx + r, czw + r, (o) => (o.t === 'c' ? obbCircle(car, o) : obbObb(car, o)));
  }
}

function boxObs(x, z, hx, hz, yaw, what) {
  // yaw: three Y dönüşü; yerel x ekseni dünyada (cos, -sin), yerel z ekseni (sin, cos)
  const c = Math.cos(yaw), s = Math.sin(yaw);
  return { t: 'b', x, z, hx, hz, ux: c, uz: -s, vx: s, vz: c, what };
}

function obbCircle(b, o) {
  const dx = o.x - b.x, dz = o.z - b.z;
  const lu = dx * b.ux + dz * b.uz, lv = dx * b.vx + dz * b.vz;
  const qu = clamp(lu, -b.hx, b.hx), qv = clamp(lv, -b.hz, b.hz);
  return (lu - qu) ** 2 + (lv - qv) ** 2 < o.r * o.r;
}

function obbObb(a, b) {
  const dx = b.x - a.x, dz = b.z - a.z;
  for (const [ax, az] of [[a.ux, a.uz], [a.vx, a.vz], [b.ux, b.uz], [b.vx, b.vz]]) {
    const ra = a.hx * Math.abs(a.ux * ax + a.uz * az) + a.hz * Math.abs(a.vx * ax + a.vz * az);
    const rb = b.hx * Math.abs(b.ux * ax + b.uz * az) + b.hz * Math.abs(b.vx * ax + b.vz * az);
    if (Math.abs(dx * ax + dz * az) > ra + rb) return false;
  }
  return true;
}

/** Basit uzamsal karma: hücre → engel listesi */
export class SpatialHash {
  constructor(cell = 16) { this.C = cell; this.m = new Map(); this.stamp = 0; this.count = 0; }
  _k(i, j) { return i * 65536 + j; }
  add(o) {
    const C = this.C;
    let x0, x1, z0, z1;
    if (o.t === 'c') { x0 = o.x - o.r; x1 = o.x + o.r; z0 = o.z - o.r; z1 = o.z + o.r; }
    else {
      const ex = Math.abs(o.ux) * o.hx + Math.abs(o.vx) * o.hz, ez = Math.abs(o.uz) * o.hx + Math.abs(o.vz) * o.hz;
      x0 = o.x - ex; x1 = o.x + ex; z0 = o.z - ez; z1 = o.z + ez;
    }
    o._s = 0;
    for (let i = Math.floor(x0 / C); i <= Math.floor(x1 / C); i++) {
      for (let j = Math.floor(z0 / C); j <= Math.floor(z1 / C); j++) {
        const k = this._k(i, j);
        let l = this.m.get(k);
        if (!l) this.m.set(k, (l = []));
        l.push(o);
      }
    }
    this.count++;
  }
  query(x0, z0, x1, z1, test) {
    const C = this.C, st = ++this.stamp;
    for (let i = Math.floor(x0 / C); i <= Math.floor(x1 / C); i++) {
      for (let j = Math.floor(z0 / C); j <= Math.floor(z1 / C); j++) {
        const l = this.m.get(this._k(i, j));
        if (!l) continue;
        for (const o of l) {
          if (o._s === st) continue;
          o._s = st;
          if (test(o)) return o;
        }
      }
    }
    return null;
  }
}

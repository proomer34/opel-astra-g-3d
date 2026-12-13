// Yerleşimden (layout.js) three.js nesneleri: kasaba zemini, çizgiler, binalar, arazi, toprak yol, donatılar.
// Bellek ilkeleri: tekrarlayan nesneler InstancedMesh; durağan parçalar malzeme başına tek birleşik geometri;
// iki tuval dokusu (atlas.js); GPU'ya yüklenen dizilerin JS kopyaları bırakılır (freeArrays).
import * as THREE from 'three';
import { W, blockPolygon, drivewayRect } from './layout.js';
import { GT, FT, tileRect } from './atlas.js';
import { fbm, smoothstep } from './noise.js';

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), _c = new THREE.Color();
const UP = new THREE.Vector3(0, 1, 0);

/** GPU'ya yüklendikten sonra JS dizisini bırak (sınır küresi önceden hesaplanır) */
export function freeArrays(geo) {
  geo.computeBoundingSphere();
  geo.computeBoundingBox();
  for (const k in geo.attributes) geo.attributes[k].onUpload(function () { this.array = null; });
  if (geo.index) geo.index.onUpload(function () { this.array = null; });
  return geo;
}

// --------------------------------------------------------------------------------------------
// Birleşik geometri kurucusu (indekssiz): position, normal, uv, aTile(4), renk(3)
// --------------------------------------------------------------------------------------------
class GB {
  constructor(colorName = 'color') { this.p = []; this.n = []; this.uv = []; this.t = []; this.c = []; this.colorName = colorName; }
  vert(x, y, z, nx, ny, nz, u, v, tile, col) {
    this.p.push(x, y, z); this.n.push(nx, ny, nz); this.uv.push(u, v);
    this.t.push(tile[0], tile[1] ?? 0, tile[2] ?? 0, tile[3] ?? 0); this.c.push(col[0], col[1], col[2]);
  }
  /** P: 4 nokta [x,y,z] (ön yüzden bakınca saat yönünün tersine), UV: 4 [u,v] */
  quad(P, UV, tile, col, out = null) {
    let [a, b, c, d] = P, [ua, ub, uc, ud] = UV;
    let n = _p.set(b[0] - a[0], b[1] - a[1], b[2] - a[2]).cross(_s.set(c[0] - a[0], c[1] - a[1], c[2] - a[2]));
    if (n.lengthSq() < 1e-12) n = _p.set(c[0] - a[0], c[1] - a[1], c[2] - a[2]).cross(_s.set(d[0] - a[0], d[1] - a[1], d[2] - a[2]));
    n.normalize();
    if (out && n.x * out[0] + n.y * out[1] + n.z * out[2] < 0) {
      // ters: sıralamayı aynala (u yönü dışarıdan soldan sağa kalsın)
      // ters yön: konumları aynala, UV'leri sırada tut (u dışarıdan soldan sağa)
      [a, b, c, d] = [b, a, d, c];
      n.negate();
    }
    const { x: nx, y: ny, z: nz } = n;
    for (const [p, u] of [[a, ua], [b, ub], [c, uc], [a, ua], [c, uc], [d, ud]]) this.vert(p[0], p[1], p[2], nx, ny, nz, u[0], u[1], tile, col);
  }
  tri(A, B, C, UV, tile, col, out = null) {
    let n = _p.set(B[0] - A[0], B[1] - A[1], B[2] - A[2]).cross(_s.set(C[0] - A[0], C[1] - A[1], C[2] - A[2])).normalize();
    let pts = [[A, UV[0]], [B, UV[1]], [C, UV[2]]];
    if (out && n.x * out[0] + n.y * out[1] + n.z * out[2] < 0) { pts = [pts[0], pts[2], pts[1]]; n.negate(); }
    for (const [p, u] of pts) this.vert(p[0], p[1], p[2], n.x, n.y, n.z, u[0], u[1], tile, col);
  }
  /** three geometrisi ekle (indekssiz hale getirilir); uvFn(x,y,z,nx,ny,nz) → [u,v] */
  geom(g, { matrix = null, tile = [0, 0, 0, 0], col = [1, 1, 1], uvFn = null, tileFn = null } = {}) {
    const ng = g.index ? g.toNonIndexed() : g;
    if (matrix) ng.applyMatrix4(matrix);
    if (!ng.attributes.normal) ng.computeVertexNormals();
    const P = ng.attributes.position, N = ng.attributes.normal, U = ng.attributes.uv;
    for (let i = 0; i < P.count; i++) {
      const x = P.getX(i), y = P.getY(i), z = P.getZ(i), nx = N.getX(i), ny = N.getY(i), nz = N.getZ(i);
      const uv = uvFn ? uvFn(x, y, z, nx, ny, nz) : U ? [U.getX(i), U.getY(i)] : [0, 0];
      this.vert(x, y, z, nx, ny, nz, uv[0], uv[1], tileFn ? tileFn(x, y, z, nx, ny, nz) : tile, col);
    }
    if (ng !== g) ng.dispose();
    g.dispose();
  }
  build() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.n, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2));
    g.setAttribute('aTile', new THREE.Float32BufferAttribute(this.t, 4));
    g.setAttribute(this.colorName, new THREE.Float32BufferAttribute(this.c, 3));
    this.p = this.n = this.uv = this.t = this.c = null;
    return freeArrays(g);
  }
  get count() { return this.p.length / 3; }
}

const WHITE = [1, 1, 1];

/** Çokgen (x,z listesi) → üst yüzü y1'de, altı y0'da olan prizma (THREE.Shape ile, iç delikli olabilir) */
function slab(gb, outer, holes, y0, y1, topTile, sideTile, topScale, col = WHITE) {
  const sh = new THREE.Shape(outer.map(([x, z]) => new THREE.Vector2(x, -z)));
  for (const h of holes || []) sh.holes.push(new THREE.Path(h.map(([x, z]) => new THREE.Vector2(x, -z))));
  const g = new THREE.ExtrudeGeometry(sh, { depth: y1 - y0, bevelEnabled: false, curveSegments: 1 });
  const m = new THREE.Matrix4().makeRotationX(-Math.PI / 2).premultiply(new THREE.Matrix4().makeTranslation(0, y0, 0));
  gb.geom(g, {
    matrix: m, col,
    uvFn: (x, y, z, nx, ny, nz) => (ny > 0.5 ? [x / topScale, z / topScale] : Math.abs(nz) > Math.abs(nx) ? [x / 1.0, (y - y0) / (y1 - y0)] : [z / 1.0, (y - y0) / (y1 - y0)]),
    tileFn: (x, y, z, nx, ny) => (ny > 0.5 ? [topTile, 0, 0, 0] : [sideTile, 0, 0, 0]),
  });
}

// --------------------------------------------------------------------------------------------
// Kasaba zemini (kasaba grubunun yerel düzleminde, asfalt y=0)
// --------------------------------------------------------------------------------------------
export function buildTownGround(L, groundMat) {
  const gb = new GB();
  const T = W.TOWN;
  // asfalt taban (tek dörtgen)
  gb.quad([[-T, 0, T], [T, 0, T], [T, 0, -T], [-T, 0, -T]], [[-T / 7, T / 7], [T / 7, T / 7], [T / 7, -T / 7], [-T / 7, -T / 7]], [GT.asphalt], WHITE);
  const K = W.KERB;
  for (const b of L.blocks) {
    const outer = blockPolygon(b), inner = blockPolygon(b, W.WALK);
    const interiorTile = b.kind === 'lot' ? GT.lot : b.kind === 'church' ? GT.pavers : GT.grass;
    const tint = b.kind === 'park' ? [0.95, 1.05, 0.9] : b.kind === 'house' ? [1.0, 1.0, 0.92] : WHITE;
    if (b.driveways.length) {
      // kaldırım şeritleri (girişlerde boşluk) + rampa
      const strips = [];
      const gaps = (edge) => b.driveways.filter((d) => d.edge === edge).sort((a, c) => a.a - c.a);
      for (const edge of ['N', 'S']) {
        const z0 = edge === 'N' ? b.z0 : b.z1 - W.WALK, z1 = z0 + W.WALK;
        let x = b.x0;
        for (const d of gaps(edge)) { strips.push([x, d.a, z0, z1]); x = d.b; }
        strips.push([x, b.x1, z0, z1]);
      }
      strips.push([b.x0, b.x0 + W.WALK, b.z0 + W.WALK, b.z1 - W.WALK], [b.x1 - W.WALK, b.x1, b.z0 + W.WALK, b.z1 - W.WALK]);
      for (const [x0, x1, z0, z1] of strips) slab(gb, [[x0, z0], [x1, z0], [x1, z1], [x0, z1]], null, -0.05, K, GT.pavers, GT.kerb, 2);
      for (const d of b.driveways) {
        const r = drivewayRect(b, d);
        const zEdge = d.edge === 'N' ? r.z0 : r.z1, zTop = d.edge === 'N' ? r.z0 + d.len : r.z1 - d.len, zIn = d.edge === 'N' ? r.z1 : r.z0;
        const out = d.edge === 'N' ? [0, 1, -0.3] : [0, 1, 0.3];
        gb.quad([[r.x0, 0.002, zEdge], [r.x1, 0.002, zEdge], [r.x1, K, zTop], [r.x0, K, zTop]], [[r.x0 / 2, zEdge / 2], [r.x1 / 2, zEdge / 2], [r.x1 / 2, zTop / 2], [r.x0 / 2, zTop / 2]], [GT.lot], WHITE, out);
        gb.quad([[r.x0, K, zTop], [r.x1, K, zTop], [r.x1, K, zIn], [r.x0, K, zIn]], [[r.x0 / 2, zTop / 2], [r.x1 / 2, zTop / 2], [r.x1 / 2, zIn / 2], [r.x0 / 2, zIn / 2]], [GT.lot], WHITE, [0, 1, 0]);
        // rampa yanları
        for (const x of [r.x0, r.x1]) gb.tri([x, 0, zEdge], [x, K, zTop], [x, 0, zTop], [[0, 0], [1, 1], [1, 0]], [GT.kerb], WHITE, [x === r.x0 ? 1 : -1, 0, 0]);
      }
      slab(gb, inner, null, -0.05, K, interiorTile, GT.kerb, 6, tint);
    } else {
      slab(gb, outer, [inner], -0.05, K, GT.pavers, GT.kerb, 2);
      slab(gb, inner, null, -0.05, K, interiorTile, GT.kerb, b.kind === 'church' ? 2 : 6, tint);
    }
  }
  // park patikaları (artı biçimi) ve çeşme havuzu
  const P = L.park, pb = P.b;
  const y = K + 0.025;
  const path = (x0, x1, z0, z1) => gb.quad([[x0, y, z1], [x1, y, z1], [x1, y, z0], [x0, y, z0]], [[x0 / 3, z1 / 3], [x1 / 3, z1 / 3], [x1 / 3, z0 / 3], [x0 / 3, z0 / 3]], [GT.gravel], WHITE, [0, 1, 0]);
  const pw = 2;
  path(pb.x0 + W.WALK, P.cx - 9, P.cz - pw, P.cz + pw); path(P.cx + 9, pb.x1 - W.WALK, P.cz - pw, P.cz + pw);
  path(P.cx - pw, P.cx + pw, pb.z0 + W.WALK, P.cz - 9); path(P.cx - pw, P.cx + pw, P.cz + 9, pb.z1 - W.WALK);
  // çeşmenin çevresi (çakıllı daire)
  const ring = new THREE.RingGeometry(P.fountainR, 9, 28, 1).rotateX(-Math.PI / 2).translate(P.cx, y, P.cz);
  gb.geom(ring, { tile: [GT.gravel], uvFn: (x, yy, z) => [x / 3, z / 3] });
  // çeşme: taş havuz kenarı ve su
  const rim = new THREE.CylinderGeometry(P.fountainR, P.fountainR + 0.2, 0.6, 28, 1, true).translate(P.cx, K + 0.3, P.cz);
  gb.geom(rim, { tile: [GT.kerb], uvFn: (x, yy, z) => [(x + z) / 1.5, yy * 2] });
  const rimTop = new THREE.RingGeometry(P.fountainR - 0.35, P.fountainR, 28, 1).rotateX(-Math.PI / 2).translate(P.cx, K + 0.6, P.cz);
  gb.geom(rimTop, { tile: [GT.kerb], uvFn: (x, yy, z) => [x, z] });
  const water = new THREE.CircleGeometry(P.fountainR - 0.3, 28).rotateX(-Math.PI / 2).translate(P.cx, K + 0.42, P.cz);
  gb.geom(water, { tile: [GT.water], uvFn: (x, yy, z) => [x / 4, z / 4] });
  // göbekli kavşak adası: bordür ve çim
  const RB = W.RB;
  const isl = new THREE.CylinderGeometry(RB.island, RB.island, 0.27, 40, 1, false).translate(RB.x, 0.085, RB.z);
  gb.geom(isl, { tileFn: (x, yy, z, nx, ny) => [ny > 0.5 ? GT.grass : GT.kerb], uvFn: (x, yy, z, nx, ny) => (ny > 0.5 ? [x / 5, z / 5] : [(x + z) / 1.2, yy * 3]) });
  const mesh = new THREE.Mesh(gb.build(), groundMat);
  mesh.receiveShadow = true;
  mesh.name = '__town_ground';
  return mesh;
}

// --------------------------------------------------------------------------------------------
// Yol çizgileri, yaya geçitleri, park çizgileri, kasis, çukur (vertexColors, polygonOffset)
// --------------------------------------------------------------------------------------------
export function buildPaint(L) {
  const p = [], c = [];
  const y0 = 0.012;
  const quad = (x0, z0, x1, z1, col, y = y0) => {
    // eksenlere paralel dikdörtgen
    p.push(x0, y, z0, x0, y, z1, x1, y, z1, x0, y, z0, x1, y, z1, x1, y, z0);
    for (let i = 0; i < 6; i++) c.push(...col);
  };
  const quadAt = (cx, cz, along, w, len, col, y = y0) => {
    // along: yön (dx,dz) birim; w genişlik, len uzunluk
    const [dx, dz] = along, nx = -dz, nz = dx;
    const P = (a, b) => [cx + dx * a + nx * b, y, cz + dz * a + nz * b];
    const A = P(-len / 2, -w / 2), B = P(len / 2, -w / 2), C = P(len / 2, w / 2), D = P(-len / 2, w / 2);
    // yukarı bakan sıralama
    const n = (B[0] - A[0]) * (D[2] - A[2]) - (B[2] - A[2]) * (D[0] - A[0]);
    const pts = n < 0 ? [A, B, C, A, C, D] : [A, C, B, A, D, C];
    for (const q of pts) p.push(...q);
    for (let i = 0; i < 6; i++) c.push(...col);
  };
  const WH = [0.92, 0.92, 0.88], YE = [0.95, 0.75, 0.15], DK = [0.08, 0.08, 0.085];
  const nearCross = (v) => W.ROADS.some((r) => Math.abs(v - r) < 10);
  const nearRB = (x, z) => Math.hypot(x - W.RB.x, z - W.RB.z) < W.RB.ring + 7;
  for (const r of W.ROADS) {
    for (let t = -W.TOWN + 2; t < W.TOWN - 3; t += 9) {
      const tm = t + 1.5;
      if (nearCross(t) || nearCross(t + 3)) continue;
      if (!nearRB(tm, r)) quad(t, r - 0.07, t + 3, r + 0.07, WH);            // doğu-batı caddesi orta çizgisi
      if (!nearRB(r, tm)) quad(r - 0.07, t, r + 0.07, t + 3, WH);            // kuzey-güney
    }
  }
  // göbekli kavşak: kesikli halka
  for (let k = 0; k < 28; k++) {
    const a = (k / 28) * Math.PI * 2;
    quadAt(W.RB.x + Math.cos(a) * W.RB.mark, W.RB.z + Math.sin(a) * W.RB.mark, [-Math.sin(a), Math.cos(a)], 0.14, 1.4, WH);
  }
  // yaya geçitleri (iç halka kavşakları) ve dur çizgileri
  for (const rx of W.ROADS) for (const rz of W.ROADS) {
    if (rx === W.RB.x && rz === W.RB.z) continue;
    const inner = Math.abs(rx) < 50 && Math.abs(rz) < 50;
    for (const s of [-1, 1]) {
      if (inner) {
        for (let k = -3; k <= 3; k++) {
          quad(rx + k - 0.25, rz + s * 4.6 - 1.5, rx + k + 0.25, rz + s * 4.6 + 1.5, WH);      // kuzey/güney kolu
          quad(rx + s * 4.6 - 1.5, rz + k - 0.25, rx + s * 4.6 + 1.5, rz + k + 0.25, WH);      // doğu/batı kolu
        }
      }
      // ara yoldan (kuzey-güney) gelene dur/yol ver çizgisi: sağ şerit boyunca
      const zl = rz + s * (inner ? 7 : 5);
      const stop = Math.abs(rx) + Math.abs(rz) < 200;
      const xa = s < 0 ? rx - W.ROAD_HW : rx, xb = s < 0 ? rx : rx + W.ROAD_HW;
      if (stop) quad(xa, zl - 0.2, xb, zl + 0.2, WH);
      else for (let x = xa; x < xb - 0.1; x += 0.9) quad(x, zl - 0.15, x + 0.5, zl + 0.15, WH);
    }
  }
  // otopark cep çizgileri
  const ly = W.KERB + 0.012;
  for (const s of L.stalls) {
    if (s.along === 'z') quad(s.x - 0.06, s.z0, s.x + 0.06, s.z1, WH, ly);
    else quad(s.x0, s.z - 0.06, s.x1, s.z + 0.06, WH, ly);
  }
  // çukurlar: koyu düzensiz lekeler
  for (const h of L.potholes) {
    const n = 9, cx = h.x, cz = h.z;
    const pts = [];
    for (let k = 0; k < n; k++) { const a = (k / n) * Math.PI * 2, r = h.r * (0.8 + 0.3 * Math.sin(k * 2.7 + h.x)); pts.push([cx + Math.cos(a) * r, cz + Math.sin(a) * r]); }
    for (let k = 0; k < n; k++) {
      const a = pts[k], b = pts[(k + 1) % n];
      p.push(cx, y0 + 0.002, cz, b[0], y0 + 0.002, b[1], a[0], y0 + 0.002, a[1]);
      for (let i = 0; i < 3; i++) c.push(...DK);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  g.computeVertexNormals();
  // kasisler: sarı-siyah tümsek (ayrı küçük ağ)
  const bumpGeo = [];
  for (const bx of L.bumps) {
    const h = new THREE.CylinderGeometry(1.5, 1.5, W.ROAD_HW * 2, 14, 1, false, -Math.PI / 2, Math.PI);
    h.rotateX(-Math.PI / 2); h.scale(1, 0.075 / 1.5, 1); h.translate(bx, 0, W.BUMPY.z);
    bumpGeo.push(h);
  }
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.75, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 });
  const mesh = new THREE.Mesh(freeArrays(g), mat);
  mesh.receiveShadow = true;
  mesh.name = '__paint';
  const gb = new GB();
  for (const h of bumpGeo) gb.geom(h, { col: YE, uvFn: () => [0, 0] });
  const bg = gb.build();
  const bumps = new THREE.Mesh(bg, new THREE.MeshStandardMaterial({ color: 0xf0c020, roughness: 0.7 }));
  bumps.receiveShadow = true;
  bumps.name = '__bumps';
  return [mesh, bumps];
}

// --------------------------------------------------------------------------------------------
// Binalar (tek birleşik geometri, cephe atlası)
// --------------------------------------------------------------------------------------------
const STYLE_TILE = [FT.panel, FT.townWin, FT.houseWin];
const BAY = [3.2, 3.0, 3.4];

export function buildBuildings(L, facadeMat) {
  const gb = new GB('aTint');
  const K = W.KERB;
  const wall = (ax, az, bx, bz, y0, y1, nu, v0, v1, tile, mask, seed, tint, out) =>
    gb.quad([[ax, y0, az], [bx, y0, bz], [bx, y1, bz], [ax, y1, az]], [[0, v0], [nu, v0], [nu, v1], [0, v1]], [tile, mask, seed], tint, out);

  const box = (b, H, opts) => {
    const { x0, x1, z0, z1 } = b, cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
    const sides = [
      ['N', x1, z0, x0, z0, [0, 0, -1]], ['S', x0, z1, x1, z1, [0, 0, 1]],
      ['W', x0, z0, x0, z1, [-1, 0, 0]], ['E', x1, z1, x1, z0, [1, 0, 0]],
    ];
    for (const [side, ax, az, bx, bz, out] of sides) {
      const len = Math.hypot(bx - ax, bz - az);
      const nu = Math.max(1, Math.round(len / opts.bay));
      const shop = opts.shop && side === b.front;
      const yBase = 0, yG = K;
      if (shop) {
        wall(ax, az, bx, bz, yBase, yG + opts.fh, nu, -yG / opts.fh, 1, FT.shop, FT.shop + 4, b.seed, opts.tint, out);
        if (opts.floors > 1) wall(ax, az, bx, bz, yG + opts.fh, H, nu, 1, opts.floors, opts.tile, opts.mask, b.seed, opts.tint, out);
      } else wall(ax, az, bx, bz, yBase, H, nu, -yG / opts.fh, opts.floors * (opts.vScale || 1), opts.tile, opts.mask, b.seed + (side.charCodeAt(0)), opts.tint, out);
    }
    void cx; void cz;
  };

  const roof = (b, H, kind, tile, tint, pitch = 0.6, over = 0.35) => {
    const { x0, x1, z0, z1 } = b;
    const alongX = x1 - x0 >= z1 - z0;
    // yerel: a sırt boyunca, c sırta dik
    const a0 = alongX ? x0 : z0, a1 = alongX ? x1 : z1, c0 = alongX ? z0 : x0, c1 = alongX ? z1 : x1;
    const P = (a, y, c) => (alongX ? [a, y, c] : [c, y, a]);
    const half = (c1 - c0) / 2, cm = (c0 + c1) / 2;
    const rise = half * Math.tan(pitch), drop = over * Math.tan(pitch);
    const Hr = H + rise, He = H - drop;
    const slope = Math.hypot(half + over, rise + drop);
    const T = [tile, -1, 0];
    const uvA = (a) => a / 1.6;
    if (kind === 'flat') {
      gb.quad([P(a0, H, c0), P(a1, H, c0), P(a1, H, c1), P(a0, H, c1)], [[a0 / 4, c0 / 4], [a1 / 4, c0 / 4], [a1 / 4, c1 / 4], [a0 / 4, c1 / 4]], [FT.roofFlat, -1, 0], [0.9, 0.9, 0.9], [0, 1, 0]);
      // korkuluk duvarı (parapet)
      const pH = 0.6;
      for (const [ax, az, bx, bz, out] of [[x1, z0, x0, z0, [0, 0, -1]], [x0, z1, x1, z1, [0, 0, 1]], [x0, z0, x0, z1, [-1, 0, 0]], [x1, z1, x1, z0, [1, 0, 0]]]) {
        wall(ax, az, bx, bz, H, H + pH, Math.hypot(bx - ax, bz - az) / 3, 0, 0.2, FT.plaster, -1, 0, tint, out);
        wall(bx, bz, ax, az, H, H + pH, Math.hypot(bx - ax, bz - az) / 3, 0, 0.2, FT.plaster, -1, 0, tint, out.map((v) => -v));
      }
      return;
    }
    const outN = alongX ? [0, 1, -1] : [-1, 1, 0], outS = alongX ? [0, 1, 1] : [1, 1, 0];
    if (kind === 'gable') {
      gb.quad([P(a0 - over, He, c0 - over), P(a1 + over, He, c0 - over), P(a1 + over, Hr, cm), P(a0 - over, Hr, cm)], [[uvA(a0), 0], [uvA(a1 + 2 * over), 0], [uvA(a1 + 2 * over), slope / 1.6], [uvA(a0), slope / 1.6]], T, tint, outN);
      gb.quad([P(a1 + over, He, c1 + over), P(a0 - over, He, c1 + over), P(a0 - over, Hr, cm), P(a1 + over, Hr, cm)], [[uvA(a0), 0], [uvA(a1 + 2 * over), 0], [uvA(a1 + 2 * over), slope / 1.6], [uvA(a0), slope / 1.6]], T, tint, outS);
      // alınlıklar (üçgen duvar)
      for (const [a, s] of [[a0, -1], [a1, 1]]) {
        const out = alongX ? [s, 0, 0] : [0, 0, s];
        gb.tri(P(a, H, c0), P(a, H, c1), P(a, Hr, cm), [[0, 0], [(c1 - c0) / 3, 0], [(c1 - c0) / 6, rise / 3]], [FT.plaster, -1, 0], b._wallTint || [1, 1, 1], out);
      }
      return;
    }
    // kırma çatı (hip)
    const r0 = Math.min(a0 + half, (a0 + a1) / 2), r1 = Math.max(a1 - half, (a0 + a1) / 2);
    gb.quad([P(a0 - over, He, c0 - over), P(a1 + over, He, c0 - over), P(r1, Hr, cm), P(r0, Hr, cm)], [[uvA(a0 - over), 0], [uvA(a1 + over), 0], [uvA(r1), slope / 1.6], [uvA(r0), slope / 1.6]], T, tint, outN);
    gb.quad([P(a1 + over, He, c1 + over), P(a0 - over, He, c1 + over), P(r0, Hr, cm), P(r1, Hr, cm)], [[uvA(a1 + over), 0], [uvA(a0 - over), 0], [uvA(r0), slope / 1.6], [uvA(r1), slope / 1.6]], T, tint, outS);
    const outE = alongX ? [1, 1, 0] : [0, 1, 1], outW = alongX ? [-1, 1, 0] : [0, 1, -1];
    gb.tri(P(a1 + over, He, c0 - over), P(a1 + over, He, c1 + over), P(r1, Hr, cm), [[c0 / 1.6, 0], [c1 / 1.6, 0], [cm / 1.6, slope / 1.6]], T, tint, outE);
    gb.tri(P(a0 - over, He, c1 + over), P(a0 - over, He, c0 - over), P(r0, Hr, cm), [[c1 / 1.6, 0], [c0 / 1.6, 0], [cm / 1.6, slope / 1.6]], T, tint, outW);
  };

  for (const b of L.buildings) {
    const H = K + b.floors * b.fh;
    const tile = STYLE_TILE[b.style];
    b._wallTint = b.tint;
    box(b, H, { bay: BAY[b.style], fh: b.fh, floors: b.floors, tile, mask: tile + 4, tint: b.tint, shop: b.shop });
    const rt = b.roofTile === 'tiles' ? FT.roofTiles : FT.roofTin;
    const rTint = b.roofTile === 'tiles' ? [1, 0.92 - (b.seed % 0.2), 0.9 - (b.seed % 0.25)] : [0.75 + (b.seed % 0.2), 0.85, 0.8];
    roof(b, H, b.roof, rt, rTint, b.kind === 'house' ? 0.62 : 0.5);
  }
  // kilise: nef, çan kulesi, piramit çatı
  const C = L.church;
  const nave = { x0: C.x - C.nave[0] / 2, x1: C.x + C.nave[0] / 2, z0: C.z - C.nave[1] / 2, z1: C.z + C.nave[1] / 2, front: 'S', seed: 7, _wallTint: [1, 0.98, 0.94] };
  const white = [1, 0.98, 0.94];
  box(nave, K + C.nave[2], { bay: 4, fh: C.nave[2], floors: 1, tile: FT.church, mask: FT.church + 1, tint: white, shop: false });
  roof(nave, K + C.nave[2], 'gable', FT.roofTin, [0.55, 0.75, 0.62], 0.75, 0.4);
  const tw = { x0: C.x - C.tower[0] / 2, x1: C.x + C.tower[0] / 2, z0: C.towerZ - C.tower[1] / 2, z1: C.towerZ + C.tower[1] / 2, seed: 9 };
  box(tw, K + C.tower[2], { bay: 6, fh: C.tower[2] / 2, floors: 2, tile: FT.church, mask: FT.church + 1, tint: white, shop: false });
  // kule çatısı: yüksek piramit
  const Ht = K + C.tower[2], tip = [C.x, Ht + 8, C.towerZ];
  const cs = [[tw.x0 - 0.3, Ht, tw.z0 - 0.3], [tw.x1 + 0.3, Ht, tw.z0 - 0.3], [tw.x1 + 0.3, Ht, tw.z1 + 0.3], [tw.x0 - 0.3, Ht, tw.z1 + 0.3]];
  for (let k = 0; k < 4; k++) {
    const a = cs[k], b2 = cs[(k + 1) % 4];
    const mid = [(a[0] + b2[0]) / 2 - C.x, 0.5, (a[2] + b2[2]) / 2 - C.towerZ];
    gb.tri(a, b2, tip, [[0, 0], [4, 0], [2, 5]], [FT.roofTin, -1, 0], [0.55, 0.78, 0.62], mid);
  }
  const mesh = new THREE.Mesh(gb.build(), facadeMat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.name = '__buildings';
  return mesh;
}

// --------------------------------------------------------------------------------------------
// Arazi (dünya grubunda): 257×257 indeksli ızgara; çim/kaya karışımı eğime göre
// --------------------------------------------------------------------------------------------
export function buildTerrain(L, groundMat) {
  const { N, SIZE, CELL } = W;
  const half = SIZE / 2, H = L.heights;
  const n = N * N;
  const pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), tile = new Float32Array(n * 4), col = new Float32Array(n * 3);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const k = j * N + i, x = -half + i * CELL, z = -half + j * CELL;
    pos[k * 3] = x; pos[k * 3 + 1] = H[k]; pos[k * 3 + 2] = z;
    uv[k * 2] = x / 6; uv[k * 2 + 1] = z / 6;
  }
  const idx = new Uint32Array((N - 1) * (N - 1) * 6);
  let q = 0;
  for (let j = 0; j < N - 1; j++) for (let i = 0; i < N - 1; i++) {
    const a = j * N + i, b = (j + 1) * N + i, c = j * N + i + 1, d = (j + 1) * N + i + 1;
    idx[q++] = a; idx[q++] = b; idx[q++] = c;
    idx[q++] = b; idx[q++] = d; idx[q++] = c;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  g.computeVertexNormals();
  const nrm = g.attributes.normal.array;
  for (let k = 0; k < n; k++) {
    const x = pos[k * 3], z = pos[k * 3 + 2], ny = nrm[k * 3 + 1];
    const steep = smoothstep(0.93, 0.78, ny);
    const hi = smoothstep(35, 60, pos[k * 3 + 1]);
    tile[k * 4] = GT.grass; tile[k * 4 + 1] = GT.rock; tile[k * 4 + 2] = Math.min(1, steep + hi * 0.6);
    const v = fbm(x / 70, z / 70, { oct: 2, seed: 77 });
    const dry = smoothstep(-0.2, 0.6, v);
    col[k * 3] = 0.9 + dry * 0.25; col[k * 3 + 1] = 0.95 + dry * 0.05; col[k * 3 + 2] = 0.75;
  }
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.setAttribute('aTile', new THREE.BufferAttribute(tile, 4));
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const mesh = new THREE.Mesh(freeArrays(g), groundMat);
  mesh.receiveShadow = true;
  mesh.name = '__terrain';
  return mesh;
}

/** Toprak yol şeridi: profil yüksekliğinde, 3 köşe genişliğinde */
export function buildDirtRoad(L, mat) {
  const D = L.dirt, n = D.pts.length;
  const pos = [], uv = [], tile = [], col = [], idx = [];
  const hw = W.DIRT_HW;
  for (let i = 0; i < n; i++) {
    const p = D.pts[i], a = D.pts[Math.max(0, i - 1)], b = D.pts[Math.min(n - 1, i + 1)];
    let tx = b[0] - a[0], tz = b[1] - a[1];
    const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l;
    const nx = -tz, nz = tx;
    const y = D.h[i] + W.DIRT_LIFT;
    for (const [o, dy] of [[-hw - 0.6, -0.05], [-hw, 0], [0, 0.02], [hw, 0], [hw + 0.6, -0.05]]) {
      pos.push(p[0] + nx * o, y + dy, p[1] + nz * o);
      uv.push((o + hw) / (2 * hw), D.s[i] / 5);
      tile.push(GT.dirt, GT.grass, Math.abs(o) > hw ? 0.7 : 0, 0);
      col.push(1, 1, 1);
    }
  }
  for (let i = 0; i < n - 1; i++) for (let k = 0; k < 4; k++) {
    const a = i * 5 + k, b = a + 1, c = a + 5, d = c + 1;
    idx.push(a, c, b, b, c, d);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('aTile', new THREE.Float32BufferAttribute(tile, 4));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  // yukarı bakmıyorsa sarımı çevir
  if (g.attributes.normal.getY(1) < 0) { const ix = g.index.array; for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; } g.computeVertexNormals(); }
  const mesh = new THREE.Mesh(freeArrays(g), mat);
  mesh.receiveShadow = true;
  mesh.name = '__dirt_road';
  return mesh;
}

// --------------------------------------------------------------------------------------------
// Donatılar (dünya koordinatında; y = zemin yüksekliği)
// --------------------------------------------------------------------------------------------
function instanced(geo, mat, list, place, { shadow = true, colors = null } = {}) {
  const m = new THREE.InstancedMesh(geo, mat, list.length);
  list.forEach((it, i) => { place(it, _m); m.setMatrixAt(i, _m); if (colors) m.setColorAt(i, colors(it, _c)); });
  m.instanceMatrix.needsUpdate = true;
  m.castShadow = shadow;
  m.receiveShadow = true;
  m.computeBoundingSphere();
  return m;
}

export function buildProps(L, groundAtlas) {
  const out = { group: new THREE.Group(), lampHeads: null, pools: null, chunks: [] };
  out.group.name = '__props';
  const G = out.group;
  const yAt = (x, z) => L.groundAt(x, z);

  // --- ağaçlar: kasaba (tek grup) + kasaba dışı (320 m'lik parçalara bölünmüş; uzaklık ayıklaması)
  const trunkGeo = new THREE.CylinderGeometry(0.14, 0.24, 2.8, 6).translate(0, 1.4, 0);
  const crownGeo = new THREE.IcosahedronGeometry(2.0, 1).scale(1, 1.15, 1).translate(0, 4.1, 0);
  const pineGeo = new THREE.ConeGeometry(1.7, 6.0, 8).translate(0, 5.0, 0);
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x5a4636, roughness: 0.95 });
  const leafMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.9, flatShading: true });
  const placeTree = (t, m) => { _q.setFromAxisAngle(UP, t.hue * 6.28); _s.setScalar(t.s); m.compose(_p.set(t.x, yAt(t.x, t.z) - 0.05, t.z), _q, _s); };
  const leafCol = (t, c) => (t.type ? c.setHSL(0.30 + t.hue * 0.05, 0.35, 0.18 + t.hue * 0.06) : c.setHSL(0.20 + t.hue * 0.10, 0.45, 0.26 + t.hue * 0.1));
  const town = L.trees.filter((t) => Math.abs(t.x) < W.TOWN && Math.abs(t.z) < W.TOWN);
  const hills = L.trees.filter((t) => !(Math.abs(t.x) < W.TOWN && Math.abs(t.z) < W.TOWN));
  const addTrees = (list, parent) => {
    const dec = list.filter((t) => !t.type), pine = list.filter((t) => t.type);
    if (list.length) parent.add(instanced(trunkGeo, trunkMat, list, placeTree));
    if (dec.length) parent.add(instanced(crownGeo, leafMat, dec, placeTree, { colors: leafCol }));
    if (pine.length) parent.add(instanced(pineGeo, leafMat, pine, placeTree, { colors: leafCol }));
  };
  addTrees(town, G);
  const CH = 320;
  const chunks = new Map();
  for (const t of hills) {
    const k = `${Math.floor(t.x / CH)},${Math.floor(t.z / CH)}`;
    if (!chunks.has(k)) chunks.set(k, []);
    chunks.get(k).push(t);
  }
  for (const [k, list] of chunks) {
    const [ci, cj] = k.split(',').map(Number);
    const grp = new THREE.Group();
    grp.name = '__trees_' + k;
    addTrees(list, grp);
    G.add(grp);
    out.chunks.push({ grp, x: (ci + 0.5) * CH, z: (cj + 0.5) * CH, r: CH * 0.71 });
  }

  // --- sokak lambaları: direk+kol (tek geometri) ve lamba başı (ışıyan)
  const poleGeo = mergeSimple([
    new THREE.CylinderGeometry(0.07, 0.11, 7.4, 8).translate(0, 3.7, 0),
    new THREE.BoxGeometry(1.7, 0.08, 0.08).translate(0.85, 7.3, 0),
    new THREE.CylinderGeometry(0.16, 0.2, 0.5, 8).translate(0, 0.25, 0),
  ]);
  const headGeo = new THREE.BoxGeometry(0.62, 0.14, 0.3).translate(1.55, 7.22, 0);
  const metal = new THREE.MeshStandardMaterial({ color: 0x6c737a, metalness: 0.5, roughness: 0.5 });
  const headMat = new THREE.MeshStandardMaterial({ color: 0xdedad0, emissive: 0xffc070, emissiveIntensity: 0, roughness: 0.4 });
  const placeLamp = (l, m) => { _q.setFromAxisAngle(UP, Math.atan2(-l.az, l.ax)); m.compose(_p.set(l.x, yAt(l.x, l.z) - 0.02, l.z), _q, _s.setScalar(1)); };
  G.add(instanced(poleGeo, metal, L.lamps, placeLamp));
  out.lampHeads = instanced(headGeo, headMat, L.lamps, placeLamp, { shadow: false });
  out.lampHeadMat = headMat;
  G.add(out.lampHeads);
  // gece ışık havuzları (toplamalı karışım, zemin atlasındaki radyal karo)
  const poolGeo = new THREE.PlaneGeometry(16, 16).rotateX(-Math.PI / 2);
  const [u0, v0, du, dv] = tileRect(8);
  const puv = poolGeo.attributes.uv;
  for (let i = 0; i < puv.count; i++) puv.setXY(i, u0 + puv.getX(i) * du, v0 + (1 - puv.getY(i)) * dv);
  const poolMat = new THREE.MeshBasicMaterial({ map: groundAtlas, color: 0xffb060, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8, fog: true });
  out.pools = instanced(poolGeo, poolMat, L.lamps, (l, m) => {
    const x = l.x + l.ax * 1.55, z = l.z + l.az * 1.55;
    m.compose(_p.set(x, yAt(x, z) + 0.03, z), _q.identity(), _s.setScalar(1));
  }, { shadow: false });
  out.pools.receiveShadow = false;
  out.poolMat = poolMat;
  out.pools.visible = false;
  out.pools.renderOrder = 2;
  G.add(out.pools);

  // --- park etmiş araçlar (alçak poligon): gövde (renkli) + cam/teker (koyu)
  const bodyGeo = mergeSimple([
    new THREE.BoxGeometry(1.72, 0.62, 4.24).translate(0, 0.58, 0),
    new THREE.BoxGeometry(1.5, 0.08, 2.0).translate(0, 1.38, 0.25),
  ]);
  const darkGeo = mergeSimple([
    new THREE.BoxGeometry(1.46, 0.5, 2.3).translate(0, 1.12, 0.2),
    ...[[-0.78, -1.3], [0.78, -1.3], [-0.78, 1.3], [0.78, 1.3]].map(([x, z]) => new THREE.CylinderGeometry(0.31, 0.31, 0.2, 10).rotateZ(Math.PI / 2).translate(x, 0.31, z)),
  ]);
  const carPaint = new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: 0.4, roughness: 0.4 });
  const carDark = new THREE.MeshStandardMaterial({ color: 0x15181c, metalness: 0.2, roughness: 0.35 });
  const placeCar = (c, m) => { _q.setFromAxisAngle(UP, c.yaw); m.compose(_p.set(c.x, yAt(c.x, c.z), c.z), _q, _s.setScalar(1)); };
  const CAR_COLS = [0xb8bcc0, 0x2a3a5a, 0x8a1a1a, 0xe8e8e4, 0x1a1a1c, 0x4a6a3a, 0xc8a050, 0x5a6a7a, 0x803020];
  G.add(instanced(bodyGeo, carPaint, L.cars, placeCar, { colors: (c, col) => col.setHex(CAR_COLS[Math.floor(c.hue * CAR_COLS.length)]) }));
  G.add(instanced(darkGeo, carDark, L.cars, placeCar));

  // --- trafik işaretleri (durağan, tek birleşik geometri, köşe renkli)
  const sg = [];
  const scol = { stop: [0.75, 0.06, 0.06], yield: [0.95, 0.95, 0.92], roundabout: [0.1, 0.3, 0.75], parking: [0.1, 0.3, 0.75] };
  for (const s of L.signs) {
    const y = yAt(s.x, s.z);
    const yaw = Math.atan2(s.fx, s.fz);
    const m = new THREE.Matrix4().compose(new THREE.Vector3(s.x, y, s.z), new THREE.Quaternion().setFromAxisAngle(UP, yaw), new THREE.Vector3(1, 1, 1));
    sg.push(colorize(new THREE.CylinderGeometry(0.035, 0.035, 2.5, 6).translate(0, 1.25, 0).applyMatrix4(m), [0.6, 0.62, 0.64]));
    let plate;
    if (s.type === 'stop') plate = new THREE.CylinderGeometry(0.38, 0.38, 0.03, 8).rotateX(Math.PI / 2).rotateZ(Math.PI / 8);
    else if (s.type === 'yield') {
      plate = mergeSimple([
        colorize(new THREE.CylinderGeometry(0.5, 0.5, 0.03, 3).rotateX(Math.PI / 2), [0.75, 0.06, 0.06]),
        colorize(new THREE.CylinderGeometry(0.32, 0.32, 0.03, 3).rotateX(Math.PI / 2).translate(0, 0, 0.012), scol.yield),
      ], true);
    } else if (s.type === 'roundabout') plate = new THREE.CylinderGeometry(0.34, 0.34, 0.03, 16).rotateX(Math.PI / 2);
    else plate = mergeSimple([colorize(new THREE.BoxGeometry(0.55, 0.55, 0.03), scol.parking), colorize(new THREE.BoxGeometry(0.1, 0.32, 0.01).translate(-0.06, 0, 0.018), [1, 1, 1]), colorize(new THREE.BoxGeometry(0.16, 0.16, 0.01).translate(0.04, 0.08, 0.018), [1, 1, 1])], true);
    plate.translate(0, 2.25, 0.04).applyMatrix4(m);
    sg.push(plate.attributes.color ? plate : colorize(plate, scol[s.type]));
  }
  // anıt (göbekli kavşak) ve çeşme sütunu
  const RB = W.RB, yr = yAt(RB.x + 3, RB.z);
  sg.push(colorize(new THREE.BoxGeometry(3.2, 1.0, 3.2).translate(RB.x, yr + 0.5, RB.z), [0.72, 0.7, 0.66]));
  sg.push(colorize(new THREE.CylinderGeometry(0.35, 0.75, 9, 4).rotateY(Math.PI / 4).translate(RB.x, yr + 5.5, RB.z), [0.85, 0.83, 0.78]));
  const P = L.park, yp = W.SLOPE * P.cx + W.KERB;
  sg.push(colorize(new THREE.CylinderGeometry(0.35, 0.6, 2.2, 10).translate(P.cx, yp + 1.1, P.cz), [0.75, 0.73, 0.68]));
  sg.push(colorize(new THREE.CylinderGeometry(1.1, 0.4, 0.4, 14).translate(P.cx, yp + 2.3, P.cz), [0.75, 0.73, 0.68]));
  const signs = new THREE.Mesh(freeArrays(mergeSimple(sg, true)), new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, side: THREE.DoubleSide }));
  signs.castShadow = true;
  signs.name = '__signs';
  G.add(signs);
  // kilise haçı (küçük, altın)
  return out;
}

function colorize(g, col) {
  const n = g.attributes.position.count;
  const c = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { c[i * 3] = col[0]; c[i * 3 + 1] = col[1]; c[i * 3 + 2] = col[2]; }
  g.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return g;
}

/** basit birleştirme: position/normal(/color) — uv atılır */
function mergeSimple(list, withColor = false) {
  const geos = list.map((g) => (g.index ? g.toNonIndexed() : g));
  let n = 0;
  for (const g of geos) n += g.attributes.position.count;
  const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), col = withColor ? new Float32Array(n * 3) : null;
  let o = 0;
  for (const g of geos) {
    if (!g.attributes.normal) g.computeVertexNormals();
    pos.set(g.attributes.position.array, o * 3);
    nrm.set(g.attributes.normal.array, o * 3);
    if (col) { if (g.attributes.color) col.set(g.attributes.color.array, o * 3); else col.fill(1, o * 3, (o + g.attributes.position.count) * 3); }
    o += g.attributes.position.count;
  }
  for (const g of list) g.dispose();
  for (const g of geos) g.dispose();
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  if (col) out.setAttribute('color', new THREE.BufferAttribute(col, 3));
  return out;
}

// Sürüş zinciri fiziği (docs/09 §3): motor → tork konvertörü → AF13 → diferansiyel → aks milleri → tekerler,
// ve direksiyon zinciri: simit → pinyon → kremayer → rotlar → aks taşıyıcıları (geometriden çözülür).
// Saf hesap modülüdür: three.js, DOM ya da sim durumu kullanmaz; böylece node ile başsız test edilebilir
// (app/scripts/drivetrain-test.mjs). Sahnedeki parçaları sürmek sim/drivetrainRig.js'in işidir.
//
// Birimler: SI (m, kg, s, rad, Nm); devir dev/dk (rpm) yalnızca arayüz ve tablolarda.
// Geometri Blender koordinatında: +X sağ, +Y ileri, +Z yukarı (docs/05).

const TAU = Math.PI * 2;
const RPM = 60 / TAU;               // rad/s → dev/dk
const G = 9.81;
const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
const lerp = (a, b, t) => a + (b - a) * t;

/** Doğrusal tablo enterpolasyonu: pts = [[x, y], ...] (x artan) */
function interp(pts, x) {
  if (x <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) {
    if (x <= pts[i][0]) {
      const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
      return y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
    }
  }
  return pts[pts.length - 1][1];
}

// --- küçük vektör yardımcıları (Blender koordinatı, [x,y,z]) ---
const v3 = {
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  mul: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a) => Math.hypot(a[0], a[1], a[2]),
  norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
};
/** Rodrigues: p noktasını, o noktasından geçen k (birim) ekseni etrafında th kadar döndür */
function rotateAbout(p, o, k, th) {
  const r = v3.sub(p, o), c = Math.cos(th), s = Math.sin(th);
  const kxr = v3.cross(k, r), kdr = v3.dot(k, r);
  return v3.add(o, v3.add(v3.add(v3.mul(r, c), v3.mul(kxr, s)), v3.mul(k, kdr * (1 - c))));
}
function rotateVec(r, k, th) { return rotateAbout(r, [0, 0, 0], k, th); }

// ---------------------------------------------------------------------------------------------
// Varsayılan değerler. Kaynaklı olanlar docs/09 §1'de; diğerleri // doğrulanmadı.
// ---------------------------------------------------------------------------------------------
export const DT_DEFAULTS = {
  // Taşıt
  mass: 1365,                 // kg: 1290 boş (Caravan) + 75 sürücü — doğrulanmadı (docs/09 §1)
  wheelR: 0.3075,             // m, 195/60 R15 (docs/02)
  wheelbase: 2.606,           // m (ADAC)
  trackF: 1.464,              // m (docs/09 §2)
  trackR: 1.452,              // m (docs/09 §2)
  cgHeight: 0.55,             // m, ağırlık merkezi yüksekliği — doğrulanmadı
  frontWeight: 0.61,          // ön aks yük payı — doğrulanmadı
  cd: 0.33,                   // hava direnci katsayısı — doğrulanmadı (docs/09 §1)
  area: 2.05,                 // m² ön alan — doğrulanmadı (docs/09 §1)
  crr: 0.012,                 // yuvarlanma direnci — doğrulanmadı (docs/09 §1)
  rho: 1.2,                   // kg/m³ hava yoğunluğu (20 °C, deniz seviyesi)
  mu: 1.0,                    // lastik-asfalt sürtünme sınırı (kuru) — doğrulanmadı
  wheelInertia: 0.9,          // kg·m² teker+lastik+disk (her biri) — doğrulanmadı

  // Motor (Z16XE)
  engineInertia: 0.15,        // kg·m² krank+volan+flexplate — doğrulanmadı (docs/09 §3 "~0,15")
  impellerInertia: 0.03,      // kg·m² konvertör gövdesi/pompa (motorla döner) — doğrulanmadı
  // Tam gaz tork eğrisi (dev/dk, Nm). 3600/150 ve 6000/117,8 (74 kW) ADAC; ara noktalar doğrulanmadı.
  torqueCurve: [[500, 82], [1000, 112], [1500, 122], [2000, 130], [2500, 137], [3000, 145], [3600, 150],
    [4000, 149], [4500, 145], [5000, 138], [5500, 128], [6000, 117.8], [6500, 98], [7000, 55]],
  // Sürtünme (pompalama dahil) Nm = a + b·n + c·n² — doğrulanmadı
  friction: [8, 1.5e-3, 3e-7],
  revCut: 6400,               // dev/dk yakıt kesme — doğrulanmadı
  idleKp: 2.5,                // rölanti ayar valfi oransal kazancı — doğrulanmadı
  idleMaxThr: 0.25,           // rölanti valfinin en fazla açıklığı (gaz eşdeğeri) — doğrulanmadı
  stallRpm: 380,              // bunun altında motor stop eder — doğrulanmadı

  // Tork konvertörü (K faktörü modeli). K (dev/dk / √Nm); duruş devri ~2380 dev/dk — doğrulanmadı
  tcK0: 205,                  // doğrulanmadı
  // K(SR)/K0 eğrisi: düşük SR'de düz, bağlanmaya doğru dik yükselir (SR = 1'de iletim yok) — doğrulanmadı
  tcKCurve: [[0, 1], [0.4, 1], [0.6, 1.08], [0.7, 1.3], [0.8, 1.95], [0.85, 2.4], [0.9, 3.0], [0.95, 4.2], [0.98, 6.5], [1, 60]],
  tcTRStall: 2.0,             // duruşta tork çarpanı (docs/09 §3 "~2,0") — doğrulanmadı
  tcCouplingSR: 0.85,         // bağlanma noktası (TR = 1) — doğrulanmadı
  tcOverrunK: 1.35,           // geri sürüşte (motor freni) K çarpanı — doğrulanmadı
  atfPump: [2.5, 1.2e-3],     // AF13 yağ pompası yükü (motor tarafı) Nm = a + b·n — doğrulanmadı
  turbineInertia: 0.05,       // kg·m² türbin + giriş mili + planet seti — doğrulanmadı
  turbineDragNm: 1.5,         // N/P'de türbin sürtünmesi — doğrulanmadı

  // AF13 (Aisin AW 60-40LE)
  gears: [2.875, 1.568, 1.0, 0.697],   // doğrulanmadı (docs/09 §1 başlangıç değerleri)
  reverse: 2.3,                        // doğrulanmadı
  // Son dişli oranı: ADAC 0–100 = 13,0 s ve 178 km/s'yi tutturacak şekilde kalibre edildi
  // (app/scripts/drivetrain-test.mjs --sweep). Gerçek değer doğrulanmadı.
  finalDrive: 4.40,
  gearEff: 0.95,              // dişli + yağ pompası verimi (şanzıman+diferansiyel) — doğrulanmadı
  shiftTime: 0.35,            // s, kavrama geçişi — doğrulanmadı
  shiftMinGap: 0.9,           // s, iki vites değişimi arası en az — doğrulanmadı
  // Vites tablosu (türbin devri, dev/dk): yukarı = a + b·gaz^p; aşağı = yukarı × down — doğrulanmadı
  shift: {
    economy: { a: 1600, b: 4200, p: 1.2, down: 0.42, kickdown: 5300 },
    sport: { a: 2300, b: 3500, p: 0.8, down: 0.48, kickdown: 5600 },
  },
  winterStartGear: 3,         // Kış programı: 3. vitesten kalkış (el kitabı 4591)

  // Diferansiyel
  sideTeeth: 16,              // yan dişli diş sayısı — doğrulanmadı
  spiderTeeth: 10,            // uydu dişli diş sayısı — doğrulanmadı

  // Frenler (teker torku toplamı, Nm)
  footBrakeNm: 3700,          // tam fren ≈ 0,9 g — doğrulanmadı
  footBrakeFront: 0.7,        // ön pay — doğrulanmadı
  handBrakeNm: 1100,          // arka tekerler (mekanik) — doğrulanmadı

  // Direksiyon
  lockDeg: 520,               // simit kilitten merkeze (data/controls.json, doğrulanmadı)
  turnCircle: 10.1,           // m, hedef dönüş çapı (ADAC) — kremayer stroku buna göre kalibre edilir
  // Blender koordinatında varsayılan direksiyon geometrisi (sol taraf; sağ taraf X aynası). Tümü doğrulanmadı.
  // Pivot ekseni alt rotil → amortisör üst yatağı (McPherson). KPI ≈ 8°, kaster ≈ 3,6°.
  geometry: {
    balljoint: [-0.700, 1.315, 0.170],     // doğrulanmadı
    strutTop: [-0.600, 1.270, 0.880],      // doğrulanmadı
    tierodOuter: [-0.644, 1.172, 0.300],   // taşıyıcı kolu ucu (aksın arkasında) — doğrulanmadı
    tierodInner: [-0.360, 1.172, 0.300],   // kremayer ucu (iç rotil) — doğrulanmadı
    rackAxis: [1, 0, 0],
  },
  steerRateDeg: 540,          // simit dönüş hızı (sürücü), °/s — doğrulanmadı
  steerReturnDeg: 720,        // bırakınca merkeze dönüş hızı, °/s — doğrulanmadı
  maxLatAcc: 7.0,             // sürücü sınırı: yanal ivme ≤ 7 m/s² — doğrulanmadı

  substep: 1 / 240,
};

/** data/systems/drivetrain.json → yapılandırma. Yalnız verified:true oranlar kalibrasyonu geçersiz kılar. */
export function normalizeDrivetrain(json) {
  const c = structuredClone(DT_DEFAULTS);
  c.__source = 'varsayılan';
  if (!json || typeof json !== 'object') return c;
  const val = (x) => (typeof x === 'number' ? x : typeof x?.value === 'number' ? x.value : undefined);
  const verified = (x) => x && typeof x === 'object' && x.verified === true;
  const pick = (...keys) => {
    for (const src of [json, json.ratios, json.transmission, json.vehicle, json.af13, json.params]) {
      if (!src || typeof src !== 'object') continue;
      for (const k of keys) if (src[k] != null) return src[k];
    }
    return undefined;
  };
  // Vites ve son dişli oranları: yalnız doğrulanmışsa (aksi halde kalibre edilmiş değerler kalır)
  const gearsRaw = pick('gears', 'gear_ratios', 'forward');
  const gearsArr = Array.isArray(gearsRaw) ? gearsRaw : Array.isArray(gearsRaw?.value) ? gearsRaw.value : null;
  if (gearsArr && gearsArr.length >= 4 && verified(gearsRaw)) c.gears = gearsArr.slice(0, 4).map(Number);
  const fd = pick('final_drive', 'final', 'final_ratio');
  if (verified(fd) && val(fd)) c.finalDrive = val(fd);
  const rv = pick('reverse', 'gear_r', 'reverse_ratio');
  if (verified(rv) && val(rv)) c.reverse = val(rv);
  // Ölçüler (doğrulanmamış olsa da modelle tutarlı olsun diye alınır)
  const num = (k, ...keys) => { const v = val(pick(...keys)); if (Number.isFinite(v) && v > 0) c[k] = v; };
  num('wheelR', 'wheel_radius', 'tyre_radius', 'wheel_r');
  num('wheelbase', 'wheelbase');
  num('trackF', 'track_front');
  num('trackR', 'track_rear');
  num('sideTeeth', 'side_gear_teeth');
  num('spiderTeeth', 'spider_gear_teeth', 'pinion_gear_teeth');
  // Direksiyon geometrisi: {geometry|steering: {balljoint:[...], strut_top, tierod_outer, tierod_inner}} (Blender, sol)
  const geo = json.geometry || json.steering?.geometry || json.steering;
  if (geo && typeof geo === 'object') {
    const pt = (...ks) => { for (const k of ks) { const p = geo[k]?.value ?? geo[k]; if (Array.isArray(p) && p.length === 3 && p.every(Number.isFinite)) return p; } return null; };
    const g = c.geometry;
    g.balljoint = pt('balljoint', 'balljoint_fl', 'ball_joint', 'anchor__balljoint_fl') || g.balljoint;
    g.strutTop = pt('strutTop', 'strut_top', 'strut_top_fl', 'anchor__strut_fl__top') || g.strutTop;
    g.tierodOuter = pt('tierodOuter', 'tierod_outer', 'tierod_left_outer', 'anchor__tierod_left__outer') || g.tierodOuter;
    g.tierodInner = pt('tierodInner', 'tierod_inner', 'tierod_left_inner', 'anchor__tierod_left__inner') || g.tierodInner;
  }
  c.__source = 'drivetrain.json';
  c.__raw = json;
  return c;
}

// ---------------------------------------------------------------------------------------------
// Direksiyon bağlantısı (geometrik çözüm)
// ---------------------------------------------------------------------------------------------
export class SteeringLinkage {
  /**
   * geo: {left:{balljoint, strutTop, tierodOuter, tierodInner}, right:{...}, rackAxis}
   * (Blender koordinatı). right verilmezse sol taraf X'e göre aynalanır.
   */
  constructor(geo, cfg) {
    this.cfg = cfg;
    const mirror = (p) => [-p[0], p[1], p[2]];
    const L = geo.left || geo;
    const R = geo.right || { balljoint: mirror(L.balljoint), strutTop: mirror(L.strutTop), tierodOuter: mirror(L.tierodOuter), tierodInner: mirror(L.tierodInner) };
    this.rackAxis = v3.norm(geo.rackAxis || [1, 0, 0]);
    this.sides = [L, R].map((s, i) => {
      const k = v3.norm(v3.sub(s.strutTop, s.balljoint));   // pivot ekseni (yukarı)
      const o = s.balljoint;
      return { name: i ? 'right' : 'left', k, o, outer0: s.tierodOuter, inner0: s.tierodInner, len: v3.len(v3.sub(s.tierodOuter, s.tierodInner)), theta: 0 };
    });
    this.sign = 1;            // simit (+ sol) → kremayer yönü; kalibrasyonda belirlenir
    this.pinionR = 0.0075;    // m; kalibrasyonda belirlenir
    this.calibrate();
  }

  /** Kremayer yolu s (m, +X) için taraf çözümü: taşıyıcı açısı θ (pivot ekseni etrafında) ve teker yönü δ (+ sol) */
  solveSide(side, s, prevTheta = side.theta) {
    const P = v3.add(side.inner0, v3.mul(this.rackAxis, s));    // iç mafsal
    // Dış mafsalın çemberi: merkez C, yarıçap vektörleri a ⟂ b
    const r0 = v3.sub(side.outer0, side.o);
    const C = v3.add(side.o, v3.mul(side.k, v3.dot(r0, side.k)));
    const a = v3.sub(side.outer0, C);
    const b = v3.cross(side.k, a);
    const d = v3.sub(C, P);
    const A = 2 * v3.dot(d, a), B = 2 * v3.dot(d, b);
    const D = side.len * side.len - v3.dot(d, d) - v3.dot(a, a);
    const M = Math.hypot(A, B);
    if (M < 1e-12) return { theta: prevTheta, ok: false };
    const cosv = D / M;
    const ok = Math.abs(cosv) <= 1;
    const phi = Math.atan2(B, A), w = Math.acos(clamp(cosv, -1, 1));
    const t1 = phi + w, t2 = phi - w;
    const wrap = (t) => Math.atan2(Math.sin(t), Math.cos(t));
    const th = Math.abs(wrap(t1 - prevTheta)) < Math.abs(wrap(t2 - prevTheta)) ? wrap(t1) : wrap(t2);
    return { theta: th, ok, inner: P, outer: rotateAbout(side.outer0, side.o, side.k, th) };
  }

  /** Taşıyıcı açısından tekerin yer düzlemindeki yön açısı (+ sola) */
  wheelAngle(side, theta) {
    const f = rotateVec([0, 1, 0], side.k, theta);
    return Math.atan2(-f[0], f[1]);
  }

  /** Kremayer yolu → iki teker */
  solve(s) {
    const out = {};
    for (const side of this.sides) {
      const r = this.solveSide(side, s);
      side.theta = r.theta;
      out[side.name] = { theta: r.theta, delta: this.wheelAngle(side, r.theta), ok: r.ok, inner: r.inner, outer: r.outer };
    }
    return out;
  }

  /** Durağan çözüm (taraf açısını değiştirmeden) */
  probe(s) {
    const res = {};
    for (const side of this.sides) {
      let th = 0;
      // küçük adımlarla ilerle (dal sürekliliği)
      const n = 24;
      for (let i = 1; i <= n; i++) th = this.solveSide(side, (s * i) / n, th).theta;
      res[side.name] = this.wheelAngle(side, th);
    }
    return res;
  }

  /** İki teker açısından araç dönüşü (bisiklet modeli, cot-ortalama) ve dönüş çapı */
  static turning(dl, dr, L, tF) {
    if (Math.abs(dl) < 1e-5 && Math.abs(dr) < 1e-5) return { R: Infinity, delta: 0, diameter: Infinity };
    const cot = (x) => (Math.abs(x) < 1e-6 ? 1e6 * Math.sign(x || 1) : 1 / Math.tan(x));
    const cm = (cot(dl) + cot(dr)) / 2;
    const delta = Math.atan(1 / cm);
    const R = L * cm;                               // arka aks merkezinin yarıçapı (+ sol)
    const dOut = Math.hypot(Math.abs(R) + tF / 2, L);
    return { R, delta, diameter: 2 * dOut };
  }

  /** Kremayer yolunu tam kilitte dönüş çapı = hedef olacak şekilde kalibre et */
  calibrate() {
    const c = this.cfg;
    const L = c.wheelbase, tF = c.trackF;
    // Yön: +s sol tekeri sola mı döndürüyor?
    const t = this.probe(0.01);
    this.sign = t.left > 0 ? 1 : -1;
    const diam = (s) => { const p = this.probe(this.sign * s); return SteeringLinkage.turning(p.left, p.right, L, tF).diameter; };
    let lo = 0.005, hi = 0.11;
    // en büyük geçerli yol (rot boyu çözümü kırılmadan)
    while (hi > lo && !this._valid(this.sign * hi)) hi -= 0.002;
    if (diam(hi) > c.turnCircle) { this.stroke = hi; }
    else {
      for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2; if (diam(m) > c.turnCircle) lo = m; else hi = m; }
      this.stroke = (lo + hi) / 2;
    }
    this.pinionR = this.stroke / (c.lockDeg * Math.PI / 180);
    const p = this.probe(this.sign * this.stroke);
    this.lock = { stroke: this.stroke, pinionR: this.pinionR, left: p.left, right: p.right, ...SteeringLinkage.turning(p.left, p.right, L, tF) };
    // simit → efektif teker açısı tablosu (hız sınırı için ters çevrilir)
    this.table = [];
    for (let i = 0; i <= 40; i++) {
      const sw = (i / 40) * c.lockDeg * Math.PI / 180;
      const q = this.probe(this.sign * sw * this.pinionR);
      this.table.push([sw, SteeringLinkage.turning(q.left, q.right, L, tF).delta]);
    }
    for (const side of this.sides) side.theta = 0;
    return this.lock;
  }

  _valid(s) { return this.sides.every((side) => { let th = 0, ok = true; for (let i = 1; i <= 24; i++) { const r = this.solveSide(side, (s * i) / 24, th); th = r.theta; ok = ok && r.ok; } return ok; }); }

  /** efektif teker açısı → simit açısı (rad, ≥0) */
  swForDelta(delta) {
    const t = this.table;
    if (delta >= t[t.length - 1][1]) return t[t.length - 1][0];
    for (let i = 1; i < t.length; i++) if (delta <= t[i][1]) return lerp(t[i - 1][0], t[i][0], (delta - t[i - 1][1]) / Math.max(t[i][1] - t[i - 1][1], 1e-9));
    return 0;
  }
}

// ---------------------------------------------------------------------------------------------
// Sürüş zinciri
// ---------------------------------------------------------------------------------------------
export const SELECTOR_RANGE = { D: [1, 4], 3: [1, 3], 2: [1, 2], 1: [1, 1] };

export class Drivetrain {
  constructor(cfgOrJson, geometryOverride = null) {
    this.cfg = cfgOrJson?.__source ? cfgOrJson : normalizeDrivetrain(cfgOrJson);
    const c = this.cfg;
    this.linkage = new SteeringLinkage(geometryOverride || { left: c.geometry, rackAxis: c.geometry.rackAxis }, c);

    // durum
    this.we = 0;              // motor açısal hızı (rad/s)
    this.wt = 0;              // türbin (rad/s)
    this.v = 0;               // ön aks ortalama teker hızı = diferansiyel kutusu × r (m/s, + ileri)
    this.gear = 1;            // 1..4 (ileri), AF13'ün seçtiği
    this.ratioEff = c.gears[0];
    this.shiftT = 0;          // vites geçişi kalan süre
    this.shiftGap = 0;
    this.lastA = 0;
    this.sw = 0;              // simit açısı (rad, + sol)
    this.rack = 0;            // kremayer (m, +X)
    this.steer = { left: 0, right: 0, thetaL: 0, thetaR: 0, R: Infinity, delta: 0 };
    this.yawRate = 0;
    this.vRear = 0;
    this.heading = 0; this.x = 0; this.y = 0;   // düzlemde konum (m), heading 0 = +Y ileri, + sol
    this.grade = 0;           // yol eğimi: sin θ (ileri yönde yokuş yukarı +); dünya (world/) ayarlar, düzde 0
    this.idleThr = 0;
    this.engineOn = false;    // true: motor kendi torkuyla döner (sim.engine === 'running')
    this.stalled = false;
    // birikimli açılar (rad) — dt_* pivotları için
    this.ang = { engine: 0, turbine: 0, output: 0, diff: 0, diff_spider: 0, wheel_fl: 0, wheel_fr: 0, wheel_rl: 0, wheel_rr: 0, steering_wheel: 0 };
    this.spd = { engine: 0, turbine: 0, output: 0, diff: 0, diff_spider: 0, wheel_fl: 0, wheel_fr: 0, wheel_rl: 0, wheel_rr: 0 };
    this.out = {};
    this._acc = 0;
    this._steerOut();
  }

  // --- motor ---
  fullTorque(rpm) { return interp(this.cfg.torqueCurve, rpm); }
  frictionTorque(rpm) { const [a, b, c] = this.cfg.friction; const n = Math.abs(rpm); return rpm <= 1 ? 0 : a + b * n + c * n * n; }
  /** net krank torku (Nm) */
  engineTorque(rpm, thr) {
    const n = Math.max(rpm, 0);
    const cut = clamp((this.cfg.revCut + 100 - n) / 100, 0, 1);   // yakıt kesme
    const tf = this.frictionTorque(n);
    return thr * cut * (this.fullTorque(n) + tf) - tf;
  }

  // --- tork konvertörü ---
  K(sr) {
    const c = this.cfg;
    return c.tcK0 * interp(c.tcKCurve, clamp(sr, 0, 1));
  }
  TR(sr) {
    const c = this.cfg;
    if (sr >= c.tcCouplingSR) return 1;
    return lerp(c.tcTRStall, 1, Math.max(sr, 0) / c.tcCouplingSR);
  }
  /** ne, nt dev/dk → {Tp: pompanın motordan çektiği tork, Tt: türbine verilen tork, sr, tr} */
  converter(ne, nt) {
    const c = this.cfg;
    if (ne >= nt) {
      if (ne <= 0) return { Tp: 0, Tt: 0, sr: 1, tr: 1 };
      const sr = clamp(nt / ne, 0, 1);
      const k = this.K(sr), tr = this.TR(sr);
      const Tp = (ne / k) ** 2;
      return { Tp, Tt: Tp * tr, sr, tr };
    }
    // geri sürüş (türbin pompadan hızlı): motor freni, TR = 1
    const sr = ne > 0 ? clamp(ne / nt, 0, 1) : 0;
    const k = this.K(sr) * c.tcOverrunK;
    const T = (nt / k) ** 2 * (nt > 0 ? 1 : -1);
    return { Tp: -T, Tt: -T, sr: nt > 0 ? nt / Math.max(ne, 1) : 0, tr: 1 };
  }

  gearRatio(g) { return this.cfg.gears[g - 1]; }

  /** seçici + mod → izin verilen vites aralığı */
  range(sel, mode) {
    const r = SELECTOR_RANGE[sel];
    if (!r) return null;
    let [lo, hi] = r;
    if (mode === 'winter') lo = Math.min(hi, Math.max(lo, sel === '2' ? 2 : this.cfg.winterStartGear));
    return [lo, hi];
  }

  /** AF13 vites seçimi (çıkış hızına ve gaza bağlı tablo) */
  _schedule(sel, mode, thr, dt) {
    const rng = this.range(sel, mode);
    if (!rng) return;
    const [lo, hi] = rng;
    this.shiftGap -= dt;
    const tab = this.cfg.shift[mode === 'sport' ? 'sport' : 'economy'];
    const up = tab.a + tab.b * Math.pow(clamp(thr, 0, 1), tab.p);
    const down = up * tab.down;
    const wOut = this.v / this.cfg.wheelR * this.cfg.finalDrive;        // çıkış mili (rad/s)
    const ntIn = (g) => wOut * this.gearRatio(g) * RPM;                 // g vitesinde türbin devri
    let g = clamp(this.gear, lo, hi);
    if (g !== this.gear) return this._shiftTo(g, true);
    if (this.shiftGap > 0 || this.shiftT > 0) return;
    if (this.v < 0.3) { if (g !== lo) this._shiftTo(lo); return; }
    if (g < hi && ntIn(g) > up && ntIn(g + 1) > down * 1.05) return this._shiftTo(g + 1);
    if (g > lo) {
      const after = ntIn(g - 1);
      const kick = thr > 0.92 && after < tab.kickdown;
      if ((ntIn(g) < down || kick) && after < Math.min(up * 0.95, 6000)) return this._shiftTo(g - 1);
    }
  }

  _shiftTo(g, force = false) {
    if (g === this.gear) return;
    this.gear = g;
    this.shiftT = force ? 0.05 : this.cfg.shiftTime;
    this.shiftGap = this.cfg.shiftMinGap;
  }

  /**
   * Bir kare ilerlet. inp:
   *  throttle 0..1, brake 0..1, handbrake 0..1, selector 'P'|'R'|'N'|'D'|'3'|'2'|'1', mode 'economy'|'sport'|'winter',
   *  steerInput -1..1 (+ sol), engine: {running:bool, rpm: (çalışmıyorsa dış devir), idleRpm}
   */
  update(dt, inp) {
    const c = this.cfg, h = c.substep;
    this._steer(dt, inp.steerInput || 0);
    this._acc = Math.min(this._acc + dt, 0.25);
    let n = 0;
    while (this._acc >= h) { this._step(h, inp); this._acc -= h; n++; }
    this._post(inp);
    return n;
  }

  // --- direksiyon (kare hızında yeterli) ---
  _steer(dt, want) {
    const c = this.cfg, lock = c.lockDeg * Math.PI / 180;
    // sürücü: yanal ivme sınırına göre en büyük simit açısı (hızla azalır)
    const vr = Math.max(Math.abs(this.v), 0.1);
    const dMax = Math.atan(c.maxLatAcc * c.wheelbase / (vr * vr));
    const swMax = Math.min(lock, this.linkage.swForDelta(dMax));
    const target = want * swMax;
    const rate = (want ? c.steerRateDeg : c.steerReturnDeg) * Math.PI / 180;
    this.sw += clamp(target - this.sw, -rate * dt, rate * dt);
    this.sw = clamp(this.sw, -lock, lock);
    this._steerOut();
  }

  /** simit açısını doğrudan ayarla (test / dış kumanda) */
  setSteeringWheel(rad) {
    const lock = this.cfg.lockDeg * Math.PI / 180;
    this.sw = clamp(rad, -lock, lock);
    this._steerOut();
  }

  _steerOut() {
    const lk = this.linkage;
    this.rack = lk.sign * this.sw * lk.pinionR;           // kremayer yolu = simit açısı × pinyon yarıçapı
    const s = lk.solve(this.rack);
    const t = SteeringLinkage.turning(s.left.delta, s.right.delta, this.cfg.wheelbase, this.cfg.trackF);
    this.steer = { left: s.left.delta, right: s.right.delta, thetaL: s.left.theta, thetaR: s.right.theta, R: t.R, delta: t.delta, diameter: t.diameter, sol: s };
    this.ang.steering_wheel = this.sw;
  }

  _step(h, inp) {
    const c = this.cfg, r = c.wheelR, m = c.mass;
    const sel = inp.selector || 'P';
    const mode = inp.mode || 'economy';
    const eng = inp.engine || { running: true, idleRpm: 828 };
    // Hidrolik basınç motor pompasından: motor dönmüyorsa kavramalar açık (boşta)
    const pressure = eng.running || this.we * RPM > 400;
    const fwd = !!SELECTOR_RANGE[sel];
    const engaged = pressure && (fwd || sel === 'R');

    // vites seçimi
    if (fwd && pressure) this._schedule(sel, mode, inp.throttle || 0, h);
    const target = sel === 'R' ? -c.reverse : fwd ? this.gearRatio(this.gear) : this.ratioEff;
    if (this.shiftT > 0) {
      const k = Math.min(1, h / this.shiftT);
      this.ratioEff += (target - this.ratioEff) * k;
      this.shiftT -= h;
    } else this.ratioEff = target;
    if (Math.sign(target) !== Math.sign(this.ratioEff)) this.ratioEff = target;   // R↔ileri (durukken seçilir)
    const Gt = this.ratioEff * c.finalDrive;                      // türbin / diferansiyel kutusu

    // geometri: dönüşte ön teker ortalaması ile arka aks merkezi hızı oranı
    const st = this.steer;
    const kRear = Number.isFinite(st.R) ? Math.abs(st.R) / ((Math.hypot(st.R - c.trackF / 2, c.wheelbase) + Math.hypot(st.R + c.trackF / 2, c.wheelbase)) / 2) : 1;

    // hızlar
    const wCase = this.v / r;
    if (engaged) this.wt = wCase * Gt;
    const ne = this.we * RPM, nt = this.wt * RPM;
    const tc = this.converter(ne, nt);

    // motor
    let thr = clamp(inp.throttle || 0, 0, 1);
    if (eng.running) {
      const tgt = eng.idleRpm || 828;
      const tf = this.frictionTorque(tgt), tfull = this.fullTorque(tgt);
      const tl = tf + c.atfPump[0] + c.atfPump[1] * tgt;
      const ff = tl / (tf + tfull);                                    // yüksüz rölanti için gereken açıklık
      this.idleThr = clamp(ff + c.idleKp * (tgt - ne) / tgt, 0, c.idleMaxThr);   // oransal: yük gelince devir hafif düşer
      thr = Math.max(thr, this.idleThr);
      const Te = this.engineTorque(ne, thr);
      this.Te = Te;
      const Tatf = c.atfPump[0] + c.atfPump[1] * Math.max(ne, 0);          // şanzıman yağ pompası
      this.Tatf = Tatf;
      this.we += h * (Te - tc.Tp - Tatf) / (c.engineInertia + c.impellerInertia);
      if (this.we * RPM < c.stallRpm && !inp.noStall) { this.stalled = true; }
      if (this.we < 0) this.we = 0;
    } else {
      this.Te = 0;
      this.idleThr = 0;
      this.we = Math.max(0, (eng.rpm || 0) / RPM);                     // marş / duruş: devir kontaktan
    }

    // türbin (boşta: serbest)
    if (!engaged) {
      const drag = Math.sign(this.wt) * c.turbineDragNm;
      this.wt += h * (tc.Tt - drag) / c.turbineInertia;
      if (sel === 'P' || sel === 'N') { if (Math.abs(this.wt) < 0.5 && Math.abs(tc.Tt) < c.turbineDragNm) this.wt = 0; }
    }

    // taşıt (tek serbestlik: v)
    const mEq = m + 4 * c.wheelInertia / (r * r) + (engaged ? c.turbineInertia * Gt * Gt / (r * r) : 0);
    let Fd = 0;
    if (engaged) {
      const Tcase = tc.Tt * Gt;                                        // diferansiyel kutusu torku
      const P = Tcase * wCase;
      Fd = (P >= 0 ? Tcase * c.gearEff : Tcase / c.gearEff) / r;
      // basit sürtünme sınırı (önden çekiş, yük aktarımı)
      const Nf = m * G * c.frontWeight - m * this.lastA * c.cgHeight / c.wheelbase;
      const lim = c.mu * Math.max(Nf, 0.2 * m * G);
      Fd = clamp(Fd, -lim, lim);
    }
    this.Tcase = engaged ? tc.Tt * Gt : 0;
    const vr = this.v * kRear;
    const Faero = 0.5 * c.rho * c.cd * c.area * vr * Math.abs(vr);
    const Froll = c.crr * m * G;
    const brake = clamp(inp.brake || 0, 0, 1), hand = clamp(inp.handbrake || 0, 0, 1);
    let Fb = (brake * c.footBrakeNm + hand * c.handBrakeNm) / r;
    Fb = Math.min(Fb, c.mu * m * G);
    const park = sel === 'P';
    const cap = Fb + Froll + (park ? 1e6 : 0);
    // yokuş kuvveti m·g·sin θ (ileri yönde yukarı eğim aracı yavaşlatır); düzde 0 → davranış değişmez
    const Fx = Fd - m * G * clamp(this.grade || 0, -0.6, 0.6);
    let a;
    if (Math.abs(this.v) < 1e-3) {
      if (Math.abs(Fx) <= cap) { this.v = 0; a = 0; }
      else { a = (Fx - Math.sign(Fx) * cap) / mEq; this.v += a * h; }
    } else {
      const s = Math.sign(this.v);
      a = (Fx - s * (Fb + Froll) - Faero) / mEq;
      if (park) { a = -this.v / Math.max(h, 0.05); }
      const nv = this.v + a * h;
      if (Math.sign(nv) !== s && Math.abs(Fx) <= cap) { this.v = 0; a = 0; } else this.v = nv;
    }
    this.lastA = a;

    // yanal: dönüş (gerçek teker açılarından)
    this.vRear = this.v * kRear;
    this.yawRate = Number.isFinite(st.R) ? this.vRear / st.R : 0;
    this.heading += this.yawRate * h;
    this.x += -Math.sin(this.heading) * this.vRear * h;
    this.y += Math.cos(this.heading) * this.vRear * h;

    // teker hızları (her tekerin anlık dönüş merkezine uzaklığı)
    let wfl = wCase, wfr = wCase, wrl = this.vRear / r, wrr = this.vRear / r;
    if (Number.isFinite(st.R)) {
      const w = this.yawRate, R = st.R, L = c.wheelbase;
      const sg = Math.sign(this.v) || 1;
      wfl = sg * Math.abs(w) * Math.hypot(R - c.trackF / 2, L) / r;
      wfr = sg * Math.abs(w) * Math.hypot(R + c.trackF / 2, L) / r;
      wrl = sg * Math.abs(w) * Math.abs(R - c.trackR / 2) / r;
      wrr = sg * Math.abs(w) * Math.abs(R + c.trackR / 2) / r;
      // açık diferansiyel: kutu = (sol + sağ) / 2 (sayısal kaymayı düzelt)
      const corr = wCase - (wfl + wfr) / 2;
      wfl += corr; wfr += corr;
    }
    const wCaseNow = this.v / r;
    const spider = ((wfl - wfr) / 2) * (c.sideTeeth / c.spiderTeeth);
    const wOut = wCaseNow * c.finalDrive;
    const S = this.spd;
    S.engine = this.we; S.turbine = this.wt; S.output = engaged ? this.wt / (this.ratioEff || 1) : wOut; S.diff = wCaseNow;
    S.diff_spider = spider; S.wheel_fl = wfl; S.wheel_fr = wfr; S.wheel_rl = wrl; S.wheel_rr = wrr;
    for (const k in S) this.ang[k] = (this.ang[k] + S[k] * h) % (TAU * 1000);
    this.tc = tc;
    this.engaged = engaged;
  }

  _post(inp) {
    const c = this.cfg, S = this.spd, tc = this.tc || { sr: 0, tr: 1, Tt: 0, Tp: 0 };
    const sel = inp.selector || 'P';
    this.out = {
      rpm: this.we * RPM,
      engineNm: this.Te || 0,
      pumpNm: tc.Tp,
      slipPct: this.we > 1 ? clamp((1 - this.wt / this.we) * 100, -100, 100) : 0,
      tr: tc.tr,
      turbineRpm: this.wt * RPM,
      turbineNm: tc.Tt,
      gear: sel === 'R' ? 'R' : SELECTOR_RANGE[sel] ? this.gear : sel,
      ratio: this.ratioEff,
      finalDrive: c.finalDrive,
      outputNm: this.engaged ? tc.Tt * this.ratioEff : 0,
      caseNm: this.Tcase || 0,
      wheelNm: (this.Tcase || 0) / 2,
      wheelRpm: { fl: S.wheel_fl * RPM, fr: S.wheel_fr * RPM, rl: S.wheel_rl * RPM, rr: S.wheel_rr * RPM },
      spiderRpm: S.diff_spider * RPM,
      kmh: this.v * 3.6,
      swDeg: this.sw * 180 / Math.PI,
      rackMm: this.rack * 1000,
      leftDeg: this.steer.left * 180 / Math.PI,
      rightDeg: this.steer.right * 180 / Math.PI,
      yawRate: this.yawRate,
      R: this.steer.R,
      engaged: !!this.engaged,
      shifting: this.shiftT > 0,
    };
    return this.out;
  }

  /** Direksiyon geometrisini değiştir (ör. chassis.glb anchor'ları); kremayer yeniden kalibre edilir */
  setGeometry(geo) {
    this.linkage = new SteeringLinkage(geo, this.cfg);
    this._steerOut();
    return this.linkage.lock;
  }

  /** yol eğimini ayarla: sin θ, ileri yönde yokuş yukarı + (world/index.js) */
  setGrade(sinTheta) { this.grade = Number.isFinite(sinTheta) ? clamp(sinTheta, -0.6, 0.6) : 0; }

  /** dış kaynaklı devir (kontak marş/duruş) ile motoru eşitle */
  syncEngine(rpm) { this.we = Math.max(0, rpm) / RPM; }

  reset() {
    this.v = 0; this.wt = 0; this.gear = 1; this.ratioEff = this.cfg.gears[0]; this.shiftT = 0;
    this.heading = 0; this.x = 0; this.y = 0; this.lastA = 0;
  }
}

export const DT_UNITS = { RPM, TAU };

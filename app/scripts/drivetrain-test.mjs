// Başsız sürüş zinciri testi (çizim yok): node scripts/drivetrain-test.mjs [--sweep] [--fd=4.1] [--json=../data/systems/drivetrain.json]
// Ölçer: 0–100 km/s, azami hız, dönüş çapı (tam kilit), sürünme hızı, frende rölanti düşüşü, viraj diferansiyeli.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Drivetrain, normalizeDrivetrain, SteeringLinkage } from '../src/sim/drivetrain.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).map((a) => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const jsonPath = args.json || path.resolve(HERE, '../../data/systems/drivetrain.json');
let json = null;
try { json = JSON.parse(fs.readFileSync(jsonPath, 'utf8')); } catch { /* yok: varsayılanlar */ }

const DT = 1 / 60;
const IDLE = 828;
const eng = { running: true, idleRpm: IDLE };

function make(over = {}) {
  const cfg = normalizeDrivetrain(json);
  Object.assign(cfg, over);
  const d = new Drivetrain(cfg);
  d.we = IDLE / 60 * 2 * Math.PI;
  return d;
}

/** P'de ısıt, D'ye al, frende bekle, tam gaz */
function accelRun(over = {}, { mode = 'economy', tMax = 150 } = {}) {
  const d = make(over);
  for (let i = 0; i < 120; i++) d.update(DT, { selector: 'D', brake: 1, engine: eng, mode });
  let t = 0, t100 = null, t60 = null, vmax = 0, lastGain = 0, shifts = [], lastGear = d.gear;
  let t400 = null, x0 = 0;
  while (t < tMax) {
    d.update(DT, { selector: 'D', throttle: 1, engine: eng, mode });
    t += DT;
    const kmh = d.v * 3.6;
    x0 += d.v * DT;
    if (t60 == null && kmh >= 60) t60 = t;
    if (t100 == null && kmh >= 100) t100 = t;
    if (t400 == null && x0 >= 402.3) t400 = t;
    if (d.gear !== lastGear) { shifts.push({ t: +t.toFixed(2), from: lastGear, to: d.gear, kmh: +kmh.toFixed(1), rpm: Math.round(d.out.rpm) }); lastGear = d.gear; }
    if (kmh > vmax + 0.01) { vmax = kmh; lastGain = t; }
    if (t - lastGain > 8) break;
  }
  return { t60, t100, t400, vmax, rpmAtVmax: d.out.rpm, gearAtVmax: d.gear, slipAtVmax: d.out.slipPct, shifts };
}

function creep(over = {}) {
  const d = make(over);
  for (let i = 0; i < 60 * 30; i++) d.update(DT, { selector: 'D', engine: eng });
  return { kmh: d.v * 3.6, rpm: d.out.rpm, slip: d.out.slipPct };
}

function idleDrop(over = {}) {
  const d = make(over);
  for (let i = 0; i < 60 * 10; i++) d.update(DT, { selector: 'N', engine: eng });
  const rN = d.out.rpm;
  for (let i = 0; i < 60 * 10; i++) d.update(DT, { selector: 'D', brake: 1, engine: eng });
  return { rpmN: rN, rpmDbrake: d.out.rpm, drop: rN - d.out.rpm, kmh: d.v * 3.6 };
}

function turning(over = {}) {
  const d = make(over);
  const lk = d.linkage.lock;
  // tam kilit, yavaş sürüş: bir tam tur, izden çap
  d.setSteeringWheel(d.cfg.lockDeg * Math.PI / 180);
  const pts = [];
  for (let i = 0; i < 60 * 60; i++) {
    d.update(DT, { selector: 'D', engine: eng, steerInput: 1 });
    d.setSteeringWheel(d.cfg.lockDeg * Math.PI / 180);
    // dış ön teker temas noktası (sağ teker, sola dönüş) dünya konumu
    const c = d.cfg, h = d.heading;
    const fx = c.trackF / 2, fy = c.wheelbase;   // arka aks merkezine göre
    pts.push([d.x + fx * Math.cos(h) - fy * Math.sin(h), d.y + fx * Math.sin(h) + fy * Math.cos(h)]);
  }
  const xs = pts.slice(600).map((p) => p[0]), ys = pts.slice(600).map((p) => p[1]);
  const diaX = Math.max(...xs) - Math.min(...xs), diaY = Math.max(...ys) - Math.min(...ys);
  const st = d.out;
  return {
    stroke_mm: lk.stroke * 1000, pinionR_mm: lk.pinionR * 1000, innerDeg: Math.max(st.leftDeg, st.rightDeg), outerDeg: Math.min(st.leftDeg, st.rightDeg),
    diameterGeom: lk.diameter, diameterTrace: (diaX + diaY) / 2, rpmL: st.wheelRpm.fl, rpmR: st.wheelRpm.fr, spiderRpm: st.spiderRpm,
    kmh: st.kmh,
  };
}

function straightSpider() {
  const d = make();
  for (let i = 0; i < 60 * 8; i++) d.update(DT, { selector: 'D', throttle: 0.4, engine: eng });
  return { kmh: d.out.kmh, spiderRpm: d.out.spiderRpm, L: d.out.wheelRpm.fl, R: d.out.wheelRpm.fr };
}

function modesRun() {
  const res = {};
  for (const mode of ['economy', 'sport', 'winter']) {
    const d = make();
    for (let i = 0; i < 60; i++) d.update(DT, { selector: 'D', brake: 1, engine: eng, mode });
    const g0 = d.gear;
    const ups = [];
    let lg = d.gear;
    for (let i = 0; i < 60 * 25; i++) { d.update(DT, { selector: 'D', throttle: 0.35, engine: eng, mode }); if (d.gear !== lg) { ups.push(`${lg}→${d.gear}@${(d.v * 3.6).toFixed(0)}`); lg = d.gear; } }
    res[mode] = { startGear: g0, shifts: ups.join(' ') };
  }
  return res;
}

const f = (x, n = 1) => (x == null ? '—' : x.toFixed(n));

if (args.sweep) {
  console.log('Son dişli taraması (tam gaz, ekonomi programı)');
  for (let fd = 3.6; fd <= 4.61; fd += 0.05) {
    const r = accelRun({ finalDrive: +fd.toFixed(3) });
    console.log(`FD ${fd.toFixed(2)}  0–100 ${f(r.t100, 2)} s  vmax ${f(r.vmax)} km/s @ ${Math.round(r.rpmAtVmax)} dev/dk (${r.gearAtVmax}. vites)`);
  }
  process.exit(0);
}

const over = args.fd ? { finalDrive: +args.fd } : {};
const cfg = normalizeDrivetrain(json);
console.log(`Kaynak: ${cfg.__source}${json ? ' (' + jsonPath + ')' : ''} · son dişli ${over.finalDrive ?? cfg.finalDrive} · vites ${cfg.gears.join('/')} R ${cfg.reverse}`);
const a = accelRun(over);
console.log(`Tam gaz: 0–60 ${f(a.t60, 2)} s · 0–100 ${f(a.t100, 2)} s (hedef 13,0±1) · 400 m ${f(a.t400, 1)} s · vmax ${f(a.vmax)} km/s (hedef 178±8) @ ${Math.round(a.rpmAtVmax)} dev/dk, ${a.gearAtVmax}. vites, kayma %${f(a.slipAtVmax)}`);
console.log('  vites geçişleri: ' + a.shifts.map((s) => `${s.from}→${s.to} ${s.kmh} km/s (${s.rpm})`).join(', '));
const as = accelRun(over, { mode: 'sport' });
console.log(`Sport: 0–100 ${f(as.t100, 2)} s · geçişler ` + as.shifts.map((s) => `${s.from}→${s.to} ${s.kmh}`).join(', '));
const cr = creep(over);
console.log(`Sürünme (D, gaz yok, düz): ${f(cr.kmh, 2)} km/s (hedef 5–7) · motor ${Math.round(cr.rpm)} dev/dk · kayma %${f(cr.slip)}`);
const id = idleDrop(over);
console.log(`Rölanti: N ${Math.round(id.rpmN)} → D+fren ${Math.round(id.rpmDbrake)} dev/dk (düşüş ${Math.round(id.drop)}), hız ${f(id.kmh, 2)}`);
const tr = turning(over);
console.log(`Direksiyon: kremayer stroku ±${f(tr.stroke_mm)} mm, pinyon r ${f(tr.pinionR_mm, 2)} mm; tam kilit iç ${f(tr.innerDeg)}° dış ${f(-tr.outerDeg)}° (iç>dış: ${Math.abs(tr.innerDeg) > Math.abs(tr.outerDeg)})`);
console.log(`  Dönüş çapı (dış ön teker): geometri ${f(tr.diameterGeom, 2)} m · iz ${f(tr.diameterTrace, 2)} m (hedef 10,1±0,5) · ${f(tr.kmh, 1)} km/s`);
console.log(`  Viraj: sol teker ${f(tr.rpmL)} / sağ ${f(tr.rpmR)} dev/dk · uydu ${f(tr.spiderRpm)} dev/dk`);
const ss = straightSpider();
console.log(`Düz: ${f(ss.kmh)} km/s · sol ${f(ss.L)} / sağ ${f(ss.R)} · uydu ${f(ss.spiderRpm, 3)} dev/dk`);
const md = modesRun();
for (const [k, v] of Object.entries(md)) console.log(`Program ${k}: kalkış ${v.startGear}. vites · %35 gaz: ${v.shifts}`);
// Torque curve check
const d = make();
console.log(`Tork eğrisi: 3600 → ${d.fullTorque(3600)} Nm, 6000 → ${d.fullTorque(6000)} Nm (${(d.fullTorque(6000) * 6000 * 2 * Math.PI / 60 / 1000).toFixed(1)} kW)`);
const geoLk = new SteeringLinkage({ left: cfg.geometry, rackAxis: cfg.geometry.rackAxis }, cfg).lock;
console.log(`Kilitte çözüm: sol ${f(geoLk.left * 180 / Math.PI)}° sağ ${f(geoLk.right * 180 / Math.PI)}°, R(arka aks) ${f(geoLk.R, 2)} m`);

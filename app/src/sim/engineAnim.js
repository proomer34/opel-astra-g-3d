// Motor animasyonu: krank açısı, rot_* pivotları, bujiler (1-3-4-2), enjektörler, göstergeler, pompa titreşimi.
import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { sim } from './state.js';
import { axisB2T, b2t } from '../core/coords.js';
import { glowTexture } from './flows.js';
import { worldCenter, keyOf } from '../core/registry.js';

// Silindir x konumları (Blender, docs/05 §5) — model yoksa yedek
const CYL_X = { 1: 0.20, 2: 0.114, 3: 0.028, 4: -0.058 };
export const STROKE_TR = ['İş', 'Egzoz', 'Emme', 'Sıkıştırma'];

/** rot_* oran tahmini (extras 'ratio' yoksa). Doğrulanmadı. */
function guessRatio(name) {
  if (/cam/.test(name)) return 0.5;
  if (/alternator|altern/.test(name)) return 2.6;
  if (/water_pump|coolant_pump/.test(name)) return 1.0;
  if (/steering|ps_pump/.test(name)) return 1.2;
  return 1;
}

function sprite(color, size) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTexture(), color, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0,
  }));
  s.scale.setScalar(size);
  s.renderOrder = 30;
  s.raycast = () => {};
  return s;
}

export class EngineAnim {
  constructor(registry, fx, cfg) {
    this.reg = registry;
    this.cfg = cfg;
    this.group = new THREE.Group();
    this.group.name = '__engine_fx';
    fx.add(this.group);
    this.fanAngle = 0;

    // Dönen pivotlar
    this.rots = [];
    for (const [name, o] of registry.rots) {
      const u = o.userData || {};
      const driver = u.driver || (/fan/.test(name) && !/belt|pulley/.test(name) ? 'fan' : 'crank');
      this.rots.push({
        o, name, q0: o.quaternion.clone(), axis: axisB2T(u.axis, [1, 0, 0]),
        ratio: Number.isFinite(+u.ratio) ? +u.ratio : guessRatio(name), driver,
        dir: u.reverse ? -1 : 1,
      });
    }

    // Pistonlar (part_piston_N varsa): krank-biyel kinematiği, Z16XE strok 81.5 mm, biyel ~129 mm (doğrulanmadı)
    this.pistons = [];
    for (let n = 1; n <= 4; n++) {
      const o = registry.get(`part_piston_${n}`) || registry.get(`piston_${n}`);
      if (o) this.pistons.push({ o, n, p0: o.position.clone() });
    }

    // Bujiler ve enjektörler
    const order = cfg.firing_order?.length ? cfg.firing_order : [1, 3, 4, 2];
    this.fireAngle = {};     // sıkıştırma ÜÖN açısı (zaman hesabı)
    this.sparkAngle = {};    // kıvılcım (avanslı)
    this.injAngle = {};      // püskürtme başlangıcı
    order.forEach((cyl, i) => {
      this.fireAngle[cyl] = (i * 720) / order.length;
      this.sparkAngle[cyl] = this.fireAngle[cyl];
      this.injAngle[cyl] = this.fireAngle[cyl] + 390;
    });
    for (const pc of cfg.cylinders || []) {   // engine_cycle.json cycle.per_cylinder
      const n = +pc.cylinder;
      if (!n) continue;
      if (Number.isFinite(pc.tdc_compression_deg)) this.fireAngle[n] = pc.tdc_compression_deg;
      if (Number.isFinite(pc.spark_deg)) this.sparkAngle[n] = pc.spark_deg;
      if (Number.isFinite(pc.injection_start_deg)) this.injAngle[n] = pc.injection_start_deg;
    }
    this.plugs = [];
    this.injectors = [];
    for (let n = 1; n <= 4; n++) {
      const pPos = this._find([`anchor__spark_plug_${n}__tip`, `anchor__spark_plug_${n}__gap`, `part_spark_plug_${n}`, `part_spark_plug_cyl${n}`, `spark_plug_${n}`],
        [CYL_X[n], 1.40, 0.80]);
      const iPos = this._find([`anchor__injector_${n}__tip`, `part_injector_${n}`, `injector_${n}`], [CYL_X[n], 1.18, 0.62]);
      const ps = sprite(0x5aa8ff, 0.11);
      ps.position.copy(pPos.p);
      const el = document.createElement('div');
      el.className = 'tag tag-cyl';
      el.textContent = String(n);
      const label = new CSS2DObject(el);
      label.position.copy(pPos.p).add(new THREE.Vector3(0, 0.07, 0));
      label.visible = false;
      const is = sprite(0xffe066, 0.07);
      is.position.copy(iPos.p);
      this.group.add(ps, label, is);
      this.plugs.push({ n, sprite: ps, label, t: 0, fromModel: pPos.model, obj: registry.get(`part_spark_plug_${n}`) });
      this.injectors.push({ n, sprite: is, t: 0, fromModel: iPos.model });
    }
    this.hasEngineModel = this.plugs.some((p) => p.fromModel) || registry.parts.has('part_engine_block');

    // Göstergeler
    this.needles = [];
    for (const [name, o] of registry.needles) {
      const u = o.userData || {};
      const kind = /tach|rev|rpm|devir/.test(name) ? 'tach' : /speed|hiz/.test(name) ? 'speed' : /temp|cool|sicak/.test(name) ? 'temp' : /fuel|yakit/.test(name) ? 'fuel' : 'other';
      const def = { tach: [0, 7000, 240], speed: [0, 240, 240], temp: [50, 130, 90], fuel: [0, 1, 90], other: [0, 1, 90] }[kind];
      this.needles.push({
        o, name, kind, q0: o.quaternion.clone(), axis: axisB2T(u.axis, [0, 1, 0]),
        min: Number.isFinite(+u.min) ? +u.min : def[0], max: Number.isFinite(+u.max) ? +u.max : def[1],
        sweep: Number.isFinite(+u.sweep_deg) ? +u.sweep_deg : def[2], val: 0,
      });
    }

    // Yakıt pompası (depoda) — "uğultu" görseli
    const pump = registry.get('part_fuel_pump');
    this.pump = pump ? { o: pump, p0: pump.position.clone(), ring: sprite(0xe8c440, 0.22) } : null;
    if (this.pump) { this.pump.ring.position.copy(worldCenter(pump)); this.group.add(this.pump.ring); }
    this.starter = registry.get('part_starter') || registry.get('part_starter_motor');
    if (this.starter) this.starterP0 = this.starter.position.clone();

    this.showLabels = false;
  }

  _find(names, fallbackBlender) {
    for (const n of names) {
      const p = this.reg.resolvePoint(n);
      if (p) return { p, model: true };
    }
    return { p: b2t(fallbackBlender), model: false };
  }

  /** Silindirin zamanı: 0 İş, 1 Egzoz, 2 Emme, 3 Sıkıştırma */
  stroke(n) {
    const ph = (((sim.crankAngle - this.fireAngle[n]) % 720) + 720) % 720;
    return Math.floor(ph / 180);
  }

  setLabels(v) {
    this.showLabels = v;
    for (const p of this.plugs) p.label.visible = v;
  }

  update(dt, t) {
    const rpm = sim.rpm;
    const prev = sim.crankAngle;
    const dA = (rpm / 60) * 360 * dt * sim.timeScale;   // ağır çekim yalnızca mekanik harekete uygulanır
    const total = prev + dA;
    sim.crankAngle = total % 720;
    this.acc = (this.acc || 0) + dA;   // birikimli (oranlı kasnaklar için sıçramasız)
    const firing = sim.conditions.engine_running || sim.conditions.cranking;

    // Ateşleme ve enjeksiyon olayları (açı geçişleriyle; kare atlansa bile kaçmaz)
    if (firing && dA > 0) {
      for (const p of this.plugs) {
        if (crossed(prev, total, this.sparkAngle[p.n])) p.t = 1;
        const inj = this.injectors[p.n - 1];
        if (crossed(prev, total, this.injAngle[p.n])) inj.t = 1;
      }
    }
    // Parlama süresi: gerçek zamanda en az ~70 ms görünür; ağır çekimde açıya bağlı uzar
    const decay = dt / Math.max(0.07, (40 / 360) * (60 / Math.max(rpm, 1)) / Math.max(sim.timeScale, 1e-3));
    for (const p of this.plugs) {
      p.t = Math.max(0, p.t - decay);
      p.sprite.material.opacity = p.t;
      p.sprite.scale.setScalar(0.06 + 0.1 * p.t);
    }
    for (const i of this.injectors) {
      i.t = Math.max(0, i.t - decay * 0.8);
      i.sprite.material.opacity = i.t * 0.9;
      i.sprite.scale.set(0.03 + 0.03 * i.t, 0.05 + 0.08 * i.t, 1);
    }

    // rot_* pivotları
    const q = new THREE.Quaternion();
    const fanTarget = sim.conditions.fan_on ? 2200 : 0;
    this._fanRpm = (this._fanRpm || 0) + (fanTarget - (this._fanRpm || 0)) * (1 - Math.exp(-1.5 * dt));
    this.fanAngle = (this.fanAngle + (this._fanRpm / 60) * 360 * dt * sim.timeScale) % 360;
    for (const r of this.rots) {
      const ang = r.driver === 'fan' ? this.fanAngle : (this.acc * r.ratio) % 360;
      q.setFromAxisAngle(r.axis, THREE.MathUtils.degToRad(ang) * r.dir);
      r.o.quaternion.copy(r.q0).multiply(q);
    }
    // Pistonlar
    const R = 0.04075, L = 0.129;
    for (const p of this.pistons) {
      const th = THREE.MathUtils.degToRad(sim.crankAngle - this.fireAngle[p.n]);
      const x = R * Math.cos(th) + Math.sqrt(L * L - (R * Math.sin(th)) ** 2) - L - R;   // ÜÖN'de 0
      p.o.position.copy(p.p0).add(new THREE.Vector3(0, x, 0));
    }

    // Göstergeler
    const fuelOn = sim.ignition >= 2;
    for (const n of this.needles) {
      const v = n.kind === 'tach' ? rpm : n.kind === 'speed' ? sim.speedKmh : n.kind === 'temp' ? (fuelOn ? sim.coolantC : n.min) : n.kind === 'fuel' ? (fuelOn ? sim.fuelLevel : 0) : 0;
      const target = THREE.MathUtils.clamp((v - n.min) / (n.max - n.min), 0, 1);
      n.val += (target - n.val) * (1 - Math.exp(-(n.kind === 'tach' ? 10 : 1.5) * dt));
      q.setFromAxisAngle(n.axis, THREE.MathUtils.degToRad(n.sweep * n.val));
      n.o.quaternion.copy(n.q0).multiply(q);
    }

    // Yakıt pompası uğultusu
    if (this.pump) {
      const on = sim.conditions.fuel_pump_running;
      this.pump.o.position.copy(this.pump.p0);
      if (on) this.pump.o.position.x += Math.sin(t * 190) * 0.0012;
      this.pump.ring.material.opacity = on ? 0.35 + 0.25 * Math.sin(t * 25) : 0;
    }
    if (this.starter) {
      this.starter.position.copy(this.starterP0);
      if (sim.conditions.cranking) this.starter.position.y += Math.sin(t * 160) * 0.0015;
    }
  }
}

/** prev→cur aralığı (açı, birikimli) hedef açıyı (mod 720) geçti mi */
function crossed(prev, cur, target) {
  const t = ((target % 720) + 720) % 720;
  const base = prev - (prev % 720);
  for (const k of [base + t - 720, base + t, base + t + 720]) if (k > prev && k <= cur) return true;
  return false;
}

export { keyOf };

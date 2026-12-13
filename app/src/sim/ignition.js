// Kontak ve motor durum makinesi (docs/05-mimari.md §7). Veri: data/systems/engine_cycle.json (yoksa varsayılanlar).
import * as THREE from 'three';
import { bus } from '../core/events.js';
import { sim, setCondition, setMessage, IGN_LABELS } from './state.js';

// Sözleşme §7 varsayılanları. Rölanti 828 dev/dk muayene ölçümü (docs/02 §B); diğerleri doğrulanmadı.
const DEFAULTS = {
  idle_rpm: 828,
  cranking_rpm: 250,
  crank_to_start_s: 1.1,
  start_flare_rpm: 1250,
  flare_s: 1.6,
  stop_s: 1.1,
  fuel_pump_prime_s: 2,
  firing_order: [1, 3, 4, 2],
  inhibitor_gears: ['P', 'N'],
  thermostat_open_c: 92,
  fan_on_c: 100,
  fan_off_c: 96,
  warmup_c_per_s: 0.6,      // hızlandırılmış ısınma (gerçekte ~10 kat yavaş)
  cold_idle_extra_rpm: 180,
  states: {},
  running: {},
  bulb_check_s: {},
};

/** Anahtar(lar)ı derin ara: ilk eşleşen değeri döndür */
function deepFind(obj, re, test = () => true, depth = 0) {
  if (!obj || typeof obj !== 'object' || depth > 5) return undefined;
  for (const [k, v] of Object.entries(obj)) if (re.test(k) && test(v)) return v;
  for (const v of Object.values(obj)) {
    const r = deepFind(v, re, test, depth + 1);
    if (r !== undefined) return r;
  }
  return undefined;
}
const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
const numOf = (v) => (isNum(v) ? v : isNum(v?.value) ? v.value : undefined);

/** engine_cycle.json'u esnek biçimde normalize et */
export function normalizeCycle(json) {
  const c = structuredClone(DEFAULTS);
  if (!json || typeof json !== 'object') return { ...c, __source: 'varsayılan' };
  const num = (re) => numOf(deepFind(json, re, (v) => numOf(v) !== undefined));
  const set = (k, v) => { if (v !== undefined) c[k] = v; };
  set('idle_rpm', num(/^(idle_rpm|rpm_idle|idle)$/i) ?? num(/idle.*rpm|rpm.*idle/i));
  set('cranking_rpm', num(/^(cranking_rpm|crank_rpm|starter_rpm)$/i) ?? num(/crank.*rpm/i));
  set('crank_to_start_s', num(/^(crank_to_start_s|catch_time_s|crank_time_s|crank_duration_s|cranking_s)$/i) ?? num(/crank.*(time|dur|_s$)/i));
  set('fuel_pump_prime_s', num(/^(fuel_pump_prime_s|prime_s|prime_time_s)$/i) ?? num(/prime/i));
  set('start_flare_rpm', num(/flare.*rpm/i));
  const fo0 = deepFind(json, /firing_order/i, (v) => Array.isArray(v) || typeof v === 'string' || Array.isArray(v?.value));
  const fo = Array.isArray(fo0?.value) ? fo0.value : fo0;
  if (Array.isArray(fo) && fo.length >= 2) c.firing_order = fo.map(Number).filter(isNum);
  else if (typeof fo === 'string') c.firing_order = fo.split(/[^0-9]+/).map(Number).filter((n) => n > 0);
  const inh = deepFind(json, /inhibitor|start_gears|allowed_gears|start_allowed/i, Array.isArray);
  if (inh) c.inhibitor_gears = inh.map(String);
  set('thermostat_open_c', num(/thermostat.*(open|_c)/i));
  set('fan_on_c', num(/^fan_(low_)?on(_c)?$/i));
  set('fan_off_c', num(/^fan_(low_)?off(_c)?$/i));
  // Isınma eğrisi (rölanti devri soğutma sıcaklığına göre) ve renk ölçeği
  const wc = json.warmup_curve;
  if (Array.isArray(wc?.points)) c.warmup = wc.points.filter((p) => isNum(p.coolant_c) && isNum(p.idle_rpm)).sort((a, b) => a.coolant_c - b.coolant_c);
  if (Array.isArray(wc?.coolant_color_scale)) c.coolant_color_scale = wc.coolant_color_scale;
  // Marş/ateşleme devir profili
  const prof = deepFind(json, /^rpm_profile$/i, Array.isArray);
  if (prof) c.rpm_profile = prof.filter((p) => isNum(p.t_s) && isNum(p.rpm));
  // Silindir başına açılar
  const pc = json.cycle?.per_cylinder;
  if (Array.isArray(pc)) c.cylinders = pc;
  // Kontak durumları: {states: {"0":{}, "I":{}, "II":{}, "III":{}}} ya da dizi [{id:"II", ...}]
  const st = json.states || json.ignition_states || json.key_states;
  if (Array.isArray(st)) for (const s of st) c.states[String(s.id ?? s.position ?? s.key)] = s;
  else if (st && typeof st === 'object') c.states = st;
  c.running = json.running || json.engine_running || json.run || c.states.running || {};
  c.bulb_check_s = json.bulb_check_s || json.bulb_check || {};
  c.__source = 'engine_cycle.json';
  c.__raw = json;
  return c;
}

const lampList = (o) => {
  if (!o || typeof o !== 'object') return null;
  const v = o.lamps_on ?? o.telltales_on ?? o.telltales ?? o.lamps ?? o.warning_lamps;
  return Array.isArray(v) ? v.map((x) => (typeof x === 'string' ? x : x?.lamp || x?.id)).filter(Boolean) : null;
};
const lampOffList = (o) => {
  if (!o || typeof o !== 'object') return null;
  const v = o.lamps_off ?? o.telltales_off;
  return Array.isArray(v) ? v.map((x) => (typeof x === 'string' ? x : x?.lamp || x?.id)).filter(Boolean) : null;
};

export class IgnitionSim {
  constructor({ controls, lamps, registry, cycleJson }) {
    this.controls = controls;
    this.lamps = lamps;
    this.reg = registry;
    this.cfg = normalizeCycle(cycleJson);
    this.key = controls.role('ignition');
    this.gear = controls.role('gear');
    this.primeLeft = 0;
    this.crankT = 0;
    this.flareT = 0;
    this.bulbT = 0;
    this.noise = 0;
    sim.gear = this.gear ? String(controls.stateOf(this.gear.id)?.id) : 'P';
    if (!this.gear) sim.controls.set('gear_selector', sim.gear);

    // Kontak lambaları: veri yoksa isimden tahmin
    const allLamps = [...registry.lamps.keys()];
    const st = (n) => this.cfg.states[n] || this.cfg.states[['0', 'I', 'II', 'III'].indexOf(n)] || this.cfg.states[{ 0: 'off', I: 'acc', II: 'on', III: 'start' }[n]];
    const ttRaw = st('II')?.telltales;
    const ttObjs = Array.isArray(ttRaw) && ttRaw.some((x) => x && typeof x === 'object') ? ttRaw.filter((x) => x?.lamp) : null;
    this.telltalesII = lampList(st('II')) || allLamps.filter((l) => /tt_|telltale|warn|ikaz/.test(l));
    if (ttObjs) {
      // {lamp, until:'engine_running'} | {lamp, off_after_s: 3}
      this.offRunning = ttObjs.filter((x) => x.until === 'engine_running').map((x) => x.lamp);
      this.bulbCheck = Object.fromEntries(ttObjs.filter((x) => isNum(x.off_after_s)).map((x) => [x.lamp, x.off_after_s]));
    } else {
      this.offRunning = lampOffList(this.cfg.running) || this.telltalesII.filter((l) => /batt|charg|alternator|oil|mil|check|engine|emission/.test(l));
      const bc = this.cfg.bulb_check_s;
      this.bulbCheck = Object.keys(bc).length ? bc : Object.fromEntries(this.telltalesII.filter((l) => /abs|airbag|srs/.test(l)).map((l) => [l, 3.5]));
    }
    this.lampsI = lampList(st('I')) || [];

    bus.on('control:changed', (e) => this._onControl(e));
    if (this.key) this._setIgnition(this.key.idx, 0, true);
  }

  _onControl({ id, idx, state, prev }) {
    if (this.gear && id === this.gear.id) {
      sim.gear = String(state.id);
      bus.emit('sim:changed');
      if (sim.engine === 'running' && !['P', 'N'].includes(sim.gear)) setMessage(`Vites ${sim.gear}: araç sürünme eğiliminde (fren basılı varsayılır).`);
    }
    if (this.key && id === this.key.id) this._setIgnition(idx, this.key.rec.states.findIndex((s) => s === prev));
  }

  /** Anahtar yoksa (iç mekan modeli/kumanda verisi gelmeden) HUD'dan sürülebilir. */
  setKey(level) {
    level = THREE.MathUtils.clamp(level, 0, 3);
    if (this.key) this.controls.set(this.key.id, Math.min(level, this.key.rec.states.length - 1));
    else this._setIgnition(level, sim.ignition);
  }

  /** HUD'daki vites düğmeleri */
  setGear(g) {
    if (this.gear) this.controls.set(this.gear.id, g);
    else { sim.gear = g; sim.controls.set('gear_selector', g); bus.emit('sim:changed'); }
  }

  _setIgnition(level, prevLevel, initial = false) {
    const prev = initial ? 0 : sim.ignition;
    sim.ignition = level;
    setCondition('accessory', level >= 1);
    setCondition('ignition_on', level >= 2);
    this.lamps.set('ign:I', this.lampsI, level >= 1);

    if (level >= 2 && prev < 2) {
      // II: ikaz lambaları ve yakıt pompası ön basıncı
      this.lamps.set('ign:II', this.telltalesII, true);
      this.bulbT = 0;
      this.primeLeft = this.cfg.fuel_pump_prime_s;
      setCondition('fuel_pump_running', true);
      setMessage(`Kontak açık: ikaz lambaları yandı, yakıt pompası ${this.cfg.fuel_pump_prime_s} sn ön basınç veriyor.`);
    }
    if (level === 3) this._startCrank();
    if (level < 2) {
      this.lamps.release('ign:II');
      this.lamps.release('ign:run');
      this.primeLeft = 0;
      setCondition('fuel_pump_running', false);
      setCondition('cranking', false);
      if (sim.engine !== 'off') {
        sim.engine = 'stopping';
        setCondition('engine_running', false);
        setMessage('Kontak kapatıldı: ateşleme ve enjeksiyon kesildi, motor duruyor.');
      } else if (!initial) setMessage(level === 1 ? 'Aksesuar konumu: radyo vb. çalışır, motor sistemleri kapalı.' : 'Kontak kapalı.');
    }
    if (level === 2 && prev === 3 && sim.engine === 'cranking') {
      // Erken bırakıldı
      sim.engine = 'stopping';
      setCondition('cranking', false);
      setMessage('Anahtar erken bırakıldı: motor ateşlemedi.');
    }
    if (!this.key) { sim.controls.set('ignition_key', IGN_LABELS[level]); sim.controls.set('ignition', IGN_LABELS[level]); }
    bus.emit('ignition:changed', { level, label: IGN_LABELS[level] });
    bus.emit('sim:changed');
  }

  _startCrank() {
    if (sim.engine === 'running' || sim.engine === 'starting') {
      setMessage('Motor zaten çalışıyor: marş basılmaz (anahtar II\'ye döner).');
      setTimeout(() => this.setKey(2), 350);
      return;
    }
    if (!this.cfg.inhibitor_gears.includes(sim.gear)) {
      setMessage(`Marş kilidi: vites ${sim.gear}. AF13'te marş yalnızca P veya N konumunda basar.`);
      setTimeout(() => this.setKey(2), 500);
      return;
    }
    sim.engine = 'cranking';
    this.crankT = 0;
    setCondition('cranking', true);
    setCondition('fuel_pump_running', true);
    setMessage(`Marş: krank ~${this.cfg.cranking_rpm} dev/dk dönüyor; ateşleme ${this.cfg.firing_order.join('-')} ve enjeksiyon başladı.`);
  }

  update(dt) {
    const c = this.cfg;
    if (dt <= 0) return;
    // yakıt pompası ön basınç sayacı
    if (this.primeLeft > 0) {
      this.primeLeft -= dt;
      if (this.primeLeft <= 0 && !sim.conditions.cranking && !sim.conditions.engine_running) setCondition('fuel_pump_running', false);
    }
    // ampul testi (ABS, airbag vb. birkaç saniye sonra söner)
    if (sim.ignition >= 2) {
      this.bulbT += dt;
      for (const [l, s] of Object.entries(this.bulbCheck)) if (this.bulbT >= s) this.lamps.set('ign:II', [l], false);
    }

    sim.idleTarget = this._idleTarget();   // rölanti ayar valfi hedefi (drivetrain.js okur)
    const target = (v, rate) => { sim.rpm += (v - sim.rpm) * (1 - Math.exp(-rate * dt)); };
    switch (sim.engine) {
      case 'cranking':
        this.crankT += dt;
        if (c.rpm_profile?.length) sim.rpm = this._profile(this.crankT);
        else target(c.cranking_rpm, 6);
        if (this.crankT >= c.crank_to_start_s) {
          sim.engine = 'starting';
          this.flareT = 0;
          setCondition('cranking', false);
          setCondition('engine_running', true);
          setCondition('fuel_pump_running', true);
          this.lamps.set('ign:II', this.offRunning, false);
          setMessage(`Motor ateşledi → rölanti (soğukken biraz yüksek, ısınınca ${c.idle_rpm} dev/dk). Anahtar yay ile II'ye döndü; şarj ve yağ lambaları söndü.`);
          if (this.key && sim.ignition === 3) this.controls.set(this.key.id, 2, { source: 'spring' });
          else if (!this.key) this._setIgnition(2, 3);
        }
        break;
      case 'starting': {
        this.flareT += dt;
        if (c.rpm_profile?.length) {
          // profil (yakalama sonrası yükselme ve düşüş), sonra ısınma eğrisindeki rölantiye yumuşak geçiş
          const t = c.crank_to_start_s + this.flareT;
          const last = c.rpm_profile[c.rpm_profile.length - 1].t_s;
          const pr = this._profile(Math.min(t, last));
          const blend = THREE.MathUtils.clamp((t - 2) / Math.max(last - 2, 0.1), 0, 1);
          sim.rpm = pr + (this._idleTarget() - pr) * blend * blend;
          if (t >= last) sim.engine = 'running';
        } else {
          const k = this.flareT / c.flare_s;
          target(k < 0.3 ? c.start_flare_rpm : this._idleTarget(), k < 0.3 ? 5 : 1.6);
          if (k >= 1) sim.engine = 'running';
        }
        break;
      }
      case 'running':
        this.noise += (Math.random() - 0.5) * dt * 40;
        this.noise *= 0.97;
        if (sim.engineModel && sim.driveRpm > 0) sim.rpm = sim.driveRpm + this.noise * 0.3;   // sürüş zinciri (drivetrain.js): rölanti ayarı dahil
        else if (sim.driveRpm > this._idleTarget() + 20) target(sim.driveRpm + this.noise, 5);   // sürüş (gaz)
        else target(this._idleTarget() + this.noise, 2);
        break;
      case 'stopping':
        target(0, 3.2);
        if (sim.rpm < 15) { sim.rpm = 0; sim.engine = 'off'; bus.emit('sim:changed'); }
        break;
      default:
        sim.rpm = 0;
    }

    // Soğutma sıvısı (hızlandırılmış)
    const running = sim.conditions.engine_running;
    if (running) {
      const fan = sim.conditions.fan_on;
      if (sim.coolantC < c.thermostat_open_c) sim.coolantC += c.warmup_c_per_s * dt;
      else sim.coolantC += (fan ? -0.18 : 0.09) * dt;
    } else if (sim.coolantC > 20) sim.coolantC = Math.max(20, sim.coolantC - 0.04 * dt);
    setCondition('thermostat_open', sim.coolantC >= c.thermostat_open_c || (sim.conditions.thermostat_open && sim.coolantC > c.thermostat_open_c - 4));
    const fanOn = sim.ignition >= 2 && (sim.coolantC >= c.fan_on_c || (sim.conditions.fan_on && sim.coolantC > c.fan_off_c));
    setCondition('fan_on', fanOn);
  }

  _idleTarget() {
    const w = this.cfg.warmup;
    if (w?.length >= 2) {
      // engine_cycle.json warmup_curve: soğutma sıcaklığına göre rölanti
      const T = sim.coolantC;
      if (T <= w[0].coolant_c) return w[0].idle_rpm;
      for (let i = 0; i < w.length - 1; i++) {
        const a = w[i], b = w[i + 1];
        if (T <= b.coolant_c) return a.idle_rpm + (b.idle_rpm - a.idle_rpm) * ((T - a.coolant_c) / Math.max(b.coolant_c - a.coolant_c, 1e-3));
      }
      return w[w.length - 1].idle_rpm;
    }
    const cold = THREE.MathUtils.clamp((70 - sim.coolantC) / 50, 0, 1);
    return this.cfg.idle_rpm + cold * this.cfg.cold_idle_extra_rpm;
  }

  _profile(t) {
    const p = this.cfg.rpm_profile;
    if (t <= p[0].t_s) return p[0].rpm;
    for (let i = 0; i < p.length - 1; i++) {
      if (t <= p[i + 1].t_s) return p[i].rpm + (p[i + 1].rpm - p[i].rpm) * ((t - p[i].t_s) / (p[i + 1].t_s - p[i].t_s));
    }
    return p[p.length - 1].rpm;
  }
}

// Elektrik devreleri: data/systems/electrical.json → aktiflik mantığı, yük lambaları, akan parçacıklı yol.
import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { bus } from '../core/events.js';
import { sim, IGN_LABELS } from './state.js';
import { FlowLine, resolvePath, glowTexture } from './flows.js';

const ANCHOR_TR = {
  ctl_ignition_key: 'kontak anahtarı', body: 'şase', engine: 'motor şasesi', selector_switch: 'vites konum anahtarı',
  fuse_box_cabin: 'kabin sigorta kutusu', fuse_box_engine: 'motor bölmesi sigorta kutusu', relay_box: 'röle kutusu',
  instrument_cluster: 'gösterge paneli', starter: 'marş motoru', alternator: 'alternatör', ecu: 'motor beyni (ECU)',
  radiator_fan: 'radyatör fanı', fan_control_unit: 'fan kontrol ünitesi', ctl_light_switch: 'far anahtarı', ctl_hazard_switch: 'dörtlü düğmesi',
};
const IGN_ALIASES = { off: 0, '0': 0, lock: 0, acc: 1, i: 1, accessory: 1, on: 2, ii: 2, run: 2, start: 3, iii: 3, crank: 3 };
const ignLevel = (v) => IGN_ALIASES[String(v).toLowerCase()] ?? (Number.isFinite(+v) ? +v : null);

/** requires.ignition yorumu: "any" | "I" (≥I) | "II" (≥II) | "III" (=III) | ["0","II"] (liste) */
function ignitionOk(req) {
  if (req == null || req === 'any' || req === '*') return true;
  if (Array.isArray(req)) return req.some((r) => ignLevel(r) === sim.ignition);
  const lv = ignLevel(req);
  if (lv == null) return true;
  if (lv === 0) return sim.ignition === 0;
  if (lv === 3) return sim.ignition === 3;
  return sim.ignition >= lv;
}

function triggerOk(tr) {
  if (!tr) return true;
  if (Array.isArray(tr)) return tr.some(triggerOk);
  if (tr.any) return tr.any.some(triggerOk);
  if (tr.all) return tr.all.every(triggerOk);
  let ok = true;
  if (tr.control) {
    const st = sim.controls.get(tr.control);
    const states = tr.states || (tr.state != null ? [tr.state] : null);
    ok = ok && st != null && (!states || states.map(String).includes(String(st)));
    // 'door' konumu (tavan lambası): yalnız bir kapı/bagaj açıkken yanar
    if (ok && String(st) === 'door') ok = !!(sim.conditions.door_open || sim.conditions.tailgate_open);
  }
  if (tr.condition) {
    // "also": koşula alternatif (VEYA) koşullar, ör. engine_running VEYA cranking
    const conds = [tr.condition, ...(Array.isArray(tr.also) ? tr.also : [])];
    const anyCond = conds.some((c) => !!sim.conditions[c]);
    ok = tr.control ? ok && anyCond : anyCond;
  }
  if (tr.ignition) ok = ok && ignitionOk(tr.ignition);
  if (tr.engine != null) ok = ok && (tr.engine === 'running' ? sim.conditions.engine_running : sim.engine === tr.engine);
  return ok;
}

function requiresOk(req, tr) {
  if (!req) return true;
  let ok = Number.isFinite(req.ignition_min) ? sim.ignition >= req.ignition_min : ignitionOk(req.ignition);
  if (req.condition) ok = ok && !!sim.conditions[req.condition];
  if (Array.isArray(req.conditions)) ok = ok && req.conditions.every((c) => !!sim.conditions[c]);
  if (req.controls && typeof req.controls === 'object') {
    // controls_apply_to_states: yalnızca tetik bu durumlardayken kontrol şartı uygulanır
    const applies = !Array.isArray(req.controls_apply_to_states) || !tr?.control
      || req.controls_apply_to_states.map(String).includes(String(sim.controls.get(tr.control)));
    if (applies) {
      for (const [cid, states] of Object.entries(req.controls)) {
        const st = sim.controls.get(cid);
        if (st == null) continue;   // kumanda henüz yok: şartı engelleme
        if (Array.isArray(states) && !states.map(String).includes(String(st))) ok = false;
      }
    }
  }
  if (req.engine_running != null) ok = ok && sim.conditions.engine_running === !!req.engine_running;
  return ok;
}

export class CircuitSystem {
  constructor(registry, circuits, lamps, fx, partsById) {
    this.reg = registry;
    this.lamps = lamps;
    this.partsById = partsById;
    this.fx = new THREE.Group();
    this.fx.name = '__electrical';
    this.fx.visible = false;
    fx.add(this.fx);
    this.list = (circuits || []).filter((c) => c && c.id).map((c) => ({
      def: c, id: c.id, active: false, lines: null, missing: [], markers: [],
    }));
    this.byId = new Map(this.list.map((c) => [c.id, c]));
    this.previewId = null;
    this.visible = false;
    const re = () => this.evaluate();
    bus.on('control:changed', re);
    bus.on('sim:changed', re);
    bus.on('ignition:changed', re);
    this.evaluate();
  }

  evaluate() {
    for (const c of this.list) {
      const a = triggerOk(c.def.trigger) && requiresOk(c.def.requires, c.def.trigger);
      if (a === c.active) continue;
      c.active = a;
      // flasher: true → yükler flaşör rölesinin fazında yanıp söner (sinyal, dörtlü)
      this.lamps.set('circuit:' + c.id, (c.def.loads || []).filter((l) => l.startsWith('lamp_')), a, { blink: !!c.def.flasher });
      if (c.lines) this._style(c);
      bus.emit('circuit:changed', { id: c.id, active: a });
    }
  }

  activeList() { return this.list.filter((c) => c.active); }

  /** Kumanda bu durumdayken tetiklenen, kontak yeterli ama başka bir kumandanın konumu yüzünden açılmayan devreler */
  blockedByControls(controlId) {
    const out = [];
    for (const c of this.list) {
      if (c.active) continue;
      const trs = Array.isArray(c.def.trigger) ? c.def.trigger : [c.def.trigger];
      if (!trs.some((t) => t?.control === controlId) || !triggerOk(c.def.trigger)) continue;
      const req = c.def.requires;
      if (!req?.controls) continue;
      const save = sim.ignition;
      const need = Number.isFinite(req.ignition_min) ? req.ignition_min : 0;
      sim.ignition = Math.max(save, need);
      const ok = requiresOk({ ...req, controls: null }, c.def.trigger);
      sim.ignition = save;
      if (!ok) continue;
      for (const [cid, states] of Object.entries(req.controls)) {
        const st = sim.controls.get(cid);
        if (st != null && Array.isArray(states) && !states.map(String).includes(String(st))) out.push({ circuit: c, control: cid, states });
      }
    }
    return out;
  }

  /** Kumanda bu durumdayken tetiklenen ama yalnız kontak yüzünden açılmayan devreler: [{circuit, need}] */
  blockedByIgnition(controlId) {
    const out = [];
    for (const c of this.list) {
      if (c.active) continue;
      const trs = Array.isArray(c.def.trigger) ? c.def.trigger : [c.def.trigger];
      if (!trs.some((t) => t?.control === controlId)) continue;
      if (!triggerOk(c.def.trigger)) continue;
      const need = Number.isFinite(c.def.requires?.ignition_min) ? c.def.requires.ignition_min : ignLevel(c.def.requires?.ignition) ?? 0;
      if (need > sim.ignition) {
        // kontak yeterli olsaydı açılır mıydı?
        const save = sim.ignition;
        sim.ignition = need;
        const ok = requiresOk(c.def.requires, c.def.trigger);
        sim.ignition = save;
        if (ok) out.push({ circuit: c, need });
      }
    }
    return out;
  }

  /** Görselleri ilk kez gerektiğinde kur (anchor konumları o anda okunur). */
  _build(c) {
    if (c.lines) return;
    const d = c.def;
    const main = resolvePath(this.reg, d.path);
    const gnd = resolvePath(this.reg, d.ground);
    c.missing = [...main.missing, ...gnd.missing];
    c.lines = [];
    const g = new THREE.Group();
    g.name = '__circuit_' + c.id;
    if (main.pts.length >= 2) {
      const l = new FlowLine(main.pts, { color: 0xff5a2a, radius: 0.005, speed: 0.55, spacing: 0.09, particleSize: 0.03, name: c.id });
      l.kind = 'pos'; c.lines.push(l); g.add(l.group);
    }
    // Şase dönüşü: yükten şaseye (path son noktasından başlar)
    if (gnd.pts.length >= 1) {
      const start = main.pts.length ? [main.pts[main.pts.length - 1]] : [];
      const pts = [...start, ...gnd.pts];
      if (pts.length >= 2) {
        const l = new FlowLine(pts, { color: 0x3aa0ff, radius: 0.004, speed: 0.55, spacing: 0.09, particleSize: 0.026, name: c.id + '_gnd' });
        l.kind = 'gnd'; c.lines.push(l); g.add(l.group);
      }
    }
    // Sigorta işaretçisi
    const fusePos = this._fusePosition(d, main.pts);
    if (fusePos) {
      const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
        map: glowTexture(), color: 0x7dff6a, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending,
      }));
      sprite.scale.setScalar(0.09);
      sprite.position.copy(fusePos);
      sprite.renderOrder = 22;
      const el = document.createElement('div');
      el.className = 'tag tag-fuse';
      const f = d.fuse || {};
      el.textContent = `Sigorta ${f.id || '?'}${f.rating_a ? ' · ' + f.rating_a + ' A' : ''}${f.verified === false ? ' ⚠' : ''}`;
      const label = new CSS2DObject(el);
      label.position.copy(fusePos).add(new THREE.Vector3(0, 0.05, 0));
      g.add(sprite, label);
      c.markers.push({ sprite, label });
    }
    // Lamba olmayan yükler (pompa, motor, korna…): parçanın üstünde parlama
    for (const load of d.loads || []) {
      if (load.startsWith('lamp_')) continue;
      const obj = this.reg.get('part_' + load) || this.reg.get(load);
      const p = obj ? new THREE.Box3().setFromObject(obj).getCenter(new THREE.Vector3()) : this.reg.resolvePoint(`anchor__${load}__conn`);
      if (!p) continue;
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({
        map: glowTexture(), color: 0xffb03a, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending,
      }));
      sp.scale.setScalar(0.14);
      sp.position.copy(p);
      sp.renderOrder = 22;
      g.add(sp);
      c.markers.push({ sprite: sp, label: { visible: true }, load: true });
    }
    c.group = g;
    this.fx.add(g);
    this._style(c);
  }

  _fusePosition(d, pts) {
    const f = d.fuse;
    if (!f) return null;
    const id = String(f.id || '').toLowerCase().replace(/[^a-z0-9]/g, '');
    for (const n of [`part_fuse_${id}`, `fuse_${id}`, `anchor__fuse_${id}__in`, `anchor__fuse_box_engine__${id}`, `anchor__fuse_box_engine__${id}_in`]) {
      const p = this.reg.resolvePoint(n);
      if (p) return p;
    }
    // yol içinde sigorta kutusu anchor'ı
    const i = (d.path || []).findIndex((p) => typeof p === 'string' && /fuse/.test(p));
    if (i >= 0) return this.reg.resolvePoint(d.path[i]);
    return pts.length > 1 ? pts[1].clone() : null;
  }

  _style(c) {
    const preview = this.previewId === c.id;
    const dim = this.previewId && !preview;
    for (const l of c.lines || []) {
      l.setState(c.active, preview && !c.active);
      l.setOpacity(dim ? 0.25 : c.active || preview ? 1 : 0.4);
    }
    for (const m of c.markers) {
      const show = m.load ? c.active : c.active || preview;
      m.sprite.visible = show;
      m.label.visible = show;
    }
  }

  setVisible(v) {
    this.visible = v;
    this.fx.visible = v;
    if (v) for (const c of this.list) this._build(c);
    if (!v) this.preview(null);
  }

  preview(id) {
    this.previewId = id;
    if (id) this._build(this.byId.get(id));
    for (const c of this.list) if (c.lines) this._style(c);
    bus.emit('circuit:preview', id);
  }

  bounds(id) {
    const c = this.byId.get(id);
    if (!c) return null;
    this._build(c);
    const box = new THREE.Box3();
    for (const l of c.lines) { const b = l.bounds(); if (b) box.union(b); }
    return box.isEmpty() ? null : box;
  }

  /** Türkçe kısa açıklama: yol anchor'larından parça adları */
  explain(id) {
    const c = this.byId.get(id);
    if (!c) return '';
    const d = c.def;
    if (d.explanation_tr || d.description_tr) return d.explanation_tr || d.description_tr;
    const names = [];
    const nameOf = (a) => {
      if (typeof a !== 'string') return null;
      const m = /^anchor__(.+?)__(.+)$/.exec(a);
      if (!m) return null;
      const part = this.partsById.get(m[1]) || this.partsById.get(m[1].replace(/^ctl_/, ''));
      let n = part?.name_tr || ANCHOR_TR[m[1]] || m[1].replace(/^ctl_/, '').replace(/_/g, ' ');
      if (/pos|plus/.test(m[2]) && /battery/.test(m[1])) n += ' (+)';
      if (/fuse/.test(m[1]) && d.fuse?.id) n += ' ' + d.fuse.id;
      return n;
    };
    for (const p of [...(d.path || []), ...(d.ground || [])]) {
      const n = nameOf(p);
      if (n && names[names.length - 1] !== n) names.push(n);
    }
    const req = d.requires?.ignition;
    const ign = req && req !== 'any' ? ` Kontak ${Array.isArray(req) ? req.join('/') : req} konumunda olmalı.` : '';
    return (names.length ? names.join(' → ') + '.' : '') + ign;
  }

  update(dt, t) {
    if (!this.visible) return;
    for (const c of this.list) {
      if (!c.lines) continue;
      for (const l of c.lines) l.update(dt, t);
      for (const m of c.markers) if (m.sprite.visible) m.sprite.material.opacity = 0.6 + 0.4 * Math.sin(t * 6);
    }
  }

  ignitionLabel() { return IGN_LABELS[sim.ignition]; }
}

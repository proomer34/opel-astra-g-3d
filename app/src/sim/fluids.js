// Akışkan yolları: data/systems/fluids.json → koşula göre akan parçacıklar.
import * as THREE from 'three';
import { bus } from '../core/events.js';
import { sim, CONDITION_TEXT } from './state.js';
import { FlowLine, resolvePath } from './flows.js';

export const MEDIUM = {
  fuel:    { tr: 'Yakıt', color: '#e8c440', speed: 0.45, rpm: false, radius: 0.006 },
  coolant: { tr: 'Soğutma sıvısı', color: '#ff8a2a', speed: 0.35, rpm: true, radius: 0.009 },
  oil:     { tr: 'Motor yağı', color: '#d08a1c', speed: 0.25, rpm: true, radius: 0.007 },
  air:     { tr: 'Emme havası', color: '#eef4ff', speed: 1.1, rpm: true, radius: 0.014 },
  exhaust: { tr: 'Egzoz gazı', color: '#8d939b', speed: 1.4, rpm: true, radius: 0.014 },
  fuel_vapour: { tr: 'Yakıt buharı', color: '#c8e080', speed: 0.3, rpm: true, radius: 0.005 },
  brake_fluid: { tr: 'Fren hidroliği', color: '#c9b98a', speed: 0.2, rpm: false, radius: 0.004 },
  brake:   { tr: 'Fren hidroliği', color: '#c9b98a', speed: 0.2, rpm: false, radius: 0.004 },
  atf:     { tr: 'Şanzıman yağı (ATF)', color: '#d0302a', speed: 0.3, rpm: true, radius: 0.007 },
  refrigerant: { tr: 'Klima gazı', color: '#7fd6ff', speed: 0.5, rpm: true, radius: 0.006 },
  washer:  { tr: 'Cam suyu', color: '#4aa8ff', speed: 0.5, rpm: false, radius: 0.004 },
};

const COLD = new THREE.Color('#3a8dff'), HOT = new THREE.Color('#ff7a1a');

function condOk(c) {
  if (c == null || c === 'always') return true;
  if (Array.isArray(c)) return c.some(condOk);
  if (typeof c === 'object') {
    if (c.any) return c.any.some(condOk);
    if (c.all) return c.all.every(condOk);
    return true;
  }
  const neg = String(c).startsWith('!');
  const v = !!sim.conditions[neg ? c.slice(1) : c];
  return neg ? !v : v;
}

export function conditionText(c) {
  if (c == null) return 'Her zaman';
  if (Array.isArray(c)) return c.map(conditionText).join(' veya ');
  if (typeof c === 'object') return c.any ? c.any.map(conditionText).join(' veya ') : c.all ? c.all.map(conditionText).join(' ve ') : '';
  const neg = String(c).startsWith('!');
  const k = neg ? c.slice(1) : c;
  return (neg ? 'değil: ' : '') + (CONDITION_TEXT[k] || k);
}

export class FluidSystem {
  constructor(registry, flows, fx) {
    this.reg = registry;
    this.fx = new THREE.Group();
    this.fx.name = '__fluids';
    this.fx.visible = false;
    fx.add(this.fx);
    this.list = (flows || []).filter((f) => f && f.id).map((f) => ({ def: f, id: f.id, active: false, lines: null, missing: [] }));
    this.byId = new Map(this.list.map((f) => [f.id, f]));
    this.showInactive = false;
    this.previewId = null;
    bus.on('sim:changed', () => this.evaluate());
    this.evaluate();
  }

  medium(f) { return MEDIUM[f.def.medium] || { tr: f.def.medium || 'Akışkan', color: '#ffffff', speed: 0.4, rpm: false, radius: 0.006 }; }

  _build(f) {
    if (f.lines) return;
    const m = this.medium(f), d = f.def;
    const color = d.color || m.color;
    const opts = { color, radius: d.radius ?? m.radius, speed: m.speed, spacing: m.radius > 0.01 ? 0.16 : 0.11,
      particleSize: m.radius > 0.01 ? 0.06 : 0.04, name: f.id };
    f.lines = [];
    f.group = new THREE.Group();
    const main = resolvePath(this.reg, d.path);
    f.missing = [...main.missing];
    if (main.pts.length >= 2) f.lines.push(new FlowLine(main.pts, opts));
    for (const br of d.branches || []) {
      const from = this.reg.resolvePoint(br.from);
      const tos = Array.isArray(br.to) ? br.to : [br.to];
      for (const t of tos) {
        if (t === '…' || t === '...') continue;
        const via = resolvePath(this.reg, br.via || []);
        const end = this.reg.resolvePoint(t);
        if (!from || !end) { f.missing.push(!from ? br.from : t); continue; }
        f.lines.push(new FlowLine([from, ...via.pts, end], { ...opts, radius: opts.radius * 0.7, name: f.id + '_br' }));
      }
    }
    for (const l of f.lines) f.group.add(l.group);
    this.fx.add(f.group);
    this._style(f);
  }

  evaluate() {
    for (const f of this.list) {
      // Motor tahrikli akışkanlar (pompa/piston) motor dönmüyorsa akmaz
      const a = condOk(f.def.condition) && (!this.medium(f).rpm || f.def.requires_rotation === false || sim.conditions.engine_running || sim.conditions.cranking);
      if (a !== f.active) {
        f.active = a;
        if (f.lines) this._style(f);
        bus.emit('flow:changed', { id: f.id, active: a });
      }
    }
  }

  _style(f) {
    const prev = this.previewId === f.id;
    const show = f.active || prev || this.showInactive;
    f.group.visible = show;
    for (const l of f.lines) {
      l.setState(f.active, prev && !f.active);
      l.setOpacity(this.previewId && !prev ? 0.25 : f.active || prev ? 1 : 0.35);
    }
  }

  /** visible: akışlar gösterilsin mi; showInactive: pasif yollar soluk görünsün mü (Akışkanlar modu) */
  setVisible(visible, showInactive = false) {
    this.fx.visible = visible;
    this.showInactive = showInactive;
    if (visible) for (const f of this.list) this._build(f);
    if (!visible) this.previewId = null;
    for (const f of this.list) if (f.lines) this._style(f);
  }

  preview(id) {
    this.previewId = id;
    if (id) this._build(this.byId.get(id));
    for (const f of this.list) if (f.lines) this._style(f);
  }

  bounds(id) {
    const f = this.byId.get(id);
    if (!f) return null;
    this._build(f);
    const box = new THREE.Box3();
    for (const l of f.lines) { const b = l.bounds(); if (b) box.union(b); }
    return box.isEmpty() ? null : box;
  }

  activeList() { return this.list.filter((f) => f.active); }

  /** engine_cycle.json warmup_curve.coolant_color_scale varsa ona göre, yoksa mavi→turuncu */
  coolantColor(c) {
    const sc = this.colorScale;
    if (Array.isArray(sc) && sc.length >= 2) {
      let i = 0;
      while (i < sc.length - 2 && c > sc[i + 1].c) i++;
      const a = sc[i], b = sc[i + 1];
      const k = THREE.MathUtils.clamp((c - a.c) / (b.c - a.c), 0, 1);
      return new THREE.Color(a.color).lerp(new THREE.Color(b.color), k);
    }
    return COLD.clone().lerp(HOT, THREE.MathUtils.clamp((c - 20) / 75, 0, 1));
  }

  update(dt) {
    if (!this.fx.visible) return;
    const rpmK = sim.rpm > 0 ? THREE.MathUtils.clamp(sim.rpm / 828, 0.3, 4) : 0.3;
    const coolant = this.coolantColor(sim.coolantC);
    for (const f of this.list) {
      if (!f.lines || !f.group.visible) continue;
      const m = this.medium(f);
      const sp = m.speed * (m.rpm ? rpmK : 1);
      for (const l of f.lines) {
        l.setSpeed(sp);
        if (f.def.medium === 'coolant' && !f.def.color) l.setColor(coolant);
        l.update(dt);
      }
    }
  }
}

// İç mekan kumandaları (ctl_*): data/controls.json'a göre durum + animasyon.
import * as THREE from 'three';
import { axisB2T, b2t, isPoint3 } from '../core/coords.js';
import { tween } from '../core/anim.js';
import { bus } from '../core/events.js';
import { sim } from '../sim/state.js';
import { keyOf } from '../core/registry.js';

const TYPE_TR = { rotary: 'Döner anahtar', push: 'Basmalı düğme', toggle: 'Açma/kapama düğmesi', key: 'Kontak anahtarı', lever: 'Kol', slider: 'Sürgü' };
export { TYPE_TR };

/** Kumanda kaydını isimden tahmin et (controls.json'da yoksa). */
function guessRecord(name, u = {}) {
  const id = name.replace(/^ctl_/, '');
  const t = u.ctl_type || u.type;
  const axis = Array.isArray(u.axis) ? u.axis : null;
  if (t && !/ignition|gear|selector/.test(id)) {
    const base = { id, mesh: name, name_tr: u.name_tr || id.replace(/_/g, ' '), type: t, axis: axis || [0, 1, 0], __guess: true };
    if (t === 'slider') return { ...base, states: [0, 1, 2].map((i) => ({ id: String(i), travel: i * (u.travel ?? 0.04), label_tr: String(i) })), default: '0' };
    if (t === 'lever' || t === 'rotary') return { ...base, states: [{ id: 'off', angle: 0, label_tr: 'Normal' }, { id: 'on', angle: u.angle ?? 25, label_tr: 'Çekili' }], default: 'off' };
    return { ...base, travel: u.travel ?? 0.004, states: [{ id: 'off', label_tr: 'Kapalı' }, { id: 'on', label_tr: 'Açık' }], default: 'off' };
  }
  if (/ignition|kontak|key/.test(id)) {
    return { id, mesh: name, name_tr: 'Kontak anahtarı', type: 'key', axis: [0, 1, 0], __guess: true,
      states: [{ id: '0', angle: 0, label_tr: '0 · Kapalı' }, { id: 'I', angle: 30, label_tr: 'I · Aksesuar' },
        { id: 'II', angle: 60, label_tr: 'II · Kontak' }, { id: 'III', angle: 90, label_tr: 'III · Marş' }], default: '0' };
  }
  if (/gear|selector|vites/.test(id)) {
    return { id, mesh: name, name_tr: 'Vites seçici', type: 'lever', axis: [0, -1, 0], __guess: true,
      states: ['P', 'R', 'N', 'D', '3', '2', '1'].map((s, i) => ({ id: s, travel: i * 0.022, label_tr: s })), default: 'P' };
  }
  return { id, mesh: name, name_tr: id.replace(/_/g, ' '), type: 'toggle', axis: [0, 1, 0], travel: 0.004, __guess: true,
    states: [{ id: 'off', label_tr: 'Kapalı' }, { id: 'on', label_tr: 'Açık' }], default: 'off' };
}

export class ControlSystem {
  constructor(registry, records = []) {
    this.reg = registry;
    this.items = new Map();     // id -> item
    this.byMesh = new Map();    // mesh name -> item
    const seen = new Set();
    for (const r of records) {
      if (!r || !r.id) continue;
      this._add({ ...r, mesh: r.mesh || 'ctl_' + r.id });
      seen.add(r.mesh || 'ctl_' + r.id);
    }
    for (const [name, o] of registry.ctls) {
      if (seen.has(name) || name === 'ctl_glovebox') continue;   // torpido gözü açılır parça olarak yönetilir
      this._add(guessRecord(name, o.userData));
    }
  }

  _add(rec) {
    const passive = rec.type === 'gauge' || rec.type === 'display';   // ibre/ekran: durumu yok, sim sürer
    if (passive) rec.states = [];
    else if (!Array.isArray(rec.states) || rec.states.length === 0) {
      rec.states = [{ id: 'off', label_tr: 'Kapalı' }, { id: 'on', label_tr: 'Açık' }];
    }
    rec.states = rec.states.map((s, i) => (typeof s === 'string' ? { id: s, label_tr: s } : { ...s, id: s.id ?? String(i) }));
    const obj = this.reg.get(rec.mesh);
    const axis = axisB2T(rec.axis, [0, 1, 0]);
    const axis2 = Array.isArray(rec.axis2) ? axisB2T(rec.axis2, [0, 1, 0]) : null;   // ikinci eksen (kol ileri/geri: uzun far, yıkama)
    let idx = Math.max(0, rec.states.findIndex((s) => s.id === rec.default));
    const item = {
      id: rec.id, rec, obj, axis, axis2, idx, held: false,
      q0: obj ? obj.quaternion.clone() : null,
      p0: obj ? obj.position.clone() : null,
      s0: obj ? obj.scale.clone() : null,
      pose: { angle: 0, angle2: 0, travel: 0, off: new THREE.Vector3(), scale: 1 },
      passive,
    };
    this.items.set(rec.id, item);
    this.byMesh.set(rec.mesh, item);
    if (passive) return;
    sim.controls.set(rec.id, rec.states[idx].id);
    if (obj) { item.pose.scale = this._targetPose(item, idx).scale; this._applyPose(item, this._targetPose(item, idx), 1); }
  }

  /** Yaylı (momentary) durum mu? Kol bırakılınca dinlenme konumuna döner. */
  isMomentary(item, idx = item.idx) { return !!item.rec.states[idx]?.momentary; }
  restIdx(item) {
    const r = item.rec;
    return Math.max(0, r.states.findIndex((s) => s.id === (r.rest ?? r.default)));
  }
  /** Tıklayınca durum menüsü açılır mı (çok konumlu, yaylı konumlu kollar) */
  usesMenu(item) {
    const r = item.rec;
    return !!r.click_menu || (r.type !== 'push' && r.type !== 'key' && r.states.length > 2 && r.states.some((s) => s.momentary));
  }

  /** Yaylı konumu basılı tut (panel/menü: pointerdown) */
  hold(id, state) {
    const item = this.items.get(id);
    if (!item) return false;
    item.held = true;
    return this.set(id, state, { source: 'hold' });
  }

  /** Bırak: yaylı konumdaysa dinlenme konumuna dön */
  unhold(id) {
    const item = this.items.get(id);
    if (!item || !item.held) return;
    item.held = false;
    if (this.isMomentary(item)) this.set(id, this.restIdx(item), { source: 'spring' });
  }

  get(id) { return this.items.get(id) || null; }
  getByMesh(name) { return this.byMesh.get(name) || null; }
  stateOf(id) { const it = this.items.get(id); return it ? it.rec.states[it.idx] : null; }
  list() { return [...this.items.values()]; }

  /** Rolü olan kumandayı bul: 'ignition' | 'gear' | 'lights' */
  role(name) {
    for (const it of this.items.values()) {
      const id = it.id, r = it.rec, sids = r.states.map((s) => String(s.id).toUpperCase());
      if (name === 'ignition' && (r.type === 'key' || /ignition|kontak/.test(id))) return it;
      if (name === 'gear' && (/gear|selector|vites/.test(id) || (sids.includes('P') && sids.includes('D')))) return it;
      if (name === 'lights' && /light_switch|far/.test(id)) return it;
    }
    return null;
  }

  _targetPose(item, idx) {
    const r = item.rec, s = r.states[idx] || {};
    const pose = { angle: 0, angle2: 0, travel: 0, off: new THREE.Vector3(), scale: 1 };
    if (r.openable) return pose;   // açılır parça (torpido gözü): hareketi Openables yapar
    if (r.mode === 'scale') { pose.scale = Number.isFinite(s.scale_y) ? s.scale_y : 1; return pose; }
    if (Number.isFinite(s.angle)) pose.angle = s.angle;
    if (Number.isFinite(s.angle2)) pose.angle2 = s.angle2;
    if (Number.isFinite(s.travel)) pose.travel = s.travel;
    else if ((r.type === 'push' || r.type === 'toggle' || r.type === 'slider') && idx > 0) {
      pose.travel = (Number.isFinite(r.travel) ? r.travel : 0.004) * (r.type === 'slider' ? idx : 1);
    }
    if (isPoint3(s.offset)) b2t(s.offset, pose.off);
    return pose;
  }

  _applyPose(item, pose, k = 1) {
    const { obj, q0, p0, axis } = item;
    if (!obj) return;
    const cur = item.pose;
    if (item.rec.mode === 'scale') {
      const sc = (cur.scale ?? 1) + ((pose.scale ?? 1) - (cur.scale ?? 1)) * k;
      obj.scale.copy(item.s0); obj.scale.y *= sc;
      if (k >= 1) item.pose = { ...cur, scale: pose.scale }; else item._live = { ...cur, scale: sc };
      return;
    }
    const a = cur.angle + (pose.angle - cur.angle) * k;
    const a2 = (cur.angle2 || 0) + ((pose.angle2 || 0) - (cur.angle2 || 0)) * k;
    const t = cur.travel + (pose.travel - cur.travel) * k;
    const off = cur.off.clone().lerp(pose.off, k);
    // pose_rule: R(axis, angle) * R(axis2, angle2), aynı pivotta
    obj.quaternion.copy(q0).multiply(new THREE.Quaternion().setFromAxisAngle(axis, THREE.MathUtils.degToRad(a)));
    if (item.axis2 && a2) obj.quaternion.multiply(new THREE.Quaternion().setFromAxisAngle(item.axis2, THREE.MathUtils.degToRad(a2)));
    const dir = axis.clone().applyQuaternion(q0);
    obj.position.copy(p0).addScaledVector(dir, t).add(off.clone().applyQuaternion(q0));
    if (k >= 1) item.pose = { angle: pose.angle, angle2: pose.angle2 || 0, travel: pose.travel, off: pose.off.clone(), scale: 1 };
    else item._live = { angle: a, angle2: a2, travel: t, off, scale: 1 };
  }

  /** Durumu ayarla. state: id (string) ya da indeks */
  set(id, state, { animate = true, source = 'user' } = {}) {
    const item = this.items.get(id);
    if (!item || item.passive) return false;
    const states = item.rec.states;
    let idx = typeof state === 'number' ? state : states.findIndex((s) => String(s.id) === String(state));
    if (idx < 0 || idx >= states.length) return false;
    const prev = states[item.idx];
    clearTimeout(item._spring);
    // Yaylı konum tıklamayla seçildiyse (tutulmuyor): kısa süre sonra kendiliğinden dinlenme konumuna döner
    if (source === 'user' && states[idx].momentary && !item.held) {
      const ms = 1000 * (states[idx].hold_s ?? item.rec.hold_s ?? 0.7);
      item._spring = setTimeout(() => { if (!item.held && item.idx === idx) this.set(id, this.restIdx(item), { source: 'spring' }); }, ms);
    }
    if (idx === item.idx) return true;
    item.idx = idx;
    sim.controls.set(id, states[idx].id);
    if (item.obj) {
      const from = item._live || item.pose;
      item.pose = { angle: from.angle, angle2: from.angle2 || 0, travel: from.travel, off: from.off.clone(), scale: from.scale ?? 1 };
      const target = this._targetPose(item, idx);
      tween({
        key: 'ctl:' + id, dur: animate ? (item.rec.type === 'push' ? 0.08 : 0.22) : 0,
        step: (k) => this._applyPose(item, target, k),
        done: () => { item._live = null; },
      });
    }
    bus.emit('control:changed', { id, state: states[idx], prev, idx, item, source });
    return true;
  }

  step(id, dir = 1, wrap = true) {
    const item = this.items.get(id);
    if (!item) return;
    const n = item.rec.states.length;
    let idx = item.idx + dir;
    if (wrap) idx = (idx + n) % n;
    else idx = Math.max(0, Math.min(n - 1, idx));
    this.set(id, idx);
  }

  /** Tıklama davranışı. dir=-1 (sağ tık / shift) geri. */
  activate(item, dir = 1, pointer = null) {
    const r = item.rec;
    if (item.passive) return;
    if (r.type === 'push') return;   // pointerdown/up ile
    if (this.usesMenu(item) && this.onMenu) return this.onMenu(item, pointer);
    if (r.type === 'key') {
      // Anahtar: 0→I→II→III (marş). Motor çalışırken tık: 0'a (kapat). Geri: bir önceki konum.
      const last = r.states.length - 1;
      if (dir < 0) return this.step(item.id, -1, false);
      if (item.idx === last - 1 && sim.engine === 'running') return this.set(item.id, 0);
      return this.step(item.id, 1, false);
    }
    this.step(item.id, dir, true);
  }

  press(item, { source = 'user' } = {}) {
    if (item.rec.type !== 'push') return;
    if (item.rec.driven_by) { bus.emit('control:driven-click', { item, target: item.rec.driven_by }); return; }
    const on = Math.min(1, item.rec.states.length - 1);
    if (item.rec.momentary === false) {
      // kilitlenen basma (çakmak): basınca içeride kalır; tekrar basınca/çekince çıkar
      this.set(item.id, item.idx === on ? 0 : on, { source });
      return;
    }
    item.held = true;
    this.set(item.id, on, { source });
  }

  release(item, { source = 'user' } = {}) {
    if (item.rec.type !== 'push' || !item.held) return;
    item.held = false;
    this.set(item.id, 0, { source });
  }

  /** Tıklanan nesneden kumandaya çık */
  fromObject(o) {
    for (let x = o; x; x = x.parent) {
      const it = this.byMesh.get(keyOf(x));
      if (it) return it;
    }
    return null;
  }
}

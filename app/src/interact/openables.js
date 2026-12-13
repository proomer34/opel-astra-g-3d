// Açılır parçalar: kapılar, bagaj kapağı, kaput, yakıt kapağı, torpido gözü.
// glTF extras: open_deg (işaretli, Blender sağ el kuralı), axis (Blender yerel), open_travel (m), open_time (s)
import * as THREE from 'three';
import { axisB2T } from '../core/coords.js';
import { easeInOut } from '../core/anim.js';
import { bus } from '../core/events.js';
import { keyOf } from '../core/registry.js';

export const OPENABLE_TR = {
  door_fl: 'Sol ön kapı', door_fr: 'Sağ ön kapı', door_rl: 'Sol arka kapı', door_rr: 'Sağ arka kapı',
  tailgate: 'Bagaj kapağı', hood: 'Kaput', fuel_flap: 'Yakıt kapağı', glovebox: 'Torpido gözü',
};

// Varsayılanlar (extras yoksa). Açılar doğrulanmadı; kaput 55° (docs/04).
const DEFAULTS = {
  door_fl: { axis: [0, 0, 1], deg: -65, time: 1.0 },
  door_rl: { axis: [0, 0, 1], deg: -65, time: 1.0 },
  door_fr: { axis: [0, 0, 1], deg: 65, time: 1.0 },
  door_rr: { axis: [0, 0, 1], deg: 65, time: 1.0 },
  tailgate: { axis: [1, 0, 0], deg: -80, time: 1.4 },
  hood: { axis: [1, 0, 0], deg: 55, time: 1.2 },
  fuel_flap: { axis: [0, 0, 1], deg: 80, time: 0.6 },
  glovebox: { axis: [1, 0, 0], deg: 65, time: 0.7 },
};

const ATTACH_RE = /^(doorcard|door_trim|door_panel|door_card)_(fl|fr|rl|rr)\b/;

export class Openables {
  constructor(registry) {
    this.reg = registry;
    this.items = new Map();
    this.byPart = new Map();    // part_door_fl -> item (pivotsuz parçadan oluşturulmuş)
    for (const [name, obj] of registry.openables) this._add(name, obj);
    // Pivot yoksa (ör. body.glb'de yalnızca part_door_fl): menteşeyi sınır kutusundan tahmin et ve pivot oluştur
    // İç mekan: torpido gözü ctl_glovebox olarak gelebilir (pivot menteşede varsayılır)
    const gb = registry.get('ctl_glovebox');
    if (gb && !this.items.has('glovebox')) {
      this._add('glovebox', gb);
      this.byPart.set('ctl_glovebox', this.items.get('glovebox'));
    }
    for (const base of Object.keys(DEFAULTS)) {
      if (this.items.has(base)) continue;
      const part = registry.get('part_' + base);
      if (!part) continue;
      const pivot = makePivot(base, part);
      if (!pivot) continue;
      this._add(base, pivot);
      this.items.get(base).auto = true;
      this.byPart.set('part_' + base, this.items.get(base));
    }
    this.reparentAttachments(registry);
  }

  _add(name, obj) {
    const u = obj.userData || {};
    const base = name.replace(/\d+$/, '');
    const d = DEFAULTS[base] || DEFAULTS[name] || { axis: [0, 0, 1], deg: 60, time: 0.8 };
    let deg = Number.isFinite(+u.open_deg) ? +u.open_deg : d.deg;
    // yakıt kapağı: hangi taraftaysa dışa doğru aç (extras yoksa)
    if (name === 'fuel_flap' && !Number.isFinite(+u.open_deg)) {
      const p = obj.getWorldPosition(new THREE.Vector3());
      deg = p.x >= 0 ? Math.abs(d.deg) : -Math.abs(d.deg);
    }
    this.items.set(name, {
      name, obj,
      axis: axisB2T(u.axis || u.open_axis, d.axis),
      deg,
      travel: Number.isFinite(+u.open_travel) ? +u.open_travel : 0,
      time: Number.isFinite(+u.open_time) ? +u.open_time : d.time,
      q0: obj.quaternion.clone(),
      p0: obj.position.clone(),
      t: 0, target: 0,
      label: u.name_tr || OPENABLE_TR[name] || name,
    });
  }

  /** İç döşeme panellerini (doorcard_fl…) ilgili kapı pivotuna taşı; dünya dönüşümü korunur. */
  reparentAttachments(registry) {
    const moves = [];
    for (const [k, o] of registry.byName) {
      const u = o.userData || {};
      let target = u.attach_to || u.parent_door || null;
      const m = ATTACH_RE.exec(k);
      if (!target && m) target = 'door_' + m[2];
      if (!target) continue;
      const door = this.items.get(target)?.obj || registry.get(target);
      if (!door || door === o || isAncestor(o, door) || isAncestor(door, o)) continue;
      moves.push([o, door]);
    }
    for (const [o, door] of moves) {
      door.updateMatrixWorld(true);
      door.attach(o);
    }
    this.attached = moves.length;
  }

  has(name) { return this.items.has(name); }
  isOpen(name) { return (this.items.get(name)?.target || 0) === 1; }

  set(name, open) {
    const it = this.items.get(name);
    if (!it) return false;
    if (this.guard && !this.guard(name, !!open)) return false;   // ör. kilitli kapı (sim/cabin.js)
    it.target = open ? 1 : 0;
    bus.emit('openable:changed', { name, open: !!open, label: it.label });
    return true;
  }

  toggle(name) { return this.set(name, !this.isOpen(name)); }

  fromObject(o) {
    for (let x = o; x; x = x.parent) {
      const k = keyOf(x);
      if (this.items.has(k)) return this.items.get(k);
    }
    return null;
  }

  update(dt) {
    const q = new THREE.Quaternion();
    for (const it of this.items.values()) {
      if (it.t === it.target) continue;
      it.t = THREE.MathUtils.clamp(it.t + Math.sign(it.target - it.t) * dt / it.time, 0, 1);
      const k = easeInOut(it.t);
      q.setFromAxisAngle(it.axis, THREE.MathUtils.degToRad(it.deg) * k);
      it.obj.quaternion.copy(it.q0).multiply(q);
      if (it.travel) it.obj.position.copy(it.p0).addScaledVector(it.axis.clone().applyQuaternion(it.q0), it.travel * k);
    }
  }
}

/** Menteşe konumu tahmini (three dünya koordinatı): extras.hinge (Blender) varsa o kullanılır. */
function makePivot(base, part) {
  part.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(part, true);
  if (box.isEmpty()) return null;
  const { min, max } = box;
  const cx = (min.x + max.x) / 2, cy = (min.y + max.y) / 2;
  const outer = cx < 0 ? min.x : max.x;
  let p;
  const h = part.userData?.hinge;
  if (Array.isArray(h) && h.length === 3) p = new THREE.Vector3(h[0], h[2], -h[1]);
  else if (base.startsWith('door_')) p = new THREE.Vector3(outer, cy, min.z);    // ön kenar, dış yüz
  else if (base === 'hood') p = new THREE.Vector3(cx, max.y, max.z);             // arka kenar (ön cam dibi)
  else if (base === 'tailgate') p = new THREE.Vector3(cx, max.y, min.z);         // üst kenar (tavan)
  else if (base === 'fuel_flap') p = new THREE.Vector3(outer, cy, min.z);
  else if (base === 'glovebox') p = new THREE.Vector3(cx, min.y, max.z);         // alt kenar
  else return null;
  const parent = part.parent;
  const pivot = new THREE.Group();
  pivot.name = base;
  pivot.userData = { name: base, __src: part.userData.__src, __autoPivot: true };
  parent.updateMatrixWorld(true);
  pivot.position.copy(parent.worldToLocal(p.clone()));
  parent.add(pivot);
  pivot.updateMatrixWorld(true);
  pivot.attach(part);
  // extras parçanın üstündeyse pivota taşı
  for (const k of ['open_deg', 'axis', 'open_axis', 'open_time', 'open_travel']) if (part.userData[k] != null) pivot.userData[k] = part.userData[k];
  return pivot;
}

function isAncestor(a, b) {
  for (let x = b.parent; x; x = x.parent) if (x === a) return true;
  return false;
}

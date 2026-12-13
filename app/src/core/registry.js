// İsim dizini: GLB nesneleri sözleşmedeki öneklere göre sınıflanır (docs/05-mimari.md §3).
import * as THREE from 'three';
import { b2t, isPoint3 } from './coords.js';

export const OPENABLE_RE = /^(door_(fl|fr|rl|rr)|tailgate|hood|fuel_flap|glovebox)$/;

/** glTF özgün adı (GLTFLoader '.' gibi karakterleri siler; userData.name özgündür) */
export const keyOf = (o) => {
  if (o.userData?.name) return o.userData.name;
  // Çok malzemeli glTF düğümünün ilkel (primitive) alt mesh'leri: kendi adları yok sayılır (part_x_1 gibi)
  if (o.isMesh && o.parent?.userData?.name) return '';
  return o.name || '';
};

const LAMP_COLORS = {
  red: 0xff2a1a, amber: 0xff9a1a, orange: 0xff8a1a, yellow: 0xffd21a, green: 0x35ff5a, blue: 0x3a7bff, white: 0xfff4e0,
};

export class Registry {
  constructor() {
    this.byName = new Map();
    this.parts = new Map();
    this.ctls = new Map();
    this.lamps = new Map();     // name -> {obj, mats:[{m, on}], on}
    this.anchors = new Map();
    this.openables = new Map();
    this.needles = new Map();
    this.rots = new Map();
    this.fasteners = new Map();
    this.wires = new Map();     // wire_/hose_/pipe_
    this.manifestAnchors = new Map();   // name -> Vector3 (three, sahnede yoksa yedek)
  }

  build(root) {
    root.updateMatrixWorld(true);
    root.traverse((o) => {
      const k = keyOf(o);
      if (!k) return;
      if (!this.byName.has(k)) this.byName.set(k, o);
      if (k.startsWith('part_')) this.parts.set(k, o);
      else if (k.startsWith('ctl_')) this.ctls.set(k, o);
      else if (k.startsWith('lamp_')) this.lamps.set(k, { obj: o, mats: [], on: false });
      else if (k.startsWith('anchor__')) this.anchors.set(k, o);
      else if (/^gauge_.+_needle$/.test(k)) this.needles.set(k, o);
      else if (k.startsWith('rot_')) this.rots.set(k, o);
      else if (k.startsWith('fastener_')) this.fasteners.set(k, o);
      else if (/^(wire|hose|pipe)_/.test(k)) this.wires.set(k, o);
      if (OPENABLE_RE.test(k) || (o.userData && o.userData.open_deg != null && !k.startsWith('ctl_'))) this.openables.set(k, o);
    });
    for (const [, L] of this.lamps) this._prepareLamp(L);
    return this;
  }

  /** Sahne dışı bilgi: manifest boşları (Blender koordinatı) anchor yedeği olur. */
  addManifest(manifest) {
    for (const file of Object.values(manifest || {})) {
      if (!file || typeof file !== 'object') continue;
      for (const [name, rec] of Object.entries(file)) {
        if (!name.startsWith('anchor__') || this.anchors.has(name)) continue;
        const loc = rec?.loc || rec?.location || rec?.pos;
        if (isPoint3(loc)) this.manifestAnchors.set(name, b2t(loc));
      }
    }
  }

  /** data/systems/*.json 'anchor_fallbacks': {anchor: [x,y,z] Blender} — modelde olmayan anchor'lar için */
  addFallbacks(map) {
    for (const [name, loc] of Object.entries(map || {})) {
      if (this.anchors.has(name) || this.manifestAnchors.has(name)) continue;
      if (isPoint3(loc)) this.manifestAnchors.set(name, b2t(loc));
    }
  }

  get(name) { return this.byName.get(name) || null; }

  /** Her lambanın malzemesini klonla (paylaşılan malzeme diğerlerini yakmasın), kapalı başlat. */
  _prepareLamp(L) {
    const name = keyOf(L.obj);
    const hint = Object.keys(LAMP_COLORS).find((c) => name.includes(c));
    L.obj.traverse((m) => {
      if (!m.isMesh) return;
      const arr = Array.isArray(m.material) ? m.material : [m.material];
      const cloned = arr.map((mat) => {
        if (!mat || !('emissive' in mat)) return mat;
        const c = mat.clone();
        let on;
        if (c.emissive && (c.emissive.r + c.emissive.g + c.emissive.b) > 0.05) on = c.emissive.clone();
        else if (hint) on = new THREE.Color(LAMP_COLORS[hint]);
        else if (/emissive_(\w+)/.test(c.name || '') && LAMP_COLORS[RegExp.$1]) on = new THREE.Color(LAMP_COLORS[RegExp.$1]);
        else on = c.color ? c.color.clone() : new THREE.Color(0xffffff);
        // çok koyu taban renkli lambalar için parlaklık
        const hsl = {}; on.getHSL(hsl);
        if (hsl.l < 0.35) on.setHSL(hsl.h, Math.max(hsl.s, 0.6), 0.5);
        c.emissive = on.clone();
        c.emissiveIntensity = 0;
        c.toneMapped = true;
        L.mats.push({ m: c, on });
        return c;
      });
      m.material = Array.isArray(m.material) ? cloned : cloned[0];
      m.userData.__lamp = name;
      m.castShadow = false;
    });
  }

  setLamp(name, on, intensity = 3.2) {
    const L = this.lamps.get(name);
    if (!L || L.on === on) return !!L;
    L.on = on;
    for (const { m } of L.mats) {
      m.emissiveIntensity = on ? intensity : 0;
      m.needsUpdate = false;
    }
    return true;
  }

  /** anchor adı ya da Blender [x,y,z] -> dünya Vector3 (three). Bulunamazsa null. */
  resolvePoint(p, out = new THREE.Vector3()) {
    if (isPoint3(p)) return b2t(p, out);
    if (typeof p !== 'string') return null;
    const o = this.anchors.get(p) || this.byName.get(p);
    if (o) return o.getWorldPosition(out);
    const m = this.manifestAnchors.get(p);
    if (m) return out.copy(m);
    // anchor__<id>__<port> yoksa parçanın kendisine düş (part_<id>)
    const mm = /^anchor__(.+?)__/.exec(p);
    if (mm) {
      const part = this.byName.get('part_' + mm[1]);
      if (part) return worldCenter(part, out);
    }
    return null;
  }
}

export function worldCenter(obj, out = new THREE.Vector3()) {
  const box = new THREE.Box3().setFromObject(obj, true);
  if (box.isEmpty()) return obj.getWorldPosition(out);
  return box.getCenter(out);
}

/** Bir nesnenin sözleşmeli ata adını bul (part_/ctl_/kapı) */
export function findAncestor(o, test) {
  for (let x = o; x; x = x.parent) {
    if (x.name?.startsWith('__')) return null;
    if (test(keyOf(x), x)) return x;
  }
  return null;
}

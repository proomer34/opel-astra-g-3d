// Lamba sürücüleri: bir lamp_* birden çok kaynaktan (devre, ikaz mantığı) yakılabilir; VEYA ile birleşir.
// Flaşör: set(..., {blink:true}) ile gelen kaynaklar tek bir flaşör rölesinin fazına bağlıdır (sinyal + dörtlü
// aynı rölede, senkron). Faz: açılışta hemen yanar, ~1,5 Hz (90 çakma/dk; ECE R6 aralığı 60–120/dk).
import * as THREE from 'three';
import { bus } from '../core/events.js';

export const FLASHER_HZ = 1.5;

export class LampDriver {
  constructor(registry, fxGroup) {
    this.reg = registry;
    this.drivers = new Map();   // lamp -> Set(source)  (sürekli)
    this.blinkers = new Map();  // lamp -> Set(source)  (flaşör fazına bağlı)
    this.fx = fxGroup;
    this.spots = new Map();     // far lambaları için ışık (tembel oluşturulur)
    this.level = new Map();     // lamp -> parlaklık çarpanı (ör. gösterge aydınlatması dimmer)
    this.flasher = { on: false, t: 0, active: false, hz: FLASHER_HZ };
    this.aim = new Map();       // far ışığı eğimi (far yükseklik ayarı): lamp -> derece (aşağı +)
  }

  /** source kaynağının yaktığı lamba kümesini ayarla. opts.blink: flaşör fazında yanıp söner */
  set(source, lamps, on, opts = {}) {
    const map = opts.blink ? this.blinkers : this.drivers;
    for (const l of lamps || []) {
      if (!map.has(l)) map.set(l, new Set());
      const s = map.get(l);
      if (on) s.add(source); else s.delete(source);
      this._refresh(l);
    }
    if (opts.blink) this._flasherCheck();
  }

  /** source'un tüm lambalarını bırak */
  release(source) {
    for (const [l, s] of this.drivers) if (s.delete(source)) this._refresh(l);
    let b = false;
    for (const [l, s] of this.blinkers) if (s.delete(source)) { this._refresh(l); b = true; }
    if (b) this._flasherCheck();
  }

  isOn(l) { return !!this.reg.lamps.get(l)?.on; }
  isDriven(l) { return (this.drivers.get(l)?.size || 0) + (this.blinkers.get(l)?.size || 0) > 0; }

  /** Parlaklık çarpanı (0..1): dimmer gibi */
  setLevel(l, k) {
    this.level.set(l, k);
    const L = this.reg.lamps.get(l);
    if (L?.on) { this.reg.setLamp(l, false); this._refresh(l); }
  }

  _want(l) {
    if ((this.drivers.get(l)?.size || 0) > 0) return true;
    return (this.blinkers.get(l)?.size || 0) > 0 && this.flasher.on;
  }

  _refresh(l) {
    const on = this._want(l);
    const L = this.reg.lamps.get(l);
    if (L && L.on === on) return;
    this._apply(l, on);
  }

  _flasherCheck() {
    let any = false;
    for (const s of this.blinkers.values()) if (s.size) { any = true; break; }
    const f = this.flasher;
    if (any && !f.active) { f.active = true; f.t = 0; f.on = true; for (const l of this.blinkers.keys()) this._refresh(l); bus.emit('flasher:tick', { on: true }); }
    if (!any && f.active) { f.active = false; f.on = false; for (const l of this.blinkers.keys()) this._refresh(l); }
  }

  /** Flaşör fazı (her karede) */
  update(dt) {
    const f = this.flasher;
    if (!f.active) return;
    f.t += dt;
    const half = 0.5 / f.hz;
    if (f.t >= half) {
      f.t -= half;
      if (f.t > half) f.t = 0;
      f.on = !f.on;
      for (const l of this.blinkers.keys()) this._refresh(l);
      bus.emit('flasher:tick', { on: f.on });
    }
  }

  _apply(name, on) {
    const k = this.level.has(name) ? this.level.get(name) : 1;
    this.reg.setLamp(name, on, 3.2 * k);
    // Far: gerçek ışık (en fazla 4)
    if (/head|far|beam/.test(name)) this._spot(name, on);
    bus.emit('lamp:changed', { name, on });
  }

  /** Far yükseklik ayarı: ışık hedefini aşağı eğ (derece) */
  setAim(name, deg) {
    this.aim.set(name, deg);
    const spot = this.spots.get(name);
    if (spot) this._aimSpot(name, spot);
  }

  _aimSpot(name, spot) {
    const deg = this.aim.get(name) || 0;
    const p = spot.position;
    const a = THREE.MathUtils.degToRad(deg) + Math.atan2(0.25, 4);
    spot.target.position.set(p.x, p.y - Math.tan(a) * 4, p.z - 4);   // ileri (three -Z), aşağı eğim
    spot.target.updateMatrixWorld();
  }

  _spot(name, on) {
    const L = this.reg.lamps.get(name);
    if (!L) return;
    let spot = this.spots.get(name);
    if (!spot && on) {
      if (this.spots.size >= 4) return;
      spot = new THREE.SpotLight(0xfff1d6, 0, 14, 0.42, 0.55, 1.2);
      const p = new THREE.Box3().setFromObject(L.obj).getCenter(new THREE.Vector3());
      spot.position.copy(p);
      spot.castShadow = false;
      this.fx.add(spot, spot.target);
      this.spots.set(name, spot);
      this._aimSpot(name, spot);
    }
    if (spot) spot.intensity = on ? (/high|uzun/.test(name) ? 40 : 22) : 0;
  }
}

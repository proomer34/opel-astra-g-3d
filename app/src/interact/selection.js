// Seçim, üzerine gelme vurgusu ve işaretçi (raycast) olayları.
import * as THREE from 'three';
import { bus } from '../core/events.js';
import { keyOf } from '../core/registry.js';

const HOVER_COLOR = 0x5ab0ff;
const SELECT_COLOR = 0xff9d00;

function overlayMaterial(color, opacity) {
  return new THREE.MeshBasicMaterial({
    color, transparent: true, opacity, depthWrite: false, depthFunc: THREE.LessEqualDepth,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, toneMapped: false,
  });
}

/** Bir nesnenin tüm mesh'lerine yarı saydam vurgu katmanı ekler (malzemeyi değiştirmez → modlarla çakışmaz). */
class Highlight {
  constructor(color, opacity, edges = false) {
    this.mat = overlayMaterial(color, opacity);
    this.edges = edges;
    this.lineMat = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.9, depthTest: false, depthWrite: false, toneMapped: false });
    this.edgeGeos = [];
    this.target = null;
    this.overlays = [];
  }
  set(obj) {
    if (obj === this.target) return;
    this.clear();
    this.target = obj;
    if (!obj) return;
    obj.traverse((m) => {
      if (!m.isMesh || m.userData.__overlay || !m.geometry) return;
      const ov = new THREE.Mesh(m.geometry, this.mat);
      ov.userData.__overlay = true;
      ov.raycast = () => {};
      ov.renderOrder = 10;
      ov.castShadow = ov.receiveShadow = false;
      m.add(ov);
      this.overlays.push(ov);
      // Seçim için kenar çizgisi (sarı parçada da görünür); büyük mesh'lerde atlanır
      if (this.edges && (m.geometry.attributes.position?.count || 0) < 60000) {
        const eg = new THREE.EdgesGeometry(m.geometry, 35);
        const ln = new THREE.LineSegments(eg, this.lineMat);
        ln.raycast = () => {};
        ln.userData.__overlay = true;
        ln.renderOrder = 11;
        m.add(ln);
        this.overlays.push(ln);
        this.edgeGeos.push(eg);
      }
    });
  }
  clear() {
    for (const ov of this.overlays) ov.removeFromParent();
    for (const g of this.edgeGeos) g.dispose();
    this.edgeGeos = [];
    this.overlays = [];
    this.target = null;
  }
}

export class Selection {
  /**
   * resolve(hitObject) -> {kind:'ctl'|'openable'|'part', obj, name, label} | null
   * activate(target, event) tıklamada çağrılır.
   */
  constructor(viewer, { resolve, activate, press, release, tooltipEl }) {
    this.viewer = viewer;
    this.resolve = resolve;
    this.activate = activate;
    this.press = press;
    this.release = release;
    this.tip = tooltipEl;
    this.hoverHL = new Highlight(HOVER_COLOR, 0.22);
    this.selectHL = new Highlight(SELECT_COLOR, 0.22, true);
    this.selected = null;        // {name, obj}
    this.history = [];
    this.ray = new THREE.Raycaster();
    this.ndc = new THREE.Vector2();
    this.pointer = null;
    this.dirty = false;
    this.lastPick = 0;
    this.enabled = true;
    this.pressed = null;

    const el = viewer.renderer.domElement;
    el.addEventListener('pointermove', (e) => { this.pointer = { x: e.clientX, y: e.clientY }; this.dirty = true; });
    el.addEventListener('pointerleave', () => { this.pointer = null; this._hover(null); });
    el.addEventListener('pointerdown', (e) => this._down(e));
    el.addEventListener('pointerup', (e) => this._up(e));
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    viewer.onUpdate((dt, t) => {
      if (this.dirty && this.pointer && t - this.lastPick > 0.045 && !viewer.fly) {
        this.dirty = false; this.lastPick = t;
        this._hover(this.pick(this.pointer.x, this.pointer.y));
      }
    });
  }

  /** Ekran noktasından etkileşimli hedef */
  pick(x, y) {
    const rect = this.viewer.renderer.domElement.getBoundingClientRect();
    this.ndc.set(((x - rect.left) / rect.width) * 2 - 1, -((y - rect.top) / rect.height) * 2 + 1);
    this.ray.setFromCamera(this.ndc, this.viewer.camera);
    const hits = this.ray.intersectObject(this.viewer.root, true);
    for (const h of hits) {
      const o = h.object;
      if (!o.visible || o.userData.__ghost || o.userData.__overlay || !isVisibleChain(o)) continue;
      const t = this.resolve(o);
      if (t) return { ...t, point: h.point };
      if (isSeeThrough(o)) continue;                 // cam vb. arkasına geç
      return null;                                   // ilk opak isabet kazanır (arkadakini seçme)
    }
    return null;
  }

  _hover(t) {
    const obj = t?.obj || null;
    if (this.selected && obj === this.selected.obj) this.hoverHL.clear();
    else this.hoverHL.set(obj);
    this.viewer.renderer.domElement.style.cursor = t ? 'pointer' : '';
    if (this.tip) {
      if (t && this.pointer) {
        this.tip.textContent = t.label;
        this.tip.style.transform = `translate(${this.pointer.x + 14}px, ${this.pointer.y + 12}px)`;
        this.tip.hidden = false;
      } else this.tip.hidden = true;
    }
  }

  _down(e) {
    this.downAt = { x: e.clientX, y: e.clientY, b: e.button, shift: e.shiftKey };
    if (e.button !== 0) return;
    const t = this.pick(e.clientX, e.clientY);
    if (t?.kind === 'ctl' && this.press?.(t)) { this.pressed = t; this.viewer.controls.enabled = false; }
  }

  _up(e) {
    if (this.pressed) {
      this.release?.(this.pressed);
      this.pressed = null;
      this.viewer.controls.enabled = true;
      return;
    }
    const d = this.downAt;
    this.downAt = null;
    if (!d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > 5) return;   // sürükleme, tık değil
    const t = this.pick(e.clientX, e.clientY);
    if (!t) return;
    this.activate(t, { back: d.b === 2 || d.shift, button: d.b });
  }

  /** Parça seç. opts.focus: kameraya odaklan; opts.push: geçmişe ekle */
  select(name, obj, { focus = true, push = true } = {}) {
    if (this.selected?.name === name) { if (focus && obj) this.viewer.focusObject(obj); return; }
    if (push && this.selected) this.history.push(this.selected);
    if (this.history.length > 50) this.history.shift();
    this.selected = { name, obj };
    this.selectHL.set(obj || null);
    this.hoverHL.clear();
    if (focus && obj) this.viewer.focusObject(obj);
    bus.emit('selection:changed', this.selected);
  }

  back() {
    const prev = this.history.pop();
    if (!prev) { this.clear(); return; }
    this.selected = prev;
    this.selectHL.set(prev.obj || null);
    if (prev.obj) this.viewer.focusObject(prev.obj);
    bus.emit('selection:changed', prev);
  }

  clear() {
    this.selected = null;
    this.selectHL.clear();
    bus.emit('selection:changed', null);
  }
}

function isSeeThrough(o) {
  const m = Array.isArray(o.material) ? o.material[0] : o.material;
  return !!m && m.transparent && m.opacity < 0.7;
}

function isVisibleChain(o) {
  for (let x = o; x; x = x.parent) if (!x.visible) return false;
  return true;
}

export { keyOf };

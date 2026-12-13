// Kabin görselleri: silecek motorları, yıkama suyu ve kalorifer havası parçacıkları, cam ve ayna hareketleri.
import * as THREE from 'three';
import { axisB2T } from '../core/coords.js';
import { glowTexture } from './flows.js';

const TAU = Math.PI * 2;

/**
 * Silecek motoru (park anahtarlı): komut kesilince süpürme tamamlanır ve kol park konumunda durur.
 * cmd: 'off' | 'int' | 'slow' | 'fast' | 'cont' ; extra: bırakıldıktan sonra atılacak ek süpürme sayısı (yıkama).
 * Hızlar tipik değer (yavaş ~45, hızlı ~65 süpürme/dk; aralıklı bekleme ~5 s) — Astra G için doğrulanmadı.
 */
export class WiperMotor {
  constructor(reg, names, { slow = 45, fast = 65, pause = 5 } = {}) {
    this.arms = names.map((n) => reg.get(n)).filter(Boolean).map((o) => ({
      o, q0: o.quaternion.clone(), axis: axisB2T(o.userData?.axis, [0, 0, 1]), sweep: +o.userData?.sweep_deg || 80,
    }));
    this.rate = { slow: slow / 60, fast: fast / 60, int: slow / 60, cont: slow / 60 };
    this.pause = pause;
    this.p = 0;           // süpürme fazı 0..1 (0 = park)
    this.running = false;
    this.cmd = 'off';
    this.extra = 0;
    this.wait = 0;
    this.powered = false;
    this.cycles = 0;
  }

  get exists() { return this.arms.length > 0; }

  set(cmd) {
    if (cmd === this.cmd) return;
    const was = this.cmd;
    this.cmd = cmd;
    if (cmd !== 'off' && !this.running) { this.running = true; this.wait = 0; }
    if (cmd === 'int' && was === 'off') this.wait = 0;   // aralıklıya alınınca önce bir süpürme
  }

  /** Tek süpürme (yaylı 'tek silme' ya da yıkama sonrası) */
  addWipes(n) { this.extra = Math.max(this.extra, n); if (!this.running) { this.running = true; this.wait = 0; } }

  update(dt) {
    if (!this.powered || !this.exists) return;
    if (!this.running) return;
    if (this.wait > 0) { this.wait -= dt; return; }
    const r = this.rate[this.cmd] || this.rate.slow;
    this.p += dt * r;
    if (this.p >= 1) {
      this.p = 0;
      this.cycles++;
      if (this.extra > 0) this.extra--;
      if (this.cmd === 'int' && this.extra <= 0) this.wait = this.pause;
      else if (this.cmd === 'off' && this.extra <= 0) this.running = false;   // park konumunda dur
    }
    this._pose();
  }

  _pose() {
    const k = (1 - Math.cos(TAU * this.p)) / 2;
    const q = new THREE.Quaternion();
    for (const a of this.arms) {
      q.setFromAxisAngle(a.axis, THREE.MathUtils.degToRad(a.sweep * k));
      a.o.quaternion.copy(a.q0).multiply(q);
    }
  }

  reset() { this.p = 0; this.running = false; this.cmd = 'off'; this.extra = 0; this.wait = 0; this._pose(); }
}

/** Basit parçacık akışı (yıkama suyu, hava): kaynaklardan yöne doğru, yerçekimli/yerçekimsiz. */
export class Stream {
  constructor(parent, { n = 300, size = 0.012, color = 0xffffff, gravity = 0, life = 0.6, opacity = 0.8 } = {}) {
    this.n = n; this.gravity = gravity; this.life = life;
    this.pos = new Float32Array(n * 3);
    this.vel = new Float32Array(n * 3);
    this.age = new Float32Array(n).fill(1e9);
    this.col = new Float32Array(n * 3);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    this.mat = new THREE.PointsMaterial({
      size, map: glowTexture(), vertexColors: true, transparent: true, opacity, depthWrite: false, blending: THREE.AdditiveBlending,
    });
    this.pts = new THREE.Points(g, this.mat);
    this.pts.frustumCulled = false;
    this.pts.renderOrder = 21;
    this.pts.visible = false;
    this.base = new THREE.Color(color);
    parent.add(this.pts);
    this.i = 0;
    this.acc = 0;
    this.alive = 0;
  }

  /** sources: [{p: Vector3, d: Vector3 (yön, birim), w: ağırlık}] ; rate: parçacık/s ; speed m/s ; color */
  update(dt, sources, rate, speed, color = this.base, spread = 0.25) {
    const tot = sources.reduce((s, x) => s + (x.w ?? 1), 0);
    if (rate > 0 && tot > 0) {
      this.acc += rate * dt;
      while (this.acc >= 1) {
        this.acc -= 1;
        let r = Math.random() * tot, src = sources[0];
        for (const s of sources) { r -= s.w ?? 1; if (r <= 0) { src = s; break; } }
        const i = this.i = (this.i + 1) % this.n;
        this.pos.set([src.p.x + (Math.random() - 0.5) * 0.02, src.p.y + (Math.random() - 0.5) * 0.02, src.p.z + (Math.random() - 0.5) * 0.02], i * 3);
        const sp = speed * (0.75 + Math.random() * 0.5);
        this.vel.set([(src.d.x + (Math.random() - 0.5) * spread) * sp, (src.d.y + (Math.random() - 0.5) * spread) * sp, (src.d.z + (Math.random() - 0.5) * spread) * sp], i * 3);
        this.age[i] = 0;
        this.col.set([color.r, color.g, color.b], i * 3);
      }
    } else this.acc = 0;
    let alive = 0;
    for (let i = 0; i < this.n; i++) {
      if (this.age[i] > this.life) { this.pos[i * 3 + 1] = -1e4; continue; }
      this.age[i] += dt;
      alive++;
      this.vel[i * 3 + 1] -= this.gravity * dt;
      this.pos[i * 3] += this.vel[i * 3] * dt;
      this.pos[i * 3 + 1] += this.vel[i * 3 + 1] * dt;
      this.pos[i * 3 + 2] += this.vel[i * 3 + 2] * dt;
      const f = 1 - this.age[i] / this.life;
      this.col[i * 3] *= 0.999; // hafif sönüm
      if (f < 0.2) { this.col[i * 3] *= 0.9; this.col[i * 3 + 1] *= 0.9; this.col[i * 3 + 2] *= 0.9; }
    }
    this.alive = alive;
    this.pts.visible = alive > 0;
    this.pts.geometry.attributes.position.needsUpdate = true;
    this.pts.geometry.attributes.color.needsUpdate = true;
  }

  clear() { this.age.fill(1e9); this.pts.visible = false; this.alive = 0; }
}

/** Cam: kapı içinde aşağı/yukarı kayan cam (yerel -Y). frac 0 = kapalı, 1 = tam açık. */
export class GlassMover {
  constructor(obj, travel) {
    this.o = obj;
    this.p0 = obj?.position.clone();
    this.travel = travel;
    this.frac = 0;
  }
  get exists() { return !!this.o; }
  setFrac(f) {
    this.frac = THREE.MathUtils.clamp(f, 0, 1);
    if (this.o) this.o.position.set(this.p0.x, this.p0.y - this.travel * this.frac, this.p0.z);
  }
}

/** Dış ayna camı: krom alt mesh'ini kendi merkezindeki bir pivota taşır ve eğer. */
export function mirrorGlassPivot(mirror) {
  if (!mirror) return null;
  let glass = null;
  mirror.traverse((m) => {
    if (!m.isMesh || glass) return;
    const mats = Array.isArray(m.material) ? m.material : [m.material];
    if (mats.some((x) => /chrome|mirror/.test(x?.name || ''))) glass = m;
  });
  if (!glass) return null;
  mirror.updateMatrixWorld(true);
  const c = new THREE.Box3().setFromObject(glass).getCenter(new THREE.Vector3());
  const pivot = new THREE.Group();
  pivot.name = '__mirror_glass_pivot';
  const parent = glass.parent;
  parent.add(pivot);
  pivot.position.copy(parent.worldToLocal(c.clone()));
  pivot.updateMatrixWorld(true);
  pivot.attach(glass);
  return { pivot, q0: pivot.quaternion.clone(), glass };
}

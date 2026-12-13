// Görüntüleyici: renderer, sahne, kamera, OrbitControls, ışıklar, etiketler, döngü, kamera uçuşları.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { CSS2DRenderer } from 'three/addons/renderers/CSS2DRenderer.js';
import { updateTweens, easeInOut } from './anim.js';

export const PRESETS = {
  home:    { label: 'Dış görünüm', pos: [4.6, 2.3, -5.2], target: [0, 0.6, 0], minDistance: 0.6 },
  bay:     { label: 'Motor bölmesi', pos: [1.6, 2.4, -3.1], target: [0, 0.6, -1.35], minDistance: 0.3 },
  // Sürücü gözü: Blender (-0.37, -0.05, 1.12) -> three (-0.37, 1.12, 0.05); bakış ön panele
  cockpit: { label: 'Kokpit', pos: [-0.37, 1.14, 0.2], target: [-0.32, 0.98, -0.45], minDistance: 0.02 },
  rear:    { label: 'Arka', pos: [-3.2, 1.9, 5.0], target: [0, 0.7, 0.6], minDistance: 0.6 },
};

export class Viewer {
  constructor(container) {
    this.container = container;
    const r = (this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' }));
    r.setPixelRatio(Math.min(devicePixelRatio, 2));
    r.setSize(innerWidth, innerHeight);
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 0.9;
    container.appendChild(r.domElement);

    this.labels = new CSS2DRenderer();
    this.labels.setSize(innerWidth, innerHeight);
    Object.assign(this.labels.domElement.style, { position: 'absolute', inset: '0', pointerEvents: 'none' });
    this.labels.domElement.className = 'labels-layer';
    container.appendChild(this.labels.domElement);

    const scene = (this.scene = new THREE.Scene());
    scene.background = new THREE.Color(0x15181c);
    this.pmrem = new THREE.PMREMGenerator(r);
    this.envTex = this.pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = this.envTex;

    this.camera = new THREE.PerspectiveCamera(40, innerWidth / innerHeight, 0.02, 120);
    this.camera.position.fromArray(PRESETS.home.pos);

    const c = (this.controls = new OrbitControls(this.camera, r.domElement));
    c.target.fromArray(PRESETS.home.target);
    c.enableDamping = true;
    c.dampingFactor = 0.08;
    c.minDistance = 0.6;
    c.maxDistance = 16;
    c.maxPolarAngle = Math.PI * 0.495;   // zeminin altına inme
    c.addEventListener('start', () => { this.fly = null; });

    const sun = (this.sun = new THREE.DirectionalLight(0xffffff, 2.2));
    sun.position.set(4, 8, -3);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.bias = -0.0004;
    Object.assign(sun.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4, near: 0.5, far: 25 });
    this.hemi = new THREE.HemisphereLight(0xdfe8ff, 0x30302c, 0.6);
    scene.add(sun, this.hemi);

    this.ground = new THREE.Mesh(new THREE.CircleGeometry(14, 72),
      new THREE.MeshStandardMaterial({ color: 0x262a2f, roughness: 0.95 }));
    this.ground.rotation.x = -Math.PI / 2;
    this.ground.receiveShadow = true;
    this.ground.name = '__ground';
    scene.add(this.ground);

    this.root = new THREE.Group();     // araç (tüm GLB'ler)
    this.root.name = '__car';
    this.fx = new THREE.Group();       // efektler (akışlar, parlamalar, vurgular)
    this.fx.name = '__fx';
    scene.add(this.root, this.fx);

    this.updaters = new Set();
    this.timer = new THREE.Timer();
    this.timer.connect?.(document);
    this.fly = null;
    this.elapsed = 0;
    this.fps = 60;

    this._onResize = () => this.resize();
    addEventListener('resize', this._onResize);
  }

  onUpdate(fn) { this.updaters.add(fn); return () => this.updaters.delete(fn); }

  start() {
    let fpsAcc = 0, fpsN = 0;
    this.renderer.setAnimationLoop((ts) => {
      this.timer.update(ts);
      const raw = this.timer.getDelta();
      const dt = Math.min(raw, 0.1);
      this.elapsed += dt;
      fpsAcc += raw; fpsN++;
      if (fpsAcc > 0.5) { this.fps = fpsN / fpsAcc; fpsAcc = 0; fpsN = 0; }
      updateTweens(dt);
      for (const fn of this.updaters) {
        try { fn(dt, this.elapsed); } catch (e) { console.error('[update]', e); }
      }
      this._updateFly(dt);
      this.controls.update(dt);
      this.renderer.render(this.scene, this.camera);
      this.labels.render(this.scene, this.camera);
    });
  }

  resize() {
    const w = innerWidth, h = innerHeight;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
    this.labels.setSize(w, h);
  }

  /** Kamerayı yumuşakça bir konuma uçur. view: {pos:[..]|Vector3, target, minDistance} */
  flyTo(view, dur = 1.0) {
    const v3 = (p) => (p.isVector3 ? p.clone() : new THREE.Vector3().fromArray(p));
    const p1 = v3(view.pos), t1 = v3(view.target);
    if (view.minDistance != null) this.controls.minDistance = Math.min(view.minDistance, p1.distanceTo(t1) * 0.9);
    this.fly = { t: 0, dur, p0: this.camera.position.clone(), t0: this.controls.target.clone(), p1, t1 };
  }

  preset(name, dur = 1.1) {
    const p = PRESETS[name];
    if (!p) return;
    const aspect = this.camera.aspect;
    if (aspect < 1.2 && name !== 'cockpit') {
      // dar/dikey ekran: aracın tamamı sığsın diye uzaklaş
      const t = new THREE.Vector3().fromArray(p.target), pos = new THREE.Vector3().fromArray(p.pos);
      pos.sub(t).multiplyScalar(Math.min(2.4, 1.25 / aspect)).add(t);
      this.flyTo({ ...p, pos, target: t }, dur);
    } else this.flyTo(p, dur);
  }

  /** Nesneye odaklan: sınır küresine göre mesafe, mevcut bakış yönü korunur. */
  focusObject(obj, { dur = 0.9, pad = 3.2 } = {}) {
    const box = new THREE.Box3().setFromObject(obj, true);
    if (box.isEmpty()) {
      const p = obj.getWorldPosition(new THREE.Vector3());
      box.setFromCenterAndSize(p, new THREE.Vector3(0.1, 0.1, 0.1));
    }
    const sphere = box.getBoundingSphere(new THREE.Sphere());
    const r = Math.max(sphere.radius, 0.05);
    const fov = THREE.MathUtils.degToRad(this.camera.fov);
    const dist = Math.min(Math.max((r * pad) / Math.tan(fov / 2) * 0.5, 0.45), 9);
    const dir = this.camera.position.clone().sub(this.controls.target).normalize();
    if (dir.y < 0.15) dir.y = 0.15;           // biraz yukarıdan bak
    dir.normalize();
    const pos = sphere.center.clone().addScaledVector(dir, dist);
    pos.y = Math.max(pos.y, 0.08);
    this.controls.minDistance = Math.min(0.1, dist * 0.5);
    this.flyTo({ pos, target: sphere.center }, dur);
  }

  _updateFly(dt) {
    const f = this.fly;
    if (!f) return;
    f.t = Math.min(1, f.t + dt / f.dur);
    const k = easeInOut(f.t);
    this.camera.position.lerpVectors(f.p0, f.p1, k);
    this.controls.target.lerpVectors(f.t0, f.t1, k);
    if (f.t >= 1) this.fly = null;
  }

  dispose() {
    this.renderer.setAnimationLoop(null);
    removeEventListener('resize', this._onResize);
    this.controls.dispose();
    this.envTex.dispose();
    this.pmrem.dispose();
    this.scene.traverse((o) => {
      o.geometry?.dispose?.();
      const ms = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
      for (const m of ms) {
        for (const k in m) if (m[k]?.isTexture) m[k].dispose();
        m.dispose();
      }
    });
    this.renderer.dispose();
    this.renderer.domElement.remove();
    this.labels.domElement.remove();
  }
}

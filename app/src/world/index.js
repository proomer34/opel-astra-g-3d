// Dünya: küçük kasaba + engebeli arazi + gökyüzü/güneş + çarpışma; "Stüdyo / Şehir" geçişi ve günün saati.
// Araç sahnede (0,0,0)'da kalır (drive.js). Şehirde dünya grubu, aracın dünya-yereli dönüşümünün tersiyle
// konumlanır: sapma (yön), ve tekerlerin altındaki zeminden hesaplanan yükseklik, yunuslama (pitch) ve yatış (roll).
// Böylece viewer.root ve viewer.fx (elektrik/akışkan çizgileri, etiketler) hiç dönüşüme uğramaz, araca bağlı kalır;
// kamera araca göre durduğundan yokuşta ufuk eğik görünür (araç-üstü kamera gibi).
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Layout, W } from './layout.js';
import { makeGroundAtlas, makeFacadeAtlas, groundMaterial, facadeMaterial } from './atlas.js';
import { buildTownGround, buildPaint, buildBuildings, buildTerrain, buildDirtRoad, buildProps } from './build.js';
import { SkySystem, TIME_PRESETS } from './sky.js';
import { bus } from '../core/events.js';
import { toast } from '../ui/toast.js';
import { h } from '../ui/dom.js';

// Teker temas noktaları (three, araç çerçevesi): x sağ, z geri; ön aks z = -1,3055
const WHEELS = { fl: [-0.732, -1.3055], fr: [0.732, -1.3055], rl: [-0.726, 1.3055], rr: [0.726, 1.3055] };
const WB = 2.611, TRACK = 1.458;
const STUDIO = { sunPos: [4, 8, -3], sunI: 2.2, shadow: { left: -4, right: 4, top: 4, bottom: -4, near: 0.5, far: 25 }, hemiS: 0xdfe8ff, hemiG: 0x30302c, hemiI: 0.6, bg: 0x15181c, exp: 0.9, far: 120, maxDist: 16 };

const _q = new THREE.Quaternion(), _e = new THREE.Euler(0, 0, 0, 'YXZ'), _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _m3 = new THREE.Matrix3();

/** kritik sönümlü yay (gövde süspansiyon gecikmesi) */
class Spring {
  constructor(w, z = 0.75) { this.w = w; this.z = z; this.x = 0; this.v = 0; }
  step(target, dt) {
    const n = Math.max(1, Math.ceil(dt / (1 / 240)));
    const h = dt / n;
    for (let i = 0; i < n; i++) { const a = this.w * this.w * (target - this.x) - 2 * this.z * this.w * this.v; this.v += a * h; this.x += this.v * h; }
    return this.x;
  }
  snap(x) { this.x = x; this.v = 0; }
}

export class World {
  constructor({ viewer, drive, lamps = null, registry = null }) {
    const t0 = performance.now();
    this.viewer = viewer;
    this.drive = drive;
    this.lamps = lamps;
    this.registry = registry;
    this.L = new Layout();
    const L = this.L;

    // --- dokular ve malzemeler
    this.uniforms = { uNight: { value: 0 } };
    this.groundAtlas = makeGroundAtlas();
    this.facadeAtlas = makeFacadeAtlas();
    this.groundMat = groundMaterial(this.groundAtlas);
    this.dirtMat = groundMaterial(this.groundAtlas, { polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 });
    this.facadeMat = facadeMaterial(this.facadeAtlas, this.uniforms);

    // --- sahne ağacı: __city (dünya-yereli) ⟶ __town (kasaba düzlemi, %1,2 eğim)
    this.group = new THREE.Group();
    this.group.name = '__city';
    this.town = new THREE.Group();
    this.town.name = '__town';
    this.town.rotation.z = Math.atan(W.SLOPE);
    this.group.add(this.town);
    this.town.add(buildTownGround(L, this.groundMat));
    for (const m of buildPaint(L)) this.town.add(m);
    this.town.add(buildBuildings(L, this.facadeMat));
    this.group.add(buildTerrain(L, this.groundMat));
    this.group.add(buildDirtRoad(L, this.dirtMat));
    this.props = buildProps(L, this.groundAtlas);
    this.group.add(this.props.group);
    this.group.traverse((o) => { o.raycast = () => {}; });
    viewer.scene.add(this.group);

    // --- gökyüzü, ışıklar
    this.sky = new SkySystem(viewer);
    viewer.scene.add(this.sky.dome);
    this.studioEnv = viewer.scene.environment;
    this.cityFog = new THREE.Fog(0xb4cfee, 200, 1100);

    // --- farlar: aracın far konumlarında iki ucuz SpotLight (her zaman sahnede, kapalıyken şiddet 0 → yeniden derleme yok)
    this.heads = [];
    for (const side of ['left', 'right']) {
      const s = new THREE.SpotLight(0xfff0d8, 0, 90, 0.42, 0.5, 1.6);
      s.castShadow = false;
      s.name = '__headlight_' + side;
      viewer.scene.add(s, s.target);
      this.heads.push({ s, side });
    }
    this._placeHeadlights();
    bus.on('lamp:changed', ({ name }) => { if (/head/.test(name)) this._lightsDirty = true; });
    this._lightsDirty = true;

    // --- araç pozu filtreleri
    this.sH = new Spring(26, 0.8); this.sP = new Spring(20, 0.8); this.sR = new Spring(20, 0.8);
    this.grade = 0;
    this.pose = { h: 0, pitch: 0, roll: 0, surface: 'asfalt' };
    this._prev = null;
    this._hitT = 0;

    this.mode = null;
    this.hour = 13;
    this._ui();
    addEventListener('keydown', (e) => {
      if (e.target.closest?.('input, select, textarea') || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key.toLowerCase() === 't' && !e.repeat && this.isCity) {
        const next = TIME_PRESETS.find((p) => p.h > this.hour + 0.01) || TIME_PRESETS[0];
        this.setTime(next.h);
        toast(`${next.label} (${fmtHour(next.h)})`, { ms: 1400 });
      }
    });
    this.buildMs = performance.now() - t0;
    this.setScene('city');
  }

  get isCity() { return this.mode === 'city'; }

  // ------------------------------------------------------------------ arayüz
  _ui() {
    const bar = document.querySelector('header.bar');
    this.ui = {};
    const seg = h('nav', { class: 'seg', id: 'scene-seg', 'aria-label': 'Ortam' },
      this.ui.studio = h('button', { onclick: () => this.setScene('studio'), title: 'Koyu stüdyo, düz zemin' }, 'Stüdyo'),
      this.ui.city = h('button', { onclick: () => this.setScene('city'), title: 'Kasaba, arazi, güneş (T: günün saati)' }, 'Şehir'));
    this.ui.timeWrap = h('label', { class: 'tod', title: 'Günün saati (T: sabah / öğle / akşam / gece)' },
      h('span', {}, '☀'),
      this.ui.range = h('input', { type: 'range', min: 0, max: 24, step: 0.25, value: this.hour, 'aria-label': 'Günün saati' }),
      this.ui.timeTxt = h('span', { class: 'tod-t' }, fmtHour(this.hour)));
    this.ui.range.addEventListener('input', () => this.setTime(+this.ui.range.value));
    const wrap = h('div', { class: 'scene-ctl' }, seg, this.ui.timeWrap);
    const views = document.getElementById('views');
    if (bar && views) bar.insertBefore(wrap, views); else bar?.append(wrap);
  }

  // ------------------------------------------------------------------ Stüdyo / Şehir
  setScene(kind) {
    if (kind === this.mode) return;
    const v = this.viewer, sc = v.scene, D = this.drive?.dt;
    this.mode = kind;
    const city = kind === 'city';
    this.group.visible = city;
    this.sky.dome.visible = city;
    if (this.drive?.world) this.drive.world.visible = !city;
    v.ground.visible = false;
    this.ui.studio.classList.toggle('on', !city);
    this.ui.city.classList.toggle('on', city);
    this.ui.timeWrap.hidden = !city;
    // araç başa döner (iki dünyanın koordinatları ortak değil)
    if (D) { D.x = 0; D.y = 0; D.heading = 0; D.v = 0; D.setGrade?.(0); }
    this._prev = null;
    this.grade = 0;
    const sh = v.sun.shadow;
    if (city) {
      sc.background = new THREE.Color(0x9fb8d8);
      sc.fog = this.cityFog;
      v.camera.far = 1600;
      v.controls.maxDistance = 60;
      sh.camera.left = -46; sh.camera.right = 46; sh.camera.top = 46; sh.camera.bottom = -46;
      sh.camera.near = 1; sh.camera.far = 420;
      sh.bias = -0.0006; sh.normalBias = 0.03;
      this._snapPose = true;
      this.setTime(this.hour, true);
    } else {
      sc.background = new THREE.Color(STUDIO.bg);
      sc.fog = new THREE.Fog(sc.background, 70, 320);
      sc.environment = this.studioEnv;
      sc.environmentIntensity = 1;
      v.renderer.toneMappingExposure = STUDIO.exp;
      v.camera.far = STUDIO.far;
      v.camera.near = 0.02;
      v.controls.maxDistance = STUDIO.maxDist;
      v.sun.position.fromArray(STUDIO.sunPos);
      v.sun.intensity = STUDIO.sunI;
      v.sun.color.set(0xffffff);
      Object.assign(sh.camera, STUDIO.shadow);
      sh.bias = -0.0004; sh.normalBias = 0;
      v.hemi.color.set(STUDIO.hemiS); v.hemi.groundColor.set(STUDIO.hemiG); v.hemi.intensity = STUDIO.hemiI;
      for (const hd of this.heads) hd.s.intensity = 0;
      this.uniforms.uNight.value = 0;
    }
    sh.camera.updateProjectionMatrix();
    v.camera.updateProjectionMatrix();
    bus.emit('world:scene', kind);
  }

  // ------------------------------------------------------------------ günün saati
  setTime(hour, force = false) {
    hour = ((hour % 24) + 24) % 24;
    const changed = Math.abs(hour - this.hour) > 1e-3;
    this.hour = hour;
    if (this.ui) { this.ui.range.value = hour; this.ui.timeTxt.textContent = fmtHour(hour); }
    if (!this.isCity) return;
    const v = this.viewer, sc = v.scene;
    const st = this.sky.compute(hour);
    this.cityFog.color.copy(st.hor).lerp(st.zen, 0.12);
    this.cityFog.near = st.fogN; this.cityFog.far = st.fogF;
    sc.background.copy(this.cityFog.color);
    v.sun.color.copy(st.sun);
    v.sun.intensity = st.sunI;
    v.hemi.color.copy(st.hemiS); v.hemi.groundColor.copy(st.hemiG); v.hemi.intensity = st.hemiI;
    v.renderer.toneMappingExposure = st.exp;
    this.uniforms.uNight.value = st.night;
    const P = this.props;
    P.lampHeadMat.emissiveIntensity = st.night > 0.25 ? 2.4 * st.night : 0;
    P.poolMat.opacity = 0.55 * st.night;
    P.pools.visible = st.night > 0.05;
    this._lightsDirty = true;
    // ortam haritası: saat değişince yeniden (en çok 4/sn)
    if (force || changed || !this.sky.env) this._envPending = true;
    if (force) this._bakeEnv();
  }

  _bakeEnv() {
    this._envPending = false;
    this._envT = 0.25;
    const sc = this.viewer.scene;
    sc.environment = this.sky.bakeEnv(this.viewer.pmrem);
    sc.environmentIntensity = this.sky.state?.env ?? 1;
  }

  // ------------------------------------------------------------------ farlar
  _placeHeadlights() {
    const R = this.registry;
    for (const hd of this.heads) {
      let p = null;
      if (R?.lamps) {
        for (const [name, L] of R.lamps) {
          if (!/headlamp/.test(name) || !new RegExp(hd.side).test(name) || !L.obj) continue;
          const c = new THREE.Box3().setFromObject(L.obj).getCenter(new THREE.Vector3());
          if (Number.isFinite(c.x) && (!p || /low/.test(name))) p = c;
        }
      }
      if (!p) p = new THREE.Vector3(hd.side === 'left' ? -0.58 : 0.58, 0.68, -2.0);
      hd.s.position.copy(p);
      hd.s.target.position.set(p.x * 1.6, p.y - 1.5, p.z - 24);
      hd.s.target.updateMatrixWorld();
    }
  }

  _headlightsOn() {
    const R = this.registry, Lm = this.lamps;
    if (!R?.lamps || !Lm) return { low: false, high: false };
    let low = false, high = false;
    for (const name of R.lamps.keys()) {
      if (!/headlamp/.test(name) || !Lm.isOn(name)) continue;
      if (/high|uzun/.test(name)) high = true; else low = true;
    }
    return { low, high };
  }

  // ------------------------------------------------------------------ araç: çarpışma, zemin, eğim, dünya dönüşümü
  /** drive.js her kare çağırır (şehir modunda); D: Drivetrain */
  placeCar(D, dt) {
    const L = this.L;
    let px = D.x, pz = -D.y, hd = D.heading;
    const hit = L.collideCar(px, pz, hd);
    if (hit) {
      const p = this._prev;
      if (p && !L.collideCar(p.x, -p.y, p.h)) { D.x = p.x; D.y = p.y; D.heading = p.h; px = D.x; pz = -D.y; hd = D.heading; }
      const v = D.v;
      D.v = Math.abs(v) > 1.2 ? -0.22 * v : 0;
      if (Math.abs(v) > 0.4 && this._hitT <= 0) {
        toast(`Çarpışma: ${hit.what}${Math.abs(v) > 3 ? ` (${Math.round(Math.abs(v) * 3.6)} km/sa)` : ''}`, { kind: 'err', ms: 1800 });
        this._hitT = 1.2;
      }
      bus.emit('world:collision', { what: hit.what, v });
    }
    this._hitT -= dt;
    this._prev = { x: D.x, y: D.y, h: D.heading };

    // dört teker temas noktası
    const c = Math.cos(hd), s = Math.sin(hd);
    const hW = {};
    for (const [k, [lx, lz]] of Object.entries(WHEELS)) hW[k] = L.groundAt(px + lx * c + lz * s, pz - lx * s + lz * c);
    const front = (hW.fl + hW.fr) / 2, rear = (hW.rl + hW.rr) / 2, left = (hW.fl + hW.rl) / 2, right = (hW.fr + hW.rr) / 2;
    const tH = (hW.fl + hW.fr + hW.rl + hW.rr) / 4;
    const tP = Math.atan2(front - rear, WB), tR = Math.atan2(right - left, TRACK);
    if (this._snapPose) { this.sH.snap(tH); this.sP.snap(tP); this.sR.snap(tR); this._snapPose = false; }
    const hc = this.sH.step(tH, dt), pitch = this.sP.step(tP, dt), roll = this.sR.step(tR, dt);
    this.grade = Math.sin(tP);
    D.setGrade?.(this.grade);
    this.pose = { h: hc, pitch, roll, wheels: hW, x: px, z: pz };

    // dünya = aracın dönüşümünün tersi
    _e.set(pitch, hd, roll, 'YXZ');
    _q.setFromEuler(_e);                         // araç (dünya-yereli)
    const g = this.group;
    g.quaternion.copy(_q).invert();
    g.position.set(px, hc, pz).applyQuaternion(g.quaternion).negate();
    return this.pose;
  }

  /** her kare (drive.update'ten sonra) */
  update(dt) {
    if (!this.isCity) return;
    const v = this.viewer, sc = v.scene, st = this.sky.state;
    if (!st) return;
    const qW = this.group.quaternion;
    // güneş / ay: dünya-yereli yön → sahne
    _v.copy(st.lightDir).applyQuaternion(qW);
    v.sun.position.copy(_v).multiplyScalar(200);
    v.sun.target.position.set(0, 0, 0);
    // gökyüzü: sahne → dünya-yereli
    this.sky.uniforms.uRot.value.setFromMatrix4(_m4.makeRotationFromQuaternion(_q.copy(qW).invert()));
    this.sky.dome.position.copy(v.camera.position);
    // sis rengi araç dönerken değişmez; ortam haritası gecikmeli
    this._envT = (this._envT || 0) - dt;
    if (this._envPending && this._envT <= 0) this._bakeEnv();
    // yakın düzlem: kamera araca çok yakınsa 2 cm, değilse 6 cm (uzak mesafede derinlik hassasiyeti)
    const d = v.camera.position.length();
    const near = d < 1.6 ? 0.02 : 0.06;
    if (v.camera.near !== near) { v.camera.near = near; v.camera.updateProjectionMatrix(); }
    // farlar
    if (this._lightsDirty) {
      this._lightsDirty = false;
      const on = this._headlightsOn();
      const k = 0.25 + 0.75 * st.night;
      for (const hd of this.heads) {
        hd.s.intensity = on.low || on.high ? (on.high ? 900 : 520) * k : 0;
        hd.s.distance = on.high ? 140 : 80;
        hd.s.angle = on.high ? 0.36 : 0.46;
      }
    }
    // uzak ağaç parçaları: sis sınırının ötesindekiler gizli
    const px = this.pose.x ?? 0, pz = this.pose.z ?? 0;
    const lim = this.cityFog.far + 40;
    for (const ch of this.props.chunks) ch.grp.visible = Math.hypot(ch.x - px, ch.z - pz) - ch.r < lim;
  }

  /** bellek ve çizim istatistikleri */
  stats() {
    const i = this.viewer.renderer.info;
    let tris = 0, verts = 0, meshes = 0, inst = 0;
    this.group.traverse((o) => {
      if (!o.isMesh) return;
      meshes++;
      const g = o.geometry, n = g.index ? g.index.count : g.attributes.position.count;
      const k = o.isInstancedMesh ? o.count : 1;
      inst += o.isInstancedMesh ? o.count : 0;
      tris += (n / 3) * k; verts += g.attributes.position.count;
    });
    return { buildMs: Math.round(this.buildMs), meshes, instances: inst, tris: Math.round(tris), verts, gl: { geometries: i.memory.geometries, textures: i.memory.textures, calls: i.render.calls, triangles: i.render.triangles }, colliders: this.L.hash.count, buildings: this.L.buildings.length, trees: this.L.trees.length, lamps: this.L.lamps.length, cars: this.L.cars.length };
  }
}
const _m4 = new THREE.Matrix4();
void _v2; void _m3; void RoomEnvironment;

function fmtHour(h) {
  const hh = Math.floor(h) % 24, mm = Math.round((h - Math.floor(h)) * 60);
  return `${String(hh).padStart(2, '0')}:${String(mm === 60 ? 0 : mm).padStart(2, '0')}`;
}

// Sürüş zincirinin sahnedeki karşılığı (docs/09 §2–3):
//  - chassis.glb varsa: dt_* pivotlarını extras'a göre sürer (spin / angle / slide / link / steer).
//  - yoksa: yedek çalışma-anı pivotları (ön aks taşıyıcısı, aks milleri) ve şematik direksiyon bağlantısı.
//  - part_wheel_* ve part_brake_caliper_* dünya dönüşümü korunarak taşıyıcı / göbek altına alınır.
//  - Aktarma modunda tork akışı (iletilen torkla ölçekli parçacıklar).
import * as THREE from 'three';
import { axisB2T, b2t, t2b } from '../core/coords.js';
import { keyOf, worldCenter } from '../core/registry.js';
import { glowTexture } from './flows.js';

const SIDES = { fl: 'left', fr: 'right' };
const X = new THREE.Vector3(1, 0, 0);
const _m = new THREE.Matrix4(), _m2 = new THREE.Matrix4(), _q = new THREE.Quaternion(), _v = new THREE.Vector3(), _v2 = new THREE.Vector3();

/** Yanal (X) eksenli dönen parçalar: ileri yuvarlanma = +X etrafında negatif dönüş (teker üstü ileri gider) */
const LATERAL_SOURCES = /^(engine|turbine|output|diff|wheel_)/;

function isAncestor(a, b) { for (let x = b.parent; x; x = x.parent) if (x === a) return true; return false; }

export class DrivetrainRig {
  /**
   * @param {object} o
   * @param registry Registry
   * @param fx       efekt grubu (dünya = araç koordinatı)
   * @param dt       Drivetrain (fizik)
   * @param controls ControlSystem (direksiyon simidi)
   */
  constructor({ registry, fx, dt, controls }) {
    this.reg = registry;
    this.dt = dt;
    this.group = new THREE.Group();
    this.group.name = '__drivetrain_fx';
    fx.add(this.group);
    this.pivots = [];       // {o, kind, ...}
    this.wheels = [];       // kendi kendine dönen tekerler (göbek pivotu yoksa)
    this.hasChassis = [...registry.byName.keys()].some((k) => k.startsWith('dt_'));
    this.mode = 'normal';

    // 1) Geometri: chassis.glb anchor'ları → bağlantı çözücüsü (Blender koordinatı)
    this.geoSource = 'varsayılan (yerleşik)';
    const geo = this._anchorGeometry();
    if (geo) { dt.setGeometry(geo); this.geoSource = 'chassis.glb anchor\'ları'; }
    else if (dt.cfg.__source === 'drivetrain.json') this.geoSource = 'drivetrain.json / varsayılan';

    // 2) Pivotlar
    if (this.hasChassis) this._bindChassis();
    else this._buildFallback();

    // 3) Direksiyon simidi (iç mekan kumandası)
    const sw = controls?.items.get('steering_wheel');
    this.steeringWheel = sw?.obj ? sw : null;

    // 4) Tork akışı
    this._buildFlow();
    this.setMode('normal');
  }

  // ------------------------------------------------------------------ geometri
  _anchorGeometry() {
    const P = (n) => { const o = this.reg.anchors.get(n) || this.reg.get(n); return o ? t2b(o.getWorldPosition(new THREE.Vector3())) : null; };
    const side = (w, s) => {
      const g = {
        balljoint: P(`anchor__balljoint_${w}`),
        strutTop: P(`anchor__strut_${w}__top`),
        tierodOuter: P(`anchor__tierod_${s}__outer`) || P(`anchor__knuckle_${w}__tierod`),
        tierodInner: P(`anchor__tierod_${s}__inner`),
      };
      return Object.values(g).every(Boolean) ? g : null;
    };
    const left = side('fl', 'left'), right = side('fr', 'right');
    if (!left) return null;
    const rack = this.reg.get('dt_slide_rack');
    const ax = rack?.userData?.axis;
    return { left, right: right || undefined, rackAxis: Array.isArray(ax) && ax.length === 3 ? ax : [1, 0, 0] };
  }

  // ------------------------------------------------------------------ chassis.glb
  _bindChassis() {
    const R = this.reg;
    const knuckle = { fl: R.get('dt_steer_knuckle_fl'), fr: R.get('dt_steer_knuckle_fr') };
    const rack = R.get('dt_slide_rack');
    // Bağlılıklar sözleşmede belirtildiği gibi değilse düzelt (dünya dönüşümü korunur)
    const ensure = (child, parent) => { if (child && parent && !isAncestor(parent, child)) { parent.updateMatrixWorld(true); parent.attach(child); } };
    for (const [w, s] of Object.entries(SIDES)) {
      ensure(R.get(`anchor__tierod_${s}__outer`), knuckle[w]);
      ensure(R.get(`anchor__knuckle_${w}__tierod`), knuckle[w]);
      ensure(R.get(`dt_rot_hub_${w}`), knuckle[w]);
      ensure(R.get(`anchor__tierod_${s}__inner`), rack);
    }
    // Teker ve kaliper: göbek (dönen) ya da taşıyıcı altına
    for (const w of ['fl', 'fr', 'rl', 'rr']) {
      const wheel = R.get(`part_wheel_${w}`);
      const hub = R.get(`dt_rot_hub_${w}`);
      const kn = knuckle[w];
      const cal = R.get(`part_brake_caliper_${w}`);
      if (cal && kn) { kn.updateMatrixWorld(true); kn.attach(cal); }
      if (!wheel) continue;
      if (hub) { hub.updateMatrixWorld(true); hub.attach(wheel); }
      else if (kn) { kn.updateMatrixWorld(true); kn.attach(wheel); this._selfSpin(wheel, w); }
      else this._selfSpin(wheel, w);
    }
    // Pivotlar
    for (const [name, o] of R.byName) {
      if (!name.startsWith('dt_')) continue;
      const u = o.userData || {};
      const kind = u.kind || (name.startsWith('dt_rot_') ? 'spin' : name.startsWith('dt_slide_') ? 'slide' : name.startsWith('dt_tierod_') ? 'link' : name.startsWith('dt_steer_knuckle_') ? 'steer' : name.startsWith('dt_steer_') ? 'angle' : null);
      if (!kind) continue;
      const p = { o, name, kind, source: u.source || this._guessSource(name), ratio: Number.isFinite(+u.ratio) ? +u.ratio : 1, q0: o.quaternion.clone(), p0: o.position.clone() };
      p.axis = axisB2T(u.axis, kind === 'steer' ? [0, 0, 1] : [1, 0, 0]);
      if (kind === 'spin' && LATERAL_SOURCES.test(p.source) && Math.abs(p.axis.x) > 0.9) { p.sign = -Math.sign(p.axis.x); p.axis = X.clone(); } else p.sign = 1;
      if (kind === 'link') {
        p.from = u.from || name.replace(/^dt_tierod_(\w+)$/, 'anchor__tierod_$1__inner');
        p.to = u.to || name.replace(/^dt_tierod_(\w+)$/, 'anchor__tierod_$1__outer');
        const a = R.resolvePoint(p.from), b = R.resolvePoint(p.to);
        if (!a || !b) continue;
        o.parent.updateMatrixWorld(true);
        const inv = _m.copy(o.parent.matrixWorld).invert();
        p.d0 = b.clone().applyMatrix4(inv).sub(a.clone().applyMatrix4(inv)).normalize();
      }
      if (kind === 'steer') {
        const w = /_(fl|fr)$/.exec(name)?.[1] || 'fl';
        p.wheel = w;
        const bj = R.resolvePoint(`anchor__balljoint_${w}`), top = R.resolvePoint(`anchor__strut_${w}__top`);
        if (bj && top) { p.P = bj; p.k = top.clone().sub(bj).normalize(); }
        else { p.P = o.getWorldPosition(new THREE.Vector3()); p.k = axisB2T(u.axis, [0, 0, 1]); }
        o.updateMatrixWorld(true);
        p.M0 = o.matrixWorld.clone();
      }
      this.pivots.push(p);
    }
    // sıralama: kremayer ve taşıyıcılar önce, rotlar en son (anchor dünya konumları güncel olsun)
    const order = { slide: 0, angle: 1, steer: 2, spin: 3, link: 4 };
    this.pivots.sort((a, b) => order[a.kind] - order[b.kind]);
  }

  _guessSource(name) {
    if (/flexplate|impeller/.test(name)) return 'engine';
    if (/turbine|input/.test(name)) return 'turbine';
    if (/output/.test(name)) return 'output';
    if (/spider/.test(name)) return 'diff_spider';
    if (/diff/.test(name)) return 'diff';
    const m = /_(left|right|fl|fr|rl|rr)$/.exec(name);
    if (m) return 'wheel_' + ({ left: 'fl', right: 'fr' }[m[1]] || m[1]);
    if (/pinion|column/.test(name)) return 'steering_wheel';
    if (/rack/.test(name)) return 'rack';
    return 'engine';
  }

  _selfSpin(wheel, w) {
    const ax = axisB2T(wheel.userData?.spin_axis, [1, 0, 0]);
    this.wheels.push({ o: wheel, w, q0: wheel.quaternion.clone(), axis: Math.abs(ax.x) > 0.9 ? X.clone() : ax, sign: -1 });
  }

  // ------------------------------------------------------------------ yedek (chassis.glb yok)
  _buildFallback() {
    const R = this.reg, lk = this.dt.linkage;
    this.fallback = { knuckles: {}, shafts: [] };
    for (const [w, s] of Object.entries(SIDES)) {
      const wheel = R.get(`part_wheel_${w}`);
      if (!wheel) continue;
      const side = lk.sides.find((x) => x.name === s);
      const parent = wheel.parent;
      parent.updateMatrixWorld(true);
      const piv = new THREE.Group();
      piv.name = `dtrig_knuckle_${w}`;
      piv.userData = { name: `dtrig_knuckle_${w}`, __src: wheel.userData.__src, __runtime: true };
      const Pw = b2t(side.o);
      piv.position.copy(parent.worldToLocal(Pw.clone()));
      parent.add(piv);
      piv.updateMatrixWorld(true);
      piv.attach(wheel);
      const cal = R.get(`part_brake_caliper_${w}`);
      if (cal) piv.attach(cal);
      // eksen ebeveyn yerel çerçevesinde
      const kW = axisB2T(side.k);
      const pq = parent.getWorldQuaternion(new THREE.Quaternion()).invert();
      this.fallback.knuckles[w] = { piv, side: s, k: kW.applyQuaternion(pq).normalize() };
      this._selfSpin(wheel, w);
    }
    for (const w of ['rl', 'rr']) { const wheel = R.get(`part_wheel_${w}`); if (wheel) this._selfSpin(wheel, w); }
    // aks milleri (bay.glb): iç mafsal → göbek ekseni etrafında dönsün
    for (const [s, w] of [['left', 'fl'], ['right', 'fr']]) {
      const shaft = R.get(`part_driveshaft_${s}`);
      const a = R.resolvePoint(`anchor__transmission__drive_${s}`), b = R.resolvePoint(`anchor__driveshaft_${s}__hub`);
      if (!shaft || !a || !b) continue;
      const parent = shaft.parent;
      parent.updateMatrixWorld(true);
      const piv = new THREE.Group();
      piv.name = `dtrig_driveshaft_${s}`;
      piv.userData = { name: piv.name, __src: shaft.userData.__src, __runtime: true };
      piv.position.copy(parent.worldToLocal(a.clone()));
      parent.add(piv);
      piv.updateMatrixWorld(true);
      piv.attach(shaft);
      const pq = parent.getWorldQuaternion(new THREE.Quaternion()).invert();
      let k = b.clone().sub(a).normalize();
      if (k.x < 0) k.negate();                       // yanal eksen +X'e çevrilir (ileri = negatif dönüş)
      this.fallback.shafts.push({ piv, w, k: k.applyQuaternion(pq) });
    }
    // Şematik direksiyon bağlantısı (Aktarma modunda görünür; gerçek parçalar chassis.glb ile gelir)
    const mk = (r, color) => {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 1, 10), new THREE.MeshStandardMaterial({ color, metalness: 0.5, roughness: 0.45, emissive: color, emissiveIntensity: 0.25 }));
      m.raycast = () => {};
      this.group.add(m);
      return m;
    };
    const ball = (color) => {
      const m = new THREE.Mesh(new THREE.SphereGeometry(0.014, 12, 8), new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.4 }));
      m.raycast = () => {};
      this.group.add(m);
      return m;
    };
    this.schem = {
      rack: mk(0.014, 0x6aa8ff),
      housing: mk(0.024, 0x4a5868),
      rods: [mk(0.008, 0x9cc8ff), mk(0.008, 0x9cc8ff)],
      arms: [mk(0.009, 0x8a9aaa), mk(0.009, 0x8a9aaa)],
      kp: [mk(0.004, 0xffd27a), mk(0.004, 0xffd27a)],
      balls: [ball(0xffffff), ball(0xffffff), ball(0xffffff), ball(0xffffff)],
    };
    this.schem.housing.material.transparent = true;
    this.schem.housing.material.opacity = 0.45;
  }

  // ------------------------------------------------------------------ tork akışı
  _buildFlow() {
    const R = this.reg;
    const pt = (...names) => { for (const n of names) { const p = R.resolvePoint(n); if (p) return p; } return null; };
    const objPos = (n) => { const o = R.get(n); return o ? worldCenter(o) : null; };
    const trans = R.get('part_transmission');
    const tc = trans ? worldCenter(trans) : b2t([-0.25, 1.40, 0.38]);
    const eng = pt('dt_rot_flexplate', 'anchor__transmission__engine_flange') || objPos('part_flexplate') || b2t([0.0, 1.40, 0.38]);
    const turb = pt('dt_rot_tc_turbine') || objPos('part_torque_converter') || eng.clone().lerp(tc, 0.35);
    const out = pt('dt_rot_output_gear') || tc.clone();
    const diffL = pt('anchor__transmission__drive_left'), diffR = pt('anchor__transmission__drive_right');
    const diff = pt('dt_rot_diff_case') || (diffL && diffR ? diffL.clone().lerp(diffR, 0.5) : tc.clone().add(new THREE.Vector3(0, -0.08, 0.05)));
    const hubL = pt('anchor__driveshaft_left__hub') || b2t([-0.67, 1.3055, 0.3075]);
    const hubR = pt('anchor__driveshaft_right__hub') || b2t([0.67, 1.3055, 0.3075]);
    const sL = diffL || diff, sR = diffR || diff;
    this.nodes = { eng, turb, out, diff, sL, sR, hubL, hubR };
    const mat = (c) => new THREE.SpriteMaterial({ map: glowTexture(), color: c, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 });
    const seg = (a, b, key, n = 7) => {
      const sp = [];
      for (let i = 0; i < n; i++) { const s = new THREE.Sprite(mat(0xffa030)); s.renderOrder = 31; s.raycast = () => {}; this.group.add(s); sp.push(s); }
      return { a, b, key, sp, phase: Math.random() };
    };
    this.segs = [
      seg(eng, turb, 'engine', 5), seg(turb, out, 'turbine', 6), seg(out, diff, 'output', 5),
      seg(diff, sL, 'case', 3), seg(diff, sR, 'case', 3),
      seg(sL, hubL, 'wheelL', 9), seg(sR, hubR, 'wheelR', 9),
    ];
    // düğüm parlamaları (krank, konvertör, şanzıman, diferansiyel)
    this.glows = ['eng', 'turb', 'out', 'diff'].map((k) => {
      const s = new THREE.Sprite(mat(0xffb040)); s.position.copy(this.nodes[k]); s.renderOrder = 30; s.raycast = () => {}; this.group.add(s); return { s, k };
    });
  }

  setMode(mode) {
    this.mode = mode;
    const on = mode === 'drivetrain';
    this.group.visible = on || mode === 'xray';
    for (const s of this.segs || []) for (const p of s.sp) p.visible = on;
    for (const g of this.glows || []) g.s.visible = on;
  }

  // ------------------------------------------------------------------ kare
  update(dt) {
    const D = this.dt, A = D.ang, st = D.steer;
    // Teker (göbek pivotu yoksa doğrudan)
    for (const w of this.wheels) {
      _q.setFromAxisAngle(w.axis, w.sign * A['wheel_' + w.w]);
      w.o.quaternion.copy(w.q0).multiply(_q);
    }
    if (this.fallback) this._updateFallback(st, A);
    else this._updateChassis(st, A);

    // Direksiyon simidi
    const sw = this.steeringWheel;
    if (sw) {
      _q.setFromAxisAngle(sw.axis, -D.sw);
      sw.obj.quaternion.copy(sw.q0).multiply(_q);
    }
    if (this.mode === 'drivetrain') this._updateFlow(dt);
  }

  _updateChassis(st, A) {
    const D = this.dt;
    for (const p of this.pivots) {
      const o = p.o;
      switch (p.kind) {
        case 'spin': {
          const a = (A[p.source] ?? 0) * p.ratio * p.sign;
          _q.setFromAxisAngle(p.axis, a);
          o.quaternion.copy(p.q0).multiply(_q);
          break;
        }
        case 'angle': {
          const src = p.source === 'rack' ? D.rack : (A[p.source] ?? D.sw);
          _q.setFromAxisAngle(p.axis, src * p.ratio);
          o.quaternion.copy(p.q0).multiply(_q);
          break;
        }
        case 'slide': {
          const s = (p.source === 'rack' ? D.rack : A[p.source] ?? 0) * p.ratio;
          o.position.copy(p.p0).addScaledVector(_v.copy(p.axis).applyQuaternion(p.q0), s);
          o.updateMatrixWorld(true);
          break;
        }
        case 'steer': {
          if (!p.P) break;
          const th = p.wheel === 'fr' ? st.thetaR : st.thetaL;
          _m.makeTranslation(p.P.x, p.P.y, p.P.z)
            .multiply(_m2.makeRotationAxis(p.k, th))
            .multiply(new THREE.Matrix4().makeTranslation(-p.P.x, -p.P.y, -p.P.z))
            .multiply(p.M0);
          o.parent.updateMatrixWorld(true);
          _m2.copy(o.parent.matrixWorld).invert().multiply(_m);
          _m2.decompose(o.position, o.quaternion, _v2);
          o.updateMatrixWorld(true);
          break;
        }
        case 'link': {
          const a = this.reg.resolvePoint(p.from, _v), b = this.reg.resolvePoint(p.to, _v2);
          if (!a || !b) break;
          o.parent.updateMatrixWorld(true);
          const inv = _m.copy(o.parent.matrixWorld).invert();
          a.applyMatrix4(inv); b.applyMatrix4(inv);
          const d = b.sub(a).normalize();
          _q.setFromUnitVectors(p.d0, d);
          o.quaternion.copy(_q).multiply(p.q0);
          o.position.copy(a);
          break;
        }
        default:
      }
    }
  }

  _updateFallback(st, A) {
    const F = this.fallback, D = this.dt;
    for (const [w, k] of Object.entries(F.knuckles)) {
      k.piv.quaternion.setFromAxisAngle(k.k, w === 'fr' ? st.thetaR : st.thetaL);
    }
    for (const s of F.shafts) s.piv.quaternion.setFromAxisAngle(s.k, -A['wheel_' + s.w]);
    // şematik bağlantı
    if (!this.group.visible || !this.schem) return;
    const sol = st.sol;
    if (!sol?.left?.inner) return;
    const S = this.schem, lk = D.linkage;
    const iL = b2t(sol.left.inner), iR = b2t(sol.right.inner), oL = b2t(sol.left.outer), oR = b2t(sol.right.outer);
    const place = (m, a, b) => {
      const d = _v.copy(b).sub(a), L = d.length();
      m.position.copy(a).addScaledVector(d, 0.5);
      m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
      m.scale.set(1, Math.max(L, 1e-4), 1);
    };
    place(S.rack, iL, iR);
    const hc = iL.clone().lerp(iR, 0.5).sub(new THREE.Vector3(D.rack, 0, 0));
    place(S.housing, hc.clone().add(new THREE.Vector3(-0.26, 0, 0)), hc.clone().add(new THREE.Vector3(0.26, 0, 0)));
    place(S.rods[0], iL, oL); place(S.rods[1], iR, oR);
    // taşıyıcı kolu: dış rotilden pivot eksenine dik
    lk.sides.forEach((sd, i) => {
      const o = i ? oR : oL;
      const ob = t2b(o), r = [ob[0] - sd.o[0], ob[1] - sd.o[1], ob[2] - sd.o[2]];
      const t = r[0] * sd.k[0] + r[1] * sd.k[1] + r[2] * sd.k[2];
      const foot = b2t([sd.o[0] + sd.k[0] * t, sd.o[1] + sd.k[1] * t, sd.o[2] + sd.k[2] * t]);
      place(S.arms[i], o, foot);
      place(S.kp[i], b2t(sd.o), b2t([sd.o[0] + sd.k[0] * 0.72, sd.o[1] + sd.k[1] * 0.72, sd.o[2] + sd.k[2] * 0.72]));
    });
    [iL, iR, oL, oR].forEach((p, i) => S.balls[i].position.copy(p));
  }

  _updateFlow(dt) {
    const o = this.dt.out;
    // referans torklar: motor 150 Nm, türbin 300, çıkış 860, kutu/teker 3800 / 1900
    const val = { engine: o.engineNm / 150, turbine: o.turbineNm / 300, output: o.outputNm / 860, case: o.caseNm / 3800, wheelL: o.wheelNm / 1900, wheelR: o.wheelNm / 1900 };
    const spd = { engine: o.rpm, turbine: o.turbineRpm, output: o.turbineRpm / Math.max(Math.abs(o.ratio), 0.5), case: o.wheelRpm.fl * 3, wheelL: o.wheelRpm.fl * 4, wheelR: o.wheelRpm.fr * 4 };
    if (!o.engaged) { val.output = val.case = val.wheelL = val.wheelR = 0; }
    // teker göbekleri tekerle birlikte hareket eder (direksiyon)
    for (const s of this.segs) {
      const v = val[s.key] || 0, mag = Math.min(1.4, Math.sqrt(Math.abs(v)));
      const dir = v >= 0 ? 1 : -1;
      s.phase = (s.phase + dt * dir * (0.35 + Math.min(2.5, Math.abs(spd[s.key] || 0) / 2500))) % 1;
      const col = v >= 0 ? 0xffa030 : 0x40c8ff;
      const n = s.sp.length;
      s.sp.forEach((p, i) => {
        const t = (((s.phase + i / n) % 1) + 1) % 1;
        p.position.copy(s.a).lerp(s.b, t);
        p.material.color.setHex(col);
        p.material.opacity = mag > 0.02 ? 0.25 + 0.6 * Math.min(mag, 1) : 0;
        p.scale.setScalar(0.025 + 0.05 * mag);
      });
    }
    for (const g of this.glows) {
      const v = g.k === 'eng' ? val.engine : g.k === 'turb' ? val.turbine : g.k === 'out' ? val.output : val.case;
      const m = Math.min(1.2, Math.sqrt(Math.abs(v)));
      g.s.material.opacity = 0.15 + 0.6 * m;
      g.s.material.color.setHex(v >= 0 ? 0xffb040 : 0x40c8ff);
      g.s.scale.setScalar(0.08 + 0.12 * m);
    }
  }
}

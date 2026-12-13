// Sürüş: W/A/S/D (veya oklar) ile aracı kullan.
// Araç sahnede (0,0,0)'da kalır, dünya (zemin, koniler, direkler) ters yönde kayar ve döner.
// Böylece akış, devre ve etiket efektlerinin dünya koordinatları bozulmaz; kamera aracı kendiliğinden izler.
// Bu dosya yalnızca girdileri, vites/marş kullanıcı deneyimini ve dünya kaydırmayı tutar.
// Hız, dönüş, teker ve direksiyon açıları sürüş zincirinden gelir (sim/drivetrain.js, docs/09 §3);
// parçaları sim/drivetrainRig.js döndürür.
import * as THREE from 'three';
import { sim, setCondition, setMessage } from './state.js';
import { bus } from '../core/events.js';
import { toast } from '../ui/toast.js';
import { h } from '../ui/dom.js';
import { Drivetrain, normalizeDrivetrain } from './drivetrain.js';
import { DrivetrainRig } from './drivetrainRig.js';

const FWD_GEARS = ['D', '3', '2', '1'];
const GEAR_ORDER = ['P', 'R', 'N', 'D', '3', '2', '1'];
const MODE_TR = { economy: 'Ekonomi', sport: 'Sport', winter: 'Kış' };
const fmt = (x, d = 0) => { if (!Number.isFinite(x)) return '—'; const v = +x.toFixed(d) || 0; return v.toLocaleString('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d }); };

function makeAsphalt() {
  const c = document.createElement('canvas');
  c.width = c.height = 512;
  const g = c.getContext('2d');
  g.fillStyle = '#2a2e33';
  g.fillRect(0, 0, 512, 512);
  const img = g.getImageData(0, 0, 512, 512);
  for (let i = 0; i < img.data.length; i += 4) {
    const n = (Math.random() - 0.5) * 22;
    img.data[i] += n; img.data[i + 1] += n; img.data[i + 2] += n;
  }
  g.putImageData(img, 0, 0);
  // park alanı çizgileri: her karo 8 m
  g.strokeStyle = 'rgba(220,220,210,0.35)';
  g.lineWidth = 5;
  g.strokeRect(0, 0, 512, 512);
  g.setLineDash([40, 30]);
  g.lineWidth = 3;
  g.beginPath(); g.moveTo(256, 0); g.lineTo(256, 512); g.stroke();
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function buildWorld() {
  const world = new THREE.Group();
  world.name = '__world';
  const SIZE = 1600, TILE = 8;
  const tex = makeAsphalt();
  tex.repeat.set(SIZE / TILE, SIZE / TILE);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(SIZE, SIZE),
    new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95 }));
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  ground.name = '__ground_drive';
  world.add(ground);

  // hız algısı için koniler ve direkler (sabit tohumlu yerleşim)
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const coneGeo = new THREE.ConeGeometry(0.16, 0.5, 16);
  const coneMat = new THREE.MeshStandardMaterial({ color: 0xff6a1a, roughness: 0.6 });
  const stripeMat = new THREE.MeshStandardMaterial({ color: 0xf2f2f2, roughness: 0.5 });
  const stripeGeo = new THREE.CylinderGeometry(0.095, 0.115, 0.08, 16);
  const poleGeo = new THREE.CylinderGeometry(0.07, 0.09, 6, 10);
  const poleMat = new THREE.MeshStandardMaterial({ color: 0x8c949c, metalness: 0.6, roughness: 0.4 });
  const lampGeo = new THREE.BoxGeometry(0.9, 0.12, 0.3);
  const cone = (x, z) => {
    const m = new THREE.Mesh(coneGeo, coneMat); m.position.set(x, 0.25, z); m.castShadow = true;
    const s = new THREE.Mesh(stripeGeo, stripeMat); s.position.set(x, 0.3, z);
    world.add(m, s);
  };
  // slalom hattı: aracın önünde, -Z yönünde
  for (let i = 0; i < 10; i++) cone(i % 2 ? 1.2 : -1.2, -14 - i * 12);
  // dağınık koniler ve aydınlatma direkleri
  for (let i = 0; i < 160; i++) {
    const x = (rnd() - 0.5) * 500, z = (rnd() - 0.5) * 500;
    if (Math.hypot(x, z) < 12) continue;
    if (i % 4 === 0) {
      const p = new THREE.Mesh(poleGeo, poleMat); p.position.set(x, 3, z); p.castShadow = true;
      const l = new THREE.Mesh(lampGeo, poleMat); l.position.set(x + 0.35, 6, z);
      world.add(p, l);
    } else cone(x, z);
  }
  return world;
}


export class DriveSim {
  constructor({ viewer, registry, controls, ignition, lamps = null, dtJson = null }) {
    this.viewer = viewer;
    this.controls = controls;
    this.ignition = ignition;
    this.lamps = lamps;
    this.keys = new Set();
    this.throttle = 0;
    this.brake = 0;
    this.revHold = 0;
    this.hintT = 0;
    this.mode = 'economy';       // AF13 programı: economy | sport | winter
    this._ctl = {};              // kumanda yansıtma (fren pedalı, el freni)

    // Sürüş zinciri (fizik) ve sahnedeki karşılığı
    this.dt = new Drivetrain(normalizeDrivetrain(dtJson));
    this.rig = new DrivetrainRig({ registry, fx: viewer.fx, dt: this.dt, controls });
    sim.engineModel = true;      // çalışırken devri sürüş zinciri belirler (ignition.js)

    this.world = buildWorld();   // Stüdyo zemini (düz asfalt, koniler); Şehir modu world/index.js'te
    viewer.scene.add(this.world);
    this.city = null;            // World (world/index.js) — main.js bağlar
    viewer.ground.visible = false;
    viewer.scene.fog = new THREE.Fog(viewer.scene.background, 70, 320);

    // Sağ alt: hız, vites, zincir okuması
    this.panel = h('div', { class: 'drive-hud', hidden: true },
      h('div', { class: 'drive-top' },
        this.spdEl = h('b', {}, '0'), h('small', {}, ' km/sa'),
        this.gearEl = h('span', { class: 'drive-gear' }, 'P'),
        this.modeEl = h('span', { class: 'drive-mode' }, '')),
      this.chainEl = h('div', { class: 'drive-chain' }),
      this.steerEl = h('div', { class: 'drive-chain steer' }),
      h('div', { class: 'drive-help' }, 'W gaz · S fren/geri · A/D direksiyon · Boşluk el freni · Q/E vites'));
    document.body.append(this.panel);
    this._hudT = 0;

    addEventListener('keydown', (e) => this._key(e, true));
    addEventListener('keyup', (e) => this._key(e, false));
    addEventListener('blur', () => this.keys.clear());

    // Sport (S) ve Kış (❄) düğmeleri: basınca program değişir (toggles_mode)
    bus.on('control:changed', ({ id, item, state }) => {
      const tm = item?.rec?.toggles_mode;
      if (!tm || String(state.id) !== 'pressed') return;
      this.setMode(this.mode === tm ? 'economy' : tm);
    });
    bus.on('ignition:changed', () => this._modeLamps());
    bus.on('mode:changed', (m) => { this.rig.setMode(m); if (m === 'drivetrain') this.panel.hidden = false; });
  }

  setMode(m) {
    this.mode = m;
    setCondition('trans_sport', m === 'sport');
    setCondition('trans_winter', m === 'winter');
    this._modeLamps();
    setMessage(m === 'winter' ? 'AF13 Kış programı: kalkış 3. vitesten, geçişler erken.' : m === 'sport' ? 'AF13 Sport programı: vites geçişleri daha yüksek devirde.' : 'AF13 Ekonomi programı.');
    bus.emit('sim:changed');
  }

  _modeLamps() {
    if (!this.lamps) return;
    const on = sim.ignition >= 2;
    this.lamps.set('trans:mode', ['lamp_trans_sport'], on && this.mode === 'sport');
    this.lamps.set('trans:mode', ['lamp_trans_winter'], on && this.mode === 'winter');
  }

  get v() { return this.dt.v; }

  _key(e, down) {
    if (e.target.closest?.('input, select, textarea')) return;
    const map = { w: 'up', arrowup: 'up', s: 'down', arrowdown: 'down', a: 'left', arrowleft: 'left', d: 'right', arrowright: 'right', ' ': 'hand' };
    const k = map[e.key.toLowerCase()];
    if (down && !e.repeat && (e.key === 'q' || e.key === 'e')) return this._shiftStep(e.key === 'e' ? 1 : -1);
    if (!k) return;
    e.preventDefault();
    if (down) this.keys.add(k); else this.keys.delete(k);
    if (down) this.panel.hidden = false;
  }

  _shiftStep(dir) {
    const i = GEAR_ORDER.indexOf(sim.gear);
    const g = GEAR_ORDER[THREE.MathUtils.clamp(i + dir, 0, GEAR_ORDER.length - 1)];
    if ((g === 'P' || g === 'R' || sim.gear === 'R') && Math.abs(this.v) > 1) { toast('Araç dururken P/R seçilebilir.', { ms: 1800 }); return; }
    this.ignition.setGear(g);
  }

  _hint() {
    if (this.hintT > 0) return;
    this.hintT = 6;
    toast('Sürmek için motoru çalıştırın (K tuşu: kontak II, sonra III).', {
      action: 'Motoru çalıştır', ms: 6000,
      onAction: () => { if (!['P', 'N'].includes(sim.gear)) this.ignition.setGear('P'); this.ignition.setKey(2); setTimeout(() => this.ignition.setKey(3), 2200); },
    });
  }

  /** Kumandayı (fren pedalı, el freni kolu) sürüş girdisiyle eşitle: stop lambası ve fren ikazı devreleri çalışır */
  _mirror(id, on, onState, offState) {
    if (this._ctl[id] === on || !this.controls.items.has(id)) return;
    this._ctl[id] = on;
    this.controls.set(id, on ? onState : offState, { source: 'drive' });
  }

  update(dt) {
    this.hintT -= dt;
    const K = this.keys;
    const up = K.has('up'), down = K.has('down'), hand = K.has('hand');
    const running = sim.engine === 'running' || sim.engine === 'starting';
    if ((up || down) && !running) this._hint();

    // --- sürücü niyeti -> gaz, fren, otomatik P/R/D ---
    let gas = 0, brk = 0;
    const fwd = FWD_GEARS.includes(sim.gear), rev = sim.gear === 'R';
    const still = Math.abs(this.v) < 0.25;
    if (running) {
      if (up) {
        if (rev) { if (still) this.ignition.setGear('D'); else brk = 1; }
        else if (!fwd) { this.ignition.setGear('D'); toast('Vites D', { ms: 1200 }); }
        else gas = 1;
      }
      if (down) {
        if (fwd && this.v > 0.25) brk = 1;
        else if (rev) gas = 1;
        else {
          this.revHold += dt;
          brk = 1;
          if (this.revHold > 0.35 && still) { this.ignition.setGear('R'); toast('Vites R', { ms: 1200 }); }
        }
      } else this.revHold = 0;
    } else if (down) brk = 1;
    this.throttle += (gas - this.throttle) * (1 - Math.exp(-6 * dt));
    if (gas === 0 && this.throttle < 0.005) this.throttle = 0;
    this.brake = brk;
    // kokpitteki kumandalar da fren yapar (fren pedalı / el freni kolu tıklanmışsa)
    const pedal = !brk && sim.controls.get('brake_pedal') === 'pressed' && this._ctl.brake_pedal !== true ? 1 : 0;
    const lever = sim.controls.get('handbrake') === 'applied' && !hand && this._ctl.handbrake !== true ? 1 : 0;
    this._mirror('brake_pedal', !!brk, 'pressed', 'released');
    this._mirror('handbrake', hand, 'applied', 'released');

    // --- sürüş zinciri ---
    const D = this.dt;
    D.update(dt, {
      throttle: this.throttle,
      brake: Math.max(brk, pedal),
      handbrake: hand || lever ? 1 : 0,
      selector: sim.gear,
      mode: this.mode,
      steerInput: (K.has('left') ? 1 : 0) - (K.has('right') ? 1 : 0),
      engine: { running: sim.engine === 'running', rpm: sim.rpm, idleRpm: sim.idleTarget || this.ignition.cfg.idle_rpm || 828 },
    });
    const o = D.out;
    if (sim.engine === 'running') {
      sim.driveRpm = o.rpm;
      if (D.stalled) {
        D.stalled = false;
        sim.engine = 'stopping';
        setCondition('engine_running', false);
        setMessage('Motor stop etti (devir çok düştü).');
      }
    } else sim.driveRpm = 0;
    this.rig.update(dt);

    // --- dünya = aracın ters dönüşümü (konum ve yön sürüş zincirinden) ---
    if (this.city?.isCity) {
      // Şehir: çarpışma, zemin yüksekliği/eğimi (yokuş kuvveti D.grade) ve dünya dönüşümü world/index.js'te
      this.city.placeCar(D, dt);
    } else {
      if (Math.hypot(D.x, D.y) > 700) { D.x = 0; D.y = 0; }   // dünyanın kenarı: başa dön
      const px = D.x, pz = -D.y, hd = D.heading;
      const w = this.world;
      w.rotation.y = -hd;
      const c = Math.cos(-hd), s = Math.sin(-hd);
      // R(-h) * (-pos): three'de Y etrafında dönüş (x,z) -> (x c + z s, -x s + z c)
      w.position.set(-(px * c + pz * s), 0, -(-px * s + pz * c));
    }

    // --- gösterge ---
    sim.speedKmh = Math.abs(o.kmh);
    sim.drive = o;
    this._hudT -= dt;
    if (this._hudT <= 0) { this._hudT = 0.1; this._hud(o, running, fwd); }
    if (D.v !== 0 || this.throttle > 0.05) bus.emit('drive:moving', D.v);
  }

  _hud(o, running, fwd) {
    const g = sim.gear;
    this.spdEl.textContent = Math.round(Math.abs(o.kmh));
    this.gearEl.textContent = fwd && running ? `${g === 'D' ? 'D' : g}${o.gear}` : g;
    this.modeEl.textContent = this.mode === 'economy' ? '' : this.mode === 'sport' ? 'S' : '❄';
    this.modeEl.hidden = this.mode === 'economy';
    const gearTxt = o.engaged ? (g === 'R' ? `R ×${fmt(Math.abs(o.ratio), 3)}` : `${o.gear}. vites ×${fmt(o.ratio, 3)}`) : g === 'P' ? 'P (çıkış kilitli)' : 'boşta';
    this.chainEl.innerHTML = '';
    const step = (label, val) => h('span', { class: 'step' }, h('em', {}, label), ' ', val);
    this.chainEl.append(
      step('Motor', `${fmt(o.rpm)} dev/dk ${fmt(o.engineNm)} Nm`), ' → ',
      step('Konvertör', `kayma %${fmt(Math.max(0, o.slipPct))}, ×${fmt(o.tr, 2)}`), ' → ',
      step('Türbin', `${fmt(o.turbineRpm)}`), ' → ',
      step('', gearTxt), ' → ',
      step('Diferansiyel', `×${fmt(o.finalDrive, 2)}`), ' → ',
      step('Sol', `${fmt(o.wheelRpm.fl)} / Sağ ${fmt(o.wheelRpm.fr)} dev/dk`), ' → ',
      step('', `${fmt(o.kmh)} km/sa`));
    this.steerEl.textContent = `Simit ${fmt(o.swDeg)}° → Kremayer ${fmt(o.rackMm, 1)} mm → Sol ${fmt(o.leftDeg, 1)}° / Sağ ${fmt(o.rightDeg, 1)}°` +
      (Math.abs(o.spiderRpm) > 0.5 ? ` · uydu ${fmt(o.spiderRpm)} dev/dk` : '') + ` · ${MODE_TR[this.mode]}`;
  }
}

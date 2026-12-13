// Kabin kumandalarının gerçek araçtaki etkileri (devre mantığının ötesindeki davranışlar).
// Kaynaklar: opelbook Astra G kullanım kılavuzu (work/web/opelbook/main__manual__*), docs/06-sistemler.md.
// "doğrulanmadı" işaretli süre ve açılar tipik değerdir; araçta ölçülmedi.
import * as THREE from 'three';
import { bus } from '../core/events.js';
import { sim, IGN_LABELS, setCondition } from './state.js';
import { WiperMotor, Stream, GlassMover, mirrorGlassPivot } from './cabinFx.js';
import { CanvasDisplay } from '../ui/displays.js';
import { sound } from '../ui/sound.js';
import { toast } from '../ui/toast.js';

const IGN_TR = ['0', 'I', 'II', 'III'];
const DOORS = ['fl', 'fr', 'rl', 'rr'];
const AMBIENT_C = 20;   // sim/state.js coolantC başlangıcı = ortam
const pad = (n, w = 2) => String(n).padStart(w, '0');

// Gösterge paneli ikaz lambaları (kılavuz "Control lights on the instrument panel")
const TT_UNTIL_RUNNING = ['lamp_oil_pressure', 'lamp_engine', 'lamp_gearbox'];   // şarj: charge_telltale devresi
const TT_BULB_CHECK = { lamp_abs: 3, lamp_airbag: 4, lamp_engine_cooling: 3, lamp_seatbelt: 6, lamp_brake: 3 };   // s, doğrulanmadı

// Radyo (CAR 300) — bant ve ön ayar frekansları yalnız gösterim içindir (örnek değerler).
const BANDS = ['FM1', 'FM2', 'FMT', 'MW', 'LW'];
const PRESETS = {
  FM1: [87.9, 89.5, 92.3, 94.6, 98.0, 101.2], FM2: [88.6, 90.9, 95.8, 99.4, 103.3, 105.7], FMT: [91.1, 93.7, 96.4, 100.6, 102.8, 107.1],
  MW: [540, 693, 873, 1116, 1251, 1440], LW: [153, 162, 183, 198, 216, 234],
};
const STEP = { FM1: 0.1, FM2: 0.1, FMT: 0.1, MW: 9, LW: 9 };
const fmtFreq = (b, f) => (b.startsWith('FM') ? `${f.toFixed(1)} MHz` : `${Math.round(f)} kHz`);

export class Cabin {
  constructor({ registry, controls, circuits, lamps, openables, viewer, drive = null }) {
    this.drive = drive;   // yalnız direksiyon simidi açısını ayarlamak için (setSteeringWheel); drive.js değiştirilmez
    this.reg = registry;
    this.controls = controls;
    this.circuits = circuits;
    this.lamps = lamps;
    this.op = openables;
    this.viewer = viewer;
    this.fx = new THREE.Group();
    this.fx.name = '__cabin_fx';
    viewer.fx.add(this.fx);
    this.t = 0;

    // --- silecekler ---
    this.wFront = new WiperMotor(registry, ['part_wiper_front_left', 'part_wiper_front_right']);
    this.wRear = new WiperMotor(registry, ['part_wiper_rear'], { pause: 7 });
    this.sprayF = new Stream(this.fx, { n: 260, size: 0.014, color: 0xbfe4ff, gravity: 3.2, life: 0.55, opacity: 0.9 });
    this.sprayR = new Stream(this.fx, { n: 120, size: 0.014, color: 0xbfe4ff, gravity: 3.2, life: 0.5, opacity: 0.9 });
    this.washT = { front: 0, rear: 0 };

    // --- camlar ---
    const glass = (n, frac) => {
      const o = registry.get(n);
      if (!o) return new GlassMover(null, 0);
      const b = new THREE.Box3().setFromObject(o);
      return new GlassMover(o, (b.max.y - b.min.y) * frac);
    };
    // ön camlar tam iner; arka kapı camı yalnız ~3/4 iner (teker kemeri) — oran doğrulanmadı
    this.glass = { fl: glass('part_glass_front_left', 0.96), fr: glass('part_glass_front_right', 0.96), rl: glass('part_glass_rear_left', 0.75), rr: glass('part_glass_rear_right', 0.75) };
    this.winSpeed = 1 / 4.0;   // tam açma ~4 s (doğrulanmadı)
    this.crankTarget = { rl: 0, rr: 0 };

    // --- aynalar ---
    this.mirror = { fl: mirrorGlassPivot(registry.get('part_mirror_left')), fr: mirrorGlassPivot(registry.get('part_mirror_right')) };
    for (const [k, m] of Object.entries(this.mirror)) if (m) { m.pivot.name = 'mirror_glass_pivot_' + k; m.pivot.userData.name = k === 'fl' ? 'part_mirror_left' : 'part_mirror_right'; }
    this.mirrorTilt = { fl: 0, fr: 0 };

    // --- aydınlatma (gösterge, düğme sembolleri) ---
    this.illum = [];
    for (const n of ['cluster_face', 'hvac_face', 'radio_face', 'light_switch_face']) {
      const o = registry.get(n);
      o?.traverse((m) => {
        if (!m.isMesh) return;
        const arr = Array.isArray(m.material) ? m.material : [m.material];
        const cl = arr.map((x) => {
          if (!x || !('emissive' in x)) return x;
          const c = x.clone();
          c.emissiveMap = c.map || null;
          c.emissive = new THREE.Color(0xffd9a0);   // sıcak beyaz (renk doğrulanmadı)
          c.emissiveIntensity = 0;
          this.illum.push(c);
          return c;
        });
        m.material = Array.isArray(m.material) ? cl : cl[0];
      });
    }

    // --- ekranlar ---
    this.displays = {};
    const tid = registry.get('display_tid'), odo = registry.get('display_odometer');
    if (tid) this.displays.display_tid = new CanvasDisplay(tid, { w: 384, h: 128, name: 'TID' });
    if (odo) this.displays.display_odometer = new CanvasDisplay(odo, { w: 320, h: 120, name: 'km' });
    this.odoKm = 133773;      // 2024-02 muayenesi (docs/02)
    this.tripKm = 0;
    this.wake = { tid: 0, odo: 0 };   // kontak kapalıyken düğmeyle 15 s gösterim (kılavuz)
    this.clockOffset = 0;     // kullanıcı saat ayarı (dk)
    this.clockSet = null;     // null | 'h' | 'm'
    this.tidHold = 0;

    this.radio = { band: 0, freq: {}, preset: {}, vol: 15, tp: false, rds: true, tape: false, msg: '', msgT: 0, wind: '' };
    for (const b of BANDS) { this.radio.freq[b] = PRESETS[b][0]; this.radio.preset[b] = 1; }

    // --- HVAC hava akışı ---
    this.air = new Stream(this.fx, { n: 700, size: 0.012, color: 0x9fd0ff, gravity: 0, life: 0.7, opacity: 0.4 });
    this.outlets = this._outlets();

    // --- zamanlayıcılar ---
    this.rearHeatT = 0;
    this.lighterT = 0;
    this.lockPulse = 0;
    this.sw = { peak: 0, dir: 0 };

    bus.on('control:changed', (e) => this._onControl(e));
    bus.on('ignition:changed', () => this._onIgnition());
    bus.on('circuit:changed', (e) => this._onCircuit(e));
    bus.on('flasher:tick', ({ on }) => sound.tick(on));
    bus.on('openable:changed', (e) => this._onOpenable(e));
    bus.on('control:driven-click', ({ target }) => { if (this.op.has(target)) this.op.toggle(target); });
    // Kilitli kapı açılmaz
    this.op.guard = (name, open) => {
      if (!open) return true;
      const d = /^door_(fl|fr|rl|rr)$/.exec(name);
      if (d && this.locked(d[1])) { toast(`${this.op.items.get(name)?.label || name} kilitli: önce kilit pimini kaldırın.`, { ms: 2600 }); return false; }
      return true;
    };
    this._onIgnition();
    this._lights();
  }

  // ------------------------------------------------------------------ yardımcılar
  st(id) { return sim.controls.get(id); }
  on(circuitId) { return !!this.circuits.byId.get(circuitId)?.active; }
  locked(d) { return this.st('door_lock_' + d) === 'locked'; }
  name(id) { return this.controls.get(id)?.rec.name_tr || id; }

  _outlets() {
    const c = (n) => { const o = this.reg.get(n); return o ? new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()) : null; };
    const v = (x, y, z) => new THREE.Vector3(x, y, z).normalize();
    const out = [];
    // yüz menfezleri: kabine doğru (three +Z = geri)
    for (const [n, wheel, x] of [['ctl_vent_left_louvres', 'vent_left_wheel', -1], ['ctl_vent_center_left_louvres', 'vent_center_left_wheel', 0], ['ctl_vent_center_right_louvres', 'vent_center_right_wheel', 0], ['ctl_vent_right_louvres', 'vent_right_wheel', 1]]) {
      const p = c(n);
      if (p) out.push({ kind: 'face', p, d: v(x * 0.25, 0.05, 1), wheel, louvre: n.replace(/^ctl_/, '') });
    }
    // cam buğu çözme ızgaraları: yukarı, ön cama
    for (const n of ['dash_defrost_grille_l', 'dash_defrost_grille_c', 'dash_defrost_grille_r']) {
      const p = c(n);
      if (p) out.push({ kind: 'defrost', p, d: v(0, 1, -0.35) });
    }
    // ayak çıkışları (kalorifer kutusu altı; konum yaklaşık, modelde ayrı mesh yok)
    const hv = c('ctl_hvac_temp');
    if (hv) for (const x of [-0.22, 0.22]) out.push({ kind: 'feet', p: new THREE.Vector3(hv.x + x, hv.y - 0.38, hv.z + 0.05), d: v(x * 1.5, -0.6, 0.8) });
    return out;
  }

  // ------------------------------------------------------------------ olaylar
  _onControl({ id, state, prev, source }) {
    const s = String(state.id);
    const user = source === 'user' || source === 'hold';
    // kontak gerekiyorsa söyle
    if (user) this._ignitionHint(id, s);

    switch (id) {
      case 'indicator_stalk':
        this.sw = { peak: 0, dir: s === 'left' ? 1 : s === 'right' ? -1 : 0 };
        break;
      case 'wiper_stalk':
        if (s === 'single' && sim.ignition >= 2) this.wFront.addWipes(1);
        if (prev && String(prev.id) === 'wash' && sim.ignition >= 2) this.wFront.addWipes(3);   // kılavuz: "birkaç süpürme"
        if (prev && String(prev.id) === 'rear_wash' && sim.ignition >= 2) this.wRear.addWipes(2);
        break;
      case 'steering_wheel': {
        if (source === 'lock' || source === 'sync') break;
        if (sim.ignition === 0 && s !== 'center') {
          // Kontak 0: direksiyon kilidi devrede (controls.json notu; kılavuz 'Ignition switch and steering column lock')
          if (user) toast('Direksiyon kilitli: kontağı I konumuna alın.', { ms: 2400 });
          setTimeout(() => this.controls.set('steering_wheel', 'center', { source: 'lock' }), 250);
          break;
        }
        const a = this.controls.stateOf('steering_wheel')?.angle ?? 0;
        this.swTarget = THREE.MathUtils.degToRad(-a);   // drivetrain: + sol; kumanda: sol kilit = -520°
        break;
      }
      case 'rear_window_heat':
        this.rearHeatT = s === 'on' ? 15 * 60 : 0;   // kılavuz: 15 dk sonra kendiliğinden kapanır
        break;
      case 'cigarette_lighter':
        this.lighterT = s === 'pressed' ? 12 : 0;     // ısınma ~12 s (doğrulanmadı)
        if (s === 'pressed' && sim.ignition < 2 && user) toast('Çakmak kontak II\'de ısınır.', { ms: 2200 });
        break;
      case 'hood_release':
        if (s === 'pulled') this.op.set('hood', true);
        break;
      case 'glovebox_handle':
        if (s === 'pulled') this.op.set('glovebox', true);
        break;
      case 'glovebox':
        if (source !== 'sync') this.op.set('glovebox', s === 'open');
        break;
      case 'fog_front':
        if (user && s === 'on') toast('Bu araçta ön sis farı yok: far anahtarının solundaki tuş kör tapa (devresi yok).', { ms: 3200 });
        if (s === 'on') setTimeout(() => this.controls.set('fog_front', 'off', { source: 'spring' }), 400);
        break;
      case 'trip_reset':
        if (s === 'pressed') {
          if (sim.ignition >= 2) { this.tripKm = 0; this._flash('odo', 'trip 0.0'); }
          else this.wake.odo = 15;   // kılavuz: kontak kapalıyken toplam km 15 s
        }
        break;
      case 'tid_button_1':
        if (s === 'pressed') { this.tidHold = 0.0001; if (sim.ignition < 2) this.wake.tid = 15; }
        else { if (this.tidHold > 0 && this.tidHold < 2 && this.clockSet) this.clockSet = this.clockSet === 'h' ? 'm' : null; this.tidHold = 0; }
        break;
      case 'tid_button_2':
        if (s === 'pressed') {
          if (sim.ignition < 2) this.wake.tid = 15;
          if (this.clockSet === 'h') this.clockOffset += 60;
          else if (this.clockSet === 'm') this.clockOffset += 1;
        }
        break;
      default:
        break;
    }
    if (/^door_lock_(fl|fr|rl|rr)$/.test(id) && source !== 'central') {
      // Merkezi kilit: sürücü kapısının pimi tüm kapıları birlikte kilitler/açar (controls.json notu; doğrulanmadı)
      if (id === 'door_lock_fl') {
        for (const d of ['fr', 'rl', 'rr']) this.controls.set('door_lock_' + d, s, { source: 'central' });
        this.lockPulse = 0.6;
        setCondition('central_locking_pulse', true);
      }
    }
    if (/^door_handle_(fl|fr|rl|rr)$/.test(id) && s === 'pulled') {
      const d = id.slice(-2);
      if (this.locked(d)) { if (user) toast(`Kapı kilitli (${d.toUpperCase()}): iç kol kilidi açmaz, önce pimi kaldırın.`, { ms: 2600 }); }
      else this.op.set('door_' + d, true);
    }
    if (/^radio_/.test(id)) this._radioControl(id, s, user);
    if (id === 'light_switch' || id === 'dimmer' || id === 'headlight_range') this._lights();
  }

  _ignitionHint(id, s) {
    if (this.circuits.list.some((c) => c.active && [c.def.trigger].flat().some((t) => t?.control === id))) return;
    const byCtl = this.circuits.blockedByControls(id).filter((b) => !(b.circuit.def.requires?.controls_apply_to_states && !b.circuit.def.requires.controls_apply_to_states.includes(s)));
    if (byCtl.length) {
      const b = byCtl[0], it = this.controls.get(b.control);
      const labels = b.states.map((x) => it?.rec.states.find((y) => String(y.id) === String(x))?.label_tr || x);
      toast(`${this.name(id)}: önce ${it?.rec.name_tr || b.control} → ${labels.slice(0, 2).join(' / ')}${labels.length > 2 ? '…' : ''} olmalı.`, { ms: 3200 });
      return;
    }
    const blocked = this.circuits.blockedByIgnition(id);
    if (!blocked.length) return;
    const need = Math.max(...blocked.map((b) => b.need));
    toast(`${this.name(id)}: kontak ${IGN_TR[need]} konumunda çalışır (şu an ${IGN_LABELS[sim.ignition]}). Anahtarı çevirin (K tuşu).`, { ms: 3200 });
  }

  _onIgnition() {
    const ign = sim.ignition;
    // arka cam ısıtma zamanlayıcısı kontak kapanınca sıfırlanır (UEC); düğme kapalı konuma döner
    if (ign < 2 && this.st('rear_window_heat') === 'on') this.controls.set('rear_window_heat', 'off', { source: 'ignition' });
    if (ign >= 2) { this.ttT = 0; }
    this._telltales();
    this._lights();
  }

  _onCircuit({ id, active }) {
    if (id === 'horn') sound.horn(active);
  }

  _onOpenable({ name, open }) {
    const d = /^door_(fl|fr|rl|rr)$/.exec(name);
    if (d) this.controls.set('door_contact_' + d[1], open ? 'open' : 'closed', { source: 'sync' });
    if (name === 'glovebox') this.controls.set('glovebox', open ? 'open' : 'closed', { source: 'sync' });
    const anyDoor = DOORS.some((x) => this.op.isOpen('door_' + x));
    setCondition('door_open', anyDoor);
  }

  // ------------------------------------------------------------------ ışıklar
  _lights() {
    const ls = this.st('light_switch');
    const lit = ls === 'park' || ls === 'dipped';
    // Gösterge/düğme aydınlatması (terminal 58) ve dimmer (kılavuz: ışıklar açıkken parlaklık tekerlekle)
    const dim = { min: 0.15, mid: 0.55, max: 1 }[this.st('dimmer')] ?? 0.55;
    this.illumLevel = lit ? dim : 0;
    for (const m of this.illum) m.emissiveIntensity = this.illumLevel * 0.9;
    setCondition('instrument_illumination', lit);
    // Far yükseklik ayarı: konum başına ~0,6° aşağı (doğrulanmadı); elektrikli ayar kontak II ister
    const rng = +(this.st('headlight_range') ?? 0);
    const deg = sim.ignition >= 2 ? rng * 0.6 : (this._aimDeg ?? 0);
    this._aimDeg = deg;
    for (const n of ['lamp_headlamp_left_low', 'lamp_headlamp_right_low', 'lamp_headlamp_left_high', 'lamp_headlamp_right_high']) this.lamps.setAim(n, deg);
  }

  _telltales() {
    const on = sim.ignition >= 2;
    const run = !!sim.conditions.engine_running;
    this.lamps.set('cabin:tt_run', TT_UNTIL_RUNNING, on && !run);
    const t = this.ttT ?? 99;
    for (const [l, s] of Object.entries(TT_BULB_CHECK)) this.lamps.set('cabin:tt_check', [l], on && t < s);
    // Dörtlü düğmesindeki kırmızı nokta: kontak açıkken sürekli yanar (dörtlü açıkken flaşörle yanıp söner)
    this.lamps.set('cabin:hazard_dot', ['lamp_hazard'], on && this.st('hazard_switch') !== 'on');
    // Yakıt rezerv: ibre kırmızı bölgede (doluluk < %10, eşik doğrulanmadı)
    this.lamps.set('cabin:fuel', ['lamp_fuel_reserve'], on && sim.fuelLevel < 0.1);
  }

  // ------------------------------------------------------------------ radyo + TID
  _radioControl(id, s, user) {
    const R = this.radio, onR = this.on('radio');
    const band = BANDS[R.band];
    if (id === 'radio_power') return;
    if (!onR) { if (user && s !== 'released' && !/pull|balance|tone/.test(id)) toast('Radyo kapalı: önce açma düğmesine basın.', { ms: 2000 }); return; }
    const say = (m, t = 2.2) => { R.msg = m; R.msgT = t; };
    if (s !== 'pressed' && /band|autostore|seek|preset|tp|rds/.test(id)) return;
    if (id === 'radio_band') { R.band = (R.band + 1) % BANDS.length; R.tape = false; const b = BANDS[R.band]; say(`${b} ${fmtFreq(b, R.freq[b])}`); }
    else if (id === 'radio_seek_up' || id === 'radio_seek_down') {
      const dir = id.endsWith('up') ? 1 : -1, list = PRESETS[band];
      const cur = R.freq[band];
      const next = dir > 0 ? list.find((f) => f > cur + 1e-6) ?? list[0] : [...list].reverse().find((f) => f < cur - 1e-6) ?? list[list.length - 1];
      R.freq[band] = next; R.preset[band] = 0; R.tape = false;
      say(`SEEK ${dir > 0 ? '>>' : '<<'} ${fmtFreq(band, next)}`);
    } else if (/radio_preset_(\d)/.test(id)) {
      const n = +id.slice(-1);
      R.freq[band] = PRESETS[band][n - 1]; R.preset[band] = n; R.tape = false;
      say(`${band} P${n} ${fmtFreq(band, R.freq[band])}`);
    } else if (id === 'radio_autostore') { R.preset[band] = 1; R.freq[band] = PRESETS[band][0]; say('AUTOSTORE', 2.5); }
    else if (id === 'radio_tp') { R.tp = !R.tp; say(R.tp ? 'TP ON' : 'TP OFF'); }
    else if (id === 'radio_rds') { R.rds = !R.rds; say(R.rds ? 'RDS ON' : 'RDS OFF'); }
    else if (id === 'radio_volume') { R.vol = { min: 3, mid: 15, max: 30 }[s] ?? 15; say(`VOL ${R.vol}`); }
    else if (id === 'radio_balance') { const p = this.st('radio_balance_pull') === 'out'; say(`${p ? 'FAD' : 'BAL'} ${{ left: p ? 'R5' : 'L5', center: '0', right: p ? 'F5' : 'R5' }[s]}`); }
    else if (id === 'radio_tone') { const p = this.st('radio_tone_pull') === 'out'; say(`${p ? 'BASS' : 'TREB'} ${{ left: '-5', center: '0', right: '+5' }[s]}`); }
    else if (id === 'radio_balance_pull' || id === 'radio_tone_pull') { say(s === 'out' ? (id.includes('balance') ? 'FADER' : 'BASS') : (id.includes('balance') ? 'BALANCE' : 'TREBLE'), 1.5); }
    else if (id === 'radio_cassette_flap') { R.tape = s === 'cassette_in'; say(R.tape ? 'TAPE PLAY' : `${band} ${fmtFreq(band, R.freq[band])}`); }
    else if (id === 'radio_cassette_rew' || id === 'radio_cassette_ff') {
      if (!R.tape) { if (s === 'pressed') say('NO TAPE', 1.5); return; }
      R.wind = s === 'pressed' ? (id.endsWith('ff') ? 'FF >>' : '<< REW') : '';
    }
  }

  _clock() {
    const d = new Date(Date.now() + this.clockOffset * 60000);
    return { h: d.getHours(), m: d.getMinutes(), d };
  }

  _drawDisplays(dt) {
    const tid = this.displays.display_tid, odo = this.displays.display_odometer;
    const ign = sim.ignition;
    for (const k of ['tid', 'odo']) if (this.wake[k] > 0) this.wake[k] -= dt;
    const back = this.illumLevel || 0;
    if (tid) {
      const radio = this.on('radio');
      const tidOn = ign >= 2 || radio || this.wake.tid > 0;
      const { h, m } = this._clock();
      const blink = Math.floor(this.t * 2) % 2 === 0;
      const hh = this.clockSet === 'h' && !blink ? '  ' : pad(h), mm = this.clockSet === 'm' && !blink ? '  ' : pad(m);
      const temp = `${AMBIENT_C.toFixed(1)}°C`;   // dış sıcaklık: simülasyonun ortam sıcaklığı (soğutma suyu başlangıcı)
      const lines = [{ t: `${hh}:${mm}`, x: 0.05, y: 0.32, size: 0.42, bold: true }, { t: temp, x: 0.95, y: 0.32, size: 0.34, align: 'right' }];
      let line2 = '';
      if (radio) {
        const R = this.radio, b = BANDS[R.band];
        line2 = R.msgT > 0 ? R.msg : R.wind || (R.tape ? 'TAPE PLAY' : `${b}${R.preset[b] ? ' P' + R.preset[b] : ''} ${fmtFreq(b, R.freq[b])}`);
        const flags = `${R.rds ? 'RDS ' : ''}${R.tp ? 'TP' : ''}`;
        lines.push({ t: line2, x: 0.05, y: 0.76, size: 0.3 }, { t: flags, x: 0.95, y: 0.76, size: 0.22, align: 'right' });
      } else if (this.clockSet) lines.push({ t: this.clockSet === 'h' ? 'SAAT AYARI' : 'DAKİKA AYARI', x: 0.05, y: 0.76, size: 0.26 });
      const key = `${tidOn}|${hh}${mm}|${temp}|${line2}|${this.radio.rds}${this.radio.tp}|${this.clockSet}`;
      tid.draw(key, lines, tidOn ? back : 0, { on: tidOn });
    }
    if (odo) {
      const on = ign >= 2 || this.wake.odo > 0;
      const trip = this.flashOdo > 0 ? this.flashText : `trip ${this.tripKm.toFixed(1)}`;
      if (this.flashOdo > 0) this.flashOdo -= dt;
      const lines = [{ t: `${Math.floor(this.odoKm)} km`, x: 0.95, y: 0.3, size: 0.38, align: 'right', bold: true }, { t: trip, x: 0.95, y: 0.74, size: 0.32, align: 'right' }];
      odo.draw(`${on}|${Math.floor(this.odoKm)}|${trip}`, lines, on ? back : 0, { on });
    }
  }

  _flash(which, text) { this.flashOdo = 1.5; this.flashText = text; }

  // ------------------------------------------------------------------ kare güncellemesi
  update(dt) {
    if (dt <= 0) return;
    dt = Math.min(dt, 0.1);
    this.t += dt;
    const ign = sim.ignition;

    // ikaz lambaları ampul testi
    if (ign >= 2) { const before = this.ttT ?? 0; this.ttT = before + dt; if (Math.floor(before * 4) !== Math.floor(this.ttT * 4) && this.ttT < 8) this._telltales(); }
    if (this._run !== !!sim.conditions.engine_running) { this._run = !!sim.conditions.engine_running; this._telltales(); }
    if (this._haz !== this.st('hazard_switch')) { this._haz = this.st('hazard_switch'); this._telltales(); }

    // sinyal kolunun direksiyonla kendiliğinden dönmesi (kılavuz: dönüş bitince geri döner, şerit değiştirmede dönmez)
    const swDeg = sim.drive?.swDeg;
    if (this.sw.dir && Number.isFinite(swDeg)) {
      const a = swDeg * this.sw.dir;   // sola dönüş + varsayımı (drive.js steerInput sol = +1)
      if (a > this.sw.peak) this.sw.peak = a;
      if (this.sw.peak > 90 && a < 15) { this.controls.set('indicator_stalk', 'neutral', { source: 'cancel' }); this.sw = { peak: 0, dir: 0 }; }
    }

    // direksiyon simidi kumandası → sürüş zincirindeki simit açısı (klavye A/D basılıysa klavye kazanır)
    const D = this.drive?.dt;
    if (this.swTarget != null && D?.setSteeringWheel) {
      if (this.drive.keys?.has('left') || this.drive.keys?.has('right')) this.swTarget = null;
      else {
        // kendi açımızı tut: sürüş zinciri duruşta simidi ortalamaya çalışır, her karede yeniden yazılır
        this.swCur ??= D.sw ?? 0;
        const step = THREE.MathUtils.degToRad(360) * dt;
        this.swCur += THREE.MathUtils.clamp(this.swTarget - this.swCur, -step, step);
        D.setSteeringWheel(this.swCur);
        if (Math.abs(this.swTarget) < 1e-3 && Math.abs(this.swCur) < 1e-3) this.swTarget = null;
      }
    } else this.swCur = null;

    // silecekler (kontak II, devreler)
    const ws = this.st('wiper_stalk');
    const pF = ign >= 2;
    this.wFront.powered = pF; this.wRear.powered = pF;
    this.wFront.set(this.on('wiper_front') ? ({ int: 'int', slow: 'slow', fast: 'fast' }[ws] || 'off') : this.on('washer_front') ? 'slow' : 'off');
    this.wRear.set(ws === 'rear' && this.on('wiper_rear') ? 'int' : ws === 'rear_wash' && this.on('wiper_rear') ? 'cont' : 'off');
    this.wFront.update(dt); this.wRear.update(dt);
    // yıkama suyu
    const wf = this.on('washer_front'), wr = this.on('washer_rear');
    this.sprayF.update(dt, wf ? this._nozzles('front') : [], wf ? 260 : 0, 2.6);
    this.sprayR.update(dt, wr ? this._nozzles('rear') : [], wr ? 140 : 0, 2.0);

    // elektrikli ön camlar: düğme tutuldukça hareket (devre aktifken)
    for (const d of ['fl', 'fr']) {
      const g = this.glass[d];
      if (!g.exists || !this.on('window_' + d)) continue;
      const dir = this.st('window_switch_' + d) === 'down' ? 1 : this.st('window_switch_' + d) === 'up' ? -1 : 0;
      g.setFrac(g.frac + dir * this.winSpeed * dt);
    }
    // manuel arka camlar: kol konumu
    for (const d of ['rl', 'rr']) {
      const g = this.glass[d];
      if (!g.exists) continue;
      const tgt = { closed: 0, half: 0.5, open: 1 }[this.st('window_crank_' + d)] ?? 0;
      if (Math.abs(tgt - g.frac) > 1e-4) g.setFrac(g.frac + Math.sign(tgt - g.frac) * Math.min(Math.abs(tgt - g.frac), dt / 2.5));
    }
    // dış aynalar (kablolu kol): cam eğimi ±4° (doğrulanmadı)
    for (const d of ['fl', 'fr']) {
      const m = this.mirror[d];
      if (!m) continue;
      const tgt = { up: -4, center: 0, down: 4 }[this.st('mirror_adjust_' + d)] ?? 0;
      this.mirrorTilt[d] += (tgt - this.mirrorTilt[d]) * (1 - Math.exp(-8 * dt));
      m.pivot.quaternion.copy(m.q0).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), THREE.MathUtils.degToRad(this.mirrorTilt[d])));
    }

    // arka cam ısıtma zamanlayıcısı
    if (this.rearHeatT > 0 && this.st('rear_window_heat') === 'on' && this.on('rear_window_heat')) {
      this.rearHeatT -= dt;
      if (this.rearHeatT <= 0) { this.controls.set('rear_window_heat', 'off', { source: 'timer' }); toast('Arka cam ısıtma 15 dk sonra kendiliğinden kapandı.', { ms: 3000 }); }
    }
    // çakmak: ısınınca dışarı fırlar
    if (this.lighterT > 0 && this.on('cigarette_lighter')) {
      this.lighterT -= dt;
      if (this.lighterT <= 0) { this.controls.set('cigarette_lighter', 'released', { source: 'timer' }); sound.click(); toast('Çakmak ısındı ve dışarı çıktı.', { ms: 2200 }); }
    }
    // merkezi kilit motorlarının kısa akım darbesi
    if (this.lockPulse > 0) { this.lockPulse -= dt; if (this.lockPulse <= 0) setCondition('central_locking_pulse', false); }
    // TID üst düğme: 2 s basılı → saat ayarı
    if (this.tidHold > 0) { this.tidHold += dt; if (this.tidHold >= 2 && !this.clockSet && !this.on('radio')) { this.clockSet = 'h'; this.tidHold = -1; } }
    if (this.radio.msgT > 0) this.radio.msgT -= dt;

    // km sayacı (sürüşten)
    const km = (sim.speedKmh || 0) * dt / 3600;
    this.odoKm += km; this.tripKm += km;
    this._drawDisplays(dt);

    // kalorifer / klima hava akışı
    this._air(dt);
  }

  _nozzles(which) {
    const ws = this.reg.get('part_windscreen'), rg = this.reg.get('part_glass_rear');
    if (which === 'front' && ws) {
      const b = new THREE.Box3().setFromObject(ws);
      const y = b.min.y + 0.005, z = b.min.z - 0.06;
      return [-0.28, 0.28].map((x) => ({ p: new THREE.Vector3(x, y, z), d: new THREE.Vector3(0, 0.75, 0.66).normalize() }));
    }
    if (which === 'rear' && rg) {
      const b = new THREE.Box3().setFromObject(rg);
      return [{ p: new THREE.Vector3(0, b.max.y + 0.02, b.min.z), d: new THREE.Vector3(0, -0.2, 1).normalize() }];
    }
    return [];
  }

  _air(dt) {
    const fan = +(this.st('fan_knob') ?? 0);
    const blowing = this.on('heater_blower') && fan > 0;
    const dist = this.st('hvac_distribution') || 'face';
    const W = { face: { face: 1, feet: 0, defrost: 0 }, face_feet: { face: 0.5, feet: 0.5, defrost: 0 }, feet: { face: 0, feet: 0.8, defrost: 0.2 },
      feet_defrost: { face: 0, feet: 0.5, defrost: 0.5 }, defrost: { face: 0.08, feet: 0, defrost: 0.92 } }[dist] || { face: 1 };
    const src = [];
    if (blowing) {
      for (const o of this.outlets) {
        let w = W[o.kind] || 0;
        if (o.kind === 'face' && this.st(o.wheel) === 'closed') w = 0;
        if (w <= 0) continue;
        let d = o.d;
        if (o.kind === 'face') {
          const tilt = { down: -0.35, mid: 0, up: 0.35 }[this.st(o.louvre)] ?? 0;
          d = new THREE.Vector3(o.d.x, o.d.y + tilt, o.d.z).normalize();
        }
        src.push({ p: o.p, d, w });
      }
    }
    // Sıcaklık: düğme × motor suyu (kalorifer peteği). Klima + motor: soğuk.
    const knob = { cold: 0, mid: 0.5, hot: 1 }[this.st('hvac_temp')] ?? 0.5;
    const warm = THREE.MathUtils.clamp((sim.coolantC - 30) / 50, 0, 1) * knob;
    const cold = this.on('ac_compressor_clutch') ? 0.6 : 0;
    const col = new THREE.Color(0xbfdfff).lerp(new THREE.Color(0xff7a3a), warm).lerp(new THREE.Color(0x5aa8ff), cold * (1 - warm));
    this.air.update(dt, src, blowing ? 90 * fan : 0, 0.35 + 0.22 * fan, col, 0.3);
    const aim = src.filter((x) => x.w > 0).map((x) => Math.round(x.d.y * 10)).join('');
    this.airInfo = blowing ? `${fan}. kademe · ${dist} · ${src.length} çıkış (${aim}) · sıcak klape %${Math.round(knob * 100)} · %${Math.round(warm * 100)} ılık${cold ? ' · klima' : ''}` : '';
  }

  /** Denetim/hata ayıklama: etkin kabin etkilerinin kısa listesi */
  describe() {
    const out = {};
    if (this.wFront.running) out.silecek_on = this.wFront.cmd;
    if (this.wRear.running) out.silecek_arka = this.wRear.cmd;
    if (this.sprayF.alive || this.sprayR.alive) out.yikama = true;
    for (const [d, g] of Object.entries(this.glass)) if (g.frac > 0.01) out['cam_' + d] = g.frac.toFixed(2);
    for (const [d, a] of Object.entries(this.mirrorTilt)) if (Math.abs(a) > 0.2) out['ayna_' + d] = a.toFixed(1);
    if (this.airInfo) out.hava = this.airInfo;
    if (this.illumLevel) out.aydinlatma = this.illumLevel;
    if (this._aimDeg) out.far_egimi = this._aimDeg.toFixed(1);
    return out;
  }

  /** Denetim: zamanlayıcıları ve konumları sıfırla */
  resetForAudit() {
    this.wFront.reset(); this.wRear.reset(); this.sprayF.clear(); this.sprayR.clear(); this.air.clear();
    for (const g of Object.values(this.glass)) g.setFrac(0);
    this.rearHeatT = 0; this.lighterT = 0; this.wake = { tid: 0, odo: 0 }; this.clockSet = null; this.tidHold = 0; this.radio.msgT = 0;
    for (const d of DOORS) if (this.op.isOpen('door_' + d)) this.op.set('door_' + d, false);
  }
}

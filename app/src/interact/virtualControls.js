// Sanal kumandalar: devre tetiklerinde geçen ama controls.json'da olmayan kumandalar (iç mekan modeli gelene kadar
// panelden kullanılabilsin diye). Modelde mesh'i olmadığı için yalnız Kumandalar panelinden çalışır.
const NAMES = {
  ignition_key: 'Kontak anahtarı', gear_selector: 'Vites seçici', light_switch: 'Far anahtarı', indicator_stalk: 'Sinyal / far kolu',
  hazard_switch: 'Dörtlü düğmesi', brake_pedal: 'Fren pedalı', horn: 'Korna', wiper_stalk: 'Silecek kolu', rear_window_heat: 'Arka cam ısıtma',
  radio_power: 'Radyo', interior_light_switch: 'Tavan lambası', fog_front: 'Ön sis', fog_rear: 'Arka sis', ac_button: 'Klima düğmesi',
  fan_knob: 'Kalorifer fanı', cigarette_lighter: 'Çakmak', window_switch_fl: 'Cam düğmesi sol ön', window_switch_fr: 'Cam düğmesi sağ ön',
  window_switch_rl: 'Cam düğmesi sol arka', window_switch_rr: 'Cam düğmesi sağ arka', handbrake: 'El freni',
};
const STATE_TR = { off: 'Kapalı', on: 'Açık', park: 'Park', dipped: 'Kısa far', main: 'Uzun far', flash: 'Selektör', left: 'Sol', right: 'Sağ',
  pressed: 'Basılı', released: 'Bırakıldı', int: 'Aralıklı', slow: 'Yavaş', fast: 'Hızlı', wash: 'Yıkama', rear: 'Arka', rear_wash: 'Arka yıkama',
  up: 'Yukarı', down: 'Aşağı', door: 'Kapı' };
const MOMENTARY = new Set(['horn', 'brake_pedal', 'cigarette_lighter']);

export function virtualControls(circuits, existing) {
  const have = new Set(existing.map((c) => c.id));
  const states = new Map();
  const note = (id, list) => {
    if (!id || have.has(id)) return;
    if (!states.has(id)) states.set(id, new Set());
    for (const s of list || []) states.get(id).add(String(s));
  };
  for (const c of circuits) {
    const trs = Array.isArray(c.trigger) ? c.trigger : [c.trigger];
    for (const t of trs) if (t?.control) note(t.control, t.states || (t.state != null ? [t.state] : []));
    for (const [id, list] of Object.entries(c.requires?.controls || {})) note(id, list);
  }
  const out = [];
  for (const [id, set] of states) {
    if (id === 'ignition_key' || id === 'ignition') {
      out.push({ id, name_tr: NAMES[id], type: 'key', __virtual: true, default: '0',
        states: ['0', 'I', 'II', 'III'].map((s) => ({ id: s, label_tr: s })) });
      continue;
    }
    if (id === 'gear_selector') {
      out.push({ id, name_tr: NAMES[id], type: 'lever', __virtual: true, default: 'P',
        states: ['P', 'R', 'N', 'D', '3', '2', '1'].map((s) => ({ id: s, label_tr: s })) });
      continue;
    }
    const list = [...set];
    const offId = MOMENTARY.has(id) ? (id === 'brake_pedal' ? 'released' : 'off') : 'off';
    const all = [offId, ...list.filter((s) => s !== offId)];
    out.push({ id, name_tr: NAMES[id] || id.replace(/_/g, ' '), type: MOMENTARY.has(id) ? 'push' : list.length > 1 ? 'rotary' : 'toggle',
      __virtual: true, default: offId, states: all.map((s) => ({ id: s, label_tr: STATE_TR[s] || s })) });
  }
  return out;
}

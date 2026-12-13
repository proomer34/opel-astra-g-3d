// Simülasyon durumu (tek kaynak). Değişiklikler bus üzerinden duyurulur.
import { bus } from '../core/events.js';

export const IGN_LABELS = ['0', 'I', 'II', 'III'];
export const IGN_TEXT = ['0 · Kapalı', 'I · Aksesuar', 'II · Kontak açık', 'III · Marş'];

export const ENGINE_TEXT = {
  off: 'Duruyor',
  priming: 'Yakıt pompası ön basınç',
  cranking: 'Marş basıyor',
  starting: 'Motor ateşledi',
  running: 'Rölantide çalışıyor',
  stopping: 'Duruyor…',
};

export const CONDITION_TEXT = {
  fuel_pump_running: 'Yakıt pompası çalışıyor',
  engine_running: 'Motor çalışıyor',
  cranking: 'Marş',
  ignition_on: 'Kontak açık',
  thermostat_open: 'Termostat açık',
  fan_on: 'Fan çalışıyor',
  accessory: 'Aksesuar konumu',
};

export const sim = {
  ignition: 0,              // 0..3
  gear: 'P',
  rpm: 0,
  engine: 'off',            // ENGINE_TEXT anahtarları
  coolantC: 20,
  fuelLevel: 0.62,          // gösterge (doğrulanmadı, sabit)
  speedKmh: 0,
  driveRpm: 0,              // sürüş zincirinin motor devri (sim/drivetrain.js); 0 = yok
  engineModel: false,       // true: çalışırken devri sürüş zinciri belirler
  idleTarget: 828,          // rölanti hedefi (ignition.js, ısınma eğrisi)
  drive: null,              // sürüş zinciri okuması (Drivetrain.out)
  crankAngle: 0,            // derece, 0..720 (4 zamanlı tam çevrim)
  timeScale: 1,             // mekanik animasyon hızı (ağır çekim)
  controls: new Map(),      // control id -> state id
  conditions: {
    fuel_pump_running: false, engine_running: false, cranking: false,
    ignition_on: false, thermostat_open: false, fan_on: false, accessory: false,
  },
  message: '',
};

export function setCondition(name, value) {
  if (sim.conditions[name] === value) return;
  sim.conditions[name] = value;
  bus.emit('sim:condition', { name, value });
  bus.emit('sim:changed');
}

export function setMessage(text) {
  sim.message = text;
  bus.emit('sim:message', text);
}

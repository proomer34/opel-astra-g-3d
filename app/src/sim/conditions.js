// Türetilmiş koşullar: kumanda durumları ve açılır parçalar -> sim.conditions
// Örn. brake_pedal=pressed -> brake_pedal_pressed, tailgate açık -> tailgate_open, wiper_stalk=wash -> washer_front
import { bus } from '../core/events.js';
import { sim, setCondition } from './state.js';

const ALIASES = {
  washer_front: () => sim.controls.get('wiper_stalk') === 'wash',
  washer_rear: () => sim.controls.get('wiper_stalk') === 'rear_wash',
  ac_on: () => sim.controls.get('ac_button') === 'on' && sim.ignition >= 2,
  handbrake_released: () => ['released', 'off'].includes(sim.controls.get('handbrake')),
};

export function installDerivedConditions(controls) {
  const update = () => {
    for (const it of controls.list()) {
      for (const st of it.rec.states) setCondition(it.id + '_' + st.id, String(sim.controls.get(it.id)) === String(st.id));
    }
    for (const [k, fn] of Object.entries(ALIASES)) setCondition(k, !!fn());
  };
  bus.on('control:changed', update);
  bus.on('ignition:changed', update);
  bus.on('openable:changed', ({ name, open }) => {
    setCondition(name + '_open', open);   // door_open (herhangi bir kapı açık) sim/cabin.js'de tüm kapılardan hesaplanır
  });
  update();
}

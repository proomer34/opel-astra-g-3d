// TEST sahnesi (?fixture=1): sözleşme adlarıyla basit nesneler. Gerçek GLB'de aynı ad varsa eklenmez.
import * as THREE from 'three';
import { b2t } from '../core/coords.js';
import { keyOf } from '../core/registry.js';

const mat = (color, name, extra = {}) => Object.assign(new THREE.MeshStandardMaterial({ color, roughness: 0.6, ...extra }), { name });
const M = {
  dark: mat(0x222428, 'black_plastic'), alu: mat(0x9a9ca0, 'aluminium', { metalness: 0.8 }), red: mat(0xb02020, 'label_red'),
  yellow: mat(0xe8c440, 'yellow_cap'), ered: mat(0x661010, 'emissive_red'), eamber: mat(0x664010, 'emissive_amber'),
  lens: mat(0xdddddd, 'lens_white'), panel: mat(0x5a6878, 'paint_4AU', { metalness: 0.5 }), trim: mat(0x2a2b2e, 'dash_grey'),
};

export function buildFixture(existingRoot) {
  const have = new Set();
  existingRoot.traverse((o) => have.add(keyOf(o)));
  const root = new THREE.Group();
  root.name = '__src_fixture';
  root.userData.__source = 'fixture';
  const add = (obj, parent = root) => { if (!have.has(obj.name)) parent.add(obj); return obj; };

  const box = (name, size, posB, m = M.dark) => {
    const o = new THREE.Mesh(new THREE.BoxGeometry(size[0], size[2], size[1]), m);
    o.name = name; o.position.copy(b2t(posB)); return o;
  };
  const cylX = (name, r, len, posB, m = M.alu) => {
    const o = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 24), m);
    o.geometry.rotateZ(Math.PI / 2); o.name = name; o.position.copy(b2t(posB)); return o;
  };
  const empty = (name, posB, parent = root) => { const e = new THREE.Object3D(); e.name = name; e.position.copy(b2t(posB)); if (!have.has(name)) parent.add(e); return e; };
  const anchor = (id, port, posB) => empty(`anchor__${id}__${port}`, posB);

  // Elektrik
  add(box('part_battery', [0.242, 0.175, 0.19], [-0.48, 1.62, 0.645]));
  anchor('battery', 'pos', [-0.42, 1.62, 0.75]); anchor('battery', 'neg', [-0.54, 1.62, 0.75]);
  add(box('part_fuse_box_engine', [0.16, 0.10, 0.08], [-0.38, 1.0, 0.82]));
  anchor('fuse_box_engine', 'f12_in', [-0.38, 1.0, 0.87]);
  anchor('body', 'gnd_g101', [-0.62, 1.90, 0.55]);
  anchor('starter', 'main', [-0.25, 1.30, 0.32]);
  add(box('part_starter', [0.12, 0.10, 0.10], [-0.25, 1.30, 0.30], M.alu));

  // Motor
  add(box('part_engine_block', [0.48, 0.30, 0.42], [0.07, 1.40, 0.55], mat(0x55575a, 'cast_alu', { metalness: 0.6 })));
  add(box('part_ignition_module', [0.38, 0.06, 0.04], [0.09, 1.38, 0.90], M.dark));
  const CX = [0.20, 0.114, 0.028, -0.058];
  CX.forEach((x, i) => {
    const n = i + 1;
    const plug = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.07, 12), mat(0xeeeeee, 'ceramic'));
    plug.name = `part_spark_plug_${n}`; plug.position.copy(b2t([x, 1.40, 0.83])); add(plug);
    anchor(`spark_plug_${n}`, 'tip', [x, 1.40, 0.79]);
    const inj = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.06, 10), M.dark);
    inj.rotation.x = 0.6; inj.name = `part_injector_${n}`; inj.position.copy(b2t([x, 1.17, 0.68])); add(inj);
    anchor(`injector_${n}`, 'tip', [x, 1.19, 0.64]);
  });
  add(cylX('part_fuel_rail', 0.008, 0.36, [0.07, 1.15, 0.71]));
  anchor('fuel_rail', 'in', [-0.12, 1.15, 0.71]);
  anchor('engine', 'coolant_out', [0.30, 1.35, 0.80]); anchor('engine', 'coolant_in', [0.30, 1.55, 0.35]);
  // Kasnaklar
  const pul = (name, r, posB, ratio) => { const o = cylX(name, r, 0.03, posB, M.alu); o.add(new THREE.Mesh(new THREE.BoxGeometry(0.032, r * 1.8, 0.012), M.red)); if (ratio) o.userData.ratio = ratio; return add(o); };
  pul('rot_crank_pulley', 0.07, [0.36, 1.42, 0.38]);
  pul('rot_cam_pulley', 0.06, [0.38, 1.38, 0.80], 0.5);
  pul('rot_alternator_pulley', 0.03, [0.38, 1.62, 0.48], 2.6);
  add(box('part_alternator', [0.12, 0.12, 0.12], [0.30, 1.62, 0.42], M.alu));

  // Soğutma
  add(box('part_radiator', [0.9, 0.03, 0.4], [0, 1.92, 0.48], mat(0x3a3d42, 'aluminium')));
  anchor('radiator', 'in', [0.40, 1.92, 0.66]); anchor('radiator', 'out', [-0.40, 1.92, 0.30]);
  const fan = new THREE.Group(); fan.name = 'rot_fan'; fan.position.copy(b2t([0, 1.86, 0.48])); fan.userData.axis = [0, 1, 0];
  for (let i = 0; i < 5; i++) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.16, 0.005), M.dark); b.position.y = 0.08; const p = new THREE.Group(); p.rotation.z = (i / 5) * Math.PI * 2; p.add(b); fan.add(p); }
  add(fan);

  // Yakıt
  add(box('part_fuel_tank', [0.7, 0.45, 0.2], [0.0, -0.6, 0.30], mat(0x202020, 'black_plastic')));
  const pump = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.16, 16), M.yellow);
  pump.name = 'part_fuel_pump'; pump.position.copy(b2t([0.25, -0.6, 0.36])); add(pump);
  anchor('fuel_tank', 'pump_out', [0.25, -0.6, 0.45]);
  add(box('part_fuel_filter', [0.06, 0.12, 0.06], [0.45, -0.9, 0.20], M.alu));
  anchor('fuel_filter', 'in', [0.45, -0.96, 0.20]); anchor('fuel_filter', 'out', [0.45, -0.84, 0.20]);

  // Farlar
  for (const [side, x] of [['left', -0.68], ['right', 0.68]]) {
    const hl = box(`part_headlamp_${side}`, [0.2, 0.06, 0.12], [x, 2.0, 0.70], M.dark);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.035, 16, 12), mat(0xf0e8d0, 'emissive_white'));
    lamp.name = `lamp_headlamp_${side}_low`; lamp.position.set(0, 0, -0.035); hl.add(lamp);
    add(hl);
    anchor(`headlamp_${side}`, 'low_beam', [x, 1.97, 0.70]); anchor(`headlamp_${side}`, 'gnd', [x + 0.05, 1.97, 0.66]);
  }

  // Gösterge paneli
  add(box('part_instrument_cluster', [0.30, 0.03, 0.12], [-0.37, 0.53, 0.98], M.trim));
  anchor('instrument_cluster', 'in', [-0.37, 0.55, 0.98]);
  const needle = (name, posB) => {
    const piv = new THREE.Object3D(); piv.name = name; piv.position.copy(b2t(posB));
    const n = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.004, 0.002), M.red); n.position.x = -0.0225; piv.add(n);
    piv.rotation.z = 0.6; // dinlenme: sol alt
    return add(piv);
  };
  needle('gauge_tach_needle', [-0.30, 0.513, 0.98]);
  needle('gauge_temp_needle', [-0.45, 0.513, 0.98]);
  const tt = (name, m, dx) => { const o = box(name, [0.012, 0.004, 0.012], [-0.37 + dx, 0.512, 0.94], m.clone()); o.material.name = m.name; return add(o); };
  tt('lamp_tt_battery', M.ered, -0.03); tt('lamp_tt_oil', M.ered, -0.01); tt('lamp_tt_mil', M.eamber, 0.01); tt('lamp_tt_abs', M.eamber, 0.03);

  // Kumandalar
  const key = box('ctl_ignition', [0.012, 0.05, 0.03], [-0.20, 0.45, 0.82], M.alu); add(key);
  const knob = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.02, 20), M.dark);
  knob.geometry.rotateX(Math.PI / 2); knob.name = 'ctl_light_switch'; knob.position.copy(b2t([-0.62, 0.55, 0.85]));
  knob.add(new THREE.Mesh(new THREE.BoxGeometry(0.004, 0.03, 0.022), M.yellow)); add(knob);
  add(box('ctl_gear_selector', [0.02, 0.02, 0.14], [0.0, 0.20, 0.66], M.dark));
  add(box('ctl_hazard', [0.03, 0.02, 0.02], [0.0, 0.56, 0.90], M.red));
  add(box('ctl_horn', [0.08, 0.02, 0.08], [-0.37, 0.25, 0.92], M.trim));

  // Açılır parçalar (test): kapı + iç döşeme (yeniden ebeveynlenmeli) + torpido
  const door = empty('door_fl', [-0.83, 0.85, 0.75]);
  if (door.parent) door.add(Object.assign(box('door_fl_skin', [0.02, 1.0, 0.6], [0, -0.5, 0], M.panel), {}));
  const dc = box('doorcard_fl', [0.01, 0.9, 0.5], [-0.80, 0.37, 0.75], M.trim);
  if (!have.has('doorcard_fl')) root.add(dc);
  const gb = empty('glovebox', [0.35, 0.55, 0.72]);
  if (gb.parent) { const lid = box('glovebox_lid', [0.35, 0.02, 0.15], [0, 0, 0.075], M.trim); gb.add(lid); }

  root.traverse((o) => { o.userData.__src = 'fixture'; if (o.isMesh) o.castShadow = true; });
  return root;
}

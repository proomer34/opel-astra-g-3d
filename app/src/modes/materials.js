// Mesh sınıflandırma ve malzeme geçersiz kılma (modlar için). Özgün malzeme hiç bozulmaz.
import * as THREE from 'three';
import { keyOf } from '../core/registry.js';

const ELEC_SYS = new Set(['electrical', 'lighting', 'ignition', 'instruments']);
const FLUID_SYS = new Set(['fuel', 'cooling', 'lubrication', 'intake', 'exhaust']);
const ELEC_RE = /battery|fuse|relay|alternator|starter|ecu|coil|ignition|dis_|lamp|bulb|headlamp|switch|sensor|wire|harness|horn|radio|spark|injector|fan_motor|motor_wiper|connector|ground|gnd/;
// Aktarma modu: güç aktarma ve direksiyon parçaları (dt_* pivotları, chassis.glb parçaları, tekerler)
const DRIVE_SYS = new Set(['transmission', 'drivetrain', 'suspension', 'brakes_wheel']);
const DRIVE_RE = /(^| )(dt_|dtrig_)|(^| )part_(wheel|tyre|rim|brake_disc|brake_drum|brake_caliper|driveshaft|transmission|torque_converter|flexplate|diff|cv_joint|tripod|trans_|wheel_hub|front_knuckle|front_strut|lower_control_arm|rear_twist_beam|rear_spring|rear_shock|crankshaft|flywheel)/;
const STEER_RE = /(^| )(dt_steer|dt_slide_rack|dt_tierod|dt_rot_pinion|dtrig_knuckle|ctl_steering_wheel)|(^| )part_(steering|tierod|front_knuckle)/;
const FLUID_RE = /fuel|tank|filter|rail|injector|radiator|thermostat|coolant|expansion|water_pump|heater_core|oil|sump|intake|manifold|throttle|air_box|airbox|air_filter|resonator|exhaust|muffler|silencer|catalyst|lambda|hose|pipe/;

/** Her mesh için sınıflar: {shell, glass, interior, elec, fluid, lamp} */
export function classify(root, partsData) {
  const out = [];
  root.traverse((m) => {
    if (!m.isMesh || m.userData.__overlay) return;
    const c = { mesh: m, orig: m.material, shell: false, glass: false, elec: false, fluid: false, lamp: !!m.userData.__lamp, src: m.userData.__src };
    const keys = [];
    let partKey = null, wheel = false, xr = null;
    for (let x = m; x && !x.name.startsWith('__'); x = x.parent) {
      const k = keyOf(x);
      keys.push(k);
      if (!partKey && k.startsWith('part_')) partKey = k;
      if (/^wheel|tyre|tire|rim/.test(k)) wheel = true;
      if (x.userData?.xray && !xr) xr = x.userData.xray;
    }
    const joined = keys.join(' ');
    const mats = Array.isArray(m.material) ? m.material : [m.material];
    const matName = mats.map((x) => x?.name || '').join(' ');
    const part = partKey ? partsData.get(partKey) : null;
    c.glass = /glass|lens_clear/.test(matName) && mats.some((x) => x?.transparent);
    c.shell = xr === 'ghost' || (xr !== 'keep' && c.src === 'body' && !wheel && !c.lamp && !/lens_/.test(matName));
    c.elec = c.lamp || /(^| )(wire_|lamp_|gauge_)/.test(joined) || (part && ELEC_SYS.has(part.system)) || (!part && ELEC_RE.test(joined));
    c.fluid = /(^| )(hose_|pipe_)/.test(joined) || (part && FLUID_SYS.has(part.system)) || (!part && FLUID_RE.test(joined));
    // yalnız en yakın adlı varlık (part_/ctl_/dt_) — taşıyıcı altına alınan teker direksiyon sayılmasın
    const own = keys.slice(0, keys.findIndex((k) => /^(part_|ctl_|dt_|dtrig_)/.test(k)) + 1 || keys.length).join(' ');
    c.steer = STEER_RE.test(own) || (!!part && part.system === 'steering' && !/pump|hose|pipe|reservoir/.test(partKey));
    c.drive = !c.lamp && (c.steer || DRIVE_RE.test(own) || (!!part && DRIVE_SYS.has(part.system)));
    c.engineFx = !!part && ['engine_mech', 'ignition', 'fuel', 'intake', 'exhaust', 'cooling', 'lubrication'].includes(part.system);
    out.push(c);
  });
  return out;
}

export class MaterialOverrides {
  constructor() {
    this.ghost = new THREE.MeshStandardMaterial({
      color: 0x8fa3b8, roughness: 0.6, metalness: 0, transparent: true, opacity: 0.06, depthWrite: false, side: THREE.DoubleSide,
    });
    this.ghost.name = '__ghost';
    this.xrayCache = new Map();
  }

  xray(orig, opacity) {
    const key = orig.uuid + ':' + opacity;
    let m = this.xrayCache.get(key);
    if (!m) {
      m = orig.clone();
      m.transparent = true;
      m.opacity = Math.min(orig.opacity ?? 1, opacity);
      m.depthWrite = false;
      m.side = THREE.DoubleSide;
      this.xrayCache.set(key, m);
    }
    return m;
  }

  /** Vurgu: özgün malzemenin kopyası + renkli yarı parlama (Aktarma modu) */
  highlight(orig, color) {
    const key = orig.uuid + ':hl:' + color;
    let m = this.xrayCache.get(key);
    if (!m) {
      m = orig.clone();
      if ('emissive' in m) { m.emissive = new THREE.Color(color); m.emissiveIntensity = 0.2; }
      this.xrayCache.set(key, m);
    }
    return m;
  }

  /** kind: 'orig' | 'ghost' | 'hl:drive' | 'hl:steer' | number (x-ray saydamlığı) */
  apply(c, kind) {
    const m = c.mesh;
    if (typeof kind === 'string' && kind.startsWith('hl:')) {
      const col = kind === 'hl:steer' ? 0x2a6cff : 0xff7a10;
      m.material = Array.isArray(c.orig) ? c.orig.map((o) => this.highlight(o, col)) : this.highlight(c.orig, col);
      m.userData.__ghost = false;
      m.castShadow = true;
      return;
    }
    if (kind === 'orig') {
      m.material = c.orig;
      m.userData.__ghost = false;
      m.castShadow = !c.glass && !c.lamp;
    } else if (kind === 'ghost') {
      m.material = this.ghost;
      m.userData.__ghost = true;
      m.castShadow = false;
    } else {
      m.material = Array.isArray(c.orig) ? c.orig.map((o) => this.xray(o, kind)) : this.xray(c.orig, kind);
      m.userData.__ghost = true;
      m.castShadow = false;
    }
  }

  dispose() {
    this.ghost.dispose();
    for (const m of this.xrayCache.values()) m.dispose();
    this.xrayCache.clear();
  }
}

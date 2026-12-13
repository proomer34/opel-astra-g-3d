// Blender (Z yukarı, +Y ileri) -> three.js (Y yukarı) dönüşümü: (x, y, z) -> (x, z, -y)
// GLB'ler zaten Y-up aktarılır; bu dönüşüm yalnızca JSON'daki açık koordinatlar ve eksenler içindir.
import * as THREE from 'three';

export function b2t(p, out = new THREE.Vector3()) {
  return out.set(p[0], p[2], -p[1]);
}

/** Blender eksen vektörü -> three eksen vektörü (birim). Geçersizse fallback. */
export function axisB2T(a, fallback = [1, 0, 0]) {
  const src = Array.isArray(a) && a.length === 3 && a.every(Number.isFinite) ? a : fallback;
  const v = b2t(src);
  return v.lengthSq() > 0 ? v.normalize() : new THREE.Vector3(1, 0, 0);
}

export function t2b(v) {
  return [v.x, -v.z, v.y];
}

export const isPoint3 = (p) => Array.isArray(p) && p.length === 3 && p.every((n) => typeof n === 'number' && Number.isFinite(n));

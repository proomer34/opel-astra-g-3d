// Model yükleyici: mevcut GLB'leri tek sahnede birleştirir, malzemeleri ayarlar.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

/** Hangi GLB'ler, hangi sırayla. body.glb varsa astra.glb (eski prototip) atlanır. */
export function pickModels(available) {
  const set = new Set(available);
  const order = [];
  if (set.has('body.glb')) order.push('body.glb');
  else if (set.has('astra.glb')) order.push('astra.glb');
  for (const m of ['bay.glb', 'engine.glb', 'interior.glb']) if (set.has(m)) order.push(m);
  // diğer GLB'ler (ör. ileride eklenecek alt sistemler)
  for (const m of available) if (!order.includes(m) && m !== 'astra.glb' && !m.includes('/')) order.push(m);
  return order;
}

const sourceKey = (file) => {
  const k = file.replace(/\.glb$|\.gltf$/, '');
  return k === 'astra' ? 'body' : k;
};

function makeLoader() {
  const loader = new GLTFLoader();
  const draco = new DRACOLoader();
  draco.setDecoderPath(import.meta.env.DEV ? '/node_modules/three/examples/jsm/libs/draco/gltf/' : '/draco/');
  loader.setDRACOLoader(draco);
  loader.setMeshoptDecoder(MeshoptDecoder);
  return { loader, draco };
}

/**
 * GLB'leri yükle; her biri viewer.root altına eklenir.
 * onProgress(file, fraction)
 * Dönüş: { sources: {key: Object3D}, failed: [file] }
 */
export async function loadModels(viewer, files, onProgress = () => {}, mtime = {}) {
  const { loader, draco } = makeLoader();
  const sources = {};
  const failed = [];
  await Promise.all(files.map(async (file) => {
    const v = mtime['models/' + file] ? '?v=' + Math.round(mtime['models/' + file]) : '';
    try {
      const gltf = await loader.loadAsync('/models/' + file + v, (e) => {
        if (e.total) onProgress(file, e.loaded / e.total);
      });
      const key = sourceKey(file);
      const root = gltf.scene;
      root.name = '__src_' + key;
      root.userData.__source = key;
      root.traverse((o) => { o.userData.__src = key; });
      prepareMaterials(root, key);
      sources[key] = root;
      onProgress(file, 1);
    } catch (e) {
      console.warn('[loader] yüklenemedi', file, e);
      failed.push(file);
    }
  }));
  // Sabit sıra: gövde, bölme, motor, iç mekan
  for (const k of ['body', 'bay', 'engine', 'interior', ...Object.keys(sources)]) {
    if (sources[k] && !sources[k].parent) viewer.root.add(sources[k]);
  }
  draco.dispose();
  viewer.root.updateMatrixWorld(true);
  return { sources, failed };
}

const SHELL_MAT = /^(paint|glass|bay|body)/i;

function prepareMaterials(root, key) {
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    o.receiveShadow = true;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m) continue;
      // Gövde kabuğu tek yüzlü: içinden bakınca da görünsün
      if (key === 'body' && (SHELL_MAT.test(m.name || '') || o.name === 'body' || o.name === 'engine_bay')) m.side = THREE.DoubleSide;
      if (m.transparent || m.opacity < 1) {
        m.transparent = true;
        m.depthWrite = false;
        m.side = THREE.DoubleSide;
        o.castShadow = false;
      }
      // emissive_* malzemeler kapalı başlar (lamp'ları web yakar)
      if (/^emissive_/i.test(m.name || '')) m.emissiveIntensity = 0;
    }
  });
}

// Veri yükleyici: /__astra/index.json'daki dosyaları okur; eksikse sessizce boş döner.
// ?fixture=1 ile src/fixtures/ altındaki test verisi de yüklenir (gerçek veri her zaman kazanır).

const KNOWN_DATA = [
  'parts/body.json', 'parts/engine.json', 'parts/bay.json', 'parts/interior.json',
  'controls.json', 'systems/electrical.json', 'systems/fluids.json', 'systems/engine_cycle.json', 'systems/drivetrain.json',
  'manifest/body.json', 'manifest/engine.json', 'manifest/bay.json', 'manifest/interior.json',
];
const KNOWN_MODELS = ['body.glb', 'astra.glb', 'engine.glb', 'bay.glb', 'interior.glb', 'chassis.glb'];

export const FIXTURE = new URLSearchParams(location.search).has('fixture');

export async function fetchIndex() {
  try {
    const r = await fetch('/__astra/index.json', { cache: 'no-store' });
    if (r.ok && (r.headers.get('content-type') || '').includes('json')) return await r.json();
  } catch { /* statik barındırma */ }
  // Yedek: bilinen dosyaları HEAD ile dene
  const exists = async (u) => {
    try {
      const r = await fetch(u, { method: 'HEAD', cache: 'no-store' });
      const ct = r.headers.get('content-type') || '';
      return r.ok && !ct.includes('text/html');
    } catch { return false; }
  };
  const models = [], data = [];
  await Promise.all([
    ...KNOWN_MODELS.map(async (m) => { if (await exists('/models/' + m)) models.push(m); }),
    ...KNOWN_DATA.map(async (d) => { if (await exists('/data/' + d)) data.push(d); }),
  ]);
  return { models, data, mtime: {} };
}

async function getJSON(url) {
  try {
    const r = await fetch(url, { cache: 'no-store' });
    if (!r.ok) return null;
    return await r.json();
  } catch (e) {
    console.warn('[data] okunamadı', url, e.message);
    return { __error: e.message };
  }
}

/**
 * Tüm veriyi topla.
 * Dönüş: { parts: Map(mesh->part), partsById, controls: [], circuits: [], flows: [], engineCycle, manifest: {}, errors: [] }
 */
export async function loadData(index) {
  const files = index.data || [];
  const out = {
    parts: new Map(), partsById: new Map(), controls: [], circuits: [], flows: [],
    engineCycle: null, manifest: {}, errors: [], files: [], anchorFallbacks: {},
  };
  const loaded = await Promise.all(files.map(async (f) => [f, await getJSON('/data/' + f)]));

  let fixtures = null;
  if (FIXTURE) fixtures = await loadFixtures();

  const addParts = (arr, src) => {
    if (!Array.isArray(arr)) arr = arr?.parts;
    if (!Array.isArray(arr)) return;
    for (const p of arr) {
      if (!p || typeof p !== 'object') continue;
      const mesh = p.mesh || (p.id ? 'part_' + p.id : null);
      if (!mesh) continue;
      const rec = { ...p, mesh, id: p.id || mesh.replace(/^part_/, ''), __src: src };
      if (src === 'fixture' && out.parts.has(mesh)) continue;
      out.parts.set(mesh, rec);
      out.partsById.set(rec.id, rec);
    }
  };

  for (const [f, json] of loaded) {
    if (!json) continue;
    if (json.__error) { out.errors.push(`${f}: ${json.__error}`); continue; }
    out.files.push(f);
    if (json && typeof json === 'object' && json.anchor_fallbacks && typeof json.anchor_fallbacks === 'object') Object.assign(out.anchorFallbacks, json.anchor_fallbacks);
    if (f.startsWith('parts/')) addParts(json, f);
    else if (f === 'controls.json') out.controls = Array.isArray(json) ? json : json.controls || [];
    else if (f === 'systems/electrical.json') out.circuits = json.circuits || (Array.isArray(json) ? json : []);
    else if (f === 'systems/fluids.json') out.flows = json.flows || (Array.isArray(json) ? json : []);
    else if (f === 'systems/engine_cycle.json') out.engineCycle = json;
    else if (f.startsWith('manifest/')) out.manifest[f.slice(9).replace(/\.json$/, '')] = json;
    else if (f.startsWith('systems/')) out.systems = { ...(out.systems || {}), [f.slice(8).replace(/\.json$/, '')]: json };
  }

  if (fixtures) {
    addParts(fixtures.parts, 'fixture');
    const merge = (real, fix) => {
      const ids = new Set(real.map((x) => x.id));
      return [...real, ...fix.filter((x) => !ids.has(x.id)).map((x) => ({ ...x, __src: 'fixture' }))];
    };
    out.controls = merge(out.controls, fixtures.controls);
    out.circuits = merge(out.circuits, fixtures.electrical.circuits);
    out.flows = merge(out.flows, fixtures.fluids.flows);
    if (!out.engineCycle) out.engineCycle = fixtures.engineCycle;
  }
  return out;
}

async function loadFixtures() {
  const [parts, controls, electrical, fluids, engineCycle] = await Promise.all([
    import('../fixtures/parts.json'),
    import('../fixtures/controls.json'),
    import('../fixtures/electrical.json'),
    import('../fixtures/fluids.json'),
    import('../fixtures/engine_cycle.json'),
  ]).then((ms) => ms.map((m) => m.default));
  return { parts, controls, electrical, fluids, engineCycle };
}

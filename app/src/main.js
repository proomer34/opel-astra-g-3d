// Opel Astra G Caravan — etkileşimli dijital ikiz. Giriş noktası: modülleri bağlar.
import * as THREE from 'three';
import { Viewer, PRESETS } from './core/viewer.js';
import { fetchIndex, loadData, FIXTURE } from './core/data.js';
import { loadModels, pickModels } from './core/loader.js';
import { Registry, keyOf } from './core/registry.js';
import { bus } from './core/events.js';
import { Openables } from './interact/openables.js';
import { ControlSystem } from './interact/controls.js';
import { virtualControls } from './interact/virtualControls.js';
import { Selection } from './interact/selection.js';
import { LampDriver } from './sim/lamps.js';
import { CircuitSystem } from './sim/electrical.js';
import { FluidSystem } from './sim/fluids.js';
import { IgnitionSim } from './sim/ignition.js';
import { EngineAnim } from './sim/engineAnim.js';
import { DriveSim } from './sim/drive.js';
import { World } from './world/index.js';
import { sim } from './sim/state.js';
import { installDerivedConditions } from './sim/conditions.js';
import { Cabin } from './sim/cabin.js';
import { showCtlMenu } from './ui/ctlMenu.js';
import { ModeManager, MODES } from './modes/index.js';
import { InfoCard } from './ui/infoCard.js';
import { SidePanel } from './ui/panels.js';
import { Hud } from './ui/hud.js';
import { toast } from './ui/toast.js';
import { $, h, prettyName } from './ui/dom.js';

const loadingEl = $('#loading');
const setLoading = (t) => { if (loadingEl) loadingEl.textContent = t; };

async function boot() {
  const viewer = new Viewer($('#app'));
  viewer.start();

  // --- dosyalar ---
  const index = await fetchIndex();
  const files = pickModels(index.models || []);
  const prog = {};
  setLoading('Model yükleniyor…');
  const { sources, failed } = await loadModels(viewer, files, (f, k) => {
    prog[f] = k;
    setLoading('Model yükleniyor… ' + Object.entries(prog).map(([n, v]) => `${n} %${Math.round(v * 100)}`).join(' · '));
  }, index.mtime);
  if (FIXTURE) {
    const { buildFixture } = await import('./fixtures/fixtureScene.js');
    viewer.root.add(buildFixture(viewer.root));
    viewer.root.updateMatrixWorld(true);
  }
  const data = await loadData(index);

  // --- dizin ve sistemler ---
  const registry = new Registry().build(viewer.root);
  registry.addManifest(data.manifest);
  registry.addFallbacks(data.anchorFallbacks);
  const openables = new Openables(registry);
  const controls = new ControlSystem(registry, [...data.controls, ...virtualControls(data.circuits, data.controls)]);
  const lamps = new LampDriver(registry, viewer.fx);
  const circuits = new CircuitSystem(registry, data.circuits, lamps, viewer.fx, data.partsById);
  const fluids = new FluidSystem(registry, data.flows, viewer.fx);
  const ignition = new IgnitionSim({ controls, lamps, registry, cycleJson: data.engineCycle });
  const engineAnim = new EngineAnim(registry, viewer.fx, ignition.cfg);
  fluids.colorScale = ignition.cfg.coolant_color_scale;
  installDerivedConditions(controls);

  const drive = new DriveSim({ viewer, registry, controls, ignition, lamps, dtJson: data.systems?.drivetrain });
  // Şehir ve arazi (world/): kasaba, tepeler, gökyüzü/güneş, çarpışma; üst çubukta "Stüdyo / Şehir"
  let world = null;
  try { world = new World({ viewer, drive, lamps, registry }); drive.city = world; }
  catch (e) { console.error('[world]', e); toast('Şehir yüklenemedi: ' + e.message, { kind: 'err', ms: 8000 }); }
  const cabin = new Cabin({ registry, controls, circuits, lamps, openables, viewer, drive });   // kumandaların gerçek etkileri
  controls.onMenu = (item, pt) => showCtlMenu(controls, item, pt);
  const modes = new ModeManager({ root: viewer.root, partsData: data.parts, circuits, fluids, engineAnim });

  // --- seçim ve tıklama ---
  const labelOf = (name) => data.parts.get(name)?.name_tr || prettyName(name);
  const resolve = (o) => {
    for (let x = o; x && !x.name.startsWith('__'); x = x.parent) {
      const k = keyOf(x);
      const ctl = controls.getByMesh(k);
      if (ctl) return { kind: 'ctl', obj: x, name: k, item: ctl, label: `${ctl.rec.name_tr || prettyName(k)} · ${controls.stateOf(ctl.id)?.label_tr || controls.stateOf(ctl.id)?.id}` };
      const op = openables.items.get(k) || openables.byPart.get(k);
      if (op) return { kind: 'openable', obj: op.obj, name: op.name, label: `${op.label} · ${openables.isOpen(op.name) ? 'kapat' : 'aç'}` };
      if (k.startsWith('part_')) return { kind: 'part', obj: x, name: k, label: labelOf(k) };
    }
    return null;
  };
  const selection = new Selection(viewer, {
    resolve,
    tooltipEl: $('#tip'),
    activate: (t, { back }) => {
      if (t.kind === 'ctl') controls.activate(t.item, back ? -1 : 1, selection.pointer);
      else if (t.kind === 'openable') openables.toggle(t.name);
      else selection.select(t.name, t.obj);
    },
    press: (t) => { if (t.item?.rec.type === 'push') { controls.press(t.item); return true; } return false; },
    release: (t) => controls.release(t.item),
  });

  const underHood = (obj) => ['bay', 'engine'].includes(obj?.userData?.__src) && openables.has('hood') && !openables.isOpen('hood');
  const selectPart = (mesh) => {
    const obj = registry.get(mesh);
    if (underHood(obj) && modes.mode === 'normal') openables.set('hood', true);   // motor bölmesindeki parça: kaputu aç
    selection.select(mesh, obj, { focus: !!obj });
    if (!obj) toast('Bu parça henüz modelde yok; yalnızca bilgi gösteriliyor.');
  };

  const fitBox = (box) => {
    if (!box) return;
    const c = box.getCenter(new THREE.Vector3());
    const r = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.2);
    const dir = viewer.camera.position.clone().sub(viewer.controls.target).normalize();
    dir.y = Math.max(dir.y, 0.35); dir.normalize();
    viewer.flyTo({ pos: c.clone().addScaledVector(dir, r / Math.tan(THREE.MathUtils.degToRad(viewer.camera.fov / 2)) * 1.1), target: c, minDistance: 0.1 });
  };

  // --- arayüz ---
  const panel = new SidePanel($('#side'), {
    parts: data.parts, registry, controls, openables, circuits, fluids, selectPart,
    previewCircuit: (id) => {
      if (id && modes.mode !== 'electrical') setMode('electrical');
      circuits.preview(id);
      if (id) fitBox(circuits.bounds(id));
    },
    previewFlow: (id) => {
      if (id && modes.mode !== 'fluids') setMode('fluids');
      fluids.preview(id);
      if (id) fitBox(fluids.bounds(id));
    },
  });
  new InfoCard($('#info'), {
    partByMesh: (m) => data.parts.get(m),
    partById: (id) => data.partsById.get(id),
    hasMesh: (m) => registry.byName.has(m),
    select: selectPart,
    back: () => selection.back(),
    canBack: () => selection.history.length > 0,
    focus: () => selection.selected?.obj && viewer.focusObject(selection.selected.obj),
    clear: () => selection.clear(),
    filterSystem: (s) => panel.filterSystem(s),
  });
  const hud = new Hud($('#hud'), { ignition, engineAnim, circuits, fluids });
  if (innerWidth < 700) { $('#hud').classList.add('mini'); panel.toggle(true); viewer.preset('home', 0.01); }

  // Üst çubuk: modlar
  const modeNav = $('#modes');
  const setMode = (m) => {
    modes.set(m);
    for (const b of modeNav.children) b.classList.toggle('on', b.dataset.mode === m);
    if (m === 'electrical') panel.show('circuits');
    if (m === 'fluids') panel.show('flows');
  };
  for (const [id, m] of Object.entries(MODES)) {
    modeNav.append(h('button', { 'data-mode': id, title: m.hint, onclick: () => setMode(id) }, m.label));
  }
  // Kamera
  const viewsNav = $('#views');
  for (const id of ['home', 'cockpit', 'bay']) {
    viewsNav.append(h('button', {
      onclick: () => {
        if (id === 'bay') openables.set('hood', true);
        viewer.preset(id);
      },
    }, PRESETS[id].label));
  }
  const hoodBtn = h('button', { id: 'btn-hood', onclick: () => openables.toggle('hood'), disabled: !openables.has('hood') }, 'Kaputu aç');
  viewsNav.append(hoodBtn);
  bus.on('openable:changed', ({ name, open }) => {
    if (name === 'hood') { hoodBtn.textContent = open ? 'Kaputu kapat' : 'Kaputu aç'; hoodBtn.classList.toggle('on', open); }
  });
  bus.on('control:changed', ({ item, state, source }) => {
    if (source === 'user' && item.rec.type !== 'push') toast(`${item.rec.name_tr || item.id}: ${state.label_tr || state.id}`, { ms: 1600 });
  });

  // Klavye kısayolları
  addEventListener('keydown', (e) => {
    if (e.target.closest?.('input, select, textarea')) return;
    const k = e.key.toLowerCase();
    if (k === 'escape') selection.clear();
    else if (k === 'k') {
      if (!e.shiftKey && sim.ignition === 2 && sim.engine === 'running') ignition.setKey(0);   // çalışırken: kapat
      else ignition.setKey(sim.ignition + (e.shiftKey ? -1 : 1));
    }
    else if (k === 'h') openables.toggle('hood');
    else if (k === 'f' && selection.selected?.obj) viewer.focusObject(selection.selected.obj);
    else if (k === 'backspace') selection.back();
    else if (['1', '2', '3', '4', '5'].includes(k)) setMode(Object.keys(MODES)[+k - 1]);
    else if (k === 'c') viewer.preset('cockpit');
    else if (k === 'b') { openables.set('hood', true); viewer.preset('bay'); }
    else if (k === 'r') viewer.preset('home');
  });

  // --- döngü ---
  viewer.onUpdate((dt, t) => {
    openables.update(dt);
    drive.update(dt);
    world?.update(dt);
    ignition.update(dt);
    lamps.update(dt);
    cabin.update(dt);
    engineAnim.update(dt, t);
    engineAnim.group.visible = modes.mode !== 'normal' || openables.isOpen('hood');
    circuits.update(dt, t);
    fluids.update(dt, t);
    hud.update(dt);
  });

  // Veri/model değişince bildir (Vite eklentisi)
  if (import.meta.hot) {
    import.meta.hot.on('astra:changed', ({ file }) => {
      toast(`Yeni veri: ${file}`, { action: 'Yenile', onAction: () => location.reload(), ms: 12000 });
    });
  }

  setMode('normal');
  loadingEl?.remove();

  // Durum özeti
  const missing = [];
  if (!files.length) missing.push('model yok');
  if (failed.length) missing.push('yüklenemeyen: ' + failed.join(', '));
  if (!data.parts.size) missing.push('parça verisi yok');
  const summary = `${files.join(', ') || '—'} · ${registry.parts.size} parça · ${controls.items.size} kumanda · ${circuits.list.length} devre · ${fluids.list.length} akış${FIXTURE ? ' · TEST verisi' : ''}`;
  $('#status').textContent = summary;
  if (missing.length) toast('Eksik: ' + missing.join(' · '), { ms: 6000 });
  for (const e of data.errors) toast('Veri hatası: ' + e, { kind: 'err', ms: 10000 });

  // Test ve hata ayıklama erişimi
  window.__astra = { viewer, registry, controls, openables, selection, circuits, fluids, ignition, engineAnim, drive, modes, sim, data, sources, setMode, selectPart, panel, lamps, cabin };
}

boot().catch((e) => {
  console.error(e);
  setLoading('Başlatılamadı: ' + e.message);
});

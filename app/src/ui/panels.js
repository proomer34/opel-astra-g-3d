// Yan panel: Parçalar (arama), Kumandalar, Devreler, Akışlar.
import { h, trLower, SYSTEM_TR, prettyName } from './dom.js';
import { bus } from '../core/events.js';
import { TYPE_TR } from '../interact/controls.js';
import { conditionText, MEDIUM } from '../sim/fluids.js';

const TABS = [
  ['parts', 'Parçalar'], ['controls', 'Kumandalar'], ['circuits', 'Devreler'], ['flows', 'Akışlar'],
];

export class SidePanel {
  /** ctx: { parts: Map, registry, controls, openables, circuits, fluids, selectPart(mesh), previewCircuit(id), previewFlow(id) } */
  constructor(el, ctx) {
    this.el = el;
    this.ctx = ctx;
    this.tab = 'parts';
    this.query = '';
    el.innerHTML = '';
    this.tabsEl = h('div', { class: 'tabs', role: 'tablist' });
    this.body = h('div', { class: 'panel-body' });
    el.append(
      h('div', { class: 'panel-top' }, this.tabsEl, h('button', { class: 'icon collapse', title: 'Paneli gizle', onclick: () => this.toggle() }, '‹')),
      this.body);
    this.renderTabs();
    this.render();
    const rr = (tab) => () => { if (this.tab === tab && !el.classList.contains('collapsed')) this.render(); };
    bus.on('control:changed', rr('controls'));
    bus.on('openable:changed', rr('controls'));
    bus.on('circuit:changed', rr('circuits'));
    bus.on('circuit:preview', rr('circuits'));
    bus.on('flow:changed', rr('flows'));
  }

  toggle(force) {
    const c = this.el.classList.toggle('collapsed', force);
    document.body.classList.toggle('side-collapsed', c);
  }

  show(tab) {
    this.tab = tab;
    this.toggle(false);
    this.renderTabs();
    this.render();
  }

  renderTabs() {
    this.tabsEl.innerHTML = '';
    for (const [id, label] of TABS) {
      const n = id === 'circuits' ? this.ctx.circuits.list.length : id === 'flows' ? this.ctx.fluids.list.length : null;
      this.tabsEl.append(h('button', {
        class: 'tab' + (this.tab === id ? ' on' : ''), role: 'tab', 'aria-selected': this.tab === id ? 'true' : 'false',
        onclick: () => this.show(id),
      }, label, n != null ? h('span', { class: 'count' }, n) : null));
    }
  }

  render() {
    const fn = { parts: this.renderParts, controls: this.renderControls, circuits: this.renderCircuits, flows: this.renderFlows }[this.tab];
    const scroll = this.body.querySelector('.list')?.scrollTop || 0;
    fn.call(this);
    const list = this.body.querySelector('.list');
    if (list) list.scrollTop = scroll;
  }

  filterSystem(sys) {
    this.query = SYSTEM_TR[sys] || sys;
    this.show('parts');
  }

  allParts() {
    const { parts, registry } = this.ctx;
    const rows = [];
    for (const [mesh, p] of parts) rows.push({ mesh, name: p.name_tr || prettyName(mesh), system: p.system || 'other', p, inModel: registry.byName.has(mesh) });
    for (const [mesh] of registry.parts) if (!parts.has(mesh)) rows.push({ mesh, name: prettyName(mesh), system: 'nodata', p: null, inModel: true });
    return rows;
  }

  renderParts() {
    const b = this.body;
    b.innerHTML = '';
    const input = h('input', { type: 'search', placeholder: 'Parça ara (ör. akü, buji, termostat)…', value: this.query, 'aria-label': 'Parça ara' });
    const list = h('div', { class: 'list' });
    const draw = () => {
      const q = trLower(this.query.trim());
      list.innerHTML = '';
      const rows = this.allParts().filter((r) => !q || [r.name, r.mesh, SYSTEM_TR[r.system], r.p?.location_tr].some((s) => trLower(s).includes(q)));
      if (!rows.length) {
        list.append(h('p', { class: 'muted pad' }, this.allParts().length ? 'Eşleşen parça yok.' : 'Henüz parça yok: modeller ve data/parts/*.json geldikçe burada listelenir.'));
        return;
      }
      const groups = new Map();
      for (const r of rows) { if (!groups.has(r.system)) groups.set(r.system, []); groups.get(r.system).push(r); }
      const order = [...Object.keys(SYSTEM_TR), 'nodata'];
      for (const sys of [...groups.keys()].sort((a, b) => order.indexOf(a) - order.indexOf(b))) {
        const items = groups.get(sys).sort((a, b) => a.name.localeCompare(b.name, 'tr'));
        list.append(h('div', { class: 'group' }, h('div', { class: 'group-title' }, sys === 'nodata' ? 'Veri bekleniyor (yalnız model)' : SYSTEM_TR[sys] || sys, h('span', { class: 'count' }, items.length)),
          items.map((r) => h('button', { class: 'row' + (r.inModel ? '' : ' missing'), title: r.mesh, onclick: () => this.ctx.selectPart(r.mesh) },
            h('span', {}, r.name), !r.inModel ? h('span', { class: 'badge' }, 'modelde yok') : null))));
      }
    };
    input.addEventListener('input', () => { this.query = input.value; draw(); });
    b.append(h('div', { class: 'pad' }, input), list);
    draw();
  }

  renderControls() {
    const { controls, openables } = this.ctx;
    const b = this.body;
    b.innerHTML = '';
    const list = h('div', { class: 'list' });
    if (openables.items.size) {
      list.append(h('div', { class: 'group' }, h('div', { class: 'group-title' }, 'Açılır parçalar'),
        h('div', { class: 'chips pad-x' }, [...openables.items.values()].map((it) =>
          h('button', { class: 'chip' + (openables.isOpen(it.name) ? ' on' : ''), onclick: () => openables.toggle(it.name) }, it.label)))));
    }
    const items = controls.list();
    if (!items.length) list.append(h('p', { class: 'muted pad' }, 'Kumanda yok: interior.glb (ctl_*) ve data/controls.json geldikçe burada listelenir. Kontak ve vites aşağıdaki panelden kullanılabilir.'));
    for (const it of items) {
      const r = it.rec;
      list.append(h('div', { class: 'ctl' },
        h('div', { class: 'ctl-head' },
          h('button', { class: 'link', disabled: !it.obj, onclick: () => this.ctx.selectPart(r.mesh) }, r.name_tr || prettyName(r.mesh)),
          h('span', { class: 'muted small' }, TYPE_TR[r.type] || r.type, !it.obj ? ' · modelde yok' : '', r.__guess ? ' · tahmini' : '', r.__virtual ? ' · sanal (devre verisinden)' : '')),
        h('div', { class: 'chips' }, r.states.map((s, i) => {
          // basmalı düğme: basılı tutulur; yaylı konum (sinyal şerit değiştirme, selektör, yıkama, cam): tuttukça
          const push = r.type === 'push' && i > 0, mom = !push && !!s.momentary;
          return h('button', {
            class: 'chip' + (i === it.idx ? ' on' : '') + (mom ? ' mom' : ''),
            title: mom ? 'Yaylı konum: basılı tuttukça etkin' : null,
            onpointerdown: push ? () => controls.press(it) : mom ? () => controls.hold(it.id, i) : null,
            onpointerup: push ? () => controls.release(it) : mom ? () => controls.unhold(it.id) : null,
            onpointerleave: push ? () => controls.release(it) : mom ? () => controls.unhold(it.id) : null,
            onclick: r.type === 'push' || mom ? null : () => controls.set(it.id, i),
          }, s.label_tr || s.id);
        }))));
    }
    b.append(list);
  }

  renderCircuits() {
    const { circuits } = this.ctx;
    const b = this.body;
    b.innerHTML = '';
    const list = h('div', { class: 'list' });
    b.append(h('p', { class: 'muted small pad' }, 'Kırmızı: akünün + ucundan yüke akım · Mavi: şase dönüşü. Bir devreye tıklayınca yolu gösterilir.'), list);
    if (!circuits.list.length) list.append(h('p', { class: 'muted pad' }, 'Devre verisi yok (data/systems/electrical.json bekleniyor).'));
    for (const c of circuits.list) {
      const d = c.def;
      const on = circuits.previewId === c.id;
      list.append(h('button', { class: 'item' + (on ? ' sel' : ''), onclick: () => this.ctx.previewCircuit(on ? null : c.id) },
        h('div', { class: 'item-head' }, h('span', { class: 'dot ' + (c.active ? 'on' : 'off') }), h('strong', {}, d.name_tr || d.id),
          h('span', { class: 'muted small' }, c.active ? 'açık' : 'kapalı')),
        h('div', { class: 'small' }, circuits.explain(c.id)),
        h('div', { class: 'muted small' },
          d.fuse ? `Sigorta ${d.fuse.id || '?'}${d.fuse.rating_a ? ' · ' + d.fuse.rating_a + ' A' : ''}` : '',
          d.fuse?.verified === false ? h('span', { class: 'badge warn' }, 'doğrulanmadı') : null,
          d.wire_colors?.length ? ` · Kablo: ${d.wire_colors.join(', ')}` : '',
          c.missing?.length ? h('span', { class: 'badge', title: c.missing.join('\n') }, `${c.missing.length} nokta eksik`) : null,
          c.def.__src === 'fixture' ? h('span', { class: 'badge warn' }, 'test') : null)));
    }
  }

  renderFlows() {
    const { fluids } = this.ctx;
    const b = this.body;
    b.innerHTML = '';
    const list = h('div', { class: 'list' });
    b.append(list);
    if (!fluids.list.length) list.append(h('p', { class: 'muted pad' }, 'Akış verisi yok (data/systems/fluids.json bekleniyor).'));
    for (const f of fluids.list) {
      const d = f.def;
      const m = MEDIUM[d.medium];
      const on = fluids.previewId === f.id;
      list.append(h('button', { class: 'item' + (on ? ' sel' : ''), onclick: () => this.ctx.previewFlow(on ? null : f.id) },
        h('div', { class: 'item-head' }, h('span', { class: 'swatch', style: `background:${d.color || m?.color || '#fff'}` }),
          h('strong', {}, d.name_tr || d.id), h('span', { class: 'muted small' }, f.active ? 'akıyor' : 'durgun')),
        h('div', { class: 'muted small' }, (m?.tr || d.medium || ''), ' · Koşul: ', conditionText(d.condition),
          f.missing?.length ? h('span', { class: 'badge', title: f.missing.join('\n') }, `${f.missing.length} nokta eksik`) : null,
          d.__src === 'fixture' ? h('span', { class: 'badge warn' }, 'test') : null)));
    }
  }
}

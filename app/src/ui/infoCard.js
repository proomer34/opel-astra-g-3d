// Parça bilgi kartı (Türkçe): ad, konum, işlev, açıklama, özellikler, parça no, belirtiler, geçmiş, kaynaklar.
import { h, esc, SYSTEM_TR, prettyName } from './dom.js';
import { bus } from '../core/events.js';

const badge = (verified) => (verified === false ? h('span', { class: 'badge warn', title: 'Kaynakla doğrulanmadı' }, 'doğrulanmadı') : verified === true ? h('span', { class: 'badge ok' }, 'doğrulandı') : null);

export class InfoCard {
  /** api: { partByMesh(name), partById(id), hasMesh(name), select(mesh), back(), focus(), clear(), canBack() } */
  constructor(el, api) {
    this.el = el;
    this.api = api;
    bus.on('selection:changed', (s) => this.show(s));
  }

  show(sel) {
    const el = this.el;
    if (!sel) { el.hidden = true; el.innerHTML = ''; return; }
    const { name, extra } = sel;
    const p = this.api.partByMesh(name);
    el.hidden = false;
    el.innerHTML = '';
    const sys = p?.system ? SYSTEM_TR[p.system] || p.system : null;
    const head = h('div', { class: 'card-head' },
      h('div', { class: 'crumbs' },
        h('button', { class: 'link', onclick: () => this.api.clear() }, 'Araç'),
        sys ? [' › ', h('button', { class: 'link', onclick: () => this.api.filterSystem(p.system) }, sys)] : null,
        ' › ', h('span', {}, p?.name_tr || extra?.label || prettyName(name))),
      h('div', { class: 'card-actions' },
        h('button', { title: 'Geri', disabled: !this.api.canBack(), onclick: () => this.api.back() }, '←'),
        h('button', { title: 'Kameraya odakla', disabled: !this.api.hasMesh(name), onclick: () => this.api.focus() }, '◎'),
        h('button', { title: 'Kapat', onclick: () => this.api.clear() }, '×')));
    el.append(head);
    el.append(h('h2', {}, p?.name_tr || extra?.label || prettyName(name)));
    el.append(h('div', { class: 'mesh-id' }, name, !this.api.hasMesh(name) ? h('span', { class: 'badge' }, 'modelde yok') : null,
      p?.__src === 'fixture' ? h('span', { class: 'badge warn' }, 'test verisi') : null));

    if (extra?.html) el.append(h('div', { class: 'extra', html: extra.html }));
    if (!p) {
      el.append(h('p', { class: 'muted' }, 'Bu parça için henüz veri eklenmedi (data/parts/*.json).'));
      return;
    }
    const sec = (title, ...content) => h('section', {}, h('h3', {}, title), ...content);
    const kv = [];
    if (p.location_tr) kv.push(['Konum', p.location_tr]);
    if (sys) kv.push(['Sistem', sys]);
    if (kv.length) el.append(h('dl', { class: 'kv' }, kv.flatMap(([k, v]) => [h('dt', {}, k), h('dd', {}, v)])));
    if (p.function_tr) el.append(sec('İşlevi', h('p', {}, p.function_tr)));
    if (p.description_tr) el.append(sec('Açıklama', h('p', {}, p.description_tr)));
    if (p.specs?.length) {
      el.append(sec('Teknik değerler', h('table', { class: 'specs' }, p.specs.map((s) =>
        h('tr', { title: s.source ? 'Kaynak: ' + s.source : '' }, h('td', {}, s.label), h('td', {}, String(s.value ?? '—'), ' ', badge(s.verified)))))));
    }
    if (p.part_numbers?.length) {
      el.append(sec('Parça numaraları', h('ul', { class: 'plain' }, p.part_numbers.map((n) =>
        h('li', { title: n.source ? 'Kaynak: ' + n.source : '' }, h('code', {}, n.number), n.brand ? ` · ${n.brand}` : '', ' ', badge(n.verified))))));
    }
    if (p.symptoms_tr?.length) el.append(sec('Arıza belirtileri', h('ul', {}, p.symptoms_tr.map((s) => h('li', {}, s)))));
    if (p.history_tr?.length) el.append(sec('Bu aracın geçmişi', h('ul', {}, p.history_tr.map((s) => h('li', {}, s)))));
    if (p.related?.length) {
      el.append(sec('İlgili parçalar', h('div', { class: 'chips' }, p.related.map((id) => {
        const r = this.api.partById(id);
        const mesh = r?.mesh || 'part_' + id;
        return h('button', { class: 'chip', onclick: () => this.api.select(mesh) }, r?.name_tr || prettyName(id));
      }))));
    }
    if (p.sources?.length) el.append(sec('Kaynaklar', h('ul', { class: 'sources' }, p.sources.map((s) => h('li', { html: linkify(s) })))));
  }
}

function linkify(s) {
  const e = esc(s);
  return e.replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
}

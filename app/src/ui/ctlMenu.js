// Çok konumlu / yaylı kollar için durum menüsü (sinyal kolu, silecek kolu, cam düğmeleri).
// Kilitli konumlar tıkla seçilir; yaylı (momentary) konumlar basılı tutulduğu sürece etkindir.
import { h } from './dom.js';
import { bus } from '../core/events.js';

let open = null;

export function closeCtlMenu() {
  if (!open) return;
  open.el.remove();
  open.off();
  open = null;
}

export function showCtlMenu(controls, item, pointer) {
  closeCtlMenu();
  const r = item.rec;
  const btns = r.states.map((s, i) => {
    const mom = !!s.momentary;
    const b = h('button', {
      class: 'chip' + (i === item.idx ? ' on' : '') + (mom ? ' mom' : ''),
      title: mom ? 'Yaylı konum: basılı tuttukça etkin' : '',
      onpointerdown: mom ? (e) => { e.preventDefault(); b.setPointerCapture?.(e.pointerId); controls.hold(item.id, i); } : null,
      onpointerup: mom ? () => controls.unhold(item.id) : null,
      onpointercancel: mom ? () => controls.unhold(item.id) : null,
      onclick: mom ? null : () => controls.set(item.id, i),
    }, s.label_tr || s.id, mom ? h('small', {}, ' (tut)') : null);
    return b;
  });
  const el = h('div', { class: 'ctl-menu', role: 'menu' },
    h('div', { class: 'ctl-menu-head' }, h('strong', {}, r.name_tr || r.id), h('button', { class: 'icon', title: 'Kapat', onclick: closeCtlMenu }, '×')),
    h('div', { class: 'chips' }, btns));
  document.body.append(el);
  const W = innerWidth, H = innerHeight, bw = el.offsetWidth, bh = el.offsetHeight;
  const x = pointer?.x ?? W / 2, y = pointer?.y ?? H / 2;
  el.style.left = Math.max(8, Math.min(W - bw - 8, x + 12)) + 'px';
  el.style.top = Math.max(8, Math.min(H - bh - 8, y + 12)) + 'px';
  const sync = ({ id }) => { if (id === item.id) btns.forEach((b, i) => b.classList.toggle('on', i === item.idx)); };
  const outside = (e) => { if (!el.contains(e.target)) closeCtlMenu(); };
  const key = (e) => { if (e.key === 'Escape') closeCtlMenu(); };
  bus.on('control:changed', sync);
  setTimeout(() => addEventListener('pointerdown', outside, true), 0);
  addEventListener('keydown', key);
  open = { el, off: () => { bus.off?.('control:changed', sync); removeEventListener('pointerdown', outside, true); removeEventListener('keydown', key); } };
  return el;
}

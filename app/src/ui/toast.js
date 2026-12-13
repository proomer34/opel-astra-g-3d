// Kısa bildirimler
import { h } from './dom.js';

let host = null;
export function toast(text, { action, onAction, ms = 3800, kind = '' } = {}) {
  host ||= document.getElementById('toasts');
  if (!host) return;
  const el = h('div', { class: 'toast ' + kind }, h('span', {}, text));
  if (action) el.append(h('button', { onclick: () => { onAction?.(); el.remove(); } }, action));
  host.append(el);
  while (host.children.length > 4) host.firstChild.remove();
  if (ms) setTimeout(() => el.remove(), ms);
  return el;
}

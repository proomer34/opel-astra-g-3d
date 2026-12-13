// Küçük DOM yardımcıları
export const $ = (sel, root = document) => root.querySelector(sel);
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const trLower = (s) => String(s ?? '').toLocaleLowerCase('tr');

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'html') el.innerHTML = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of children.flat()) if (c != null && c !== false) el.append(c.nodeType ? c : document.createTextNode(String(c)));
  return el;
}

export const SYSTEM_TR = {
  electrical: 'Elektrik', ignition: 'Ateşleme', fuel: 'Yakıt', intake: 'Emme', exhaust: 'Egzoz', cooling: 'Soğutma',
  lubrication: 'Yağlama', engine_mech: 'Motor mekaniği', transmission: 'Şanzıman', brakes: 'Frenler', steering: 'Direksiyon',
  suspension: 'Süspansiyon', body: 'Gövde', lighting: 'Aydınlatma', interior: 'İç mekan', hvac: 'Isıtma / klima',
  instruments: 'Göstergeler', other: 'Diğer',
};

/** part_battery_tray -> "battery tray" (veri yoksa okunur ad) */
export const prettyName = (mesh) => String(mesh).replace(/^(part|ctl|lamp)_/, '').replace(/_/g, ' ');

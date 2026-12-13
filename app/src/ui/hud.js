// Simülasyon HUD'u: kontak, vites, devir, motor durumu, sıcaklık, aktif akışlar, ağır çekim.
import { h } from './dom.js';
import { bus } from '../core/events.js';
import { sim, IGN_LABELS, IGN_TEXT, ENGINE_TEXT, CONDITION_TEXT } from '../sim/state.js';
import { STROKE_TR } from '../sim/engineAnim.js';

const SPEEDS = [[1, 'Gerçek hız'], [0.25, '1/4'], [0.1, '1/10'], [0.04, '1/25'], [0.02, '1/50 ağır çekim'], [0.01, '1/100']];
const GEARS = ['P', 'R', 'N', 'D', '3', '2', '1'];

export class Hud {
  constructor(el, { ignition, engineAnim, circuits, fluids }) {
    this.el = el;
    this.ign = ignition;
    this.anim = engineAnim;
    this.circuits = circuits;
    this.fluids = fluids;
    el.innerHTML = '';
    this.keyBtns = IGN_LABELS.map((l, i) => h('button', {
      class: 'key-btn', title: IGN_TEXT[i], onclick: () => ignition.setKey(i),
    }, l));
    this.gearBtns = GEARS.map((g) => h('button', { class: 'gear-btn', onclick: () => ignition.setGear(g) }, g));
    this.rpmEl = h('span', { class: 'big' }, '0');
    this.rpmBar = h('div', { class: 'bar-fill' });
    this.engEl = h('span', {}, '');
    this.ignEl = h('span', {}, '');
    this.tempEl = h('span', {}, '');
    this.flowsEl = h('div', { class: 'conds' });
    this.msgEl = h('div', { class: 'msg' }, 'Kontağı açmak için anahtara tıklayın ya da aşağıdaki 0 / I / II / III düğmelerini kullanın.');
    this.cyls = [1, 2, 3, 4].map((n) => h('div', { class: 'cyl' }, h('b', {}, n), h('span', {}, '—')));
    const speedSel = h('select', { 'aria-label': 'Mekanik animasyon hızı', onchange: (e) => { sim.timeScale = +e.target.value; } },
      SPEEDS.map(([v, l]) => h('option', { value: v }, l)));

    el.append(
      h('div', { class: 'hud-head' },
        h('strong', {}, 'Simülasyon'),
        h('label', { class: 'speed', title: 'Krank, kasnak ve buji çakmaları yavaşlar; devir göstergesi gerçek değeri gösterir.' }, 'Mekanik hız ', speedSel),
        h('button', { class: 'icon', title: 'Küçült / büyüt', onclick: () => el.classList.toggle('mini') }, '▾')),
      h('div', { class: 'hud-grid' },
        h('div', { class: 'cell' }, h('label', {}, 'Kontak'), h('div', { class: 'btns' }, this.keyBtns), this.ignEl),
        h('div', { class: 'cell' }, h('label', {}, 'Vites (AF13)'), h('div', { class: 'btns' }, this.gearBtns)),
        h('div', { class: 'cell rpm' }, h('label', {}, 'Devir'), h('div', {}, this.rpmEl, h('small', {}, ' dev/dk')), h('div', { class: 'rbar' }, this.rpmBar)),
        h('div', { class: 'cell' }, h('label', {}, 'Motor'), this.engEl, h('div', { class: 'muted small' }, 'Soğutma: ', this.tempEl)),
        h('div', { class: 'cell wide' }, h('label', {}, 'Silindirler (ateşleme sırası ' + (engineAnim.cfg.firing_order || [1, 3, 4, 2]).join('-') + ')'), h('div', { class: 'cyls' }, this.cyls)),
        h('div', { class: 'cell wide' }, h('label', {}, 'Aktif durumlar ve akışlar'), this.flowsEl)),
      this.msgEl);

    bus.on('sim:message', (t) => { this.msgEl.textContent = t; this.msgEl.classList.remove('flash'); void this.msgEl.offsetWidth; this.msgEl.classList.add('flash'); });
    this._acc = 0;
  }

  update(dt) {
    this._acc += dt;
    if (this._acc < 0.1) return;
    this._acc = 0;
    this.keyBtns.forEach((b, i) => b.classList.toggle('on', sim.ignition === i));
    this.gearBtns.forEach((b) => b.classList.toggle('on', b.textContent === sim.gear));
    this.rpmEl.textContent = Math.round(sim.rpm);
    this.rpmBar.style.width = Math.min(100, (sim.rpm / 7000) * 100) + '%';
    this.engEl.textContent = sim.engine === 'running' && sim.rpm > (sim.idleTarget || 828) + 250 ? 'Çalışıyor (yükte)' : ENGINE_TEXT[sim.engine] || sim.engine;
    this.ignEl.textContent = IGN_TEXT[sim.ignition];
    const fan = sim.conditions.fan_on ? ' · fan' : '';
    this.tempEl.textContent = `${Math.round(sim.coolantC)} °C${sim.conditions.thermostat_open ? ' · termostat açık' : ''}${fan}`;
    const running = sim.conditions.engine_running || sim.conditions.cranking;
    this.cyls.forEach((c, i) => {
      const s = running || sim.rpm > 0 ? this.anim.stroke(i + 1) : -1;
      c.lastChild.textContent = s >= 0 ? STROKE_TR[s] : '—';
      c.classList.toggle('fire', running && this.anim.plugs[i].t > 0.3);
      c.dataset.stroke = s;
    });
    // Yalnız bilinen ana koşullar (türetilmiş kumanda koşulları gösterilmez)
    const conds = Object.entries(sim.conditions).filter(([k, v]) => v && CONDITION_TEXT[k] && k !== 'accessory').map(([k]) => CONDITION_TEXT[k]);
    const short = (s) => String(s).replace(/\s*\(.*?\)\s*/g, ' ').trim();
    const flows = this.fluids.activeList().map((f) => short(f.def.name_tr || f.id));
    const circ = this.circuits.activeList().map((c) => short(c.def.name_tr || c.id));
    const sig = conds.join() + '|' + flows.join() + '|' + circ.join();
    if (sig !== this._sig) {
      this._sig = sig;
      this.flowsEl.innerHTML = '';
      if (!conds.length && !flows.length && !circ.length) this.flowsEl.append(h('span', { class: 'muted' }, 'Hiçbiri'));
      for (const c of conds) this.flowsEl.append(h('span', { class: 'pill' }, c));
      if (flows.length) this.flowsEl.append(h('span', { class: 'pill flow', title: flows.join('\n') }, `≈ ${flows.length} akış: ${flows.slice(0, 3).join(', ')}${flows.length > 3 ? '…' : ''}`));
      if (circ.length) this.flowsEl.append(h('span', { class: 'pill elec', title: circ.join('\n') }, `⚡ ${circ.length} devre: ${circ.slice(0, 3).join(', ')}${circ.length > 3 ? '…' : ''}`));
    }
  }
}

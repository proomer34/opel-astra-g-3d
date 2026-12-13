// Görüntü modları (docs/05 §6): Normal, Röntgen, Elektrik, Akışkanlar, Aktarma (docs/09 §3).
import { classify, MaterialOverrides } from './materials.js';
import { bus } from '../core/events.js';

export const MODES = {
  normal: { label: 'Normal', hint: 'Gerçekçi görünüm' },
  xray: { label: 'Röntgen', hint: 'Gövde yarı saydam; mekanik ve aktif akışlar görünür' },
  electrical: { label: 'Elektrik', hint: 'Kablolar ve devreler; bir kumandayı çalıştırınca akım akar' },
  fluids: { label: 'Akışkanlar', hint: 'Yakıt, soğutma, yağ, hava ve egzoz yolları' },
  drivetrain: { label: 'Aktarma', hint: 'Motor → konvertör → AF13 → diferansiyel → aks milleri → tekerler; direksiyon zinciri. Tork akışı iletilen torkla parlar.' },
};

export class ModeManager {
  constructor({ root, partsData, circuits, fluids, engineAnim }) {
    this.classes = classify(root, partsData);
    this.ovr = new MaterialOverrides();
    this.circuits = circuits;
    this.fluids = fluids;
    this.engineAnim = engineAnim;
    this.mode = 'normal';
  }

  set(mode) {
    if (!MODES[mode]) return;
    this.mode = mode;
    for (const c of this.classes) this.ovr.apply(c, this._kind(c, mode));
    this.circuits?.setVisible(mode === 'electrical');
    if (mode === 'electrical') this.fluids?.setVisible(false);
    else this.fluids?.setVisible(mode === 'xray' || mode === 'fluids', mode === 'fluids');
    this.engineAnim?.setLabels(mode !== 'normal');
    document.body.dataset.mode = mode;
    bus.emit('mode:changed', mode);
  }

  _kind(c, mode) {
    if (c.lamp) return 'orig';
    switch (mode) {
      case 'xray': return c.shell ? (c.glass ? 0.05 : 0.14) : 'orig';
      case 'electrical': return c.elec ? 'orig' : c.shell ? 'ghost' : 0.1;
      case 'fluids': return c.fluid ? 'orig' : c.shell ? 'ghost' : 0.12;
      case 'drivetrain': return c.steer ? 'hl:steer' : c.drive ? 'hl:drive' : c.shell ? 'ghost' : c.src === 'engine' ? 0.22 : 0.07;
      default: return 'orig';
    }
  }

  dispose() { this.ovr.dispose(); }
}

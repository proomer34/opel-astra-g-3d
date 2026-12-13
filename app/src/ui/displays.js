// Kanvas ekranlar: display_tid (Triple-Info-Display: saat, dış sıcaklık, radyo) ve display_odometer (km / günlük km).
// Fotoğraf 4598: TID kapalıyken gri, pozitif LCD (koyu rakamlar açık zemin). Arka aydınlatma rengi doğrulanmadı.
import * as THREE from 'three';

export class CanvasDisplay {
  constructor(obj, { w = 384, h = 128, name = '' } = {}) {
    this.obj = obj;
    this.name = name;
    this.canvas = document.createElement('canvas');
    this.canvas.width = w; this.canvas.height = h;
    this.g = this.canvas.getContext('2d');
    this.tex = new THREE.CanvasTexture(this.canvas);
    this.tex.colorSpace = THREE.SRGBColorSpace;
    this.tex.flipY = false;   // glTF UV düzeni
    this.tex.anisotropy = 4;
    this.mats = [];
    this.text = '';
    this.lit = -1;
    obj?.traverse((m) => {
      if (!m.isMesh) return;
      const arr = Array.isArray(m.material) ? m.material : [m.material];
      const cl = arr.map((mat) => {
        const c = mat.clone();
        c.map = this.tex;
        if ('emissive' in c) { c.emissiveMap = this.tex; c.emissive = new THREE.Color(1, 1, 1); c.emissiveIntensity = 0; }
        c.color = new THREE.Color(1, 1, 1);
        this.mats.push(c);
        return c;
      });
      m.material = Array.isArray(m.material) ? cl : cl[0];
    });
  }

  /** lines: [{t, x, y, size, align, bold, blink}] ; backlight: 0..1 */
  draw(key, lines, backlight = 0, { on = true } = {}) {
    if (key === this.text && backlight === this.lit) return;
    this.text = key;
    this.lit = backlight;
    const { g, canvas: c } = this;
    const W = c.width, H = c.height;
    // LCD zemini: kapalıyken gri, arka aydınlatma ile hafif kehribar (doğrulanmadı)
    g.fillStyle = on ? (backlight > 0 ? '#b9b48f' : '#9aa092') : '#5d625c';
    g.fillRect(0, 0, W, H);
    if (on) {
      g.fillStyle = '#16180f';
      g.textBaseline = 'middle';
      for (const L of lines) {
        g.font = `${L.bold ? '700 ' : ''}${Math.round((L.size || 0.5) * H)}px "DejaVu Sans Mono", Menlo, monospace`;
        g.textAlign = L.align || 'left';
        g.fillText(L.t, (L.x ?? 0.05) * W, (L.y ?? 0.5) * H);
      }
    }
    this.tex.needsUpdate = true;
    for (const m of this.mats) if ('emissiveIntensity' in m) m.emissiveIntensity = on ? 0.25 + 0.75 * backlight : 0;
  }
}

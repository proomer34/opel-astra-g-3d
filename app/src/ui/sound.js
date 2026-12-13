// Küçük WebAudio sesleri: flaşör tık-tak, korna (çift ton), çakmak "pıt". Tarayıcı ilk kullanıcı
// etkileşiminde sesi açar; o zamana kadar çağrılar sessizce yok sayılır. Ses kapatma: sound.muted = true.
let ctx = null;
const unlock = () => {
  try {
    ctx ||= new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === 'suspended') ctx.resume();
  } catch { ctx = null; }
};
addEventListener('pointerdown', unlock, { capture: true });
addEventListener('keydown', unlock, { capture: true });

const ready = () => ctx && ctx.state === 'running' && !sound.muted;

function blip(freq, dur, gain = 0.08, type = 'square') {
  if (!ready()) return;
  const t = ctx.currentTime;
  const o = ctx.createOscillator(), g = ctx.createGain();
  o.type = type; o.frequency.value = freq;
  g.gain.setValueAtTime(gain, t);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  o.connect(g).connect(ctx.destination);
  o.start(t); o.stop(t + dur + 0.01);
}

let horn = null;

export const sound = {
  muted: false,
  /** Flaşör rölesi: açılışta "tık", kapanışta daha kısık "tak" */
  tick(on) { blip(on ? 1900 : 1500, 0.018, on ? 0.06 : 0.04); },
  click() { blip(2400, 0.012, 0.04); },
  /** Korna: iki disk korna (alçak + yüksek ton). Frekanslar tipik değer, doğrulanmadı. */
  horn(on) {
    if (!on) { if (horn) { const t = ctx.currentTime; horn.g.gain.setTargetAtTime(0, t, 0.02); const h = horn; setTimeout(() => h.o.forEach((o) => o.stop()), 120); horn = null; } return; }
    if (!ready() || horn) return;
    const g = ctx.createGain();
    g.gain.value = 0.0001;
    g.gain.setTargetAtTime(0.06, ctx.currentTime, 0.01);
    const o = [410, 510].map((f) => { const x = ctx.createOscillator(); x.type = 'sawtooth'; x.frequency.value = f; x.connect(g); x.start(); return x; });
    g.connect(ctx.destination);
    horn = { g, o };
  },
};

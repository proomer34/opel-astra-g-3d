// Basit zamanlı geçişler (tween). update(dt) her karede viewer tarafından çağrılır.
export const easeInOut = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);
export const easeOut = (t) => 1 - Math.pow(1 - t, 3);

const active = new Map();   // key -> tween
let seq = 0;

/** key aynı olan önceki geçişi iptal eder. step(k) 0..1 arası eased değer alır. */
export function tween({ key = 'tw' + seq++, dur = 0.6, ease = easeInOut, step, done }) {
  const prev = active.get(key);
  if (prev) prev.cancelled = true;
  const tw = { t: 0, dur: Math.max(1e-4, dur), ease, step, done, cancelled: false };
  active.set(key, tw);
  if (dur <= 0) { step(1); active.delete(key); done?.(); }
  return tw;
}

export function updateTweens(dt) {
  for (const [key, tw] of active) {
    if (tw.cancelled) { active.delete(key); continue; }
    tw.t = Math.min(1, tw.t + dt / tw.dur);
    tw.step(tw.ease(tw.t));
    if (tw.t >= 1) {
      active.delete(key);
      tw.done?.();
    }
  }
}

export const lerp = (a, b, k) => a + (b - a) * k;
/** Zaman bağımsız yumuşatma katsayısı */
export const damp = (lambda, dt) => 1 - Math.exp(-lambda * dt);

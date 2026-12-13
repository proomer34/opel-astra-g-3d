// Akış çizgileri: bir yol boyunca parlayan tüp + akan parçacıklar.
// Hem elektrik devreleri hem akışkanlar (yakıt, soğutma, yağ, hava, egzoz) bunu kullanır.
import * as THREE from 'three';

let _glow = null;
/** Paylaşılan yumuşak parlama dokusu */
export function glowTexture() {
  if (_glow) return _glow;
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grd.addColorStop(0, 'rgba(255,255,255,1)');
  grd.addColorStop(0.25, 'rgba(255,255,255,0.85)');
  grd.addColorStop(0.6, 'rgba(255,255,255,0.18)');
  grd.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 64, 64);
  _glow = new THREE.CanvasTexture(c);
  _glow.colorSpace = THREE.SRGBColorSpace;
  return _glow;
}

const tubeVert = /* glsl */`
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;
const tubeFrag = /* glsl */`
  uniform vec3 uColor;
  uniform float uTime, uSpacing, uLen, uActive, uOpacity, uPreview;
  varying vec2 vUv;
  void main() {
    float s = vUv.x * uLen;
    float ph = fract((s - uTime) / uSpacing);
    float pulse = smoothstep(0.0, 0.12, ph) * (1.0 - smoothstep(0.12, 0.55, ph));
    float a = uActive;
    float glow = mix(0.32, 0.30 + 1.5 * pulse, a);
    vec3 col = uColor * glow + vec3(1.0) * pulse * a * 0.25;
    float alpha = uOpacity * mix(0.35 + 0.25 * uPreview, 0.45 + 0.55 * pulse, a);
    gl_FragColor = vec4(col, alpha);
  }
`;

/** Noktalardan yumuşak eğri; çakışan noktaları ayıkla */
export function makeCurve(points) {
  const pts = [];
  for (const p of points) if (!pts.length || pts[pts.length - 1].distanceToSquared(p) > 1e-6) pts.push(p.clone());
  if (pts.length < 2) return null;
  if (pts.length === 2) return new THREE.LineCurve3(pts[0], pts[1]);
  return new THREE.CatmullRomCurve3(pts, false, 'centripetal', 0.5);
}

export class FlowLine {
  /**
   * points: Vector3[] (dünya)
   * opts: {color, radius, speed (m/s), spacing (m), particleSize, name}
   */
  constructor(points, opts = {}) {
    this.curve = makeCurve(points);
    this.ok = !!this.curve;
    this.group = new THREE.Group();
    this.group.name = '__flow_' + (opts.name || '');
    this.speed = opts.speed ?? 0.5;
    this.baseSpeed = this.speed;
    this.active = false;
    this.preview = false;
    if (!this.ok) return;
    const len = (this.len = Math.max(this.curve.getLength(), 0.01));
    const color = new THREE.Color(opts.color ?? 0xffcc33);
    const radius = opts.radius ?? 0.006;
    const segs = Math.min(600, Math.max(12, Math.round(len * 70)));
    const geo = new THREE.TubeGeometry(this.curve, segs, radius, 6, false);
    this.uniforms = {
      uColor: { value: color }, uTime: { value: 0 },
      uSpacing: { value: opts.spacing ?? 0.12 }, uLen: { value: len },
      uActive: { value: 0 }, uOpacity: { value: opts.opacity ?? 0.9 }, uPreview: { value: 0 },
    };
    this.tubeMat = new THREE.ShaderMaterial({
      uniforms: this.uniforms, vertexShader: tubeVert, fragmentShader: tubeFrag,
      transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    });
    this.tube = new THREE.Mesh(geo, this.tubeMat);
    this.tube.renderOrder = 20;
    this.tube.raycast = () => {};
    this.group.add(this.tube);

    // Eşit aralıklı örnek tablosu (hızlı parçacık konumu)
    const N = Math.min(512, Math.max(16, Math.round(len * 80)));
    this.samples = this.curve.getSpacedPoints(N);
    const count = (this.count = Math.min(220, Math.max(3, Math.round(len / (opts.spacing ?? 0.12)))));
    const pos = new Float32Array(count * 3);
    const pgeo = new THREE.BufferGeometry();
    pgeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    this.pointsMat = new THREE.PointsMaterial({
      size: opts.particleSize ?? 0.035, map: glowTexture(), color, transparent: true,
      depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, sizeAttenuation: true,
    });
    this.points = new THREE.Points(pgeo, this.pointsMat);
    this.points.renderOrder = 21;
    this.points.frustumCulled = false;
    this.points.raycast = () => {};
    this.points.visible = false;
    this.group.add(this.points);
    this.phase = 0;
  }

  setColor(c) { if (this.ok) { this.uniforms.uColor.value.set(c); this.pointsMat.color.set(c); } }
  setSpeed(s) { this.speed = s; }

  /** active: akıyor; preview: pasif ama vurgulu gösterim */
  setState(active, preview = false) {
    this.active = active;
    this.preview = preview;
    if (!this.ok) return;
    this.uniforms.uActive.value = active || preview ? 1 : 0;
    this.uniforms.uPreview.value = preview ? 1 : 0;
    this.points.visible = active || preview;
  }

  setOpacity(o) { if (this.ok) this.uniforms.uOpacity.value = o; }

  update(dt, t) {
    if (!this.ok || !this.group.visible) return;
    const sp = this.active ? this.speed : this.preview ? this.baseSpeed * 0.5 : 0;
    this.phase += dt * sp;
    this.uniforms.uTime.value = this.phase;   // kat edilen yol (m)
    if (!this.points.visible) return;
    const arr = this.points.geometry.attributes.position.array;
    const S = this.samples, n = S.length - 1, cnt = this.count;
    const shift = this.phase / this.len;
    for (let i = 0; i < cnt; i++) {
      let u = (i / cnt + shift) % 1;
      if (u < 0) u += 1;
      const f = u * n, j = Math.floor(f), k = f - j;
      const a = S[j], b = S[Math.min(j + 1, n)];
      arr[i * 3] = a.x + (b.x - a.x) * k;
      arr[i * 3 + 1] = a.y + (b.y - a.y) * k;
      arr[i * 3 + 2] = a.z + (b.z - a.z) * k;
    }
    this.points.geometry.attributes.position.needsUpdate = true;
  }

  bounds() {
    return this.ok ? new THREE.Box3().setFromPoints(this.samples) : null;
  }

  dispose() {
    if (!this.ok) return;
    this.tube.geometry.dispose();
    this.tubeMat.dispose();
    this.points.geometry.dispose();
    this.pointsMat.dispose();
    this.group.removeFromParent();
  }
}

/** Yol tanımını (anchor adları / Blender koordinatları) dünya noktalarına çevir. Eksikleri raporla. */
export function resolvePath(registry, path) {
  const pts = [], missing = [];
  for (const p of path || []) {
    if (p === '…' || p === '...') continue;
    const v = registry.resolvePoint(p);
    if (v) pts.push(v);
    else missing.push(typeof p === 'string' ? p : JSON.stringify(p));
  }
  return { pts, missing };
}

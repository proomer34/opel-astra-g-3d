"""Ajan B3 yardımcıları: şasi ve aktarma modeli (chassis.glb) için geometri ve bağlantı çözücü.
common.py dosyasına dokunmaz; paleti yalnızca bellekte genişletir (bay_lib ile aynı yöntem)."""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import common
from common import *  # noqa
from bay_lib import mesh_obj, part_mesh, sweep, bellows, beam, parent, set_origin, anc, empty  # noqa

common.PALETTE.update({
    "chassis_black": ((0.035, 0.035, 0.038), 0.35, 0.55),   # kataforez siyah (kol, kiriş)
    "spring_black":  ((0.03, 0.03, 0.033), 0.25, 0.4),
    "strut_black":   ((0.025, 0.025, 0.028), 0.3, 0.35),
    "gear_steel":    ((0.66, 0.66, 0.64), 0.95, 0.28),       # işlenmiş dişli yüzeyi
    "shaft_steel":   ((0.32, 0.32, 0.33), 0.9, 0.45),
    "tc_steel":      ((0.48, 0.49, 0.50), 0.85, 0.42),
    "turbine_steel": ((0.70, 0.62, 0.42), 0.85, 0.35),        # türbin ayırt edilsin diye sarımsı
    "planet_schem":  ((0.35, 0.42, 0.62), 0.5, 0.5),          # şematik parça: bilerek farklı renk
    "rack_alu":      ((0.55, 0.55, 0.53), 0.75, 0.55),
    "hub_steel":     ((0.40, 0.40, 0.41), 0.9, 0.45),
})
common.TRANSLUCENT.update({"planet_schem": 0.75})


# ------------------------------------------------------------------ çerçeve ve mesh yardımcıları
def frame(axis):
    a = Vector(axis).normalized()
    t = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    u = a.cross(t).normalized(); v = a.cross(u).normalized()
    return a, u, v


def _finish_mesh(o, smooth):
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free(); o.data.update()
    for p in o.data.polygons:
        p.use_smooth = smooth
    return o


def lathe(name, prof, c, axis, mat=None, col=None, segs=32, closed=False, smooth=True, phase=0.0):
    """prof: [(r, t)] eksen boyunca; c merkez, axis dönme ekseni (dünya)."""
    a, u, v = frame(axis); c = Vector(c)
    verts, faces = [], []
    for r, t in prof:
        for k in range(segs):
            ang = phase + 2 * math.pi * k / segs
            verts.append(c + a * t + (u * math.cos(ang) + v * math.sin(ang)) * r)
    n = len(prof)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        j = (i + 1) % n
        for k in range(segs):
            k2 = (k + 1) % segs
            faces.append((i * segs + k, i * segs + k2, j * segs + k2, j * segs + k))
    o = mesh_obj(name, verts, faces, mat, col)
    return _finish_mesh(o, smooth)


def rod(name, p0, p1, r, mat=None, col=None, segs=16):
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    return lathe(name, [(0, 0), (r, 0), (r, L), (0, L)], p0, p1 - p0, mat, col, segs)


def disc(name, c, axis, r_in, r_out, t0, t1, mat=None, col=None, segs=32):
    if r_in <= 0:
        return lathe(name, [(0, t0), (r_out, t0), (r_out, t1), (0, t1)], c, axis, mat, col, segs)
    return lathe(name, [(r_in, t0), (r_out, t0), (r_out, t1), (r_in, t1)], c, axis, mat, col, segs, closed=True)


def gear(name, c, axis, n, r_root, r_tip, t0, t1, mat="gear_steel", col=None, bore=0.0, scale1=1.0, phase=0.0):
    """Basit düz (ya da scale1<1 ile konik) dişli: her dişte 4 noktalı yamuk profil, eksen boyunca ekstrüzyon."""
    a, u, v = frame(axis); c = Vector(c)
    p = 2 * math.pi / n
    prof = []
    for i in range(n):
        b = phase + i * p
        prof += [(b + 0.02 * p, r_root), (b + 0.27 * p, r_tip), (b + 0.50 * p, r_tip), (b + 0.75 * p, r_root)]
    m = len(prof)
    verts = []
    for t, s in ((t0, 1.0), (t1, scale1)):
        for ang, r in prof:
            verts.append(c + a * t + (u * math.cos(ang) + v * math.sin(ang)) * r * s)
    faces = []
    for k in range(m):
        k2 = (k + 1) % m
        faces.append((k, k2, m + k2, m + k))
    if bore > 0:
        base = len(verts)
        for t, s in ((t0, 1.0), (t1, scale1)):
            for ang, r in prof:
                verts.append(c + a * t + (u * math.cos(ang) + v * math.sin(ang)) * bore * s)
        for k in range(m):
            k2 = (k + 1) % m
            faces.append((base + k2, base + k, k, k2))                       # t0 yüzü
            faces.append((m + k, m + k2, base + m + k2, base + m + k))       # t1 yüzü
            faces.append((base + k, base + k2, base + m + k2, base + m + k))  # delik
    else:
        c0 = len(verts); verts.append(c + a * t0)
        c1 = len(verts); verts.append(c + a * t1)
        for k in range(m):
            k2 = (k + 1) % m
            faces.append((c0, k2, k)); faces.append((c1, m + k, m + k2))
    o = mesh_obj(name, verts, faces, mat, col)
    return _finish_mesh(o, False)


def coil(name, c, axis, R, wire, t0, t1, turns, mat="spring_black", col=None, flat_end=0.6, rfun=None):
    """Helezon yay. flat_end: uçlarda kapalı (sık) tur sayısı. rfun(f) -> yarıçap çarpanı (f 0..1)."""
    a, u, v = frame(axis); c = Vector(c)
    N = int(turns * 24)
    pts = []
    for i in range(N + 1):
        f = i / N
        th = 2 * math.pi * turns * f
        # uçlarda sık sarım: hız profili
        g = f
        e = flat_end / turns
        if f < e: g = f * 0.35
        elif f > 1 - e: g = 1 - (1 - f) * 0.35
        else: g = e * 0.35 + (f - e) * (1 - 2 * e * 0.35) / (1 - 2 * e)
        t = t0 + (t1 - t0) * g
        rr = R * (rfun(f) if rfun else 1.0)
        pts.append(c + a * t + (u * math.cos(th) + v * math.sin(th)) * rr)
    return sweep(name, pts, wire, mat, col, segs=8, n=1)


def boxw(name, size, c, axes, mat=None, col=None):
    """Yönlendirilmiş kutu: axes = (ex, ey, ez) dünya birim vektörleri, size boyları."""
    c = Vector(c); ex, ey, ez = [Vector(e).normalized() for e in axes]
    sx, sy, sz = [s / 2 for s in size]
    verts = [c + ex * i * sx + ey * j * sy + ez * k * sz for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh_obj(name, verts, faces, mat, col)
    return _finish_mesh(o, False)


def bar(name, p0, p1, w, h, mat=None, col=None, up=(0, 0, 1)):
    """p0->p1 arası dikdörtgen kesitli çubuk (dünya köşeleriyle)."""
    p0, p1 = Vector(p0), Vector(p1)
    ey = (p1 - p0); L = ey.length; ey.normalize()
    ez = Vector(up); ez = (ez - ey * ez.dot(ey)).normalized(); ex = ey.cross(ez)
    return boxw(name, (w, L, h), (p0 + p1) / 2, (ex, ey, ez), mat, col)


def plate(name, poly, t0, t1, mat=None, col=None):
    """Yatay plaka: poly [(x,y)], z t0..t1."""
    n = len(poly)
    verts = [(x, y, t0) for x, y in poly] + [(x, y, t1) for x, y in poly]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return _finish_mesh(mesh_obj(name, verts, faces, mat, col), False)


def pivot(name, loc, col, extras=None, parent_to=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.04
    e.location = loc
    col.objects.link(e)
    for k, v in (extras or {}).items():
        e[k] = v
    if parent_to is not None:
        parent(e, parent_to)
    return e


def r4(v):
    return [round(float(x), 5) for x in v]


# ------------------------------------------------------------------ direksiyon bağlantı çözücüsü (numpy)
def rotv(v, a, ang):
    a = a / np.linalg.norm(a); c, s = math.cos(ang), math.sin(ang)
    return v * c + np.cross(a, v) * s + a * np.dot(a, v) * (1 - c)


def bisect(f, a, b, tol=1e-10, it=200):
    fa = f(a); fb = f(b)
    if fa * fb > 0:
        raise ValueError("kök aralıkta değil")
    for _ in range(it):
        m = 0.5 * (a + b); fm = f(m)
        if fa * fm <= 0: b, fb = m, fm
        else: a, fa = m, fm
        if b - a < tol: break
    return 0.5 * (a + b)


class Corner:
    """Tek ön köşe: pivot ekseni (rotil -> üst yatak), kol ucu O, rot iç mafsalı I0 (kremayer ortada)."""
    def __init__(self, s, BJ, TOP, zO, Larm, phi, xI, yR, zR):
        self.s = s
        self.BJ = np.array([s * BJ[0], BJ[1], BJ[2]])
        self.TOP = np.array([s * TOP[0], TOP[1], TOP[2]])
        a = self.TOP - self.BJ; self.a = a / np.linalg.norm(a)
        t = (zO - self.BJ[2]) / self.a[2]
        self.A0 = self.BJ + self.a * t                        # kolun pivot eksenindeki kökü
        self.O = self.A0 + Larm * np.array([-s * math.sin(phi), -math.cos(phi), 0.0])
        self.I0 = np.array([s * xI, yR, zR])
        self.L = float(np.linalg.norm(self.O - self.I0))

    def O_at(self, d):
        return self.BJ + rotv(self.O - self.BJ, self.a, d)

    def delta(self, u):
        """Kremayer +X yönünde u metre kaydığında taşıyıcının eksen etrafındaki dönüşü (rad, + = sola)."""
        I = self.I0 + np.array([u, 0, 0])
        f = lambda d: np.linalg.norm(self.O_at(d) - I) - self.L
        ds = np.linspace(-1.2, 1.2, 121); fs = [f(d) for d in ds]
        roots = []
        for i in range(len(ds) - 1):
            if fs[i] * fs[i + 1] <= 0:
                roots.append(bisect(f, ds[i], ds[i + 1]))
        if not roots:
            raise ValueError("rot boyu yetmiyor")
        return min(roots, key=abs)

    def plan(self, d):
        """Eksen etrafında d dönüşte tekerin plan (üstten) açısı, derece, + = sola."""
        f = rotv(np.array([0, 1.0, 0]), self.a, d)
        return math.degrees(math.atan2(-f[0], f[1]))


def steering_setup(P, phi):
    return {s: Corner(s, P["BJ"], P["TOP"], P["ZO"], P["LARM"], phi, P["XI"], P["YR"], P["ZR"]) for s in (-1, 1)}


def calibrate(P):
    """1) Kol iç açısı phi: iç teker 20° iken dış teker 20° - 1°20' (opelbook tekn. veri, 2000+).
    2) Kremayer stroku: dış teker açısı dönüş çapı 10,1 m'yi verecek kadar (ADAC).
    3) Pinyon yarıçapı: merkezde 17:1 direksiyon oranı (opelbook tekn. veri)."""
    target = 1 + 20 / 60

    def toe(phi):
        G = steering_setup(P, phi)
        L = G[-1]
        u20 = bisect(lambda u: L.plan(L.delta(u)) - 20.0, 0.0, 0.065, tol=1e-8)
        R = G[1]
        return 20.0 - R.plan(R.delta(u20))

    phi = bisect(lambda p: toe(p) - target, math.radians(-8), math.radians(12), tol=1e-7)
    G = steering_setup(P, phi)
    WB = P["WB"]
    d_out = math.degrees(math.asin(WB / (P["TURN_D"] / 2)))
    R, L = G[1], G[-1]                          # sola dönüş: sağ teker dış, sol teker iç
    umax = bisect(lambda u: R.plan(R.delta(u)) - d_out, 0.02, 0.08, tol=1e-9)
    di = L.plan(L.delta(umax)); do = R.plan(R.delta(umax))
    du = 1e-4
    g0 = (L.plan(L.delta(du)) + R.plan(R.delta(du))) / 2 / du     # derece / m
    rp = 1.0 / (g0 * P["STEER_RATIO"]) * (180 / math.pi)          # m / rad (simit)
    sw_lock = math.degrees(umax / rp)
    return dict(phi=phi, G=G, umax=umax, d_in=di, d_out=do, rp=rp, sw_lock_deg=sw_lock,
                toe20=toe(phi), deg_per_m=g0)

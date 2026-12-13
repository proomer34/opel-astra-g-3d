"""Ajan A — gövde kabuğu: STL'den temiz, pürüzsüz dış yüzey üretir.

Yöntem:
  1. CC-BY STL (Thingiverse 2807229) içe alınır, gerçek ölçülere ölçeklenir.
  2. Bağlı parçalara ayrılır; en büyük parça = dış kabuk. İç mekân/motor parçaları atılır
     (onlar diğer ajanların işi).
  3. Kabuğun delikleri kapatılır, voksel remesh ile düzgün, kapalı ve tek katlı ağ elde edilir
     (çift kat iç yüzeyler ve kırık üçgenler böylece kaybolur).
  4. Her köşe, STL yüzeyinin "Phong tessellation" ile eğrisel hale getirilmiş haline izdüşürülür:
     düşük poligonlu STL'nin faset kırıkları yumuşar, keskin kenarlar korunur.
"""
import bpy, bmesh, math, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, "AA3_Astra.stl")

# model birimi -> metre (build_car.py v0.1 ile aynı)
S_LEN = 4.288 / 100.0
S_WID = 1.709 / 36.82
Y_MID = 1.0
Z_GROUND = -5.13


def to_m(c):
    return Vector((c.x * S_WID, (c.y - Y_MID) * S_LEN, (c.z - Z_GROUND) * S_LEN))


def load_stl_bmesh():
    bpy.ops.wm.stl_import(filepath=STL)
    ob = bpy.context.selected_objects[0]
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for v in bm.verts:
        v.co = to_m(v.co)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0005)
    bpy.data.objects.remove(ob)
    bm.faces.ensure_lookup_table()
    return bm


def components(bm):
    """Bağlı yüz grupları: [(face_index_list, bmin, bmax)] büyükten küçüğe."""
    comp_of = [-1] * len(bm.faces)
    comps = []
    for f in bm.faces:
        if comp_of[f.index] >= 0:
            continue
        cid = len(comps); stack = [f]; comp_of[f.index] = cid; lst = []
        while stack:
            g = stack.pop(); lst.append(g.index)
            for e in g.edges:
                for h in e.link_faces:
                    if comp_of[h.index] < 0:
                        comp_of[h.index] = cid; stack.append(h)
        comps.append(lst)
    out = []
    for lst in comps:
        vs = {v for i in lst for v in bm.faces[i].verts}
        mn = Vector([min(v.co[k] for v in vs) for k in range(3)])
        mx = Vector([max(v.co[k] for v in vs) for k in range(3)])
        out.append((lst, mn, mx))
    out.sort(key=lambda t: -len(t[0]))
    return out


def sub_bmesh(bm, face_idx):
    new = bmesh.new(); vmap = {}
    for i in face_idx:
        f = bm.faces[i]; vs = []
        for v in f.verts:
            if v not in vmap:
                vmap[v] = new.verts.new(v.co)
            vs.append(vmap[v])
        try:
            new.faces.new(vs)
        except ValueError:
            pass
    return new


class PhongTarget:
    """Düz üçgenli hedef yüzey + köşe normalleri -> eğrisel izdüşüm."""

    def __init__(self, bm, crease_deg=38.0, alpha=0.75):
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
        self.bm = bm
        self.alpha = alpha
        self.tree = BVHTree.FromBMesh(bm)
        cos_t = math.cos(math.radians(crease_deg))
        fn = [f.normal.copy() for f in bm.faces]
        fa = [f.calc_area() for f in bm.faces]
        self.tri = []
        self.cn = []
        for f in bm.faces:
            ps, ns = [], []
            for v in f.verts:
                acc = Vector()
                for g in v.link_faces:
                    if fn[g.index].dot(fn[f.index]) >= cos_t:
                        acc += fn[g.index] * fa[g.index]
                if acc.length < 1e-12:
                    acc = fn[f.index].copy()
                ps.append(v.co.copy()); ns.append(acc.normalized())
            self.tri.append(ps); self.cn.append(ns)

    def project(self, q, max_dist=0.08):
        loc, nrm, fi, d = self.tree.find_nearest(q, max_dist)
        if loc is None:
            return None
        a, b, c = self.tri[fi]
        n0, n1, n2 = self.cn[fi]
        # barisentrik
        v0, v1, v2 = b - a, c - a, loc - a
        d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
        d20, d21 = v2.dot(v0), v2.dot(v1)
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-18:
            return loc
        w1 = (d11 * d20 - d01 * d21) / den
        w2 = (d00 * d21 - d01 * d20) / den
        w0 = 1 - w1 - w2
        w0, w1, w2 = max(w0, 0), max(w1, 0), max(w2, 0)
        s = w0 + w1 + w2
        w0, w1, w2 = w0 / s, w1 / s, w2 / s
        p = loc
        pp = (w0 * (p - (p - a).dot(n0) * n0) + w1 * (p - (p - b).dot(n1) * n1)
              + w2 * (p - (p - c).dot(n2) * n2))
        return p.lerp(pp, self.alpha)


def is_shell(comp):
    lst, mn, mx = comp
    return (mx.y - mn.y) > 4.0 and (mx.x - mn.x) > 1.6 and mx.z > 1.4


def taubin(bm, iters=10, lam=0.5, mu=-0.53, fixed=None):
    """Hacim korumalı (Taubin) yumuşatma: faset dalgalarını giderir, büzülmez."""
    import numpy as np
    bm.verts.index_update()
    n = len(bm.verts)
    co = np.array([v.co[:] for v in bm.verts])
    e = np.array([(ed.verts[0].index, ed.verts[1].index) for ed in bm.edges])
    deg = np.bincount(e.ravel(), minlength=n).astype(float)
    deg[deg == 0] = 1
    mask = np.ones((n, 1))
    if fixed is not None:
        mask[list(fixed)] = 0
    for i in range(iters * 2):
        f = lam if i % 2 == 0 else mu
        acc = np.zeros_like(co)
        np.add.at(acc, e[:, 0], co[e[:, 1]])
        np.add.at(acc, e[:, 1], co[e[:, 0]])
        avg = acc / deg[:, None]
        co = co + f * (avg - co) * mask
    for v, c in zip(bm.verts, co):
        v.co = c


def remesh_project(sbm, voxel, relax_iters=3, name="skin", fill_holes=True, crease_deg=38.0, smooth_iters=0, side_fit=False):
    """sbm (bmesh, tüketilir) -> voksel remesh + Phong izdüşümü uygulanmış nesne."""
    tbm = sbm.copy()
    target = PhongTarget(tbm, crease_deg=crease_deg)
    if fill_holes:
        bnd = [e for e in sbm.edges if len(e.link_faces) == 1]
        bmesh.ops.holes_fill(sbm, edges=bnd, sides=0)
    me = bpy.data.meshes.new(name); sbm.to_mesh(me); sbm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.remesh_voxel_size = voxel
    me.remesh_voxel_adaptivity = 0.0
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.voxel_remesh()
    me = ob.data
    out = bmesh.new(); out.from_mesh(me)
    maxd = max(0.08, voxel * 4)

    def reproject():
        miss = 0
        for v in out.verts:
            p = target.project(v.co, maxd)
            if p is None:
                miss += 1
            else:
                v.co = p
        return miss

    miss = reproject()
    for _ in range(relax_iters):
        bmesh.ops.smooth_vert(out, verts=out.verts[:], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
        miss = reproject()
    if smooth_iters:
        taubin(out, smooth_iters)
    if side_fit:
        smooth_sides(out)
        smooth_panels(out)
    out.normal_update()
    out.to_mesh(me); out.free(); tbm.free()
    print("remesh_project", name, len(me.vertices), "verts, miss", miss)
    return ob


def build_skin(voxel=0.015, relax_iters=3, name="skin", smooth_iters=6, side_fit=True):
    """Pürüzsüz dış kabuk nesnesi + STL bileşenleri (bm, comps) döndürür."""
    bm = load_stl_bmesh()
    comps = components(bm)
    shell = next(c for c in comps if is_shell(c))
    sbm = sub_bmesh(bm, shell[0])
    # kapı kolu girintileri: cep yüzlerini sil, delik düz kapatılsın (remesh cep üretmesin)
    sbm.normal_update()
    pocket = []
    for f in sbm.faces:
        c = f.calc_center_median()
        if abs(c.x) > 0.6 and any(((c.y - hy) / 0.10) ** 2 + ((c.z - hz) / 0.045) ** 2 < 1
                                  for hy, hz in ((-0.054, 0.85), (-0.936, 0.888))):
            if f.normal.x * (1 if c.x > 0 else -1) < 0.85:
                pocket.append(f)
    bmesh.ops.delete(sbm, geom=pocket, context='FACES')
    ob = remesh_project(sbm, voxel, relax_iters, name, smooth_iters=smooth_iters, side_fit=side_fit)
    return ob, bm, comps


def find_comp(comps, center, max_faces=2000, tol=0.08):
    """Merkezi verilen noktaya en yakın küçük STL bileşeni."""
    best, bd = None, 1e9
    for c in comps:
        if len(c[0]) > max_faces:
            continue
        cc = (c[1] + c[2]) / 2
        d = (cc - Vector(center)).length
        if d < bd:
            best, bd = c, d
    return best if bd < tol else None


def stl_parts_bmesh():
    """Diğer betikler için: (bm, comps) — STL'deki ayna, kapı kolu vb. referans konumları."""
    bm = load_stl_bmesh()
    return bm, components(bm)


# ---------------------------------------------------------------- büyük ölçekli düzgünleştirme
def _bspline_basis(t, t0, h, n):
    """Düzgün kübik B-spline tabanı: t (N,), düğüm aralığı h, n taban fonksiyonu -> (N, n)."""
    import numpy as np
    B = np.zeros((len(t), n))
    for i in range(n):
        u = (t - (t0 + (i - 1) * h)) / h      # taban i, [t0+(i-3)h, t0+(i+1)h] destekli; merkez t0+(i-1)h
        a = np.abs(u)
        v = np.where(a < 1, (4 - 6 * a ** 2 + 3 * a ** 3) / 6, np.where(a < 2, (2 - a) ** 3 / 6, 0))
        B[:, i] = v
    return B


def fit_heightfield(bm, ui, vi, hi, pred, weight, hu, hv, reg=1e-4):
    """pred(co, n) seçili köşelerde h = f(u, v) kübik B-spline yüzeyi oturtur, weight(co) ile harmanlar.
    STL'nin büyük faset dalgalanmalarını (kapı, çamurluk yan yüzleri) giderir."""
    import numpy as np
    bm.normal_update()
    sel = [v for v in bm.verts if pred(v.co, v.normal)]
    if len(sel) < 50:
        return 0
    U = np.array([v.co[ui] for v in sel]); V = np.array([v.co[vi] for v in sel]); H = np.array([v.co[hi] for v in sel])
    u0, u1, v0, v1 = U.min(), U.max(), V.min(), V.max()
    nu = int(math.ceil((u1 - u0) / hu)) + 3; nv = int(math.ceil((v1 - v0) / hv)) + 3
    Bu = _bspline_basis(U, u0, hu, nu); Bv = _bspline_basis(V, v0, hv, nv)
    A = (Bu[:, :, None] * Bv[:, None, :]).reshape(len(sel), nu * nv)
    # 2. türev düzgünlük cezası (komşu katsayı farkları)
    rows = []
    for i in range(nu):
        for j in range(nv):
            k = i * nv + j
            if 0 < i < nu - 1:
                r = np.zeros(nu * nv); r[k] = -2; r[k - nv] = 1; r[k + nv] = 1; rows.append(r)
            if 0 < j < nv - 1:
                r = np.zeros(nu * nv); r[k] = -2; r[k - 1] = 1; r[k + 1] = 1; rows.append(r)
    D = np.array(rows) * math.sqrt(reg * len(sel))
    AA = np.vstack([A, D]); bb = np.concatenate([H, np.zeros(len(D))])
    coef, *_ = np.linalg.lstsq(AA, bb, rcond=None)
    fit = A @ coef
    moved = 0
    for v, f in zip(sel, fit):
        w = weight(v.co)
        if w > 0:
            c = v.co.copy(); c[hi] = c[hi] * (1 - w) + f * w; v.co = c; moved += 1
    return moved


def smooth_sides(bm, axle_f=1.3055, axle_r=-1.3055, wheel_z=0.3075):
    """Yan yüzeyleri (kapılar, çamurluk yanları) düzgün bir yüzeye oturt."""
    def ramp(d, w=0.06):
        return max(0.0, min(1.0, d / w))

    for s in (1, -1):
        def arch_d(c):
            return min(math.hypot(c.y - axle_f, c.z - wheel_z), math.hypot(c.y - axle_r, c.z - wheel_z)) - 0.50

        def near_handle(c):
            return any(((c.y - hy) / 0.12) ** 2 + ((c.z - hz) / 0.055) ** 2 < 1 for hy, hz in ((-0.054, 0.85), (-0.936, 0.888)))

        def pred(c, n, s=s):
            return c.x * s > 0.55 and (n.x * s > 0.45 or near_handle(c)) and 0.33 < c.z < 1.0 \
                and -1.95 < c.y < 1.80 and arch_d(c) > -0.02

        def weight(c):
            return min(ramp(c.z - 0.34), ramp(0.985 - c.z, 0.04), ramp(c.y + 1.88, 0.1), ramp(1.72 - c.y, 0.1),
                       ramp(arch_d(c), 0.05))
        n = fit_heightfield(bm, 1, 2, 0, pred, weight, 0.28, 0.11, reg=3e-4)
        print("smooth_sides", s, n)


def smooth_panels(bm):
    """Ön tampon yüzü, kaput üstü, tavan ve bagaj kapağı alt yüzü için büyük ölçekli düzgünleştirme."""
    def ramp(d, w):
        return max(0.0, min(1.0, d / w))
    jobs = [
        # (ad, u, v, h, pred, weight, hu, hv, reg)
        ("bumper_front", 0, 2, 1,
         lambda c, n: abs(c.x) < 0.72 and 0.30 < c.z < 0.64 and c.y > 1.85 and n.y > 0.55,
         lambda c: min(ramp(0.70 - abs(c.x), 0.12), ramp(c.z - 0.31, 0.04), ramp(0.63 - c.z, 0.03)), 0.16, 0.08, 3e-4),
        ("hood", 0, 1, 2,
         lambda c, n: abs(c.x) < 0.66 and 1.15 < c.y < 1.98 and c.z > 0.70 and n.z > 0.6,
         lambda c: min(ramp(0.64 - abs(c.x), 0.05), ramp(c.y - 1.17, 0.05), ramp(1.95 - c.y, 0.08)), 0.14, 0.16, 1e-4),
        ("roof", 0, 1, 2,
         lambda c, n: abs(c.x) < 0.52 and -1.85 < c.y < 0.30 and c.z > 1.30 and n.z > 0.7,
         lambda c: min(ramp(0.50 - abs(c.x), 0.08), ramp(c.y + 1.84, 0.08), ramp(0.28 - c.y, 0.06)), 0.2, 0.3, 3e-4),
        ("tailgate_low", 0, 2, 1,
         lambda c, n: abs(c.x) < 0.62 and 0.68 < c.z < 1.0 and c.y < -1.95 and n.y < -0.6,
         lambda c: min(ramp(0.60 - abs(c.x), 0.06), ramp(c.z - 0.67, 0.03), ramp(0.99 - c.z, 0.03)), 0.15, 0.1, 3e-4),
    ]
    for name, u, v, h, pred, w, hu, hv, reg in jobs:
        n = fit_heightfield(bm, u, v, h, pred, w, hu, hv, reg)
        print("smooth_panel", name, n)

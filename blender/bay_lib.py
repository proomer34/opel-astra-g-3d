"""Ajan B2 yardımcıları (common.py'yi değiştirmeden genişletir)."""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy, bmesh
from mathutils import Vector, Matrix
import common
from common import *  # noqa

# --- ek malzemeler (yalnızca bellekte; common.py dosyası değişmez) ---
common.PALETTE.update({
    "brake_tank":     ((0.92, 0.90, 0.80), 0.0, 0.3),
    "washer_tank":    ((0.85, 0.87, 0.90), 0.0, 0.4),
    "fuse_yellow":    ((0.95, 0.80, 0.05), 0.0, 0.4),
    "fuse_green":     ((0.10, 0.55, 0.15), 0.0, 0.4),
    "fuse_orange":    ((0.95, 0.45, 0.05), 0.0, 0.4),
    "fuse_blue":      ((0.08, 0.25, 0.80), 0.0, 0.4),
    "fuse_red":       ((0.80, 0.06, 0.05), 0.0, 0.4),
    "fuse_clear":     ((0.85, 0.85, 0.80), 0.0, 0.2),
    "filter_paper":   ((0.85, 0.72, 0.45), 0.0, 0.9),
    "label_white":    ((0.88, 0.88, 0.86), 0.0, 0.5),
    "label_blue":     ((0.12, 0.30, 0.70), 0.0, 0.5),
    "label_yellow":   ((0.95, 0.85, 0.15), 0.0, 0.5),
    "bulb_glass":     ((0.95, 0.95, 0.98), 0.0, 0.05),
    "bulb_blue":      ((0.55, 0.70, 0.95), 0.2, 0.05),
    "lead":           ((0.45, 0.46, 0.48), 0.6, 0.5),
    "zinc":           ((0.70, 0.71, 0.66), 0.8, 0.4),
    "cable_red_cap":  ((0.75, 0.05, 0.04), 0.0, 0.5),
    "emissive_white": ((1.0, 0.97, 0.90), 0.0, 0.3),
    "atf_red":        ((0.80, 0.10, 0.05), 0.0, 0.5),
    # denetim 08: AF13 dökümü kirli ve koyu (foto 4602'de akü ile motor arası koyu), klima kondenseri
    # ve radyatör peteği koyu (4604'te traversin önü koyu görünüyor)
    "af13_cast":      ((0.10, 0.098, 0.092), 0.35, 0.8),
    "cond_black":     ((0.03, 0.03, 0.032), 0.35, 0.6),
    "rad_core":       ((0.14, 0.14, 0.135), 0.55, 0.65),
})
# denetim 08 B11: genleşme kabı fotoğrafta sarımsı krem (eskimiş plastik), modeldeki gibi beyaz değil
common.PALETTE["coolant_tank"] = ((0.80, 0.70, 0.46), 0.0, 0.35)
common.TRANSLUCENT.update({"coolant_tank": 0.7, "brake_tank": 0.7, "washer_tank": 0.75,
                           "bulb_glass": 0.4, "bulb_blue": 0.45, "fuse_clear": 0.6})


def parent(child, par):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = par
    child.matrix_world = mw
    return child


def mesh_obj(name, verts, faces, mat=None, col=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate(); me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        o.data.materials.append(M(mat))
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if col: link(o, col)
    return o


def part_mesh(name, objs, col):
    """Birden çok mesh'i tek tıklanabilir parça yap."""
    objs = [o for o in objs if o is not None]
    if len(objs) == 1:
        o = objs[0]; o.name = name; o.data.name = name
        link(o, col); return o
    return join(name, objs, col)


def _catmull(pts, n):
    P = [Vector(p) for p in pts]
    if len(P) == 2:
        return [P[0].lerp(P[1], i / (n * 2)) for i in range(n * 2 + 1)]
    out = []
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return out


def sweep(name, pts, r, mat="hose_black", col=None, segs=12, n=8, rfun=None, smooth=True, caps=True):
    """Noktalardan geçen yumuşak boru. rfun(s) -> yarıçap (s = yay uzunluğu, metre)."""
    path = _catmull(pts, n)
    # yay uzunluğu
    S = [0.0]
    for i in range(1, len(path)):
        S.append(S[-1] + (path[i] - path[i - 1]).length)
    T = []
    for i in range(len(path)):
        a = path[max(i - 1, 0)]; b = path[min(i + 1, len(path) - 1)]
        t = (b - a)
        T.append(t.normalized() if t.length > 1e-9 else Vector((0, 0, 1)))
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    N = T[0].cross(up).normalized()
    verts, faces = [], []
    for i, p in enumerate(path):
        if i > 0:
            N = (N - T[i] * N.dot(T[i]))
            if N.length < 1e-9: N = T[i].orthogonal()
            N.normalize()
        B = T[i].cross(N)
        rr = rfun(S[i]) if rfun else r
        for k in range(segs):
            a = 2 * math.pi * k / segs
            verts.append(p + (N * math.cos(a) + B * math.sin(a)) * rr)
    L = len(path)
    for i in range(L - 1):
        for k in range(segs):
            a = i * segs + k; b = i * segs + (k + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    if caps:
        c0 = len(verts); verts.append(path[0]); c1 = len(verts); verts.append(path[-1])
        for k in range(segs):
            faces.append((c0, (k + 1) % segs, k))
            faces.append((c1, (L - 1) * segs + k, (L - 1) * segs + (k + 1) % segs))
    return mesh_obj(name, verts, faces, mat, col, smooth)


def bellows(name, pts, r, mat="hose_black", col=None, pitch=0.014, depth=0.12, plain_ends=0.03):
    def rf(s):
        return r * (1 - depth * 0.5 * (1 + math.cos(2 * math.pi * s / pitch)))
    path_len = sum((Vector(pts[i + 1]) - Vector(pts[i])).length for i in range(len(pts) - 1))
    def rfe(s):
        return r if (s < plain_ends or s > path_len - plain_ends) else rf(s)
    return sweep(name, pts, r, mat, col, segs=14, n=max(8, int(path_len / pitch * 2 / max(1, len(pts) - 1))), rfun=rfe)


def prism(name, poly, axis, a0, a1, mat=None, col=None):
    """poly: 2B noktalar. axis='x' -> poly (y,z), x a0..a1; 'y' -> (x,z); 'z' -> (x,y)."""
    def P(u, v, w):
        if axis == 'x': return (w, u, v)
        if axis == 'y': return (u, w, v)
        return (u, v, w)
    n = len(poly)
    verts = [P(u, v, a0) for u, v in poly] + [P(u, v, a1) for u, v in poly]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    o = mesh_obj(name, verts, faces, mat, col)
    # normaller tutarlı olsun
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free()
    return o


def beam(name, p0, p1, w, h, mat="paint_4AU", col=None, up=(0, 0, 1)):
    """p0->p1 arasında dikdörtgen kesitli kiriş (w yatay, h dikey)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    o = box(name, (w, d.length, h), (0, 0, 0), mat, col)   # common.box konumu mesh'e uygular
    o.location = (p0 + p1) / 2
    q = d.to_track_quat('Y', 'Z')
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = q
    return o


def rbox(name, size, loc, mat=None, col=None, bev=0.006, rot=(0, 0, 0)):
    return box(name, size, loc, mat, col, rot=rot, bevel=bev)


def text_mesh(name, txt, loc, size, mat="label_white", col=None, rot=(0, 0, 0), depth=0.0006, align='CENTER'):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = txt; cu.size = size
    cu.extrude = depth; cu.align_x = align; cu.align_y = 'CENTER'
    o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    for ob in bpy.context.selected_objects: ob.select_set(False)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.active_object; o.name = name; o.data.name = name
    o.data.materials.clear(); o.data.materials.append(M(mat))
    if col: link(o, col)
    return o


def fastener(name, par, loc, axis=(0, 0, 1), d=0.008, head=0.012, col=None):
    o = bolt(name, loc, axis, d, head, col=col)
    if col: link(o, col)
    parent(o, par)
    return o


def clip(name, par, loc, size=(0.012, 0.006, 0.02), mat="steel", col=None, rot=(0, 0, 0)):
    o = box(name, size, loc, mat, col, rot=rot)
    parent(o, par)
    return o


def anc(part_id, port, loc, col, par=None):
    e = anchor(part_id, port, loc, col)
    if par is not None:
        bpy.context.view_layer.update()
        parent(e, par)
    return e


def empty(name, loc, col):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.03; e.location = loc
    col.objects.link(e)
    return e


def rot_to(o, axis):
    """Z eksenli nesneyi 'axis' yönüne çevir."""
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Vector(axis).normalized().to_track_quat('Z', 'Y')
    return o


def cyl_ax(name, r, depth, center, axis, mat=None, col=None, verts=24):
    o = cyl(name, r, depth, center, mat, col, verts=verts)
    return rot_to(o, axis)


def set_origin(o, p):
    """Nesnenin dönüşümünü mesh'e uygula ve orijini p noktasına taşı (pivot)."""
    p = Vector(p)
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
    o.data.transform(Matrix.Translation(-p))
    o.location = p
    bpy.context.view_layer.update()
    return o


# --- gövde v2 (body_shape.F) ile çakışma önleme -------------------------------------------
# F(x,y,z) > 0 gövde dış kabuğunun içi. conform(): kabuğun dışına taşan köşeleri F=m yüzeyine
# (gradyan yönünde) çeker; parça şekli kabuğa uyar, adı/ebeveyni değişmez.
import numpy as _np
import body_shape as _BS


def skin_F(P):
    P = _np.asarray(P, float)
    sh = P.shape[:-1]; Q = P.reshape(-1, 3)
    return _BS.F(Q[:, 0], Q[:, 1], Q[:, 2]).reshape(sh)


def skin_grad(P, e=1e-3):
    P = _np.asarray(P, float)
    g = _np.zeros_like(P)
    for k in range(3):
        d = _np.zeros(3); d[k] = e
        g[..., k] = (skin_F(P + d) - skin_F(P - d)) / (2 * e)
    return g


def push_in(P, m=0.006, zmin=0.26, iters=30):
    """F(P) >= m olacak şekilde noktaları kabuğun içine it (Newton, gradyan yönünde)."""
    P = _np.array(P, float).reshape(-1, 3)
    act = P[:, 2] > zmin
    for _ in range(iters):
        f = skin_F(P)
        bad = act & (f < m)
        if not bad.any():
            break
        g = skin_grad(P[bad]); gn = (g * g).sum(1, keepdims=True) + 1e-12
        step = g * ((m - f[bad])[:, None] + 1e-4) / gn
        L = _np.linalg.norm(step, axis=1, keepdims=True)
        P[bad] += step * _np.minimum(1.0, 0.02 / _np.maximum(L, 1e-12))
    return P


def skin_y_front(x, z, y0=1.2, y1=2.4):
    """Ön kabuk yüzeyinin y'si (x, z'de, ön taraf)."""
    lo, hi = y0, y1
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if skin_F((x, mid, z)) > 0: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)


def skin_normal(p):
    """Dışa bakan birim normal."""
    g = -skin_grad(_np.asarray(p, float))
    return Vector(tuple(g / (_np.linalg.norm(g) + 1e-12)))


def conform(o, m=0.006, max_edge=0.02, zmin=0.26):
    """Nesnenin kabuk dışına taşan köşelerini içeri çek (gerekirse önce uzun kenarları böl)."""
    bpy.context.view_layer.update()
    Mw = o.matrix_world.copy(); Mi = Mw.inverted()
    me = o.data
    n = len(me.vertices)
    co = _np.zeros(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    A = _np.array(Mw)
    W = co @ A[:3, :3].T + A[:3, 3]
    if not ((skin_F(W) < m) & (W[:, 2] > zmin)).any():
        return o
    if max_edge:
        bm = bmesh.new(); bm.from_mesh(me)
        for _ in range(6):
            # yalnız kabuğa yakın (dışarıda ya da max_edge kadar yakın) uzun kenarlar bölünür
            ev = [(e, Mw @ e.verts[0].co, Mw @ e.verts[1].co) for e in bm.edges]
            ev = [t for t in ev if (t[1] - t[2]).length > max_edge]
            if ev:
                fa = skin_F(_np.array([tuple(t[1]) for t in ev])); fb = skin_F(_np.array([tuple(t[2]) for t in ev]))
                ev = [t for t, a_, b_ in zip(ev, fa, fb) if min(a_, b_) < m + (t[1] - t[2]).length]
            long = [t[0] for t in ev]
            if not long:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bm.to_mesh(me); bm.free(); me.update()
        n = len(me.vertices)
        co = _np.zeros(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        W = co @ A[:3, :3].T + A[:3, 3]
    W = push_in(W, m, zmin)
    Ai = _np.array(Mi)
    co = W @ Ai[:3, :3].T + Ai[:3, 3]
    me.vertices.foreach_set('co', co.reshape(-1))
    me.update()
    return o

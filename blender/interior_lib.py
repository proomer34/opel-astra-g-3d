"""Ajan C iç mekan yardımcıları (bmesh tabanlı; common.py'ye dokunmaz).
Kural: her mesh yerel koordinatta kurulur, M (4x4 dünya matrisi) ile yerleştirilir.
Panel çerçevesi (frame): yerel X = sağ, yerel Y = panelin yukarısı, yerel Z = panelden sürücüye doğru (normal).
"""
import bpy, bmesh, math, os, json
from mathutils import Vector, Matrix
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import M as PM, ROOT

TEX = os.path.join(ROOT, "work", "interior_tex")
COL = None          # interior_build ayarlar
CONTROLS = []       # controls.json kayıtları
LAMPS_EXTRA = []
ATLAS = {}


def set_col(c):
    global COL
    COL = c


# ------------------------------------------------------------------ matris yardımcıları
def frame(origin, u=(1, 0, 0), v=(0, 0, 1)):
    """u: yerel X, v: yerel Y (ortogonalleştirilir), n = u x v."""
    u = Vector(u).normalized(); v = Vector(v)
    v = (v - u * v.dot(u)).normalized()
    n = u.cross(v)
    m = Matrix((u, v, n)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def tilt_frame(origin, tilt_deg, yaw_deg=0.0):
    """Sürücüye bakan panel: normal -Y; tilt>0 => üst kenar öne (normal yukarı bakar)."""
    t = math.radians(tilt_deg)
    u = Vector((1, 0, 0)); v = Vector((0, math.sin(t), math.cos(t)))
    if yaw_deg:
        R = Matrix.Rotation(math.radians(yaw_deg), 3, 'Z'); u = R @ u; v = R @ v
    return frame(origin, u, v)


def at(Mf, x=0, y=0, z=0, rx=0, ry=0, rz=0):
    """Çerçeve içinde yerel öteleme + döndürme (derece)."""
    r = (Matrix.Rotation(math.radians(rz), 4, 'Z') @ Matrix.Rotation(math.radians(ry), 4, 'Y')
         @ Matrix.Rotation(math.radians(rx), 4, 'X'))
    return Mf @ Matrix.Translation((x, y, z)) @ r


def wp(Mf, x=0, y=0, z=0):
    return Mf @ Vector((x, y, z))


# ------------------------------------------------------------------ malzemeler
_M = {}


# Denetim 08 / I1: ortak paletteki iç mekan plastikleri (dash_grey 0.11, textured_black 0.05, black_plastic 0.035,
# fabric_grey 0.20) fotoğraflara göre çok açık. common.py gövde/bölme ile ortak olduğu için DEĞİŞTİRİLMEZ;
# iç mekanda bu adlar iç mekana özel malzemelere yönlendirilir (yalnız interior.glb etkilenir).
REMAP = {
    "dash_grey": "dash_anthracite",
    "textured_black": "int_black_grain",
    "black_plastic": "int_black_plastic",
    "fabric_grey": "int_fabric",
}


def mat(name):
    """Ortak palet (common.M) ya da iç mekana özel ek renkler."""
    name = REMAP.get(name, name)
    EXTRA = {
        "carpet_dark": ((0.022, 0.022, 0.024), 0.0, 0.98),
        # foto 4598/4599/4601: torpido, kapı ve konsol plastikleri antrasit (sRGB ~35-45). Gölgedeki yüzeylerde ölçülen
        # oran: orta konsol çerçevesi torpidonun 2-3 katı parlak (gri "titan" çerçeve), menfez ve kollar daha koyu.
        "dash_anthracite": ((0.025, 0.025, 0.028), 0.0, 0.75),
        "int_black_grain": ((0.014, 0.014, 0.016), 0.0, 0.82),
        "int_black_plastic": ((0.016, 0.016, 0.018), 0.0, 0.6),
        "int_fabric": ((0.045, 0.047, 0.055), 0.0, 0.95),    # kapı döşemesi kumaş/yumuşak bölgeler (4601)
        "stack_grey": ((0.055, 0.056, 0.062), 0.0, 0.55),   # orta konsol gri çerçeve (foto 4599)
        "headliner_grey": ((0.30, 0.30, 0.31), 0.0, 0.95),
        "red_plastic": ((0.45, 0.03, 0.02), 0.0, 0.4),
        "knob_black": ((0.02, 0.02, 0.022), 0.0, 0.45),
        "needle_white": ((0.95, 0.95, 0.95), 0.0, 0.4),
        "mirror_glass": ((0.8, 0.82, 0.85), 1.0, 0.03),
        "belt_grey": ((0.06, 0.06, 0.065), 0.0, 0.7),
    }
    if name in _M:
        return _M[name]
    if name in EXTRA:
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        rgb, me, ro = EXTRA[name]
        b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Metallic"].default_value = me
        b.inputs["Roughness"].default_value = ro
    else:
        m = PM(name)
    _M[name] = m
    return m


def _img(fname):
    p = os.path.join(TEX, fname)
    im = bpy.data.images.get(fname) or bpy.data.images.load(p)
    return im


def tex_mat(name, fname, alpha=False, rough=0.5, emissive=None, base_tint=None, metal=0.0):
    """Doku malzemesi. alpha=True: dokunun alfa kanalı kesik (etiket/ikaz simgesi).
    emissive=(r,g,b): 'emissive_*' ikaz lambası; Emission Strength 0 (web yakar), emissive renk ayarlı."""
    if name in _M:
        return _M[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = _img(fname)
    t.interpolation = 'Linear'
    if base_tint is not None:
        b.inputs["Base Color"].default_value = (*base_tint, 1)
    else:
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if alpha:
        nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
        m.surface_render_method = 'BLENDED'
        try:
            m.use_backface_culling = True
        except Exception:
            pass
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emissive is not None:
        b.inputs["Emission Color"].default_value = (*emissive, 1)
        b.inputs["Emission Strength"].default_value = 0.0
    _M[name] = m
    return m


def lens_mat():
    if "cluster_lens_clear" in _M:
        return _M["cluster_lens_clear"]
    m = bpy.data.materials.new("cluster_lens_clear"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1); b.inputs["Roughness"].default_value = 0.04
    b.inputs["Alpha"].default_value = 0.12; m.surface_render_method = 'BLENDED'
    _M["cluster_lens_clear"] = m
    return m


def lamp_mat(lamp_id, color):
    cols = {"amber": (1.0, 0.55, 0.1), "red": (1.0, 0.1, 0.05), "green": (0.2, 1.0, 0.3),
            "blue": (0.15, 0.35, 1.0), "white": (1, 1, 1)}
    return tex_mat(f"emissive_{color}__{lamp_id}", "atlas.png", alpha=True, rough=0.4,
                   emissive=cols[color], base_tint=(0.05, 0.05, 0.05))


def led_mat(lamp_id, color):
    cols = {"amber": (1.0, 0.55, 0.1), "red": (1.0, 0.1, 0.05), "green": (0.2, 1.0, 0.3), "white": (1, 1, 1)}
    m = bpy.data.materials.new(f"emissive_{color}__{lamp_id}"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.12, 0.05, 0.03, 1) if color != "green" else (0.03, 0.1, 0.04, 1)
    b.inputs["Emission Color"].default_value = (*cols[color], 1); b.inputs["Emission Strength"].default_value = 0.0
    b.inputs["Roughness"].default_value = 0.3
    return m


# ------------------------------------------------------------------ nesne oluşturma
def obj_from_bm(name, bm, mats, Mw=None, parent=None, smooth=False, col=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); (col or COL).objects.link(o)
    if isinstance(mats, (str, bpy.types.Material)):
        mats = [mats]
    for mm in mats:
        me.materials.append(mat(mm) if isinstance(mm, str) else mm)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if Mw is not None:
        o.matrix_world = Mw
    if parent is not None:
        parent_keep(o, parent)
    return o


def smooth_by_angle(o, deg=35.0):
    """Yüzleri yumuşak göster, 'deg' üstündeki kırımları keskin bırak (glTF köşe normallerine yansır)."""
    me = o.data
    for p in me.polygons:
        p.use_smooth = True
    try:
        me.set_sharpness_by_angle(angle=math.radians(deg))
    except Exception:
        pass
    return o


def weighted_normals(o):
    """Boolean ile kesilmiş sert yüzeylerde yüz alanı ağırlıklı özel normaller (glTF'e aktarılır)."""
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("wn", 'WEIGHTED_NORMAL')
    m.keep_sharp = True
    m.weight = 50
    try:
        bpy.ops.object.modifier_apply(modifier=m.name)
    except Exception:
        o.modifiers.remove(m)
    return o


def parent_keep(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw
    return child


def empty(name, Mw, parent=None, size=0.02, col=None):
    e = bpy.data.objects.new(name, None); e.empty_display_size = size
    (col or COL).objects.link(e)
    e.matrix_world = Mw
    if parent is not None:
        parent_keep(e, parent)
    return e


def anchor_at(part, port, loc, parent=None):
    nm = f"anchor__{part}__{port}"
    if nm in bpy.data.objects:
        return bpy.data.objects[nm]
    return empty(f"anchor__{part}__{port}", Matrix.Translation(Vector(loc)), parent, 0.01)


# ------------------------------------------------------------------ bmesh primitifleri (yerel)
def bm_box(sx, sy, sz, bevel=0.0, segs=2, c=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + c[0], v.co.y * sy + c[1], v.co.z * sz + c[2]))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=min(bevel, min(sx, sy, sz) * 0.49),
                        segments=segs, affect='EDGES', profile=0.5)
    return bm


def bm_cyl(r, depth, verts=32, r2=None, c=(0, 0, 0), bevel=0.0):
    """Eksen yerel Z, merkez c."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r,
                          radius2=r if r2 is None else r2, depth=depth)
    for v in bm.verts:
        v.co += Vector(c)
    if bevel > 0:
        edges = [e for e in bm.edges if not e.is_manifold or len(e.link_faces) == 2 and
                 abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect='EDGES', profile=0.5)
    return bm


def bm_sphere(r, c=(0, 0, 0), segs=16, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(6, segs // 2), radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) + Vector(c)
    return bm


def bm_loft(sections, closed=False, cap=True, uv_scale=None):
    """sections: [[Vector,...], ...] eşit uzunlukta. closed: kesit kapalı halka mı.
    uv_scale: metre->uv (doku tekrarı) verilirse UV üret."""
    bm = bmesh.new()
    rows = [[bm.verts.new(Vector(p)) for p in s] for s in sections]
    n = len(sections[0])
    uvl = bm.loops.layers.uv.new("UVMap") if uv_scale else None
    # yay uzunlukları
    if uv_scale:
        us = []
        for s in sections:
            acc = [0.0]
            for i in range(1, n):
                acc.append(acc[-1] + (Vector(s[i]) - Vector(s[i - 1])).length)
            us.append(acc)
        vs = [0.0]
        for j in range(1, len(sections)):
            vs.append(vs[-1] + (Vector(sections[j][n // 2]) - Vector(sections[j - 1][n // 2])).length)
    m = n if closed else n - 1
    for j in range(len(rows) - 1):
        for i in range(m):
            i2 = (i + 1) % n
            f = bm.faces.new((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]))
            if uvl:
                for lp, (jj, ii) in zip(f.loops, ((j, i), (j, i2), (j + 1, i2), (j + 1, i))):
                    uu = us[jj][ii] if not (closed and ii == 0 and i2 == 0) else us[jj][ii]
                    if closed and ii == 0 and i == n - 1:
                        uu = us[jj][n - 1] + (Vector(sections[jj][0]) - Vector(sections[jj][n - 1])).length
                    lp[uvl].uv = (uu * uv_scale, vs[jj] * uv_scale)
    if cap and closed:
        for r in (rows[0], rows[-1]):
            try:
                bm.faces.new(r)
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def bm_extrude(pts2d, depth, z0=0.0, bevel=0.0):
    """XY düzleminde çokgen, Z boyunca depth kadar (z0..z0+depth)."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y, z0)) for x, y in pts2d]
    b = [bm.verts.new((x, y, z0 + depth)) for x, y in pts2d]
    n = len(pts2d)
    bm.faces.new(a[::-1]); bm.faces.new(b)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES', profile=0.5)
    return bm


def bm_sweep(path, r, verts=10, closed=False, scale=(1, 1)):
    """Yol boyunca dairesel (ya da elips) kesitli boru."""
    path = [Vector(p) for p in path]
    secs = []
    n = len(path)
    for i, p in enumerate(path):
        if closed:
            t = (path[(i + 1) % n] - path[i - 1]).normalized()
        else:
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        a = t.cross(up).normalized(); b = t.cross(a).normalized()
        rr = r(i / (n - 1)) if callable(r) else r
        secs.append([p + (a * math.cos(2 * math.pi * k / verts) * scale[0] +
                          b * math.sin(2 * math.pi * k / verts) * scale[1]) * rr for k in range(verts)])
    if closed:
        secs.append(secs[0])
    bm = bm_loft(secs, closed=True, cap=not closed)
    if closed:
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    return bm


def bm_quad(w, h, uv=(0, 0, 1, 1), c=(0, 0, 0)):
    """XY düzleminde, +Z'ye bakan dikdörtgen, UV alt-bölgesi uv=(u0,v0,u1,v1)."""
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    x0, x1, y0, y1 = c[0] - w / 2, c[0] + w / 2, c[1] - h / 2, c[1] + h / 2
    vs = [bm.verts.new((x0, y0, c[2])), bm.verts.new((x1, y0, c[2])), bm.verts.new((x1, y1, c[2])), bm.verts.new((x0, y1, c[2]))]
    f = bm.faces.new(vs)
    u0, v0, u1, v1 = uv
    for lp, t in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uvl].uv = t
    return bm


def join_bms(*bms):
    out = bmesh.new()
    for b in bms:
        me = bpy.data.meshes.new("_tmp"); b.to_mesh(me); b.free()
        out.from_mesh(me); bpy.data.meshes.remove(me)
    return out


def xform(bm, Mloc):
    bmesh.ops.transform(bm, matrix=Mloc, verts=bm.verts[:])
    return bm


def decal(name, key, w, Mw, parent=None, mat_name=None, color=None, h=None):
    """Atlas etiketi (beyaz simge/yazı). key: atlas.json anahtarı."""
    u0, v0, u1, v1 = ATLAS[key]
    if h is None:
        h = w * (v1 - v0) / (u1 - u0) * (2048 / 2048)
    m = mat_name or "label_white"
    if m not in _M:
        tex_mat(m, "atlas.png", alpha=True, rough=0.5,
                base_tint=color if color else (0.85, 0.85, 0.85))
    return obj_from_bm(name, bm_quad(w, h, (u0, v0, u1, v1)), _M[m], Mw, parent)


def lamp(lamp_id, key, w, Mw, color, parent=None, h=None):
    u0, v0, u1, v1 = ATLAS[key]
    if h is None:
        h = w * (v1 - v0) / (u1 - u0)
    return obj_from_bm(f"lamp_{lamp_id}", bm_quad(w, h, (u0, v0, u1, v1)), lamp_mat(lamp_id, color), Mw, parent)


def textured_quad(name, fname, w, h, Mw, parent=None, uv=(0, 0, 1, 1), rough=0.6, alpha=False):
    m = tex_mat("tex_" + os.path.splitext(fname)[0], fname, alpha=alpha, rough=rough)
    return obj_from_bm(name, bm_quad(w, h, uv), m, Mw, parent)


# ------------------------------------------------------------------ kumanda (ctl_*) kaydı
def control(cid, Mw, ctype, axis, states, default, circuits, name_tr, parent=None, **extra):
    """Pivot empty 'ctl_<id>' oluştur, controls.json kaydı ekle.
    Açılar/ötelemeler dışa aktarılan (dinlenme) poza GÖREDİR; dinlenme = default durum."""
    mname = extra.pop("mesh_name", None) or ("ctl_" + cid)
    e = empty(mname, Mw, parent, 0.015)
    e["axis"] = list(axis); e["ctl_type"] = ctype
    for k_ in ("open_deg",):
        if k_ in extra:
            e[k_] = extra[k_]
    rec = {"id": cid, "mesh": mname, "name_tr": name_tr, "type": ctype, "axis": list(axis),
           "states": states, "default": default, "circuits": circuits}
    rec.update(extra)
    CONTROLS.append(rec)
    if circuits:
        loc = Mw.translation
        anchor_at("ctl_" + cid, "in", loc + (Mw.to_3x3() @ Vector((0, 0, -0.025))), e)
        anchor_at("ctl_" + cid, "out", loc + (Mw.to_3x3() @ Vector((0.006, 0, -0.025))), e)
    return e


def st(sid, label, angle=None, travel=None, **kw):
    d = {"id": sid, "label_tr": label}
    if angle is not None:
        d["angle"] = angle
    if travel is not None:
        d["travel"] = travel
    d.update(kw)
    return d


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


def conform(o, m=0.012, max_edge=0.02, zmin=0.26):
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


def rear_skin_y(x, z, y0=-1.0, y1=-2.4):
    """Arka kabuk yüzeyinin y'si (x, z'de)."""
    lo, hi = y0, y1
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if skin_F((x, mid, z)) > 0: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

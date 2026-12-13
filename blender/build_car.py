# Astra G Caravan NJOY 2003 — BODY v2 (Agent A). Run:
#   /Applications/Blender.app/Contents/MacOS/Blender --background --python blender/build_car.py [-- --render]
# Output: app/public/models/body.glb (+ identical astra.glb), data/manifest/body.json, data/parts/body.json
# The outer skin is designed from scratch (blender/body_shape.py: analytic solid fitted to the
# the-blueprints.com Astra G Caravan drawing + user photos), sampled into a smooth mesh (body_mesh.py),
# then split along the real shut lines (body_layout.py) with clean plane cuts (body_cut.py).
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *                       # noqa: F401,F403
import common
import body_cut as C, body_layout as L, body_shape as BS, body_mesh

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

SLOTS = ['paint_4AU', 'black_plastic', 'textured_black', 'rubber', 'dash_grey', 'grey_plastic', 'glass',
         'lens_clear', 'lens_red', 'lens_amber', 'reflector', 'bay_dark', 'emissive_red', 'emissive_amber',
         'emissive_white', 'chrome', 'aluminium', 'sill_grey', 'lamp_red', 'lamp_amber', 'lamp_clear', 'gap_dark']
S = {n: i for i, n in enumerate(SLOTS)}

CUSTOM = {'plate_white': ((0.88, 0.88, 0.86), 0.0, 0.35), 'plate_blue': ((0.0, 0.12, 0.55), 0.0, 0.4),
          'sill_grey': ((0.085, 0.088, 0.095), 0.0, 0.7), 'rim_silver': ((0.66, 0.67, 0.68), 0.85, 0.32),
          'tyre_rubber': ((0.022, 0.022, 0.024), 0.0, 0.85),
          'lamp_red': ((0.30, 0.012, 0.016), 0.0, 0.06), 'lamp_amber': ((0.85, 0.36, 0.03), 0.0, 0.06),
          'lamp_clear': ((0.56, 0.57, 0.59), 0.45, 0.12), 'gap_dark': ((0.035, 0.038, 0.042), 0.3, 0.6),
          # denetim 08: geri vites bölümü gri/tırtıllı (foto 4609, 4610) — saf beyaz değil
          'rail_anthracite': ((0.030, 0.031, 0.034), 0.0, 0.5),          # tavan rayı: koyu antrasit, mat (foto 4606, 4609)
          'exhaust_tip_steel': ((0.20, 0.19, 0.18), 0.75, 0.55),        # egzoz ucu (foto 4609)
          'dealer_plate': ((0.55, 0.56, 0.57), 0.8, 0.35)}               # bayi etiketi zemini (foto 4610)
LAMP_MAT = {'emissive_red': 'lamp_red', 'emissive_amber': 'lamp_amber', 'emissive_white': 'lamp_clear'}


def material(name):
    if name in CUSTOM:
        m = bpy.data.materials.get(name)
        if m is None:
            m = bpy.data.materials.new(name); m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            rgb, met, rough = CUSTOM[name]
            b.inputs["Base Color"].default_value = (*rgb, 1)
            b.inputs["Metallic"].default_value = met; b.inputs["Roughness"].default_value = rough
            common._MATS[name] = m
        return m
    if name == 'clear_lens_emissive_amber':
        # yan sinyal: şeffaf/beyaz cam, içinde turuncu ampul (foto 4606). Ad 'emissive_amber' ile biter: web turuncu yakar.
        m = bpy.data.materials.get(name)
        if m is None:
            m = bpy.data.materials.new(name); m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (0.86, 0.87, 0.88, 1)
            b.inputs["Roughness"].default_value = 0.08
            b.inputs["Alpha"].default_value = 0.6
            m.surface_render_method = 'BLENDED'
            common._MATS[name] = m
        return m
    if name == 'emissive_white':
        m = bpy.data.materials.get(name)
        if m is None:
            m = bpy.data.materials.new(name); m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (0.92, 0.92, 0.9, 1)
            b.inputs["Roughness"].default_value = 0.15
            b.inputs["Emission Color"].default_value = (1, 1, 0.95, 1)
            b.inputs["Emission Strength"].default_value = 0.0
            common._MATS[name] = m
        return m
    m = M(name)
    b = m.node_tree.nodes["Principled BSDF"]
    if name == 'paint_4AU' and not m.get('_tuned'):
        # 4AU gümüş-mavi metalik. Bagaj kapağı ve kapılarda (foto 4606/4609) ölçülen ortalama sRGB ~(125,144,169),
        # bulutlu gök ışığında; albedo biraz daha açık alındı. Önceki (0.42,0.47,0.55) fazla gri ve açıktı.
        b.inputs["Base Color"].default_value = (0.24, 0.31, 0.44, 1)   # mavi/kırmızı ~1,32 (denetim 08)
        b.inputs["Metallic"].default_value = 0.6
        b.inputs["Roughness"].default_value = 0.33
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 1.0
            b.inputs["Coat Roughness"].default_value = 0.04
        m['_tuned'] = 1
    if name in ('lens_red', 'lens_amber') and not m.get('_tuned'):
        b.inputs["Alpha"].default_value = 0.85
        m.surface_render_method = 'BLENDED'
        m['_tuned'] = 1
    if name == 'glass' and not m.get('_tuned'):
        m.use_backface_culling = False
        m['_tuned'] = 1
    return m


def mesh_obj(name, bm, col, slots=SLOTS):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    for s in slots:
        me.materials.append(material(s))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    prune_slots(ob)
    return ob


def prune_slots(ob):
    me = ob.data
    used = sorted({p.material_index for p in me.polygons})
    if not used:
        return
    remap = {old: new for new, old in enumerate(used)}
    mats = [me.materials[i] for i in used]
    idx = [remap[p.material_index] for p in me.polygons]
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    for p, i in zip(me.polygons, idx):
        p.material_index = i


def join_objs(name, objs):
    return join(name, [o for o in objs if o is not None])


def empty(name, loc, col, size=0.08):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    e.location = loc
    col.objects.link(e)
    return e


def parent(child, par):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = par
    child.matrix_world = mw


class Surf:
    """Ray queries on the uncut skin."""

    def __init__(self, bm):
        self.tree = BVHTree.FromBMesh(bm)

    def hit(self, o, d):
        loc, n, i, dist = self.tree.ray_cast(Vector(o), Vector(d).normalized(), 10)
        return loc, n

    def free(self, c, d, eps=0.004):
        d = Vector(d)
        loc, n, i, dist = self.tree.ray_cast(Vector(c) + d * eps, d, 10)
        return loc is None

    def side(self, sgn, y, z):
        return self.hit((sgn * 2.0, y, z), (-sgn, 0, 0))

    def top(self, x, y):
        return self.hit((x, y, 3.0), (0, 0, -1))

    def back(self, x, z):
        return self.hit((x, -4.0, z), (0, 1, 0))

    def front(self, x, z):
        return self.hit((x, 4.0, z), (0, -1, 0))


def mirror_x(poly):
    return [(-a, b) for a, b in poly]


def _interp(pts, t, xi=1, yi=0):
    P = sorted(pts, key=lambda p: p[xi])
    if t <= P[0][xi]:
        return P[0][yi]
    for a, b in zip(P, P[1:]):
        if a[xi] <= t <= b[xi]:
            u = (t - a[xi]) / (b[xi] - a[xi] + 1e-12)
            return a[yi] + u * (b[yi] - a[yi])
    return P[-1][yi]


# ------------------------------------------------------------------ windscreen outline from the shape model
def windscreen_poly():
    """Top-view (x, y) outline of the windscreen glass: inset from the A-pillar crease, base on the cowl,
    top at WS_TOP_Z. Computed from body_shape so the glass follows the designed surface."""
    a_pillar_x = L.a_pillar_crease_x

    def top_y(x):
        ys = np.linspace(0.0, 0.8, 800)
        z = BS.Ztop(np.full_like(ys, x), ys)
        return ys[np.argmin(np.abs(z - L.WS_TOP_Z))]

    ys = np.linspace(0.20, 1.10, 91)
    ax = np.array([a_pillar_x(y) for y in ys]) - L.WS_INSET
    base = lambda x: 1.078 - 0.42 * x * x
    right = []
    for y, x in zip(ys, ax):
        if y <= base(x) and y >= top_y(x):
            right.append((float(x), float(y)))
    right.sort(key=lambda p: p[1])          # top -> base
    xb = right[-1][0]; xt = right[0][0]
    bottom = [(float(x), float(base(x))) for x in np.linspace(xb, -xb, 25)]
    top = [(float(x), float(top_y(x))) for x in np.linspace(-xt, xt, 25)]
    return top + right[1:-1] + bottom + mirror_x(right[1:-1][::-1])


# ------------------------------------------------------------------ panel edge treatment
def make_panel(bm, gap, depth, rim_mat, inner_mat=None, seal_mat=None, seal_w=0.0):
    """Panel or opening edge: shut-line gap + return flange (+ inner skin) (+ seal lip)."""
    bm.normal_update()
    inward = C.boundary_loops_dirs(bm)
    # smooth the inward directions along the boundary (bisect slivers make them noisy -> wavy gaps)
    nb = {v: [e.other_vert(v) for e in v.link_edges if len(e.link_faces) == 1] for v in inward}
    for _ in range(4):
        inward = {v: (w * 2 + sum((inward[u] for u in nb[v] if u in inward), Vector())).normalized()
                  for v, w in inward.items()}
    nrm = {v: v.normal.copy() for v in bm.verts}
    for _ in range(6):
        new = {}
        for v in bm.verts:
            acc = nrm[v].copy()
            for e in v.link_edges:
                acc += nrm[e.other_vert(v)]
            new[v] = acc.normalized() if acc.length > 1e-9 else nrm[v]
        nrm = new
    bset = set(inward)
    for v, w in inward.items():
        lim = gap
        for e in v.link_edges:
            u = e.other_vert(v)
            if u not in bset:
                lim = min(lim, max(0.0, (u.co - v.co).dot(w)) * 0.5)
        v.co += w * lim
    off = {}
    dep = depth if callable(depth) else (lambda co, d=depth: d)
    if inner_mat is not None:
        for v in list(bm.verts):
            off[v] = bm.verts.new(v.co - nrm[v] * dep(v.co))
        for f in list(bm.faces):
            if f.material_index == S['glass']:
                continue
            try:
                nf = bm.faces.new([off[v] for v in reversed(f.verts)])
                nf.material_index = S[inner_mat]; nf.smooth = True
            except ValueError:
                pass
    else:
        for v in inward:
            off[v] = bm.verts.new(v.co - nrm[v] * dep(v.co))
    bnd = [e for e in bm.edges if len(e.link_faces) == 1 and all(v in inward for v in e.verts)]
    for e in bnd:
        l = e.link_loops[0]
        a, b = l.vert, l.link_loop_next.vert
        adj = e.link_faces[0].material_index
        try:
            f = bm.faces.new((b, a, off[a], off[b]))
            f.material_index = S['gap_dark'] if adj == S['paint_4AU'] and rim_mat == 'paint_4AU' else (
                adj if rim_mat == 'paint_4AU' else S[rim_mat])
            f.smooth = False
        except ValueError:
            pass
    if seal_mat and seal_w > 0:
        sv = {v: bm.verts.new(off[v].co - inward[v] * seal_w) for v in inward}
        for e in bnd:
            l = e.link_loops[0]
            a, b = l.vert, l.link_loop_next.vert
            try:
                f = bm.faces.new((off[b], off[a], sv[a], sv[b]))
                f.material_index = S[seal_mat]; f.smooth = False
            except ValueError:
                pass
    bm.normal_update()
    return bm


def offset_faces(bm, d):
    bm.normal_update()
    nr = {v: v.normal.copy() for v in bm.verts}
    for v in bm.verts:
        v.co += nr[v] * d


def hood_inner_frame(bm):
    """Kaputun alt takviye iskeleti: kenar boyunca ~9 cm çerçeve, orta ve iki boyuna kaburga, bir enine kaburga.
    Dış sacın 6 mm altından başlar, 2,4 cm derinlik. Desen yaklaşık (foto: motor bölmesi fotoğrafları, doğrulanmadı)."""
    bm.normal_update()
    bnd = np.array([v.co[:] for v in bm.verts if v.is_boundary])
    ys = [v.co.y for v in bm.verts]
    ymid = (min(ys) + max(ys)) / 2
    drop = []
    for f in bm.faces:
        c = f.calc_center_median()
        d = float(np.min(np.linalg.norm(bnd - np.array(c[:]), axis=1))) if len(bnd) else 1
        rib = abs(c.x) < 0.03 or abs(abs(c.x) - 0.32) < 0.028 or abs(c.y - ymid) < 0.028
        if not (d < 0.09 or rib):
            drop.append(f)
    bmesh.ops.delete(bm, geom=drop, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.normal_update()
    nr = {v: v.normal.copy() for v in bm.verts}
    for v in bm.verts:
        v.co -= nr[v] * 0.006
    for f in bm.faces:
        f.material_index = S['paint_4AU']; f.smooth = True
    res = bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.024)
    bm.normal_update()
    return bm


SIDE = {1: 'right', -1: 'left'}


# ------------------------------------------------------------------ skin + cuts + classification
def build_body(col):
    t0 = __import__('time').time()
    skin = body_mesh.build_object('skin', target=float(os.environ.get('ASTRA_RES', '0.015')), col=col)
    bm = bmesh.new(); bm.from_mesh(skin.data)
    bpy.data.objects.remove(skin)
    bm.normal_update()
    for f in bm.faces:
        f.material_index = S['paint_4AU']; f.smooth = True
    surf = Surf(bm)
    print("skin", len(bm.verts), "verts", round(__import__('time').time() - t0, 1), "s")
    WS = windscreen_poly()
    L.WINDSCREEN = WS

    FDP, RDP = L.front_door_poly(), L.rear_door_poly()
    SEAL_POLYS = [C.offset_poly(p, L.GLASS_SEAL) for p in (L.FRONT_GLASS, L.REAR_GLASS, L.VENT_GLASS)] + \
                 [C.offset_poly(L.QUARTER_GLASS, L.QUARTER_SEAL)]
    BELT_SEAL_LINE = [(y + (0.05 if i == 0 else -0.05 if i == len(L.BELT) - 1 else 0), z + 0.004 + L.BELT_SEAL)
                      for i, (y, z) in enumerate(L.BELT)]
    belt_seal_z = lambda y: _interp(BELT_SEAL_LINE, y, xi=0, yi=1)
    fy, fz, fr = L.FUEL_FLAP
    ry, rz, ra, rb = L.REPEATER
    # ---------------- cuts
    for sgn in (1, -1):
        sf = (lambda c, s=sgn: c.x * s > 0.40)
        sg = (lambda c, s=sgn: c.x * s > 0.45 and c.z > 0.9)
        for poly in (FDP, RDP):
            C.bisect_polyline(bm, poly, 'x', sf)
        C.bisect_polyline(bm, L.DLO, 'x', sg)
        for poly in (L.FRONT_GLASS, L.REAR_GLASS, L.VENT_GLASS, L.QUARTER_GLASS, L.SAIL):
            C.bisect_polyline(bm, poly, 'x', sg)
        for poly in SEAL_POLYS:                      # thin black seals; the rest of the window frames is body colour
            C.bisect_polyline(bm, poly, 'x', sg)
        C.bisect_polyline(bm, BELT_SEAL_LINE, 'x', sg, closed=False)
        C.bisect_polyline(bm, C.ellipse((ry, rz), ra, rb, 20), 'x', sf)
        C.bisect_polyline(bm, L.BUMPER_F_SIDE, 'x', lambda c, s=sgn: c.x * s > 0.5 and c.y > 1.5, closed=False)
        C.bisect_polyline(bm, [(L.BUMPER_R_FRONT_Y, 0.15), (L.BUMPER_R_FRONT_Y, L.BUMPER_R_TOP + 0.02)], 'x',
                          lambda c, s=sgn: c.x * s > 0.5 and c.y < -1.5, closed=False)
        C.bisect_polyline(bm, [(L.TAIL_LAMP_SIDE_Y, L.BUMPER_R_TOP - 0.01), (L.TAIL_LAMP_SIDE_Y, 1.03)], 'x',
                          lambda c, s=sgn: c.x * s > 0.6 and c.y < -1.8, closed=False)
        # sill moulding line (below the doors)
        C.bisect_polyline(bm, [(0.80, L.DOOR_BOTTOM - 0.004), (-0.80, L.DOOR_BOTTOM - 0.004)], 'x',
                          lambda c, s=sgn: c.x * s > 0.55 and c.z < 0.4, closed=False)
        hl = L.HEADLAMP if sgn > 0 else mirror_x(L.HEADLAMP)
        C.bisect_polyline(bm, hl, 'y', lambda c, s=sgn: c.y > 1.70 and c.x * s > 0.2)
        tl = L.TAIL_LAMP_RZ if sgn > 0 else mirror_x(L.TAIL_LAMP_RZ)
        C.bisect_polyline(bm, tl, 'y', lambda c, s=sgn: c.y < -1.82 and c.x * s > 0.5)
        for z0, z1, *_ in L.tail_splits(SIDE[sgn])[1:]:
            C.bisect_polyline(bm, [(sgn * 0.58, z0), (sgn * 1.0, z0)], 'y',
                              lambda c, s=sgn: c.y < -1.82 and c.x * s > 0.55, closed=False)
        hs = L.HOOD_SIDE if sgn > 0 else mirror_x(L.HOOD_SIDE)
        C.bisect_polyline(bm, hs, 'z', lambda c: c.z > 0.70 and c.y > 0.85, closed=False)
        for ay in (L.AXLE_F, L.AXLE_R):
            C.bisect_polyline(bm, C.ellipse((ay, L.WHEEL_Z), L.ARCH_CUT_R, L.ARCH_CUT_R, 72), 'x',
                              lambda c, s=sgn: c.x * s > 0.55)
    C.bisect_polyline(bm, C.ellipse((fy, fz), fr, fr, 36), 'x', lambda c: c.x > 0.5)
    hf = mirror_x(L.HOOD_FRONT[::-1]) + L.HOOD_FRONT[1:]
    C.bisect_polyline(bm, hf, 'y', lambda c: c.y > 1.70 and c.z > 0.60, closed=False)
    C.bisect_polyline(bm, L.GRILLE, 'y', lambda c: c.y > 1.85)
    bfl = mirror_x(L.BUMPER_F_LINE[::-1]) + L.BUMPER_F_LINE[1:]
    C.bisect_polyline(bm, bfl, 'y', lambda c: c.y > 1.65 and c.z > 0.55, closed=False)
    C.bisect_polyline(bm, L.FRONT_INTAKE, 'y', lambda c: c.y > 1.85)
    C.bisect_polyline(bm, [(-1.0, L.FRONT_LIP_Z), (1.0, L.FRONT_LIP_Z)], 'y', lambda c: c.y > 1.6, closed=False)
    hr = mirror_x(L.HOOD_REAR[::-1]) + L.HOOD_REAR[1:]
    C.bisect_polyline(bm, hr, 'z', lambda c: c.z > 0.85 and 0.85 < c.y < 1.25, closed=False)
    WSG = C.offset_poly(WS, -L.WS_FRIT)            # glass inside the black frit band (direk düzeltmesi 11.10)
    RWG = C.offset_poly(L.REAR_WINDOW_RZ, -L.REAR_FRIT)
    C.bisect_polyline(bm, WS, 'z', lambda c: c.z > 0.9 and 0.1 < c.y < 1.2)
    C.bisect_polyline(bm, WSG, 'z', lambda c: c.z > 0.9 and 0.1 < c.y < 1.2)
    C.bisect_polyline(bm, [(-1.6, L.BUMPER_R_TOP), (-2.4, L.BUMPER_R_TOP)], 'x', lambda c: c.y < -1.6, closed=False)
    C.bisect_polyline(bm, [(-1.6, 0.325), (-2.4, 0.325)], 'x', lambda c: c.y < -1.6, closed=False)
    C.bisect_polyline(bm, L.TAILGATE_RZ, 'y', lambda c: c.y < -1.75)
    C.bisect_polyline(bm, [(-0.9, L.TAILGATE_TOP_Y), (0.9, L.TAILGATE_TOP_Y)], 'z',
                      lambda c: c.z > 1.2 and c.y < -1.7, closed=False)
    C.bisect_polyline(bm, L.REAR_WINDOW_RZ, 'y', lambda c: c.y < -1.80 and c.z > 0.9)
    C.bisect_polyline(bm, RWG, 'y', lambda c: c.y < -1.80 and c.z > 0.9)
    # wheel openings: delete the side faces inside the arch circle
    bm.normal_update()
    lip = []
    for f in bm.faces:
        c = f.calc_center_median()
        for ay in (L.AXLE_F, L.AXLE_R):
            if math.hypot(c.y - ay, c.z - L.WHEEL_Z) < L.ARCH_CUT_R and abs(c.x) > 0.55:
                lip.append(f); break
    bmesh.ops.delete(bm, geom=lip, context='FACES')
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.normal_update()
    print("cuts done", len(bm.faces))

    groups = {}

    def take(name, pred):
        fs = [f for f in bm.faces if f.tag is False and pred(f.calc_center_median(), f.normal)]
        for f in fs:
            f.tag = True
        groups[name] = groups.get(name, []) + fs
        return fs

    for f in bm.faces:
        f.tag = False
    DOORS = {1: ('door_fr', 'door_rr'), -1: ('door_fl', 'door_rl')}
    for sgn in (1, -1):
        sd = SIDE[sgn]
        hl = L.HEADLAMP if sgn > 0 else mirror_x(L.HEADLAMP)
        take('headlamp_' + sd, lambda c, n, hl=hl, s=sgn: c.y > 1.74 and c.x * s > 0.2
             and (n.y > 0.05 or n.x * s > 0.3) and C.inside((c.x, c.z), hl))
        tl = L.TAIL_LAMP_RZ if sgn > 0 else mirror_x(L.TAIL_LAMP_RZ)
        for z0, z1, fn, lens, em in L.tail_splits(sd):
            take(f'tail_{fn}_{sd}', lambda c, n, tl=tl, s=sgn, z0=z0, z1=z1: c.y < L.TAIL_LAMP_SIDE_Y
                 and c.x * s > 0.55 and z0 <= c.z < z1 and C.inside((c.x, c.z), tl) and (n.y < -0.1 or n.x * s > 0.3))
        take('repeater_' + sd, lambda c, n, s=sgn: c.x * s > 0.6 and n.x * s > 0.3
             and ((c.y - ry) / ra) ** 2 + ((c.z - rz) / rb) ** 2 < 1)
    take('fuel_flap', lambda c, n: c.x > 0.6 and n.x > 0.3 and (c.y - fy) ** 2 + (c.z - fz) ** 2 < fr * fr)
    take('intake', lambda c, n: c.y > 1.85 and n.y > 0.2 and C.inside((c.x, c.z), L.FRONT_INTAKE))
    take('grille', lambda c, n: c.y > 1.85 and n.y > 0.1 and C.inside((c.x, c.z), L.GRILLE))
    take('glass_windscreen', lambda c, n: c.z > 0.9 and 0.1 < c.y < 1.2 and n.z > 0.2 and C.inside((c.x, c.y), WSG))
    take('glass_rear', lambda c, n: c.y < -1.8 and c.z > 0.9 and n.y < -0.15 and C.inside((c.x, c.z), RWG))
    for sgn in (1, -1):
        sd = SIDE[sgn]
        for nm, poly in (('glass_front_', L.FRONT_GLASS), ('glass_rear_', L.REAR_GLASS),
                         ('glass_vent_', L.VENT_GLASS), ('glass_quarter_', L.QUARTER_GLASS)):
            take(nm + sd, lambda c, n, p=poly, s=sgn: c.x * s > 0.45 and n.x * s > 0.3 and c.z > 0.9
                 and C.inside((c.y, c.z), p))
    # black: window surrounds (DLO), sail, windscreen and rear-window frit bands
    wso = WS                    # black frit ring = outline minus glass (frit inside the outline)
    rwo = L.REAR_WINDOW_RZ
    for f in bm.faces:
        if f.tag:
            continue
        c, n = f.calc_center_median(), f.normal
        if abs(c.x) > 0.45 and abs(n.x) > 0.25 and c.z > 0.9 and C.inside((c.y, c.z), L.DLO):
            # denetim 08 D13/D15 (foto 4606): kapı cam çerçeveleri, B direği ve C direği gövde renginde.
            # Siyah: cam çevresindeki fitil, kemer fitili ve ayna üçgeni.
            if C.inside((c.y, c.z), L.SAIL):
                f.material_index = S['textured_black']
            elif c.z < belt_seal_z(c.y) or any(C.inside((c.y, c.z), p) for p in SEAL_POLYS):
                f.material_index = S['black_plastic']
        elif c.z > 0.9 and 0.1 < c.y < 1.2 and n.z > 0.15 and C.inside((c.x, c.y), wso):
            f.material_index = S['black_plastic']
        elif c.y < -1.8 and c.z > 0.9 and n.y < -0.1 and C.inside((c.x, c.z), rwo):
            f.material_index = S['black_plastic']
        elif 0.80 < c.y < L.hood_rear_y(c.x) and c.z > 0.88 and abs(c.x) < 0.64 and n.z > 0.3:
            f.material_index = S['textured_black']       # cowl panel (B2 owns the real part_cowl_cover)
        elif c.y > 1.6 and c.z < L.FRONT_LIP_Z:
            f.material_index = S['textured_black']       # front bumper lower lip
        elif c.y > 1.85 and C.inside((c.x, c.z), L.FRONT_INTAKE) and n.y > 0.2:
            f.material_index = S['textured_black']       # lower intake
        elif c.y < -1.6 and c.z < 0.325:
            f.material_index = S['textured_black']       # rear bumper lower diffuser
        elif abs(c.y) < 0.86 and c.z < L.DOOR_BOTTOM - 0.004 and abs(n.z) < 0.9:
            f.material_index = S['sill_grey']            # rocker moulding (photo 4607)
    for sgn in (1, -1):
        fd, rd = DOORS[sgn]
        take(fd, lambda c, n, s=sgn: c.x * s > 0.5 and abs(n.z) < 0.85 and C.inside((c.y, c.z), FDP))
        take(rd, lambda c, n, s=sgn: c.x * s > 0.5 and abs(n.z) < 0.85 and C.inside((c.y, c.z), RDP))

    def hood_pred(c, n):
        if c.y < L.hood_rear_y(c.x) or c.z < 0.62:
            return False
        if abs(c.x) > _interp(L.HOOD_SIDE, c.y):
            return False
        if c.y > 1.6 and c.z < _interp(L.HOOD_FRONT, abs(c.x), xi=0, yi=1):
            return False
        return n.z > -0.3
    take('hood', hood_pred)
    take('tailgate', lambda c, n: c.y < -1.75 and c.y < L.TAILGATE_TOP_Y and C.inside((c.x, c.z), L.TAILGATE_RZ)
         and n.y < 0.2 and c.z > L.BUMPER_R_TOP)
    take('bumper_front', lambda c, n: c.y > 1.6 and c.y > _interp(L.BUMPER_F_SIDE, c.z, xi=1, yi=0)
         and c.z < _interp(L.BUMPER_F_LINE, abs(c.x), xi=0, yi=1) + 0.003)
    take('bumper_rear', lambda c, n: c.y < L.BUMPER_R_FRONT_Y and c.z < L.BUMPER_R_TOP)
    for f in bm.faces:
        if f.tag:
            continue
        c, n = f.calc_center_median(), f.normal
        if n.z < -0.6 and c.z < 0.36:
            f.material_index = S['bay_dark']
    # engine-bay floor: the real bay is open underneath (B2 builds the bay structure)
    kill = [f for f in bm.faces if not f.tag and abs(f.calc_center_median().x) < 0.70
            and 0.95 < f.calc_center_median().y < 1.95 and f.normal.z < -0.5 and f.calc_center_median().z < 0.4]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    for g in sorted(groups):
        print("group", g, len(groups[g]))
    parts = {}
    for name, fs in groups.items():
        fs = [f for f in fs if f.is_valid]
        if fs:
            parts[name] = C.split_off(bm, fs)
    bm.normal_update()
    return bm, parts, surf


def assemble(col, bm_body, parts, surf):
    objs = {}
    make_panel(bm_body, gap=0.0018, depth=0.05, rim_mat='paint_4AU', seal_mat='rubber', seal_w=0.018)
    objs['body'] = mesh_obj('body', bm_body, col)

    def panel(name, depth, inner, rim='paint_4AU', gap=0.0018):
        return make_panel(parts[name], gap, depth, rim, inner_mat=inner)

    for g in [k for k in parts if k.startswith('glass_')]:
        bm = parts[g]
        for f in bm.faces:
            f.material_index = S['glass']
        offset_faces(bm, -0.004)
        objs[g] = mesh_obj('part_' + g if g != 'glass_windscreen' else 'part_windscreen', bm, col)
    for k in ('grille', 'intake'):
        if k in parts:
            parts.pop(k).free()             # rebuilt as recessed inserts in body_parts
    for sd in ('left', 'right'):
        bm = parts['headlamp_' + sd]
        for f in bm.faces:
            f.material_index = S['lens_clear']
        offset_faces(bm, -0.002)
        objs['lens_headlamp_' + sd] = mesh_obj('lens_headlamp_' + sd, bm, col)
        grp = empty('part_tail_lamp_' + sd, (0.76 if sd == 'right' else -0.76, -2.06, 0.80), col)
        for z0, z1, fn, lens, em in L.tail_splits(sd):
            key = f'tail_{fn}_{sd}'
            if key not in parts:
                continue
            bm = parts[key]
            for f in bm.faces:
                f.material_index = S[LAMP_MAT[em]]
            make_panel(bm, 0.0008, 0.02, 'black_plastic', inner_mat='reflector')
            o = mesh_obj(f'lamp_{fn}_{sd}', bm, col)
            parent(o, grp)
        objs['part_tail_lamp_' + sd] = grp
        bm = parts['repeater_' + sd]
        for f in bm.faces:
            f.material_index = 0
        offset_faces(bm, 0.003)
        lens = mesh_obj('lamp_indicator_side_' + sd, bm, col, slots=['clear_lens_emissive_amber'])
        sgn = 1 if sd == 'right' else -1
        ry_, rz_ = L.REPEATER[0], L.REPEATER[1]
        loc, nr = surf.side(sgn, ry_, rz_)
        bulb = common.sphere('repeater_bulb_' + sd, 0.0055, loc - nr * 0.009, None, col, segs=12)
        bulb.data.materials.append(material('lamp_amber'))
        objs['lamp_indicator_side_' + sd] = join_objs('lamp_indicator_side_' + sd, [lens, bulb])
        hz = common.sphere('repeater_housing_' + sd, 1.0, loc - nr * 0.016, None, col, segs=16)
        hz.scale = (0.012, L.REPEATER[2] + 0.004, L.REPEATER[3] + 0.005)
        bpy.context.view_layer.update()
        hz.data.materials.append(material('textured_black'))
    objs['_door_meshes'] = {}
    # Rear doors now reach y≈-1,21 (foto 4606). Their window-frame strip behind the vent glass stays shallow (2,2 cm)
    # so its inner skin does not show through the interior C-pillar trim (interior_cabin, ~3,5 cm inside the shell).
    rear_frame_depth = lambda co: 0.022 if (co.z > 0.94 and co.y < -1.03) else 0.065
    for d in ('door_fl', 'door_fr', 'door_rl', 'door_rr'):
        objs['_door_meshes'][d] = mesh_obj('part_' + d, panel(d, rear_frame_depth if d in ('door_rl', 'door_rr')
                                                              else 0.065, 'dash_grey'), col)
    hood_src = parts['hood'].copy()
    objs['_hood_mesh'] = mesh_obj('part_hood', panel('hood', 0.004, 'paint_4AU'), col)
    objs['_hood_inner'] = mesh_obj('part_hood_inner', hood_inner_frame(hood_src), col)
    objs['_tailgate_mesh'] = mesh_obj('part_tailgate', panel('tailgate', 0.06, 'grey_plastic'), col)
    objs['_flap_mesh'] = mesh_obj('part_fuel_flap', panel('fuel_flap', 0.006, 'paint_4AU', gap=0.0015), col)
    objs['part_bumper_front'] = mesh_obj('part_bumper_front', panel('bumper_front', 0.03, 'black_plastic', gap=0.0015), col)
    objs['part_bumper_rear'] = mesh_obj('part_bumper_rear', panel('bumper_rear', 0.03, 'black_plastic', gap=0.0015), col)
    return objs


def main():
    reset_scene()
    col = new_collection('body')
    bm_body, parts, surf = build_body(col)
    objs = assemble(col, bm_body, parts, surf)
    import types, body_parts
    for n in CUSTOM:
        material(n)
    material('emissive_white')
    bc = types.SimpleNamespace(material=material, join_objs=join_objs, S=S)
    objs['_pivots'] = body_parts.build(col, objs, surf, bc)
    for o in col.all_objects:
        o.select_set(False)
    if '--noexport' not in ARGS:
        export_glb(col, 'body.glb')
        export_glb(col, 'astra.glb')
        write_manifest(col, 'body.json')
        import body_data
        body_data.write(objs)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(common.HERE, 'astra.blend'))
    if '--render' in ARGS:
        import body_verify
        body_verify.run_all()


main()

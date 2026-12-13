"""Bölme yapısı: torpido duvarı, plenum/kaporta ızgarası, iç çamurluklar, dodik kuleleri,
şasi kolları, ön travers, kaput kilidi, VIN plakası ve uyarı etiketi."""
import math
import numpy as np
from mathutils.bvhtree import BVHTree
from bay_lib import *


def rail_z(y):
    # çamurluk üst flanşı: kaputun ~2 cm altında (astra.glb ışın örneklemesi)
    return 0.865 - (y - 0.80) * 0.115 - max(0.0, y - 1.5) * 0.06


# chassis.glb (Ajan B3) amortisör pivot ekseni: alt rotil -> üst yatak (sol; sağ x işareti ters)
STRUT_BJ = (-0.668, 1.310, 0.165)
STRUT_TOP = (-0.575, 1.2672, 0.865)
TOWER_Z0, TOWER_TOP = 0.680, 0.846      # kule gövdesi alt/üst (tepe sacı 0.846–0.852, yatak 0.874'e kadar çıkar)

# şasi kolu kesiti boyunca (y, z_alt, z_üst). Teker önü/arkası eski yükseklikte; aks bölgesinde kıvrık.
_LEG_REAR = [(0.76, 0.28, 0.38), (0.93, 0.28, 0.38), (1.02, 0.37, 0.46), (1.10, 0.48, 0.54), (1.15, 0.50, 0.56)]
LEG_PROFILE_LEFT = _LEG_REAR + [(1.42, 0.50, 0.56), (1.47, 0.476, 0.531), (1.775, 0.476, 0.531),
                                (1.815, 0.38, 0.46), (1.85, 0.28, 0.38), (1.87, 0.28, 0.38)]
LEG_PROFILE_RIGHT = _LEG_REAR + [(1.50, 0.50, 0.56), (1.56, 0.493, 0.530), (1.775, 0.493, 0.530),
                                 (1.815, 0.38, 0.46), (1.85, 0.28, 0.38), (1.87, 0.28, 0.38)]


def ring(name, center, r_in, r_out, h, mat, col, segs=24):
    """Düşey eksenli kapalı halka (alt yüzü center.z)."""
    cx, cy, cz = center
    v, f = [], []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        c, s_ = math.cos(a), math.sin(a)
        for r in (r_in, r_out):
            for z in (cz, cz + h):
                v.append((cx + r * c, cy + r * s_, z))
    for k in range(segs):
        i, j = 4 * k, 4 * ((k + 1) % segs)
        # sıra: 0 iç-alt, 1 iç-üst, 2 dış-alt, 3 dış-üst
        f.append((i + 1, j + 1, j + 3, i + 3))      # üst
        f.append((i + 0, i + 2, j + 2, j + 0))      # alt
        f.append((i + 2, i + 3, j + 3, j + 2))      # dış
        f.append((i + 0, j + 0, j + 1, i + 1))      # iç
    o = mesh_obj(name, v, f, mat, col)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free()
    return o


def _leg_mesh(name, x0, x1, prof, mat, col):
    """Dikdörtgen kesitli, y boyunca kesit yüksekliği değişen kiriş."""
    v, f = [], []
    for y, zb, zt in prof:
        v += [(x0, y, zb), (x1, y, zb), (x1, y, zt), (x0, y, zt)]
    n = len(prof)
    for i in range(n - 1):
        a, b = 4 * i, 4 * (i + 1)
        for k in range(4):
            k2 = (k + 1) % 4
            f.append((a + k, a + k2, b + k2, b + k))
    f.append((3, 2, 1, 0)); e = 4 * (n - 1); f.append((e, e + 1, e + 2, e + 3))
    o = mesh_obj(name, v, f, mat, col)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free()
    return o


def build(col):
    # ---------------- torpido duvarı (firewall) ----------------
    fw = box("fw_panel", (1.40, 0.008, 0.62), (0, 0.80, 0.555), "paint_4AU", col)
    toe = beam("fw_toe", (-0.70 + 0.70, 0.80, 0.25), (0, 0.66, 0.16), 1.40, 0.008, "paint_4AU", col)
    tun = sweep("fw_tunnel", [(0, 0.80, 0.24), (0, 0.70, 0.22)], 0.10, "paint_4AU", col, segs=16)
    insul = box("fw_insul", (1.0, 0.004, 0.25), (0, 0.805, 0.40), "textured_black", col)
    g1 = cyl_ax("fw_grommet_harness", 0.022, 0.02, (-0.42, 0.806, 0.70), (0, 1, 0), "rubber", col)
    g2 = cyl_ax("fw_grommet_selector", 0.016, 0.02, (-0.18, 0.806, 0.47), (0, 1, 0), "rubber", col)
    g3 = cyl_ax("fw_grommet_ac", 0.026, 0.02, (0.40, 0.806, 0.74), (0, 1, 0), "rubber", col)
    part_mesh("part_firewall", [fw, toe, tun, insul, g1, g2, g3], col)

    # ---------------- plenum + plastik ızgara (cowl) ----------------
    pl_floor = box("pl_floor", (1.40, 0.16, 0.006), (0, 0.88, 0.843), "paint_4AU", col)
    pl_front = box("pl_front", (1.32, 0.006, 0.085), (0, 0.957, 0.885), "paint_4AU", col)
    part_mesh("part_plenum", [pl_floor, pl_front], col)
    # plastik kapak: ön dik etek + eğik üst yüzey + kaput fitili
    skirt = box("cw_skirt", (1.0, 0.006, 0.125), (0, 0.965, 0.922), "textured_black", col)
    skirt_l = box("cw_skirt_l", (0.16, 0.006, 0.07), (-0.58, 0.965, 0.895), "textured_black", col)
    skirt_r = box("cw_skirt_r", (0.16, 0.006, 0.07), (0.58, 0.965, 0.895), "textured_black", col)
    top = prism("cw_top", [(0.86, 1.000), (0.97, 0.985), (0.97, 0.975), (0.86, 0.990)], 'x', -0.50, 0.50,
                "textured_black", col)
    seal = sweep("cw_seal", [(-0.50, 0.968, 0.986), (0, 0.968, 0.988), (0.50, 0.968, 0.986)], 0.006, "rubber", col, segs=8)
    louv = []
    for side in (-1, 1):
        for i in range(9):
            x = side * (0.27 + i * 0.024)
            louv.append(box(f"cw_louv_{side}_{i}", (0.012, 0.07, 0.004), (x, 0.915, 0.995), "black_plastic", col))
        louv.append(box(f"cw_vent_front_{side}", (0.16, 0.004, 0.05), (side * 0.38, 0.969, 0.93), "black_plastic", col))
    cw = part_mesh("part_cowl_cover", [skirt, skirt_l, skirt_r, top, seal] + louv, col)
    conform(cw, 0.005, max_edge=0.03)        # gövde v2: üst yüzey kaput/cam kabuğunun altında kalsın
    for i, x in enumerate((-0.45, -0.15, 0.15, 0.45)):
        clip(f"fastener_cowl_cover_{i+1}", cw, (x, 0.969, 0.965), (0.012, 0.006, 0.012), "black_plastic", col)

    # ---------------- iç çamurluklar + dodik kuleleri ----------------
    for side, sname in ((-1, "left"), (1, "right")):
        ys = [0.80 + i * 0.1 for i in range(9)] + [1.66]
        top_e = [(y, rail_z(y)) for y in ys]
        flange = prism(f"fl_{sname}", top_e + [(y, z - 0.035) for y, z in reversed(top_e)], 'x',
                       side * 0.70 if side > 0 else -0.78, 0.78 if side > 0 else -0.70, "paint_4AU", col)
        wall = prism(f"wall_{sname}", [(0.80, 0.66), (1.66, 0.66)] + [(y, z - 0.03) for y, z in reversed(top_e)],
                     'x', side * 0.716 if side > 0 else -0.724, 0.724 if side > 0 else -0.716, "paint_4AU", col)
        # dodik kulesi — şasi uyumu (docs/07 "Şasi uyumu düzeltmeleri"): chassis.glb'deki amortisör
        # ekseni rotil (±0.668, 1.310, 0.165) -> üst yatak (±0.575, 1.267, 0.865) (kaster 3,5°).
        # Kule bu eksen boyunca kurulur; yayı ve üst yatak çanağını çevreler, tepe sacı yatağın altında.
        # (eski: x ±0.60, y 1.05, düşey)
        def ax(z):
            t = (z - STRUT_BJ[2]) / (STRUT_TOP[2] - STRUT_BJ[2])
            return Vector((side * (STRUT_BJ[0] + (STRUT_TOP[0] - STRUT_BJ[0]) * t),
                           STRUT_BJ[1] + (STRUT_TOP[1] - STRUT_BJ[1]) * t, z))
        tz0, tz1 = TOWER_Z0, TOWER_TOP
        tower = sweep(f"tower_{sname}", [ax(tz0), ax(tz1)], 0.1, "paint_4AU", col, segs=28, n=4, caps=False,
                      rfun=lambda s: 0.100 - 0.014 * min(1.0, s / (tz1 - tz0)))
        tc = ax(tz1)
        cap = ring(f"tower_cap_{sname}", tc, 0.044, 0.087, 0.006, "paint_4AU", col, segs=28)
        conform(part_mesh(f"part_inner_fender_{sname}", [flange, wall, tower, cap], col), 0.006, max_edge=0.03)
        # üst destek (top mount): yatak (chassis) kule tepesinden çıkar; takoz halkası ve somun kaput iç sacının
        # altında kalır (kaput iç sacı burada z≈0.884)
        sx, sy = tc.x, tc.y
        zc = tz1 + 0.006
        rub = ring(f"tm_rubber_{sname}", (sx, sy, zc), 0.0405, 0.060, 0.012, "rubber", col, segs=24)
        plate = ring(f"tm_plate_{sname}", (sx, sy, zc + 0.012), 0.0405, 0.052, 0.003, "zinc", col, segs=24)
        tm = part_mesh(f"part_strut_mount_{sname}", [rub, plate], col)
        top = Vector((side * STRUT_TOP[0], STRUT_TOP[1], 0.874))      # yatak üstü (chassis strut tepesi)
        fastener(f"fastener_strut_mount_{sname}_1", tm, tuple(top), d=0.010, head=0.012, col=col)
        for k in range(3):
            a = math.radians(90 + 120 * k)
            fastener(f"fastener_strut_mount_{sname}_{k+2}", tm,
                     (sx + 0.072 * math.cos(a), sy + 0.072 * math.sin(a), zc), col=col)
        anc(f"strut_mount_{sname}", "top", tuple(top), col, tm)

        # şasi kolu — şasi uyumu: eski düz kutu (z 0.28–0.38) aks millerini, homokinetik mafsalları, rotları,
        # taşıyıcı kelepçesini ve AF13'ü kesiyordu. Yeni kol tekerin önünde ve arkasında eski yükseklikte
        # (tampon arkası, torpido duvarı altı), aks bölgesinde yukarı kıvrılır: aks mili/AF13 üstü,
        # yay tablası (z≥0.624) altı. Sol tarafta akü tablası (alt z 0.535) altından geçer.
        lx0, lx1 = (-0.555, -0.505) if side < 0 else (0.505, 0.555)
        prof = LEG_PROFILE_LEFT if side < 0 else LEG_PROFILE_RIGHT
        leg = _leg_mesh(f"leg_{sname}", lx0, lx1, prof, "paint_4AU", col)
        leg_end = box(f"leg_plate_{sname}", (0.12, 0.01, 0.13), (side * 0.54, 1.865, 0.33), "paint_4AU", col)
        part_mesh(f"part_chassis_leg_{sname}", [leg, leg_end], col)

    # ön travers (kilit paneli): build_front_panel() — farlar kurulduktan sonra bay_build çağırır

    # kaput kilidi (travers altında) + emniyet mandalı + açma teli
    lk_body = box("lk_body", (0.07, 0.03, 0.06), (0, 1.905, 0.705), "zinc", col)
    lk_spring = sweep("lk_spring", [(0, 1.895, 0.70), (0, 1.895, 0.738)], 0.009, "steel", col, segs=8, n=2)
    lk_catch = sweep("lk_catch", [(-0.03, 1.925, 0.70), (-0.06, 1.935, 0.75), (-0.075, 1.925, 0.765), (-0.06, 1.915, 0.76)],
                     0.0025, "steel", col, segs=6)
    lk = part_mesh("part_bonnet_lock", [lk_body, lk_spring, lk_catch], col)
    fastener("fastener_bonnet_lock_1", lk, (-0.025, 1.895, 0.745), col=col)
    fastener("fastener_bonnet_lock_2", lk, (0.025, 1.895, 0.745), col=col)
    anc("bonnet_lock", "striker", (0, 1.895, 0.75), col, lk)
    # şasi uyumu: genleşme kabı öne alındı; tel akünün önünden, farın arkasından geçip kabın dış yanı boyunca
    # (çamurluk flanşının iç kenarı) arkaya gider. Eski yol kabın ve akünün içinden geçiyordu.
    cable = sweep("part_bonnet_release_cable", [(0.03, 1.905, 0.70), (-0.25, 1.87, 0.70), (-0.40, 1.815, 0.70),
                                                (-0.47, 1.765, 0.705), (-0.515, 1.752, 0.712), (-0.555, 1.75, 0.745),
                                                (-0.60, 1.722, 0.75), (-0.635, 1.672, 0.762), (-0.696, 1.612, 0.79),
                                                (-0.696, 1.40, 0.80), (-0.69, 1.20, 0.80), (-0.682, 1.05, 0.81), (-0.62, 0.80, 0.70)],
                  0.003, "black_plastic", col, segs=6)
    link(cable, col)

    # VIN plakası + GM uyarı etiketi + mavi servis etiketi (foto 4602/4605, plakalar ters okunur)
    vin = box("part_vin_plate", (0.115, 0.06, 0.0015), (0.12, 1.896, 0.7458), "aluminium", col)
    for i, x in enumerate((0.07, 0.17)):
        r = cyl(f"fastener_vin_plate_{i+1}", 0.0035, 0.002, (x, 1.896, 0.7468), "aluminium", col, verts=8)
        parent(r, vin)
    lbl = box("lbl_gm", (0.13, 0.075, 0.001), (0.27, 1.896, 0.7455), "label_white", col)
    lbl_t = box("lbl_gm_logo", (0.012, 0.012, 0.0006), (0.215, 1.915, 0.7462), "label_blue", col)
    part_mesh("part_caution_label", [lbl, lbl_t], col)
    box("part_service_label", (0.085, 0.05, 0.001), (-0.29, 1.896, 0.7455), "label_blue", col)   # denetim 08: foto 4602 x≈-0.29, ~9×5 cm


# ---------------- ön travers / kilit paneli (denetim 08, B2 + ilk 10 #4) ----------------
# Foto 4602/4604/4605: boyalı, geniş, basık panel. Kesit ters "U" (üst flanş + ön dudak + arka duvar).
# İki uçta far gövdelerinin üstünü örterek çamurluk ucuna kadar uzanır; far arkası artık siyah boşluk değil.
# Üst yüzey kaput iç sacının altında kalır (dış kabuk - 3,6 cm; kaput iç sacı kabuğun ~3 cm altında, örneklendi).
CM_Y0, CM_Y1, CM_Z = 1.848, 1.948, 0.745     # orta üst flanş (y arka/ön) ve üst yüz z
CM_T = 0.0025                                # sac kalınlığı
HOOD_GAP = 0.036


def _skin_ztop(x, y, lo=0.5, hi=1.2):
    if skin_F((x, y, lo)) <= 0:
        return None
    for _ in range(28):
        m = 0.5 * (lo + hi)
        if skin_F((x, y, m)) > 0: lo = m
        else: hi = m
    return lo


def _hl_trees():
    trees = []
    for nm in ("part_headlamp_left", "part_headlamp_right"):
        o = bpy.data.objects.get(nm)
        if o is None:
            continue
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
        trees.append(BVHTree.FromBMesh(bm)); bm.free()
    return trees


def _hl_top(trees, x, y):
    best = None
    for t in trees:
        hit = t.ray_cast(Vector((x, y, 1.2)), Vector((0, 0, -1)))
        if hit[0] is not None and hit[0].z > 0.6:
            best = hit[0].z if best is None else max(best, hit[0].z)
    return best


def _panel_columns(trees):
    """Her x için üst sacın y aralığı [yb, yf]. Orta bölüm sabit; uçlar far gövdesinin üstünü izler."""
    cols = []
    for x in np.round(np.arange(0.0, 0.7601, 0.02), 4):
        if x <= 0.33:
            cols.append((x, CM_Y0, CM_Y1)); continue
        ys = np.arange(1.55, 1.99, 0.004)
        tops = [_hl_top(trees, x, y) for y in ys]
        hb = next((y for y, t in zip(ys, tops) if t is not None), None)
        yb = min(CM_Y0, hb + 0.004) if hb is not None else CM_Y0
        yf = None
        for y, t in zip(ys, tops):
            if y < yb:
                continue
            zl = _skin_ztop(x, y)
            need = max(CM_Z, (t + 0.006) if t is not None else CM_Z)
            if zl is None or need + CM_T > zl - HOOD_GAP + CM_T or y > CM_Y1:
                break
            yf = y
        if yf is None or yf - yb < 0.03:
            break
        cols.append((x, yb, yf))
    # y sınırlarını x boyunca yumuşat (tırtıl olmasın)
    yb = np.array([c[1] for c in cols]); yf = np.array([c[2] for c in cols])
    for _ in range(2):
        yb[1:-1] = (yb[:-2] + yb[1:-1] + yb[2:]) / 3
        yf[1:-1] = np.minimum(yf[1:-1], (yf[:-2] + yf[1:-1] + yf[2:]) / 3)
    return [(c[0], float(b), float(f)) for c, b, f in zip(cols, yb, yf)]


def _panel_mesh(name, trees, col):
    half = _panel_columns(trees)
    cols = [(-x, b, f) for x, b, f in reversed(half[1:])] + half
    NY = 10
    nx = len(cols)
    Z = np.zeros((nx, NY + 1)); P = []
    for i, (x, yb, yf) in enumerate(cols):
        row = []
        for j in range(NY + 1):
            y = yb + (yf - yb) * j / NY
            t = _hl_top(trees, x, y) if abs(x) > 0.33 else None
            Z[i, j] = max(CM_Z, t + 0.006) if t is not None else CM_Z
            row.append((x, y))
        P.append(row)
    # yükseklikleri yumuşat, ama far gövdesinin 4 mm altına inme
    Zmin = np.maximum(Z - 0.002, CM_Z)
    for _ in range(3):
        Zs = Z.copy()
        Zs[1:-1, :] = (Z[:-2, :] + 2 * Z[1:-1, :] + Z[2:, :]) / 4
        Zs[:, 1:-1] = (Zs[:, :-2] + 2 * Zs[:, 1:-1] + Zs[:, 2:]) / 4
        Z = np.maximum(Zs, Zmin)
    verts, faces = [], []
    def vid(i, j, b): return (i * (NY + 1) + j) * 2 + b
    for i in range(nx):
        for j in range(NY + 1):
            x, y = P[i][j]
            verts.append((x, y, Z[i, j])); verts.append((x, y, Z[i, j] - CM_T))
    for i in range(nx - 1):
        for j in range(NY):
            faces.append((vid(i, j, 0), vid(i + 1, j, 0), vid(i + 1, j + 1, 0), vid(i, j + 1, 0)))
            faces.append((vid(i, j, 1), vid(i, j + 1, 1), vid(i + 1, j + 1, 1), vid(i + 1, j, 1)))
        for j in (0, NY):
            faces.append((vid(i, j, 0), vid(i, j, 1), vid(i + 1, j, 1), vid(i + 1, j, 0)))
    for i in (0, nx - 1):
        for j in range(NY):
            faces.append((vid(i, j, 0), vid(i, j + 1, 0), vid(i, j + 1, 1), vid(i, j, 1)))
    o = mesh_obj(name, verts, faces, "paint_4AU", col)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free()
    return o, cols


def build_front_panel(col):
    trees = _hl_trees()
    top, cols = _panel_mesh("cm_top", trees, col)
    xe = max(c[0] for c in cols)
    W = 0.69                                     # orta bölüm (far gövdeleri arası)
    parts = [top,
             # ön dudak (aşağı kıvrık) ve arka duvar: ters U kesit
             box("cm_front", (W, 0.004, 0.078), (0, CM_Y1 - 0.002, CM_Z - 0.039), "paint_4AU", col),
             box("cm_rear", (W + 0.02, 0.004, CM_Z - 0.686), (0, CM_Y0 + 0.002, (CM_Z + 0.686) / 2), "paint_4AU", col),
             # üstte boydan boya pres nervürü (kilit gerisinde)
             box("cm_bead", (0.62, 0.012, 0.004), (0, 1.862, CM_Z + 0.002), "paint_4AU", col, bevel=0.0015)]
    for side in (-1, 1):
        # radyatör yan dikmeleri, far rafları, far iç ucu bağlantıları (önceki yapı korunur)
        parts.append(box(f"cm_post_{side}", (0.03, 0.045, 0.40), (side * 0.45, 1.94, 0.46), "paint_4AU", col))
        parts.append(box(f"cm_shelf_{side}", (0.32, 0.08, 0.008), (side * 0.58, 1.86, 0.646), "paint_4AU", col))
        parts.append(beam(f"cm_upright_{side}", (side * 0.37, 1.93, 0.70), (side * 0.45, 1.94, 0.66), 0.03, 0.02, "paint_4AU", col))
        # orta flanştan far üstüne geçişte köşe takviyesi (arka duvarın ucu)
        parts.append(box(f"cm_corner_{side}", (0.004, 0.10, CM_Z - 0.70), (side * (W / 2 + 0.008), CM_Y0 + 0.05, (CM_Z + 0.70) / 2), "paint_4AU", col))
        # uç: çamurluk ucuna bağlanan dik kıvrım (foto 4604 sol kenar)
        xb = [c for c in cols if abs(c[0] - side * xe) < 1e-6][0]
        parts.append(box(f"cm_end_{side}", (0.004, max(0.02, xb[2] - xb[1]), 0.022),
                         (side * (xe + 0.002), (xb[1] + xb[2]) / 2, CM_Z + 0.004), "paint_4AU", col))
    # alt kiriş: tamponun içinde, radyatörün altında (eskiden tampon altından açık renkli levha gibi taşıyordu: D10)
    parts.append(box("cm_lower", (1.10, 0.06, 0.045), (0, 1.905, 0.2775), "paint_4AU", col))
    parts.append(cyl_ax("cm_lock_hole", 0.022, 0.008, (0, 1.895, CM_Z), (0, 0, 1), "bay_dark", col))
    parts.append(box("cm_sq_hole", (0.025, 0.03, 0.002), (-0.185, 1.895, CM_Z + 0.001), "bay_dark", col))
    bm = bmesh.new(); bm.from_mesh(top.data); ttree = BVHTree.FromBMesh(bm); bm.free()
    for k, x in enumerate((-0.52, -0.40, 0.40, 0.52)):     # far üst bağlantı cıvata delikleri (foto 4604)
        y = 1.79 if abs(x) > 0.45 else 1.835
        h = ttree.ray_cast(Vector((x, y, 1.2)), Vector((0, 0, -1)))
        if h[0] is not None:
            parts.append(cyl_ax(f"cm_hl_hole_{k}", 0.0065, 0.0015, (x, y, h[0].z + 0.0004), (0, 0, 1), "bay_dark", col, 16))
    cm = part_mesh("part_front_crossmember", parts, col)
    conform(cm, 0.006, max_edge=0.02)
    for i, x in enumerate((-0.33, 0.33)):
        fastener(f"fastener_front_crossmember_{i+1}", cm, (x, 1.895, CM_Z), col=col)
    return cm

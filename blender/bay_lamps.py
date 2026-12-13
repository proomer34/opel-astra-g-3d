"""Far üniteleri (sol/sağ): gövde, reflektörler, toz/tutucu kapaklar, H7 kısa far (Philips RacingVision GT200),
H1 uzun far, W5W park, PY21W sinyal ampulleri, far yükseklik ayar motoru, soketler, bağlantı klipsleri.
Dış cam Ajan A'nındır; ünite cam boşluğunun arkasına oturur (astra.glb ön yüzeyi ışınla örneklendi)."""
import math
from bay_lib import *

# Gövde v2 (09.10): dış cam = kabuk yüzeyi (body_shape.F) ~3 mm içeride. Cam sınırı (önden, x,z):
# body_layout.HEADLAMP; x 0.330–0.764, y 1.737–2.014, z 0.6465–0.7796. Ünite camın arkasına oturur.
XI, XO = 0.345, 0.755    # ünite iç/dış x (cam sınırının içinde)
_FY = {}


def F(x, z):
    """Cam iç yüzünün ~3 mm arkası (y). Kabuk ön yüzeyi - 0.006."""
    k = (round(abs(x), 4), round(z, 4))
    if k not in _FY:
        _FY[k] = skin_y_front(abs(x), z) - 0.006
    return _FY[k]


def _pl(pts, x):
    x = abs(x)
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        if x <= x1:
            t = max(0.0, (x - x0) / (x1 - x0)); return z0 + (z1 - z0) * t
    return pts[-1][1]


def ZT(x):   # ünite üst kenarı: cam üst kenarı - 4 mm
    return _pl([(0.345, 0.696), (0.36, 0.712), (0.42, 0.740), (0.50, 0.758), (0.60, 0.768), (0.70, 0.774),
                (0.72, 0.772), (0.745, 0.755), (0.755, 0.742)], x)


def ZB(x):   # ünite alt kenarı: cam alt kenarı (tampon üstü) + 4 mm
    return _pl([(0.345, 0.666), (0.42, 0.656), (0.56, 0.652), (0.70, 0.656), (0.755, 0.664)], x)


def DEPTH(x):
    return 0.15 - 0.05 * (abs(x) - XI) / (XO - XI)


def back_y(x, z):
    return F(x, z) - DEPTH(x)


def surf_pt(x, z, d):
    """Cam yüzeyinde (x,z) noktasının kabuk normali boyunca d kadar içerisi + dışa normal."""
    p = Vector((x, skin_y_front(abs(x), z) if x >= 0 else skin_y_front(-x, z), z))
    n = skin_normal(tuple(p))
    return p - n * d, n


def housing_mesh(name, s, col, inset=0.014, mat="black_plastic"):
    nx, nz = 18, 7
    verts = []
    for side_i, back in enumerate((False, True)):
        for i in range(nx + 1):
            x = XI + (XO - XI) * i / nx
            zt, zb = ZT(x), ZB(x)
            for j in range(nz + 1):
                z = zb + (zt - zb) * j / nz
                if back:
                    zc = (zb + zt) / 2; zz = zc + (z - zc) * 0.82
                    y = F(x, z) - DEPTH(x)
                    verts.append((s * x, y, zz))
                else:
                    verts.append(tuple(surf_pt(s * x, z, inset)[0]))
    def idx(b, i, j): return b * (nx + 1) * (nz + 1) + i * (nz + 1) + j
    faces = []
    for b in (0, 1):
        for i in range(nx):
            for j in range(nz):
                faces.append((idx(b, i, j), idx(b, i + 1, j), idx(b, i + 1, j + 1), idx(b, i, j + 1)))
    for i in range(nx):
        faces.append((idx(0, i, 0), idx(0, i + 1, 0), idx(1, i + 1, 0), idx(1, i, 0)))
        faces.append((idx(0, i, nz), idx(1, i, nz), idx(1, i + 1, nz), idx(0, i + 1, nz)))
    for j in range(nz):
        faces.append((idx(0, 0, j), idx(1, 0, j), idx(1, 0, j + 1), idx(0, 0, j + 1)))
        faces.append((idx(0, nx, j), idx(0, nx, j + 1), idx(1, nx, j + 1), idx(1, nx, j)))
    o = mesh_obj(name, verts, faces, mat, col)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data); bm.free()
    return o


def ring_clip(name, center, r, axis, col):
    c = Vector(center); a = Vector(axis).normalized()
    t = a.orthogonal().normalized(); b = a.cross(t)
    pts = [c + (t * math.cos(k) + b * math.sin(k)) * r for k in (math.radians(d) for d in range(-120, 121, 30))]
    pts = [c - a * 0.012 + (pts[0] - c)] + pts + [c - a * 0.012 + (pts[-1] - c)]
    return sweep(name, pts, 0.0009, "steel", col, segs=5, n=3)


def build_lamp(col, sname, s):
    hs = housing_mesh(f"hl_housing_{sname}", s, col)
    objs = [hs]
    LOW = (s * 0.635, 0.722); HIGH = (s * 0.50, 0.712); SIDE = (s * 0.585, 0.690); IND = (s * 0.725, 0.705)
    lamps = {}
    for key, (x, z), r in (("low", LOW, 0.046), ("high", HIGH, 0.040), ("indicator", IND, 0.024)):
        c, n = surf_pt(x, z, 0.0115)      # yansıtıcı cama paralel (kabuk normali), gövde ön yüzünün 2.5 mm önünde
        objs.append(cyl_ax(f"hl_refl_{key}_{sname}", r, 0.003, tuple(c), tuple(n), "reflector", col, 32))
        lamps[key] = (x, z, r)
    # tutucu kapak boyunları (gövdenin arkasında)
    for key, (x, z), r in (("low", LOW, 0.036), ("high", HIGH, 0.032)):
        yb = back_y(x, z)
        objs.append(cyl_ax(f"hl_neck_{key}_{sname}", r + 0.004, 0.02, (x, yb - 0.004, z), (0, 1, 0), "black_plastic", col, 28))
    # montaj kulakları
    tabs = [(s * 0.45, 0.69), (s * 0.62, 0.72), (s * 0.74, 0.70)]
    for i, (x, z) in enumerate(tabs):
        objs.append(box(f"hl_tab_{i}_{sname}", (0.03, 0.012, 0.03), (x, back_y(x, z) - 0.004, z), "black_plastic", col))
    hl = part_mesh(f"part_headlamp_{sname}", objs, col)
    conform(hl, 0.004, max_edge=0.015)
    for i, (x, z) in enumerate(tabs):
        fastener(f"fastener_headlamp_{sname}_{i+1}", hl, (x, back_y(x, z) - 0.01, z), (0, -1, 0), col=col)

    # yanabilen ışık diskleri (web yakar)
    for key, mat in (("low", "emissive_white"), ("high", "emissive_white"), ("indicator", "emissive_amber")):
        x, z, r = lamps[key]
        c, n = surf_pt(x, z, 0.0085)
        lname = f"lamp_indicator_front_{sname}" if key == "indicator" else f"lamp_headlamp_{sname}_{key}"
        lp = cyl_ax(lname, r * 0.8, 0.001, tuple(c), tuple(n), mat, col, 24)
        parent(lp, hl)
    c, n = surf_pt(SIDE[0], SIDE[1], 0.0085)
    lpS = cyl_ax(f"lamp_side_front_{sname}", 0.012, 0.001, tuple(c), tuple(n), "emissive_white", col, 16)
    parent(lpS, hl)

    # --- kısa far (H7) : tutucu kapak + ampul + yay klips + soket
    for key, (x, z), cap_r, btype in (("low", LOW, 0.036, "H7"), ("high", HIGH, 0.032, "H1")):
        yb = back_y(x, z) - 0.014
        capo = [cyl_ax(f"cap_{key}_{sname}_disc", cap_r, 0.014, (x, yb - 0.007, z), (0, 1, 0), "black_plastic", col, 28)]
        for k in range(4):
            a = math.radians(45 + 90 * k)
            capo.append(box(f"cap_{key}_{sname}_rib{k}", (0.006, 0.01, 0.02), (x + 0.018 * math.cos(a), yb - 0.016, z + 0.018 * math.sin(a)), "black_plastic", col))
        cap = part_mesh(f"part_headlamp_cap_{key}_{sname}", capo, col)
        set_origin(cap, (x, yb, z))
        parent(cap, hl)
        for k in range(2):
            a = math.radians(90 + 180 * k)
            clip(f"fastener_headlamp_cap_{key}_{sname}_{k+1}", cap,
                 (x + (cap_r + 0.004) * math.cos(a), yb + 0.004, z + (cap_r + 0.004) * math.sin(a)), (0.012, 0.006, 0.006), "black_plastic", col)
        # ampul: taban arkada (kapak içinde), cam öne
        bo = [cyl_ax(f"b_{key}_{sname}_flange", 0.0135, 0.004, (x, yb + 0.012, z), (0, 1, 0), "zinc" if btype == "H1" else "black_plastic", col, 20),
              cyl_ax(f"b_{key}_{sname}_base", 0.0075, 0.02, (x, yb + 0.004, z), (0, 1, 0), "zinc", col, 16),
              cyl_ax(f"b_{key}_{sname}_glass", 0.0055, 0.026, (x, yb + 0.027, z), (0, 1, 0), "bulb_glass", col, 16),
              sphere(f"b_{key}_{sname}_tip", 0.0055, (x, yb + 0.040, z), "chrome" if key == "low" else "bulb_glass", col, 12),
              sweep(f"b_{key}_{sname}_filament", [(x, yb + 0.020, z), (x, yb + 0.034, z)], 0.0009, "copper", col, segs=5, n=1)]
        bulb = part_mesh(f"part_bulb_{key}_{sname}", bo, col)
        set_origin(bulb, (x, yb + 0.012, z))
        parent(bulb, cap)
        sp = ring_clip(f"fastener_bulb_{key}_{sname}_1", (x, yb + 0.016, z), 0.0145, (0, 1, 0), col)
        parent(sp, bulb)
        anc(f"headlamp_{sname}", f"{key}_beam", (x, yb + 0.027, z), col, bulb)
        # soket (fiş) + kablolar
        po = [box(f"plug_{key}_{sname}_body", (0.022, 0.024, 0.016), (x, yb - 0.026, z - 0.004), "black_plastic", col),
              sweep(f"plug_{key}_{sname}_wire", [(x, yb - 0.038, z - 0.004), (x - s * 0.01, yb - 0.06, z - 0.03), (x - s * 0.04, yb - 0.07, z - 0.06)],
                    0.003, "wire_brown", col, segs=6)]
        plug = part_mesh(f"part_headlamp_plug_{key}_{sname}", po, col)
        parent(plug, cap)
        anc(f"headlamp_{sname}", f"{key}_plug", (x, yb - 0.038, z - 0.004), col, plug)

    # park lambası (W5W) ve sinyal (PY21W): döner duy + ampul
    for key, (x, z), btype, gmat, hr in (("side", SIDE, "W5W", "bulb_glass", 0.011), ("indicator", IND, "PY21W", "lens_amber", 0.016)):
        yb = back_y(x, z) - 0.004
        ho = [cyl_ax(f"h_{key}_{sname}_body", hr, 0.02, (x, yb - 0.01, z), (0, 1, 0), "black_plastic", col, 16),
              box(f"h_{key}_{sname}_wing", (hr * 2.6, 0.006, 0.006), (x, yb - 0.017, z), "black_plastic", col)]
        holder = part_mesh(f"part_bulb_holder_{key}_{sname}", ho, col)
        set_origin(holder, (x, yb, z))
        parent(holder, hl)
        if btype == "W5W":
            bo = [box(f"b_{key}_{sname}_wedge", (0.008, 0.006, 0.003), (x, yb + 0.004, z), "bulb_glass", col),
                  cyl_ax(f"b_{key}_{sname}_glass", 0.0045, 0.012, (x, yb + 0.013, z), (0, 1, 0), "bulb_glass", col, 12)]
        else:
            bo = [cyl_ax(f"b_{key}_{sname}_base", 0.0075, 0.014, (x, yb + 0.004, z), (0, 1, 0), "zinc", col, 14),
                  cyl_ax(f"b_{key}_{sname}_glass", 0.0125, 0.024, (x, yb + 0.022, z), (0, 1, 0), gmat, col, 18)]
        bulb = part_mesh(f"part_bulb_{key}_{sname}", bo, col)
        parent(bulb, holder)
        anc(f"headlamp_{sname}", "side_light" if key == "side" else "indicator", (x, yb + 0.012, z), col, bulb)

    # far yükseklik ayar motoru
    mx, mz = s * 0.56, 0.680
    myb = back_y(mx, mz)
    mo = [cyl_ax(f"m_{sname}_body", 0.019, 0.045, (mx, myb - 0.022, mz), (0, 1, 0), "black_plastic", col, 18),
          box(f"m_{sname}_conn", (0.016, 0.014, 0.012), (mx, myb - 0.05, mz + 0.008), "black_plastic", col)]
    mot = part_mesh(f"part_headlamp_motor_{sname}", mo, col)
    parent(mot, hl)
    fastener(f"fastener_headlamp_motor_{sname}_1", mot, (mx + 0.02, myb - 0.004, mz), (0, -1, 0), d=0.005, head=0.008, col=col)
    anc(f"headlamp_{sname}", "range_motor", (mx, myb - 0.056, mz + 0.008), col, mot)
    anc(f"headlamp_{sname}", "gnd", (s * 0.57, back_y(s * 0.57, 0.70) - 0.08, 0.66), col, hl)
    anc(f"headlamp_{sname}", "connector", (s * 0.57, back_y(s * 0.57, 0.70) - 0.08, 0.66), col, hl)


def build(col):
    build_lamp(col, "left", -1)
    build_lamp(col, "right", 1)

"""Ajan B1: Z16XE motoru + yakıt sistemi -> app/public/models/engine.glb
Çalıştır: /Applications/Blender.app/Contents/MacOS/Blender --background --python blender/engine_build.py
Koordinatlar: docs/05-mimari.md §1 (Blender, metre). Yerleşim: §5.
"""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *          # noqa
import bpy, bmesh
from mathutils import Vector, Matrix

PI = math.pi
RX = (0, PI / 2, 0)      # silindir ekseni Z -> X
RY = (PI / 2, 0, 0)      # silindir ekseni Z -> Y

PALETTE.update({
    "ceramic_white": ((0.88, 0.87, 0.84), 0.0, 0.35),
    "exhaust_steel": ((0.33, 0.30, 0.28), 0.85, 0.55),
    "heat_shield":   ((0.38, 0.38, 0.37), 0.8, 0.45),   # denetim 08: preslenmiş sac, tozlu ama parlak (foto 4602)
    "tank_black":    ((0.045, 0.045, 0.05), 0.0, 0.7),
    "fuel_line":     ((0.06, 0.06, 0.065), 0.0, 0.5),
    "connector_grey": ((0.30, 0.31, 0.32), 0.0, 0.55),
    "cam_cover":     ((0.24, 0.24, 0.235), 0.3, 0.75),  # denetim 08 B4: mat, tozlu, orta-koyu gri döküm (foto 4602/4604)
    "brass":         ((0.75, 0.6, 0.25), 1.0, 0.35),
    "ecu_alu":       ((0.45, 0.46, 0.47), 0.85, 0.45),
})

reset_scene()
COL = new_collection("engine")

# ------------------------------------------------------------- yardımcılar
def attach(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw
    return child


def mesh_obj(name, verts, faces, mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new(name, me)
    COL.objects.link(o)
    if mat: set_mat(o, mat)
    for p in me.polygons: p.use_smooth = smooth
    return o


def hull2d(pts):
    pts = sorted(set((round(a, 6), round(b, 6)) for a, b in pts))
    if len(pts) < 3: return pts
    def cross(o, a, b): return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]          # CCW


def circ(c, r, n=40):
    return [(c[0] + r*math.cos(2*PI*i/n), c[1] + r*math.sin(2*PI*i/n)) for i in range(n)]


def extrude_x(name, prof, x0, x1, mat):
    n = len(prof)
    v = [(x0, a, b) for a, b in prof] + [(x1, a, b) for a, b in prof]
    f = [list(range(n)), list(range(2*n-1, n-1, -1))] + \
        [[i, (i+1) % n, n+(i+1) % n, n+i] for i in range(n)]
    return mesh_obj(name, v, f, mat)


def belt(name, circles, x0, x1, thick, mat="rubber"):
    """Kasnakları saran düz kayış (iç yüzey = dışbükey zarf)."""
    pts = hull2d(sum([circ(c, r, 72) for c, r in circles], []))
    n = len(pts); V = []; F = []
    for i in range(n):
        a, b = pts[i-1], pts[(i+1) % n]
        ty, tz = b[0]-a[0], b[1]-a[1]; L = math.hypot(ty, tz) or 1
        ny, nz = tz/L, -ty/L
        y, z = pts[i]
        V += [(x0, y, z), (x1, y, z), (x1, y+ny*thick, z+nz*thick), (x0, y+ny*thick, z+nz*thick)]
    for i in range(n):
        j = (i+1) % n
        for k in range(4):
            F.append([4*i+k, 4*i+(k+1) % 4, 4*j+(k+1) % 4, 4*j+k])
    return mesh_obj(name, V, F, mat, smooth=True)


def xcyl(name, y, z, r, x0, x1, mat, verts=32, bevel=0.0):
    return cyl(name, r, abs(x1-x0), ((x0+x1)/2, y, z), mat, COL, rot=RX, verts=verts, bevel=bevel)


def ycyl(name, x, z, r, y0, y1, mat, verts=32):
    return cyl(name, r, abs(y1-y0), (x, (y0+y1)/2, z), mat, COL, rot=RY, verts=verts)


def zcyl(name, x, y, r, z0, z1, mat, verts=32, bevel=0.0):
    return cyl(name, r, abs(z1-z0), (x, y, (z0+z1)/2), mat, COL, verts=verts, bevel=bevel)


def bx(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.0, rot=(0, 0, 0)):
    return box(name, (x1-x0, y1-y0, z1-z0), ((x0+x1)/2, (y0+y1)/2, (z0+z1)/2), mat, COL, rot=rot, bevel=bevel)


def rod(name, p0, p1, r, mat, verts=16):
    return cyl_between(name, p0, p1, r, mat, COL, verts=verts)


def hose(name, pts, r, mat="hose_black"):
    return tube(name, pts, r, mat, COL)


def part(name, objs):
    """Birden çok mesh -> tek part_ mesh'i (malzemeler korunur)."""
    if len(objs) == 1:
        o = objs[0]; o.name = name; o.data.name = name; return o
    return join(name, objs, COL)


ANCH = {}
def A(pid, port, loc, parent=None):
    e = anchor(pid, port, loc, COL)
    if parent is not None: attach(e, parent)
    ANCH[e.name] = [round(v, 4) for v in loc]
    return e


def F(pid, n, loc, axis, parent, d=0.008, head=0.013):
    b = bolt(f"fastener_{pid}_{n}", loc, axis, d=d, head=head, col=COL)
    attach(b, parent)
    return b


ROTS = {}
def rot_pivot(name, center, child_objs, ratio, axis=(-1, 0, 0)):
    e = group(name, child_objs, COL, pivot=center)
    e["axis"] = list(axis); e["ratio"] = ratio
    ROTS[name] = {"loc": [round(v, 4) for v in center], "axis": list(axis), "ratio": ratio}
    return e

# ------------------------------------------------------------- ana ölçüler
CY, CZ = 1.40, 0.38                     # krank ekseni (§5)
CYL = [0.200, 0.114, 0.028, -0.058]     # silindir 1..4 x (§5, 86 mm aralık)
DECK = 0.58
HEAD_Y0, HEAD_Y1 = 1.265, 1.52           # kafa arka (emme) / ön (egzoz) yüzü
PLUG_Y = 1.39
CAM_IN = (1.325, 0.785); CAM_EX = (1.455, 0.785)
XB0, XB1 = -0.14, 0.27                   # blok x sınırları (şanzıman / triger)
TB_X = 0.355                             # triger kayışı düzlemi
AUX_X = 0.426                            # aksesuar kayışı düzlemi

# ============================================================= MOTOR MEKANİĞİ
# --- silindir bloğu (dökme demir) + şanzıman flanşı
# şasi uyumu (docs/07 "Şasi uyumu düzeltmeleri"): sağ aks mili chassis.glb'de y≈1.29, z≈0.30'da (r≈0.045)
# bloğun arka-alt köşesinin altından geçer. Blok eteği arkada SKIRT_Y'den başlar (z < SKIRT_Z), mil
# bu basamağın altında kalır. Eski blok y 1.27/1.28'den başlıyordu.
SKIRT_Y, SKIRT_Z = 1.362, 0.372
blk = [bx("blk_main", XB0, XB1, 1.28, 1.51, SKIRT_Z, DECK, "cast_iron", bevel=0.006),
       bx("blk_lower", XB0, XB1, SKIRT_Y, 1.51, 0.30, SKIRT_Z + 0.01, "cast_iron", bevel=0.004),
       bx("blk_skirt", XB0, XB1, SKIRT_Y, 1.53, 0.255, 0.31, "cast_iron", bevel=0.004),
       bx("blk_flange", -0.152, XB0, 1.23, 1.57, SKIRT_Z, 0.57, "cast_iron", bevel=0.004),
       bx("blk_flange_lo", -0.152, XB0, SKIRT_Y, 1.57, 0.20, SKIRT_Z + 0.01, "cast_iron", bevel=0.004)]
for i, cx in enumerate(CYL):           # ön ve arka yüzde silindir çıkıntıları
    blk.append(xcyl(f"blk_rib_f{i}", 1.51, 0.44, 0.006, cx-0.03, cx+0.03, "cast_iron"))
    blk.append(zcyl(f"blk_bulge_f{i}", cx, 1.505, 0.035, 0.34, 0.56, "cast_iron", verts=24))
    blk.append(zcyl(f"blk_bulge_r{i}", cx, 1.285, 0.035, SKIRT_Z, 0.56, "cast_iron", verts=24))
block = part("part_engine_block", blk)
A("engine", "gnd_strap", (-0.13, 1.53, 0.50), block)
A("engine_block", "main_gallery", (0.07, 1.30, 0.40), block)
A("engine_block", "coolant_jacket", (0.07, 1.40, 0.50), block)

# --- yağ karteri (klimalı modelde alüminyum, şanzıman flanşlı)
# şasi uyumu: karter de eteğe uyar (arka kenarı SKIRT_Y); aks mili karterin arkasından geçer
pan = [bx("pan_upper", XB0, XB1, SKIRT_Y, 1.53, 0.215, 0.258, "cast_alu", bevel=0.006),
       bx("pan_flange", -0.152, XB0, SKIRT_Y, 1.55, 0.20, 0.26, "cast_alu"),
       bx("pan_well", -0.08, 0.20, SKIRT_Y + 0.01, 1.50, 0.20, 0.23, "cast_alu", bevel=0.008)]
for i in range(6):
    pan.append(bx(f"pan_rib{i}", -0.06+i*0.05, -0.054+i*0.05, SKIRT_Y + 0.01, 1.50, 0.198, 0.215, "cast_alu"))
pan.append(ycyl("pan_drain", 0.06, 0.208, 0.009, 1.50, 1.515, "steel", verts=6))
oil_pan = part("part_oil_pan", pan)
A("oil_sump", "pickup", (0.06, 1.40, 0.215), oil_pan)

# --- yağ pompası (triger tarafı ön kapak, krank tahrikli)
# şasi uyumu: pompa gövdesinin arka-alt köşesi aks milinin geçtiği yerden kesildi (eski y 1.31, z 0.25'ten)
op = [bx("op_body", XB1, 0.325, 1.31, 1.50, SKIRT_Z, 0.47, "cast_alu", bevel=0.01),
      bx("op_body_lo", XB1, 0.325, SKIRT_Y, 1.50, 0.25, SKIRT_Z + 0.01, "cast_alu", bevel=0.006),
      xcyl("op_seal", CY, CZ, 0.03, 0.32, 0.335, "rubber")]
oil_pump = part("part_oil_pump", op)
A("oil_pump", "in", (0.29, 1.40, 0.27), oil_pump)
A("oil_pump", "out", (0.30, 1.47, 0.40), oil_pump)

ops_ = [ycyl("ops_hex", 0.30, 0.30, 0.011, 1.50, 1.515, "steel", verts=6),
        ycyl("ops_body", 0.30, 0.30, 0.008, 1.515, 1.54, "black_plastic")]
oil_ps = part("part_oil_pressure_switch", ops_)
A("oil_pressure_switch", "conn", (0.30, 1.542, 0.30), oil_ps)

# --- yağ filtresi (Mann W 712/75), ön, krank kasnağına yakın
fdir = Vector((0, 0.88, -0.47)).normalized()
f0 = Vector((0.14, 1.53, 0.33))
of = [rod("of_can", f0 + fdir*0.006, f0 + fdir*0.082, 0.038, "label_red", verts=32),
      rod("of_base", f0, f0 + fdir*0.008, 0.034, "steel", verts=32),
      bx("of_boss", 0.10, 0.18, 1.50, 1.535, 0.29, 0.37, "cast_alu", bevel=0.005)]
oil_filter = part("part_oil_filter", of)
A("oil_filter", "in", tuple(f0 + Vector((0, 0, 0.02))), oil_filter)
A("oil_filter", "out", tuple(f0), oil_filter)
F("oil_filter", 1, tuple(f0 + fdir*0.082), tuple(fdir), oil_filter, d=0.02, head=0.024)   # filtre ucundaki anahtar altıgeni

# --- silindir kapağı (alüminyum)
hd = [bx("head_main", XB0-0.01, 0.30, HEAD_Y0, HEAD_Y1, DECK, 0.72, "cast_alu", bevel=0.006),
      bx("head_gasket", XB0, XB1, 1.275, 1.515, DECK-0.003, DECK+0.003, "steel")]
head = part("part_cylinder_head", hd)
A("cylinder_head", "oil_feed", (0.07, 1.39, 0.72), head)
A("engine", "gnd_e2", (-0.15, 1.45, 0.69), head)
A("camshaft_intake", "oil", (0.07, CAM_IN[0], CAM_IN[1]), head)
A("camshaft_exhaust", "oil", (0.07, CAM_EX[0], CAM_EX[1]), head)
for i, cx in enumerate(CYL):
    A(f"intake_port_{i+1}", "valve", (cx, 1.31, 0.62), head)
    A(f"exhaust_port_{i+1}", "valve", (cx, 1.47, 0.62), head)

# --- kam kapakları (iki ayrı alüminyum kapak, "ECOTEC")
cci = [bx("cci_base", -0.145, 0.30, 1.275, 1.372, 0.72, 0.85, "cam_cover", bevel=0.012),
       bx("cci_top", -0.13, 0.285, 1.285, 1.362, 0.85, 0.866, "cam_cover", bevel=0.005)]
# denetim 08 B4: kutu gibi enine nervürler kaldırıldı. Gerçek kapak düz üstlü; ön (kaset tarafı) kenarında
# dört yuvarlak cıvata çıkıntısı var (foto 4602: x ≈ -0.10, 0.0, 0.10, 0.20)
cci.append(bx("cci_bead", -0.125, 0.28, 1.287, 1.36, 0.866, 0.870, "cam_cover", bevel=0.002))
for i, bxx in enumerate((-0.10, 0.0, 0.10, 0.20)):
    cci.append(zcyl(f"cci_fboss{i}", bxx, 1.364, 0.013, 0.79, 0.868, "cam_cover", verts=20, bevel=0.002))
for i, cx in enumerate(CYL):
    cci.append(zcyl(f"cci_boss{i}", cx-0.043, 1.29, 0.007, 0.86, 0.872, "cam_cover", verts=12))
cam_cover_in = part("part_cam_cover_intake", cci)
A("cylinder_head_cover", "breather", (0.22, 1.30, 0.874), cam_cover_in)

cce = [bx("cce_base", -0.145, 0.30, 1.408, 1.505, 0.72, 0.80, "cam_cover", bevel=0.01),
       xcyl("cce_round", 1.4565, 0.818, 0.048, -0.145, 0.30, "cam_cover", verts=40),
       zcyl("cce_neck", 0.24, 1.458, 0.026, 0.84, 0.878, "cam_cover", verts=32)]
# denetim 08 B4: halka nervürler kaldırıldı (gerçek egzoz kam kapağı düz, yuvarlak sırtlı; foto 4602)
cce.append(xcyl("cce_endcap_l", 1.4565, 0.818, 0.050, -0.147, -0.139, "cam_cover", verts=40))
cce.append(xcyl("cce_endcap_r", 1.4565, 0.818, 0.050, 0.294, 0.302, "cam_cover", verts=40))
cam_cover_ex = part("part_cam_cover_exhaust", cce)
for n, (o, xs) in enumerate([(cam_cover_in, (-0.12, 0.08, 0.28)), (cam_cover_ex, (-0.12, 0.08, 0.20))]):
    pid = "cam_cover_intake" if n == 0 else "cam_cover_exhaust"
    yb = 1.29 if n == 0 else 1.50
    for k, x in enumerate(xs):
        F(pid, k+1, (x, yb, 0.80 if n == 0 else 0.79), (0, -1 if n == 0 else 1, 0), o, d=0.006, head=0.01)

# --- yağ doldurma kapağı (sarı)
ocap = [zcyl("ocap_body", 0.24, 1.458, 0.034, 0.876, 0.90, "yellow_cap", verts=40, bevel=0.003),
        bx("ocap_grip", 0.215, 0.265, 1.452, 1.464, 0.90, 0.907, "yellow_cap", bevel=0.003)]   # gövde v2: kaput altında kalsın
oil_cap = part("part_oil_filler_cap", ocap)

# --- yağ çubuğu (sarı tutamak) + borusu: şanzıman tarafı ön
dtube = hose("dip_tube", [(-0.112, 1.545, 0.34), (-0.118, 1.57, 0.45), (-0.12, 1.575, 0.62), (-0.12, 1.57, 0.745)], 0.006, "steel")
dhand = [dtube,
         zcyl("dip_ring", -0.12, 1.57, 0.012, 0.745, 0.758, "yellow_cap", verts=20),
         bx("dip_handle", -0.135, -0.105, 1.564, 1.576, 0.756, 0.79, "yellow_cap", bevel=0.004)]
dipstick = part("part_dipstick", dhand)

# --- krank kasnağı (aksesuar), krank dişlisi (triger)
crank_p = [xcyl("cp_rim", CY, CZ, 0.068, AUX_X-0.013, AUX_X+0.013, "cast_iron", verts=48),
           xcyl("cp_hub", CY, CZ, 0.03, 0.335, AUX_X, "steel", verts=32),
           xcyl("cp_damper", CY, CZ, 0.06, AUX_X-0.02, AUX_X-0.013, "rubber", verts=48),
           xcyl("cp_bolt", CY, CZ, 0.011, AUX_X+0.013, AUX_X+0.022, "steel", verts=6)]
for k in range(4):                        # krank sensörü için tetik dişleri izlenimi
    a = k*PI/2 + PI/4
    crank_p.append(xcyl(f"cp_hole{k}", CY+0.042*math.cos(a), CZ+0.042*math.sin(a), 0.01, AUX_X+0.012, AUX_X+0.0135, "rubber", verts=16))
crank_pulley = part("part_crank_pulley", crank_p)
crank_spr = xcyl("crank_sprocket", CY, CZ, 0.032, TB_X-0.012, TB_X+0.012, "steel", verts=44)
rot_pivot("rot_crank_pulley", (AUX_X, CY, CZ), [crank_pulley, crank_spr], 1.0)

# --- triger: eksantrik dişlileri, gergi, avara, devirdaim
def toothed(name, c, r, mat="steel"):
    objs = [xcyl(name+"_disc", c[0], c[1], r, TB_X-0.012, TB_X+0.012, mat, verts=48),
            xcyl(name+"_hub", c[0], c[1], r*0.35, TB_X-0.02, TB_X+0.016, "steel", verts=24)]
    for k in range(6):
        a = k*PI/3
        objs.append(xcyl(f"{name}_hole{k}", c[0]+r*0.62*math.cos(a), c[1]+r*0.62*math.sin(a), r*0.16, TB_X+0.011, TB_X+0.0125, "cast_iron", verts=16))
    return part(name, objs)

cpi = toothed("part_cam_pulley_intake", CAM_IN, 0.062)
cpe = toothed("part_cam_pulley_exhaust", CAM_EX, 0.062)
rot_pivot("rot_cam_pulley_intake", (TB_X, *CAM_IN), [cpi], 0.5)
rot_pivot("rot_cam_pulley_exhaust", (TB_X, *CAM_EX), [cpe], 0.5)

WP_C, WP_R = (1.27, 0.50), 0.032
TEN_C, TEN_R = (1.262, 0.645), 0.03
IDL_C, IDL_R = (1.50, 0.56), 0.028

wp = [xcyl("wp_body", WP_C[0], WP_C[1], 0.042, 0.272, 0.338, "cast_alu", verts=32),
      bx("wp_flange", 0.272, 0.285, 1.225, 1.315, 0.45, 0.55, "cast_alu", bevel=0.004),
      ycyl("wp_inlet", 0.30, 0.47, 0.016, 1.20, 1.235, "cast_alu")]
water_pump = part("part_water_pump", wp)
wpp = xcyl("water_pump_pulley", WP_C[0], WP_C[1], WP_R, TB_X-0.012, TB_X+0.012, "steel", verts=40)
rot_pivot("rot_water_pump_pulley", (TB_X, *WP_C), [wpp], round(0.032/WP_R, 3))
A("water_pump", "in", (0.30, 1.20, 0.47), water_pump)
A("water_pump", "out", (0.272, 1.29, 0.52), water_pump)

ten = [xcyl("ten_roller", TEN_C[0], TEN_C[1], TEN_R, TB_X-0.012, TB_X+0.012, "steel", verts=32),
       bx("ten_arm", 0.338, 0.345, TEN_C[0]-0.01, TEN_C[0]+0.03, TEN_C[1]-0.06, TEN_C[1]+0.01, "cast_alu", bevel=0.003)]
tensioner = part("part_timing_belt_tensioner", ten)
rot_pivot("rot_timing_tensioner", (TB_X, *TEN_C), [tensioner], round(0.032/TEN_R, 3))
idl = xcyl("part_timing_belt_idler", IDL_C[0], IDL_C[1], IDL_R, TB_X-0.012, TB_X+0.012, "steel", verts=32)
rot_pivot("rot_timing_idler", (TB_X, *IDL_C), [idl], round(0.032/IDL_R, 3))

tbelt = belt("part_timing_belt", [((CY, CZ), 0.032), (CAM_IN, 0.062), (CAM_EX, 0.062),
                                 (WP_C, WP_R), (TEN_C, TEN_R), (IDL_C, IDL_R)],
             TB_X-0.0115, TB_X+0.0115, 0.004)

# arka triger plakası
rear_plate_prof = hull2d(sum([circ(CAM_IN, 0.07, 24), circ(CAM_EX, 0.07, 24), circ((CY, CZ), 0.05, 24), circ(WP_C, 0.045, 24)], []))
rplate = extrude_x("timing_rear_plate", rear_plate_prof, 0.330, 0.336, "black_plastic")

# kam sensörü (eksantrik konum), triger tarafı egzoz kamı ucunda
cams = [bx("cams_body", 0.30, 0.33, 1.505, 1.53, 0.80, 0.83, "black_plastic", bevel=0.003),
        bx("cams_conn", 0.305, 0.325, 1.53, 1.55, 0.805, 0.825, "connector_grey")]
cam_sensor = part("part_cam_sensor", cams)
A("cam_sensor", "conn", (0.315, 1.55, 0.815), cam_sensor)

# triger kapakları (üst / alt)
up_prof = hull2d(sum([circ(CAM_IN, 0.076, 32), circ(CAM_EX, 0.076, 32)], []) + [(1.245, 0.655), (1.535, 0.655)])
uc = [extrude_x("tcu_shell", up_prof, 0.336, 0.402, "black_plastic")]
for k in range(3):
    uc.append(bx(f"tcu_rib{k}", 0.402, 0.405, 1.27+k*0.1, 1.28+k*0.1, 0.70, 0.84, "black_plastic"))
timing_cover_up = part("part_timing_cover_upper", uc)
for k, (y, z) in enumerate([(1.26, 0.70), (1.52, 0.70), (1.39, 0.855)]):
    F("timing_cover_upper", k+1, (0.402, y, z), (1, 0, 0), timing_cover_up, d=0.006, head=0.01)
lo_prof = hull2d(sum([circ((CY, CZ), 0.048, 32), circ(WP_C, 0.05, 32), circ(IDL_C, 0.042, 32), circ(TEN_C, 0.04, 32)], []) + [(1.225, 0.655), (1.54, 0.655)])
lc = [extrude_x("tcl_shell", lo_prof, 0.336, 0.402, "black_plastic")]
timing_cover_lo = part("part_timing_cover_lower", lc)
# Not: kapaklar kasnakları gizler; web kapakları saydam yapabilir.

# --- aksesuar kayışı: krank, klima kompresörü, alternatör, gergi
AC_C, AC_R = (1.60, 0.22), 0.058
ALT_C, ALT_R = (1.66, 0.42), 0.028
ATN_C, ATN_R = (1.55, 0.53), 0.032

alt = [xcyl("alt_body", ALT_C[0], ALT_C[1], 0.063, 0.25, 0.392, "cast_alu", verts=40),
       xcyl("alt_rear", ALT_C[0], ALT_C[1], 0.055, 0.238, 0.25, "black_plastic", verts=40),
       xcyl("alt_shaft", ALT_C[0], ALT_C[1], 0.008, 0.392, AUX_X, "steel", verts=12)]
for k in range(10):                        # soğutma yarıkları
    a = k*2*PI/10
    alt.append(xcyl(f"alt_fin{k}", ALT_C[0]+0.064*math.cos(a), ALT_C[1]+0.064*math.sin(a), 0.004, 0.33, 0.39, "cast_alu", verts=8))
alt.append(bx("alt_lug_top", 0.27, 0.33, ALT_C[0]-0.012, ALT_C[0]+0.012, ALT_C[1]+0.055, ALT_C[1]+0.085, "cast_alu"))
alt.append(bx("alt_lug_bot", 0.27, 0.33, ALT_C[0]-0.012, ALT_C[0]+0.012, ALT_C[1]-0.085, ALT_C[1]-0.055, "cast_alu"))
alt.append(xcyl("alt_bplus", ALT_C[0]+0.02, ALT_C[1]+0.02, 0.005, 0.226, 0.238, "copper", verts=6))
alternator = part("part_alternator", alt)
altp = [xcyl("altp_disc", ALT_C[0], ALT_C[1], ALT_R, AUX_X-0.012, AUX_X+0.012, "steel", verts=32),
        xcyl("altp_nut", ALT_C[0], ALT_C[1], 0.01, AUX_X+0.012, AUX_X+0.02, "steel", verts=6)]
alt_pulley = part("alternator_pulley", altp)
rot_pivot("rot_alternator_pulley", (AUX_X, *ALT_C), [alt_pulley], round(0.068/ALT_R, 3))
A("alternator", "b_plus", (0.226, ALT_C[0]+0.02, ALT_C[1]+0.02), alternator)
A("alternator", "d_plus", (0.236, ALT_C[0]-0.02, ALT_C[1]+0.03), alternator)
A("alternator", "gnd", (0.30, ALT_C[0], ALT_C[1]-0.085), alternator)
F("alternator", 1, (0.335, ALT_C[0], ALT_C[1]+0.07), (1, 0, 0), alternator, d=0.01, head=0.016)
F("alternator", 2, (0.335, ALT_C[0], ALT_C[1]-0.07), (1, 0, 0), alternator, d=0.01, head=0.016)

abr = [bx("abr_plate", 0.22, 0.27, 1.505, 1.60, 0.27, 0.56, "cast_alu", bevel=0.006),
       bx("abr_arm_top", 0.26, 0.33, 1.56, 1.66, 0.475, 0.51, "cast_alu", bevel=0.004),
       bx("abr_arm_bot", 0.26, 0.33, 1.56, 1.66, 0.33, 0.365, "cast_alu", bevel=0.004),
       bx("abr_ten_mount", 0.33, 0.40, 1.53, 1.57, 0.50, 0.56, "cast_alu", bevel=0.004)]
alt_bracket = part("part_alternator_bracket", abr)

acc = [xcyl("ac_body", AC_C[0], AC_C[1], 0.06, 0.20, 0.395, "cast_alu", verts=40),
       xcyl("ac_clutch", AC_C[0], AC_C[1], 0.05, 0.395, 0.405, "steel", verts=40),
       bx("ac_ports", 0.24, 0.30, AC_C[0]-0.02, AC_C[0]+0.02, AC_C[1]+0.055, AC_C[1]+0.08, "cast_alu"),
       bx("ac_mount", 0.21, 0.27, 1.50, 1.56, 0.17, 0.27, "cast_alu")]
ac_comp = part("part_ac_compressor", acc)
acp = xcyl("ac_compressor_pulley", AC_C[0], AC_C[1], AC_R, AUX_X-0.012, AUX_X+0.012, "steel", verts=40)
rot_pivot("rot_ac_compressor_pulley", (AUX_X, *AC_C), [acp], round(0.068/AC_R, 3))
A("ac_compressor", "clutch", (0.27, AC_C[0], AC_C[1]+0.08), ac_comp)
A("ac_compressor", "suction", (0.25, AC_C[0], AC_C[1]+0.08), ac_comp)
A("ac_compressor", "discharge", (0.29, AC_C[0], AC_C[1]+0.08), ac_comp)

atn = [xcyl("atn_roller", ATN_C[0], ATN_C[1], ATN_R, AUX_X-0.012, AUX_X+0.012, "steel", verts=32),
       bx("atn_arm", 0.40, 0.413, ATN_C[0]-0.012, ATN_C[0]+0.012, ATN_C[1]-0.01, ATN_C[1]+0.06, "cast_alu", bevel=0.003)]
aux_ten = part("part_aux_belt_tensioner", atn)
rot_pivot("rot_aux_belt_tensioner", (AUX_X, *ATN_C), [aux_ten], round(0.068/ATN_R, 3))
aux_belt = belt("part_aux_belt", [((CY, CZ), 0.068), (AC_C, AC_R), (ALT_C, ALT_R), (ATN_C, ATN_R)],
                AUX_X-0.0105, AUX_X+0.0105, 0.005)

# --- marş motoru: arka, şanzıman tarafı, emme manifoldunun altında
st = [xcyl("st_body", 1.215, 0.36, 0.042, -0.10, 0.065, "black_plastic", verts=32),
      xcyl("st_endcap", 1.215, 0.36, 0.036, 0.065, 0.08, "steel", verts=32),
      xcyl("st_nose", 1.215, 0.36, 0.03, -0.152, -0.10, "cast_alu", verts=32),
      xcyl("st_solenoid", 1.215, 0.428, 0.024, -0.095, 0.005, "steel", verts=24),
      xcyl("st_term30", 1.205, 0.452, 0.004, 0.003, 0.016, "copper", verts=6),
      xcyl("st_term50", 1.230, 0.445, 0.003, 0.003, 0.014, "brass", verts=6)]
starter = part("part_starter", st)
A("starter", "b_plus", (0.016, 1.205, 0.452), starter)
A("starter", "solenoid", (0.014, 1.230, 0.445), starter)
A("starter", "gnd", (-0.14, 1.215, 0.36), starter)

# --- vuruntu sensörü (blok arkası, marşın üstü)
ks = [ycyl("ks_body", 0.07, 0.45, 0.016, 1.262, 1.28, "black_plastic"),
      bx("ks_tab", 0.075, 0.10, 1.262, 1.272, 0.44, 0.46, "black_plastic")]
knock = part("part_knock_sensor", ks)
F("knock_sensor", 1, (0.07, 1.262, 0.45), (0, -1, 0), knock)
A("knock_sensor", "conn", (0.10, 1.267, 0.45), knock)

# --- krank konum sensörü (ön, krank kasnağı yanında)
csd = Vector((0, -0.7, 0.7)).normalized()
cs0 = Vector((0.405, 1.47, 0.295))
cs = [rod("cs_body", cs0, cs0 - csd*0.04, 0.009, "black_plastic"),
      bx("cs_bracket", 0.385, 0.41, 1.46, 1.50, 0.25, 0.27, "steel")]
crank_sensor = part("part_crank_sensor", cs)
A("crank_sensor", "conn", tuple(cs0 - csd*0.04), crank_sensor)

# ============================================================= ATEŞLEME
# --- ateşleme kaseti (DIS): kam kapakları arasında
dis = [bx("dis_body", -0.10, 0.28, 1.372, 1.408, 0.76, 0.862, "black_plastic", bevel=0.003),
       bx("dis_top", -0.105, 0.285, 1.352, 1.428, 0.858, 0.902, "black_plastic", bevel=0.006),
       bx("dis_conn", -0.128, -0.103, 1.373, 1.407, 0.864, 0.896, "black_plastic", bevel=0.002),
       bx("dis_conn_lock", -0.132, -0.126, 1.38, 1.40, 0.872, 0.89, "connector_grey")]
for i in range(5):
    x = -0.07 + i*0.08
    dis.append(bx(f"dis_rib{i}", x-0.004, x+0.004, 1.356, 1.424, 0.902, 0.907, "black_plastic"))
for i, cx in enumerate(CYL):
    dis.append(zcyl(f"dis_boot{i}", cx, PLUG_Y, 0.012, 0.70, 0.765, "grey_plastic", verts=20))
    dis.append(zcyl(f"dis_lift{i}", cx + 0.043, PLUG_Y, 0.005, 0.902, 0.906, "steel", verts=12))   # M8 çekme delikleri
ign = part("part_ignition_module", dis)
A("ignition_module", "conn", (-0.13, 1.39, 0.88), ign)
A("ignition_module", "gnd_e3", (-0.10, 1.39, 0.88), ign)
for i, x in enumerate([-0.085, 0.07, 0.155, 0.27]):
    F("ignition_module", i+1, (x, 1.39 + (0.026 if i % 2 else -0.026), 0.902), (0, 0, 1), ign, d=0.006, head=0.011)

# --- bujiler
for i, cx in enumerate(CYL):
    sp = [zcyl(f"sp{i}_term", cx, PLUG_Y, 0.0035, 0.688, 0.70, "steel", verts=12),
          zcyl(f"sp{i}_ins", cx, PLUG_Y, 0.0055, 0.645, 0.688, "ceramic_white", verts=20),
          zcyl(f"sp{i}_hex", cx, PLUG_Y, 0.0095, 0.628, 0.645, "steel", verts=6),
          zcyl(f"sp{i}_thread", cx, PLUG_Y, 0.007, 0.601, 0.628, "steel", verts=16),
          zcyl(f"sp{i}_elec", cx, PLUG_Y, 0.0012, 0.595, 0.601, "steel", verts=8)]
    plug = part(f"part_spark_plug_{i+1}", sp)
    A(f"spark_plug_{i+1}", "tip", (cx, PLUG_Y, 0.596), plug)
    A(f"spark_plug_{i+1}", "top", (cx, PLUG_Y, 0.70), plug)
    F(f"spark_plug_{i+1}", 1, (cx, PLUG_Y, 0.628), (0, 0, 1), plug, d=0.014, head=0.019)  # 16 mm buji altıgeni

# ============================================================= SOĞUTMA
th = [bx("th_base", 0.248, 0.302, HEAD_Y1, 1.548, 0.62, 0.68, "cast_alu", bevel=0.005),
      ycyl("th_dome", 0.272, 0.65, 0.026, 1.540, 1.562, "cast_alu"),
      ycyl("th_outlet", 0.265, 0.65, 0.017, 1.555, 1.59, "cast_alu")]
thermo = part("part_thermostat_housing", th)
A("thermostat_housing", "in", (0.275, HEAD_Y1, 0.65), thermo)
A("thermostat_housing", "to_radiator", (0.265, 1.59, 0.65), thermo)
A("thermostat_housing", "to_heater", (0.30, 1.535, 0.63), thermo)
A("thermostat_housing", "bypass", (0.25, 1.535, 0.63), thermo)
for k, (x, z) in enumerate([(0.254, 0.672), (0.296, 0.672), (0.296, 0.628)]):
    F("thermostat_housing", k+1, (x, 1.548, z), (0, 1, 0), thermo, d=0.006, head=0.01)

ect = [zcyl("ect_hex", 0.292, 1.534, 0.009, 0.68, 0.69, "brass", verts=6),
       zcyl("ect_body", 0.292, 1.534, 0.007, 0.69, 0.712, "black_plastic", verts=16)]
ect_s = part("part_coolant_temp_sensor", ect)
A("coolant_temp_sensor", "conn", (0.292, 1.534, 0.712), ect_s)

uhose = hose("part_upper_radiator_hose", [(0.265, 1.585, 0.65), (0.225, 1.62, 0.625), (0.195, 1.668, 0.565),
                                         (0.25, 1.715, 0.515), (0.37, 1.79, 0.51), (0.40, 1.875, 0.555)], 0.018)
A("upper_radiator_hose", "radiator_end", (0.40, 1.875, 0.555), uhose)

cfl = [bx("cf_body", -0.178, -0.15, 1.28, 1.36, 0.62, 0.69, "cast_alu", bevel=0.005),
       xcyl("cf_heater", 1.31, 0.645, 0.011, -0.205, -0.178, "cast_alu")]
cflange = part("part_coolant_flange", cfl)
A("coolant_flange", "heater_out", (-0.205, 1.31, 0.645), cflange)
A("coolant_flange", "in", (-0.15, 1.32, 0.655), cflange)

# ============================================================= EMME
plen = [xcyl("plenum", 1.115, 0.55, 0.06, -0.12, 0.20, "black_plastic", verts=40),
        bx("im_flange", -0.105, 0.255, 1.255, HEAD_Y0, 0.622, 0.678, "black_plastic"),
        xcyl("plenum_capL", 1.115, 0.55, 0.055, -0.13, -0.12, "black_plastic", verts=40)]
for i, cx in enumerate(CYL):
    plen.append(tube(f"runner{i}", [(cx, 1.258, 0.65), (cx, 1.215, 0.685), (cx, 1.155, 0.668), (cx, 1.12, 0.60)], 0.022, "black_plastic", COL))
intake = part("part_intake_manifold", plen)
for i, cx in enumerate(CYL):
    A("intake_manifold", f"runner_{i+1}", (cx, HEAD_Y0, 0.65), intake)
A("intake_manifold", "plenum", (0.04, 1.115, 0.55), intake)
A("intake_manifold", "vacuum", (-0.05, 1.115, 0.61), intake)

tbd = [bx("tb_body", 0.20, 0.262, 1.07, 1.16, 0.505, 0.595, "cast_alu", bevel=0.006),
       xcyl("tb_inlet", 1.115, 0.55, 0.034, 0.262, 0.28, "cast_alu", verts=32),
       xcyl("tb_bore", 1.115, 0.55, 0.028, 0.2805, 0.281, "black_plastic", verts=32),
       xcyl("tb_motor", 1.115, 0.475, 0.022, 0.205, 0.262, "black_plastic", verts=24),
       bx("tb_conn", 0.215, 0.25, 1.16, 1.18, 0.56, 0.59, "black_plastic")]
throttle = part("part_throttle_body", tbd)
A("throttle_body", "in", (0.281, 1.115, 0.55), throttle)
A("throttle_body", "out", (0.20, 1.115, 0.55), throttle)
A("throttle_body", "conn", (0.232, 1.18, 0.575), throttle)
for k, (dy, dz) in enumerate([(-0.038, 0.038), (0.038, 0.038), (-0.038, -0.038), (0.038, -0.038)]):
    F("throttle_body", k+1, (0.262, 1.115+dy, 0.55+dz), (1, 0, 0), throttle, d=0.006, head=0.01)

mp = [bx("map_body", 0.0, 0.035, 1.10, 1.13, 0.608, 0.626, "black_plastic", bevel=0.002),
      bx("map_conn", 0.035, 0.05, 1.105, 1.125, 0.61, 0.624, "black_plastic")]
map_s = part("part_map_sensor", mp)
A("map_sensor", "conn", (0.05, 1.115, 0.617), map_s)

# EGR valfi: kafanın şanzıman ucunda, ön tarafta
egr = [zcyl("egr_body", -0.182, 1.43, 0.033, 0.655, 0.72, "cast_alu", verts=32),
       zcyl("egr_cap", -0.182, 1.43, 0.03, 0.72, 0.742, "black_plastic", verts=32),
       bx("egr_conn", -0.198, -0.166, 1.452, 1.47, 0.722, 0.742, "black_plastic"),
       tube("egr_pipe", [(-0.182, 1.41, 0.655), (-0.175, 1.33, 0.60), (-0.15, 1.20, 0.56), (-0.13, 1.13, 0.55)], 0.009, "steel", COL)]
egr_v = part("part_egr_valve", egr)
A("egr_valve", "in", (-0.182, 1.43, 0.655), egr_v)
A("egr_valve", "out", (-0.13, 1.13, 0.55), egr_v)
A("egr_valve", "conn", (-0.182, 1.47, 0.732), egr_v)

# ============================================================= YAKIT (motor üstü)
RAIL_Y, RAIL_Z = 1.245, 0.737
rl = [xcyl("rail_tube", RAIL_Y, RAIL_Z, 0.011, -0.095, 0.262, "aluminium", verts=24),
      zcyl("rail_testport", 0.01, RAIL_Y, 0.006, RAIL_Z, RAIL_Z+0.022, "brass", verts=12),
      zcyl("rail_testcap", 0.01, RAIL_Y, 0.008, RAIL_Z+0.022, RAIL_Z+0.03, "black_plastic", verts=12),
      xcyl("rail_inlet", RAIL_Y, RAIL_Z, 0.008, 0.262, 0.285, "steel", verts=16)]
for k, x in enumerate([-0.015, 0.157]):
    rl.append(bx(f"rail_brk{k}", x-0.01, x+0.01, RAIL_Y, HEAD_Y0+0.006, RAIL_Z-0.03, RAIL_Z+0.005, "steel"))
rail = part("part_fuel_rail", rl)
A("fuel_rail", "in", (0.285, RAIL_Y, RAIL_Z), rail)
A("fuel_rail", "test_port", (0.01, RAIL_Y, RAIL_Z+0.03), rail)
for i, cx in enumerate(CYL):
    p0 = Vector((cx, 1.247, 0.726)); p1 = Vector((cx, 1.258, 0.668))
    d = (p1 - p0).normalized()
    inj = [rod(f"inj{i}_body", p0, p0 + d*0.035, 0.0075, "black_plastic"),
           rod(f"inj{i}_nozzle", p0 + d*0.035, p1, 0.005, "steel"),
           bx(f"inj{i}_conn", cx-0.008, cx+0.008, 1.225, 1.24, 0.708, 0.72, "connector_grey")]
    injector = part(f"part_injector_{i+1}", inj)
    A(f"injector_{i+1}", "tip", tuple(p1), injector)
    A(f"injector_{i+1}", "conn", (cx, 1.225, 0.714), injector)
    A(f"injector_{i+1}", "in", tuple(p0), injector)

pv = [ycyl("pv_body", 0.30, 0.64, 0.014, 1.15, 1.19, "black_plastic"),
      bx("pv_conn", 0.29, 0.31, 1.165, 1.18, 0.654, 0.668, "black_plastic")]
purge = part("part_purge_valve", pv)
A("purge_valve", "in", (0.30, 1.19, 0.64), purge)
A("purge_valve", "out", (0.30, 1.15, 0.64), purge)
A("purge_valve", "conn", (0.30, 1.172, 0.668), purge)
hose("hose_purge_to_plenum", [(0.30, 1.15, 0.64), (0.27, 1.12, 0.63), (0.19, 1.115, 0.605)], 0.004)

# ============================================================= EGZOZ
COLL = Vector((0.10, 1.59, 0.46))
em = [bx("em_flange", -0.10, 0.25, HEAD_Y1, HEAD_Y1+0.012, 0.618, 0.672, "cast_iron")]
for i, cx in enumerate(CYL):
    em.append(tube(f"em_primary{i}", [(cx, HEAD_Y1+0.008, 0.645), (cx, 1.56, 0.635),
                                       (COLL.x + (cx-COLL.x)*0.45, 1.585, 0.53), (COLL.x, COLL.y, COLL.z+0.02)], 0.017, "cast_iron", COL))
em.append(zcyl("em_collector", COLL.x, COLL.y, 0.032, 0.40, 0.48, "cast_iron"))
exman = part("part_exhaust_manifold", em)
for i, cx in enumerate(CYL):
    A("exhaust_manifold", f"in_{i+1}", (cx, HEAD_Y1, 0.645), exman)
A("exhaust_manifold", "out", (COLL.x, COLL.y, 0.40), exman)
F("exhaust_manifold", 1, (-0.09, HEAD_Y1+0.012, 0.66), (0, 1, 0), exman)
F("exhaust_manifold", 2, (0.24, HEAD_Y1+0.012, 0.66), (0, 1, 0), exman)

# denetim 08 B6: büyük, preslenmiş egzoz manifoldu ısı kalkanı (foto 4602/4604). Kam kapağının altından başlar,
# manifoldun önünü sarar, alt kenarı lambda sondasının hemen üstünde. Her primer borunun önünde bir şişkinlik.
def heat_shield_mesh(name, x0, x1, prof, t=0.0015, nx=48, nv=24, amp=0.0065, rim=0.012):
    import bisect
    L = [0.0]
    for a, b in zip(prof, prof[1:]):
        L.append(L[-1] + math.hypot(b[0]-a[0], b[1]-a[1]))
    def at(sv):
        i = min(max(bisect.bisect_right(L, sv) - 1, 0), len(prof) - 2)
        u = (sv - L[i]) / max(L[i+1] - L[i], 1e-9)
        (y0, z0), (y1, z1) = prof[i], prof[i+1]
        ty, tz = y1 - y0, z1 - z0; n = math.hypot(ty, tz)
        return y0 + ty*u, z0 + tz*u, tz/n, -ty/n          # nokta + dışa (öne) normal
    V = []; F_ = []
    for side, off in ((0, 0.0), (1, -t)):
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            for j in range(nv + 1):
                sv = L[-1] * j / nv
                y, z, ny, nz = at(sv)
                ex = min(x - x0, x1 - x, sv, L[-1] - sv)
                w = 0.0 if ex < rim else min(1.0, (ex - rim) / 0.015)
                bump = 0.5 + 0.5 * math.cos(2 * PI * (x - 0.157) / 0.086)       # silindir aralığı 86 mm
                band = 0.5 + 0.5 * math.cos(2 * PI * sv / (L[-1] / 3.0))        # enine pres bantları
                d = amp * w * (0.7 * bump + 0.3 * band) + off
                V.append((x, y + ny * d, z + nz * d))
    def idx(sd, i, j): return sd * (nx + 1) * (nv + 1) + i * (nv + 1) + j
    for i in range(nx):
        for j in range(nv):
            F_.append([idx(0, i, j), idx(0, i+1, j), idx(0, i+1, j+1), idx(0, i, j+1)])
            F_.append([idx(1, i, j), idx(1, i, j+1), idx(1, i+1, j+1), idx(1, i+1, j)])
    for i in range(nx):
        for j in (0, nv):
            F_.append([idx(0, i, j), idx(1, i, j), idx(1, i+1, j), idx(0, i+1, j)])
    for i in (0, nx):
        for j in range(nv):
            F_.append([idx(0, i, j), idx(0, i, j+1), idx(1, i, j+1), idx(1, i, j)])
    return mesh_obj(name, V, F_, "heat_shield", smooth=True)

HS_PROF = [(1.512, 0.716), (1.562, 0.712), (1.603, 0.690), (1.628, 0.640), (1.640, 0.560), (1.640, 0.500), (1.632, 0.455)]
hs = [heat_shield_mesh("hs_shell", -0.098, 0.235, HS_PROF)]
for k, (x, z) in enumerate([(-0.085, 0.70), (0.222, 0.70), (0.07, 0.465)]):     # bağlantı kulakları
    hs.append(bx(f"hs_tab{k}", x-0.012, x+0.012, 1.505 if z > 0.6 else 1.628, 1.52 if z > 0.6 else 1.640,
                 z-0.008, z+0.008, "heat_shield"))
heat_shield = part("part_exhaust_heat_shield", hs)
for k, (x, z) in enumerate([(-0.085, 0.70), (0.222, 0.70)]):
    F("exhaust_heat_shield", k+1, (x, 1.52, z), (0, 1, 0), heat_shield, d=0.006, head=0.011)

ld = Vector((0, 0.6, -0.8)).normalized(); l0 = Vector((COLL.x, 1.62, 0.43))
lam = [rod("lam_hex", l0 - ld*0.005, l0 + ld*0.01, 0.011, "steel", verts=6),
       rod("lam_body", l0 + ld*0.01, l0 + ld*0.04, 0.008, "steel")]
lam.append(tube("lam_wire", [tuple(l0 + ld*0.04), (0.14, 1.70, 0.40), (0.05, 1.66, 0.62), (-0.08, 1.58, 0.71)], 0.003, "wire_black", COL))
lambda_f = part("part_lambda_sensor_front", lam)
A("lambda_sensor_front", "tip", tuple(l0 - ld*0.01), lambda_f)
A("lambda_sensor_front", "conn", (-0.08, 1.58, 0.71), lambda_f)

dp = [tube("dp_pipe", [(COLL.x, COLL.y, 0.40), (0.085, 1.605, 0.30), (0.04, 1.585, 0.20), (0.0, 1.46, 0.155),
                        (-0.02, 1.25, 0.152), (-0.02, 1.02, 0.158)], 0.024, "exhaust_steel", COL),
      ycyl("dp_flex", -0.02, 0.158, 0.03, 0.94, 1.02, "steel", verts=24),
      tube("dp_pipe2", [(-0.02, 0.94, 0.158), (-0.02, 0.91, 0.17)], 0.024, "exhaust_steel", COL)]
for k in range(6):
    dp.append(ycyl(f"dp_flexrib{k}", -0.02, 0.158, 0.032, 0.948+k*0.012, 0.952+k*0.012, "steel", verts=24))
downpipe = part("part_downpipe", dp)

cat = [ycyl("cat_body", -0.02, 0.18, 0.068, 0.58, 0.86, "exhaust_steel", verts=40),
       cyl("cat_cone_in", 0.045, 0.05, (-0.02, 0.885, 0.18), "exhaust_steel", COL, rot=RY, verts=40),
       ycyl("cat_inpipe", -0.02, 0.17, 0.024, 0.88, 0.915, "exhaust_steel"),
       cyl("cat_cone_out", 0.045, 0.05, (-0.02, 0.555, 0.18), "exhaust_steel", COL, rot=RY, verts=40),
       ycyl("cat_outpipe", -0.02, 0.18, 0.024, 0.42, 0.55, "exhaust_steel"),
       ycyl("cat_shield", -0.02, 0.18, 0.072, 0.60, 0.84, "heat_shield", verts=40)]
catconv = part("part_catalytic_converter", cat)
A("catalytic_converter", "in", (-0.02, 0.915, 0.17), catconv)
A("catalytic_converter", "out", (-0.02, 0.42, 0.18), catconv)

lr = [zcyl("lamr_hex", -0.02, 0.50, 0.011, 0.20, 0.212, "steel", verts=6),
      zcyl("lamr_body", -0.02, 0.50, 0.008, 0.212, 0.245, "steel")]
lambda_r = part("part_lambda_sensor_rear", lr)
A("lambda_sensor_rear", "conn", (-0.02, 0.50, 0.245), lambda_r)

# ============================================================= MOTOR BEYNİ, TAKOZLAR
ecu = [bx("ecu_case", -0.218, -0.185, 1.13, 1.29, 0.645, 0.76, "ecu_alu", bevel=0.004),
       bx("ecu_conn1", -0.215, -0.188, 1.145, 1.205, 0.76, 0.785, "black_plastic"),
       bx("ecu_conn2", -0.215, -0.188, 1.215, 1.275, 0.76, 0.785, "black_plastic"),
       bx("ecu_bracket", -0.185, -0.15, 1.18, 1.24, 0.66, 0.70, "steel")]
for k in range(6):
    ecu.append(bx(f"ecu_fin{k}", -0.222, -0.218, 1.14+k*0.026, 1.146+k*0.026, 0.655, 0.75, "ecu_alu"))
ecu_o = part("part_ecu", ecu)
A("ecu", "conn", (-0.2, 1.175, 0.785), ecu_o)
A("ecu", "conn_b", (-0.2, 1.245, 0.785), ecu_o)
A("ecu", "gnd", (-0.185, 1.25, 0.70), ecu_o)

# şasi uyumu: sağ takoz eskiden (x 0.30–0.62, y 1.17–1.29, z 0.56–0.68) sağ amortisör yayının içindeydi.
# Yeni yer: dodik kulesinin önü, sağ şasi kolunun üstü (kol üstü z 0.56); motor braketi triger tarafından
# dışarı uzanır. Hava filtresi kutusunun altında kalır (kutu altı z≈0.645). Konum doğrulanmadı.
mr = [bx("mr_bracket", 0.405, 0.50, 1.418, 1.462, 0.585, 0.635, "cast_alu", bevel=0.005),
      xcyl("mr_bush", 1.44, 0.61, 0.026, 0.48, 0.52, "rubber", verts=32),
      bx("mr_body", 0.50, 0.565, 1.39, 1.49, 0.562, 0.636, "steel", bevel=0.006)]
mount_r = part("part_engine_mount_right", mr)
ml = [bx("ml_bracket", -0.60, -0.48, 1.36, 1.44, 0.60, 0.65, "steel", bevel=0.004),
      xcyl("ml_bush", 1.40, 0.635, 0.04, -0.66, -0.58, "rubber", verts=32)]
mount_l = part("part_engine_mount_left", ml)
mf = [rod("mf_rod", (-0.06, 1.56, 0.24), (-0.06, 1.74, 0.20), 0.016, "steel"),
      xcyl("mf_bush", 1.74, 0.20, 0.03, -0.09, -0.03, "rubber", verts=24)]
mount_f = part("part_engine_mount_front", mf)
mrr = [rod("mrr_rod", (-0.06, 1.26, 0.24), (-0.06, 1.05, 0.20), 0.016, "steel"),
       xcyl("mrr_bush", 1.05, 0.20, 0.032, -0.10, -0.02, "rubber", verts=24)]
mount_rr = part("part_engine_mount_rear", mrr)

# ============================================================= YAKIT SİSTEMİ (gövde altı)
TK = dict(x0=-0.55, x1=0.55, y0=-1.02, y1=-0.48, z0=0.17, z1=0.40)
tk = [bx("tank_right", 0.10, TK["x1"], TK["y0"], TK["y1"], TK["z0"], TK["z1"], "tank_black", bevel=0.03),
      bx("tank_left", TK["x0"], -0.10, TK["y0"], TK["y1"], TK["z0"], TK["z1"], "tank_black", bevel=0.03),
      bx("tank_bridge", -0.14, 0.14, TK["y0"]+0.02, TK["y1"]-0.02, 0.29, TK["z1"], "tank_black", bevel=0.02)]
for k, x in enumerate([-0.33, 0.33]):
    tk.append(bx(f"tank_strap{k}", x-0.015, x+0.015, TK["y0"]-0.005, TK["y1"]+0.005, TK["z0"]-0.004, TK["z0"]+0.001, "steel"))
fuel_tank = part("part_fuel_tank", tk)
A("fuel_tank", "pump_out", (0.30, -0.72, 0.425), fuel_tank)
A("fuel_tank", "vent_out", (0.0, -0.75, 0.40), fuel_tank)
A("fuel_tank", "pump_conn", (0.268, -0.758, 0.432), fuel_tank)
A("fuel_tank", "filler_bottom", (0.50, -0.98, 0.37), fuel_tank)
A("fuel_tank", "filler_top", (0.735, -1.665, 0.815), fuel_tank)   # gövde v2: yakıt kapağı merkezi (0.79, -1.665, 0.815)
A("fuel_tank", "level", (0.30, -0.75, 0.25), fuel_tank)

PM = (0.30, -0.75)
fp = [zcyl("fp_flange", PM[0], PM[1], 0.062, 0.40, 0.415, "black_plastic", verts=40),
      zcyl("fp_ring", PM[0], PM[1], 0.068, 0.395, 0.405, "black_plastic", verts=40),
      zcyl("fp_reservoir", PM[0], PM[1], 0.05, 0.18, 0.395, "grey_plastic", verts=32),
      zcyl("fp_pump", PM[0], PM[1]-0.01, 0.017, 0.20, 0.36, "steel", verts=24),
      zcyl("fp_outlet", PM[0], PM[1]+0.03, 0.006, 0.415, 0.432, "black_plastic", verts=12),
      bx("fp_conn", PM[0]-0.045, PM[0]-0.02, PM[1]-0.02, PM[1]+0.005, 0.415, 0.432, "black_plastic"),
      zcyl("fp_strainer", PM[0], PM[1], 0.045, 0.172, 0.182, "translucent_white", verts=32)]
fuel_pump = part("part_fuel_pump", fp)
A("fuel_pump", "in", (PM[0], PM[1], 0.177), fuel_pump)
A("fuel_pump", "out", (PM[0], PM[1]+0.03, 0.432), fuel_pump)
A("fuel_pump", "conn", (PM[0]-0.032, PM[1]-0.008, 0.432), fuel_pump)

snd = [bx("snd_arm", PM[0]-0.12, PM[0]-0.04, PM[1]-0.004, PM[1]+0.004, 0.25, 0.258, "steel"),
       box("snd_float", (0.05, 0.03, 0.02), (PM[0]-0.14, PM[1], 0.25), "black_plastic", COL, bevel=0.005),
       bx("snd_resistor", PM[0]-0.055, PM[0]-0.045, PM[1]-0.012, PM[1]+0.012, 0.23, 0.29, "pcb_green")]
sender = part("part_fuel_level_sender", snd)
A("fuel_level_sender", "conn", (PM[0]-0.032, PM[1]-0.008, 0.432), sender)

fpr = [zcyl("fpr_body", PM[0]+0.03, PM[1]-0.025, 0.016, 0.33, 0.39, "steel", verts=24),
       zcyl("fpr_cap", PM[0]+0.03, PM[1]-0.025, 0.012, 0.39, 0.398, "steel", verts=24)]
fpreg = part("part_fuel_pressure_regulator", fpr)
A("fuel_pressure_regulator", "return_to_tank", (PM[0]+0.03, PM[1]-0.025, 0.33), fpreg)

FF = dict(x=0.35, y0=-0.475, y1=-0.36, z=0.205)
ff = [ycyl("ff_body", FF["x"], FF["z"], 0.034, FF["y0"]+0.008, FF["y1"]-0.008, "steel", verts=32),
      ycyl("ff_in", FF["x"], FF["z"], 0.006, FF["y0"]-0.012, FF["y0"]+0.008, "steel", verts=12),
      ycyl("ff_out", FF["x"], FF["z"], 0.006, FF["y1"]-0.008, FF["y1"]+0.012, "steel", verts=12),
      bx("ff_clamp", FF["x"]-0.04, FF["x"]+0.04, -0.425, -0.405, FF["z"]-0.038, FF["z"]-0.03, "steel")]
fuel_filter = part("part_fuel_filter", ff)
A("fuel_filter", "in", (FF["x"], FF["y0"]-0.012, FF["z"]), fuel_filter)
A("fuel_filter", "out", (FF["x"], FF["y1"]+0.012, FF["z"]), fuel_filter)

feed1 = hose("fl_tank_to_filter", [(PM[0], PM[1]+0.03, 0.432), (0.33, -0.60, 0.44), (0.37, -0.47, 0.42),
                                   (0.38, -0.44, 0.30), (FF["x"], -0.50, 0.215), (FF["x"], FF["y0"]-0.012, FF["z"])], 0.004, "fuel_line")
feed2 = hose("fl_filter_to_rail", [(FF["x"], FF["y1"]+0.012, FF["z"]), (0.30, -0.20, 0.225), (0.18, 0.30, 0.235),
                                   (0.14, 0.80, 0.25), (0.14, 0.97, 0.32), (0.08, 1.03, 0.50), (0.05, 1.06, 0.69),
                                   (0.12, 1.17, 0.75), (0.24, 1.235, 0.752), (0.285, RAIL_Y, RAIL_Z)], 0.004, "fuel_line")
feed = part("part_fuel_line_feed", [feed1, feed2])
A("fuel_line_feed", "underbody_mid", (0.18, 0.30, 0.235), feed)
A("fuel_line_feed", "bay_entry", (0.14, 0.97, 0.32), feed)

# şasi uyumu: hat sağ aks mili (y≈1.29, z≈0.30) ile kesişiyordu. Yeni yol: direksiyon kutusunun arkasından,
# motorla sağ şasi kolu arasından (x≈0.47) milin 4 cm üstünden aşar, kolun altından kanistere iner.
vent = hose("part_evap_line", [(0.0, -0.75, 0.40), (0.06, -0.50, 0.42), (0.10, -0.40, 0.24), (0.11, 0.30, 0.235),
                                (0.10, 0.80, 0.25), (0.12, 0.98, 0.30), (0.30, 1.06, 0.335), (0.455, 1.10, 0.36),
                                (0.472, 1.22, 0.378), (0.475, 1.30, 0.38), (0.48, 1.45, 0.37), (0.52, 1.60, 0.34),
                                (0.565, 1.69, 0.32), (0.58, 1.72, 0.32)], 0.004, "fuel_line")

# gövde v2: boyun ucu yakıt kapağı çanağının hemen içinde (çanak x≈0.738-0.742, kapak merkezi y -1.665, z 0.815)
fn = [hose("fn_neck", [(0.50, -0.98, 0.37), (0.555, -1.14, 0.49), (0.64, -1.42, 0.735), (0.705, -1.61, 0.80), (0.735, -1.665, 0.815)], 0.024, "tank_black"),
      hose("fn_vent", [(0.45, -0.99, 0.39), (0.52, -1.16, 0.54), (0.61, -1.43, 0.78), (0.70, -1.615, 0.84), (0.715, -1.64, 0.845)], 0.005, "fuel_line")]
filler = part("part_filler_neck", fn)
fcap = [xcyl("fcap_body", -1.665, 0.815, 0.030, 0.744, 0.761, "black_plastic", verts=32),
        bx("fcap_grip", 0.761, 0.769, -1.69, -1.64, 0.809, 0.821, "black_plastic", bevel=0.002)]
fuel_cap = part("part_fuel_cap", fcap)

can = [zcyl("can_body", 0.58, 1.72, 0.052, 0.33, 0.47, "black_plastic", verts=32),
       zcyl("can_port1", 0.565, 1.71, 0.006, 0.47, 0.49, "black_plastic", verts=12),
       zcyl("can_port2", 0.595, 1.73, 0.006, 0.47, 0.49, "black_plastic", verts=12),
       zcyl("can_air", 0.58, 1.72, 0.008, 0.31, 0.33, "black_plastic", verts=12)]
canister = part("part_evap_canister", can)
A("evap_canister", "in", (0.58, 1.72, 0.33), canister)
A("evap_canister", "out", (0.565, 1.71, 0.49), canister)
A("evap_canister", "atm", (0.58, 1.72, 0.31), canister)
hose("hose_canister_to_purge", [(0.565, 1.71, 0.49), (0.56, 1.62, 0.43), (0.46, 1.30, 0.45), (0.36, 1.20, 0.58), (0.30, 1.19, 0.64)], 0.004)

# ============================================================= ÇIKTI
bpy.context.view_layer.update()
export_glb(COL, "engine.glb")
write_manifest(COL, "engine.json")
print("B1_ANCHORS_JSON " + json.dumps({"anchors": ANCH, "rotating": ROTS}))

import engine_data; engine_data.write(ROOT)

if os.environ.get("ENGINE_RENDER", "1") == "1":
    T = (0.12, 1.38, 0.55)
    render_views("agentB1", target=T, views={
        "front": (0.12, 2.6, 1.05), "top": (0.121, 1.40, 2.0),
        "right": (1.5, 1.45, 0.75), "rear_left": (-1.1, 0.3, 1.25),
        "front_left": (-1.0, 2.5, 1.3), "below": (0.3, 2.2, -0.35)})
    sc = bpy.context.scene; cam = sc.camera
    for n, (pos, tgt) in {"fuel_overview": ((2.6, 0.2, 1.6), (0.2, 0.0, 0.3)),
                          "tank": ((1.3, -0.2, 1.0), (0.3, -0.85, 0.3))}.items():
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(RENDERS, f"agentB1_{n}.png")
        bpy.ops.render.render(write_still=True)

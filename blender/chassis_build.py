"""Ajan B3: şasi ve aktarma organları -> app/public/models/chassis.glb (sözleşme: docs/09 §2).
Çalıştır: /Applications/Blender.app/Contents/MacOS/Blender --background --python blender/chassis_build.py

Koordinatlar docs/05: Blender metre, +X sağ, +Y ileri, +Z yukarı.
Dönme işaretleri (tüm dt_* extras):
  - 'spin' pivotları: pozitif değer = ileri yöndeki dönüş. Krank ve teker ileri giderken -X ekseni etrafında
    pozitif döner (engine.glb rot_crank_pulley axis [-1,0,0] ve drive.js ile aynı).
  - 'angle' (direksiyon): pozitif = simit sola (sürücüden bakınca saat yönü tersi). Eksenler sürücüye/yukarı bakar.
  - 'slide' (kremayer): pozitif = +X (sağa) kayma = sola dönüş.
  - 'steer' (taşıyıcı): eksen rotilden üst yatağa (yukarı) birim vektör; pozitif açı = teker sola döner.
Pivot empty'ler dönüşsüzdür; extras eksenleri dinlenme konumunda dünya (Blender) eksenidir. Bir pivot başka bir
dönen pivotun çocuğuysa (uydu dişliler diferansiyel kutusunun, göbekler taşıyıcının) eksen ebeveynin yerel
çerçevesindedir ve ebeveynle birlikte döner.
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib
import bay_lib; importlib.reload(bay_lib)
import chassis_lib; importlib.reload(chassis_lib)
from chassis_lib import *  # noqa
import chassis_data; importlib.reload(chassis_data)

# ------------------------------------------------------------------ sabitler
AF, AR, WZ = AXLE_F_Y, AXLE_R_Y, WHEEL_R            # 1.3055, -1.3055, 0.3075
WXF, WXR = TRACK_F / 2, TRACK_R / 2                 # 0.732, 0.726
CR_Y, CR_Z = 1.40, 0.38        # krank / şanzıman giriş ekseni (docs/05 §5, bay_trans CRANK)
DF_Y, DF_Z = 1.29, 0.30        # diferansiyel / aks çıkış ekseni (bay_trans DIFF)
DIFF_X = -0.36                 # diferansiyel merkezi (sol çıkış -0.48, sağ çıkış -0.19 arası; konvertörle çakışmasın)
CASTER = 3.5                   # derece, opelbook tekn. veri (2000+, standart süspansiyon 3°30'±30')
TOP_Z, BJ = 0.865, (0.668, 1.310, 0.165)
TOP_Y = BJ[1] - (TOP_Z - BJ[2]) * math.tan(math.radians(CASTER))
P = dict(BJ=BJ, TOP=(0.575, TOP_Y, TOP_Z), ZO=0.265, LARM=0.135, XI=0.37, YR=1.125, ZR=0.285,
         WB=WHEELBASE, TURN_D=10.1, STEER_RATIO=17.0)
STEER_WHEEL = Vector((-0.37, 0.40, 0.93))            # interior.glb ctl_steering_wheel
COL_DIR = Vector((0.0, 0.9272, -0.3746))             # kolon ekseni simitten öne-aşağı (interior steering_column_tube)
COL_END = STEER_WHEEL + COL_DIR * 0.46               # interior kolon borusunun ucu (-0.37, 0.8265, 0.7577)
PIN_X, PIN_TILT = -0.27, 35.0                        # pinyon kremayer üzerinde x; mil eksenini geriye yatırma (der.)

cal = calibrate(P)
G = cal["G"]
print("CAL phi=%.3f deg umax=%.4f m d_in=%.2f d_out=%.2f rp=%.5f m/rad sw_lock=%.1f deg toe20=%.3f" % (
    math.degrees(cal["phi"]), cal["umax"], cal["d_in"], cal["d_out"], cal["rp"], cal["sw_lock_deg"], cal["toe20"]))

reset_scene()
col = new_collection("chassis")
V = Vector
PIV = {}       # ad -> extras (drivetrain.json için)


def piv(name, loc, extras, parent_to=None):
    PIV[name] = dict(extras, loc=r4(loc), parent=parent_to.name if parent_to else None)
    return pivot(name, loc, col, extras, parent_to)


def under(objs, par):
    for o in objs:
        parent(o, par)


def fast(name, par, loc, axis, d=0.010, head=0.015):
    o = bolt(name, loc, axis, d, head, col=col)
    parent(o, par)
    return o


X = (1, 0, 0); NX = (-1, 0, 0)

# ================================================================== 1) şanzıman içi (B2 part_transmission kasası içinde)
CR = V((0, CR_Y, CR_Z))
# flexplate + marş dişli çemberi (motor bloğu yüzü x=-0.152 ile çan flanşı x=-0.18 arası)
fp_x = -0.170
p_fp = piv("dt_rot_flexplate", (fp_x, CR_Y, CR_Z), {"kind": "spin", "source": "engine", "axis": [-1, 0, 0], "ratio": 1})
o = [disc("fp_plate", (fp_x, CR_Y, CR_Z), X, 0, 0.128, -0.0015, 0.0015, "steel", col, 48),
     gear("fp_ring", (fp_x, CR_Y, CR_Z), X, 118, 0.1315, 0.1400, -0.006, 0.006, "gear_steel", col, bore=0.1245),
     disc("fp_hub", (fp_x, CR_Y, CR_Z), X, 0.012, 0.034, 0.0015, 0.012, "steel", col, 24)]
for k in range(3):   # konvertör saplama delikleri (dönüş okunsun diye koyu)
    a = 2 * math.pi * k / 3 + 0.3
    o.append(disc(f"fp_hole_{k}", (fp_x - 0.0016, CR_Y + 0.100 * math.cos(a), CR_Z + 0.100 * math.sin(a)), X, 0, 0.009, -0.0006, 0.0006, "black_plastic", col, 12))
    o.append(disc(f"fp_win_{k}", (fp_x + 0.0016, CR_Y + 0.065 * math.cos(a + 1.05), CR_Z + 0.065 * math.sin(a + 1.05)), X, 0, 0.018, -0.0006, 0.0006, "black_plastic", col, 16))
under([part_mesh("part_flexplate", o, col)], p_fp)

# tork konvertörü: pompa gövdesi (motorla döner) + türbin
tc_x = -0.2525
p_imp = piv("dt_rot_tc_impeller", (tc_x, CR_Y, CR_Z), {"kind": "spin", "source": "engine", "axis": [-1, 0, 0], "ratio": 1})
prof = [(0.0, 0.047), (0.090, 0.047), (0.108, 0.042), (0.117, 0.030), (0.118, 0.005), (0.116, -0.015),
        (0.105, -0.032), (0.085, -0.043), (0.055, -0.047), (0.030, -0.048), (0.028, -0.065), (0.0, -0.065)]
o = [lathe("tc_shell", prof, (tc_x, CR_Y, CR_Z), X, "tc_steel", col, 48)]
for k in range(3):
    a = 2 * math.pi * k / 3 + 0.3
    c = V((tc_x + 0.051, CR_Y + 0.100 * math.cos(a), CR_Z + 0.100 * math.sin(a)))
    o.append(boxw(f"tc_lug_{k}", (0.010, 0.030, 0.020), c, (X, (0, -math.sin(a), math.cos(a)), (0, math.cos(a), math.sin(a))), "tc_steel", col))
    o.append(rod(f"tc_stud_{k}", c, c + V((0.024, 0, 0)), 0.004, "steel", col, 8))
for k in range(12):   # dış yüzeyde kaynak dikişi izleri: dönüş görünür olsun
    a = 2 * math.pi * k / 12
    c = V((tc_x - 0.02, CR_Y + 0.1185 * math.cos(a), CR_Z + 0.1185 * math.sin(a)))
    o.append(boxw(f"tc_rib_{k}", (0.03, 0.004, 0.002), c, (X, (0, -math.sin(a), math.cos(a)), (0, math.cos(a), math.sin(a))), "steel", col))
under([part_mesh("part_torque_converter", o, col)], p_imp)
p_tur = piv("dt_rot_tc_turbine", (tc_x, CR_Y, CR_Z), {"kind": "spin", "source": "turbine", "axis": [-1, 0, 0], "ratio": 1})
o = [lathe("tt_core", [(0.022, -0.016), (0.100, -0.016), (0.104, 0.000), (0.100, 0.022), (0.022, 0.022)], (tc_x, CR_Y, CR_Z), X, "turbine_steel", col, 40, closed=True)]
for k in range(16):
    a = 2 * math.pi * k / 16
    c = V((tc_x + 0.003, CR_Y + 0.062 * math.cos(a), CR_Z + 0.062 * math.sin(a)))
    o.append(boxw(f"tt_blade_{k}", (0.044, 0.003, 0.074), c, (X, (0, -math.sin(a), math.cos(a)), (0, math.cos(a), math.sin(a))), "turbine_steel", col))
under([part_mesh("part_tc_turbine", o, col)], p_tur)

# giriş mili
p_in = piv("dt_rot_input_shaft", (-0.40, CR_Y, CR_Z), {"kind": "spin", "source": "turbine", "axis": [-1, 0, 0], "ratio": 1})
o = [rod("is_shaft", (-0.236, CR_Y, CR_Z), (-0.535, CR_Y, CR_Z), 0.011, "shaft_steel", col, 20)]
for k in range(2):
    a = math.pi * k
    o.append(boxw(f"is_key_{k}", (0.03, 0.006, 0.006), (-0.345, CR_Y + 0.012 * math.cos(a), CR_Z + 0.012 * math.sin(a)), (X, (0, 1, 0), (0, 0, 1)), "gear_steel", col))
under([part_mesh("part_trans_input_shaft", o, col)], p_in)

# planet dişli seti: kaynak yok -> tek şematik silindir (diş sayısı yok)
part_mesh("part_planetary_set", [lathe("pl_drum", [(0.0, 0.0), (0.084, 0.0), (0.086, 0.004), (0.086, 0.086), (0.084, 0.090), (0.0, 0.090)],
                                       (-0.535, CR_Y, CR_Z), X, "planet_schem", col, 40)], col)

# çıkış dişlisi (ana eksende); çanak dişliyle arasında ara mil vardır (modellenmedi, şematik boşluk)
p_out = piv("dt_rot_output_gear", (-0.42, CR_Y, CR_Z), {"kind": "spin", "source": "output", "axis": [-1, 0, 0], "ratio": 1})
o = [gear("og_gear", (-0.42, CR_Y, CR_Z), X, 27, 0.0355, 0.042, -0.010, 0.010, "gear_steel", col, bore=0.011),
     disc("og_hub", (-0.42, CR_Y, CR_Z), X, 0.011, 0.020, -0.016, 0.016, "gear_steel", col, 24)]
under([part_mesh("part_trans_output_gear", o, col)], p_out)

# diferansiyel
DC = V((DIFF_X, DF_Y, DF_Z))
p_dc = piv("dt_rot_diff_case", tuple(DC), {"kind": "spin", "source": "diff", "axis": [-1, 0, 0], "ratio": 1})
o = [gear("rg_teeth", DC, X, 63, 0.0775, 0.085, -0.065, -0.045, "gear_steel", col, bore=0.066),
     disc("rg_web", DC, X, 0.040, 0.0665, -0.052, -0.045, "gear_steel", col, 48)]
under([part_mesh("part_diff_ring_gear", o, col)], p_dc)
o = [disc("dc_end_l", DC, X, 0.0145, 0.046, -0.046, -0.036, "cast_iron", col, 32),
     disc("dc_end_r", DC, X, 0.0145, 0.046, 0.036, 0.046, "cast_iron", col, 32),
     disc("dc_hub_l", DC, X, 0.0145, 0.022, -0.062, -0.046, "cast_iron", col, 24),
     disc("dc_hub_r", DC, X, 0.0145, 0.022, 0.046, 0.062, "cast_iron", col, 24),
     rod("dc_pin", DC + V((0, 0, -0.047)), DC + V((0, 0, 0.047)), 0.0055, "steel", col, 12)]
for k, z in enumerate((0.040, -0.040)):
    o.append(boxw(f"dc_strap_{k}", (0.082, 0.020, 0.012), DC + V((0, 0, z)), (X, (0, 1, 0), (0, 0, 1)), "cast_iron", col))
under([part_mesh("part_diff_case", o, col)], p_dc)
SIDE_SPIDER = 1.5   # görsel yan/uydu dişli oranı (15/10 diş, doğrulanmadı)
for k, sg in ((1, 1), (2, -1)):
    pz = piv(f"dt_rot_diff_spider_{k}", tuple(DC + V((0, 0, sg * 0.028))),
             {"kind": "spin", "source": "diff_spider", "axis": [0, 0, -sg], "ratio": 1,
              "side_to_spider_ratio": SIDE_SPIDER, "frame": "parent"}, p_dc)
    g = gear(f"part_diff_spider_gear_{k}", DC, (0, 0, sg), 10, 0.0165, 0.0205, 0.034, 0.022, "gear_steel", col, bore=0.006, scale1=0.65)
    parent(g, pz)
for sn, sg, xo in (("left", -1, -0.48), ("right", 1, -0.19)):
    src = "wheel_fl" if sn == "left" else "wheel_fr"
    ps = piv(f"dt_rot_side_gear_{sn}", tuple(DC + V((sg * 0.028, 0, 0))), {"kind": "spin", "source": src, "axis": [-1, 0, 0], "ratio": 1})
    o = [gear(f"sg_{sn}_teeth", DC, (sg, 0, 0), 15, 0.0255, 0.030, 0.034, 0.022, "gear_steel", col, bore=0.0, scale1=0.68),
         rod(f"sg_{sn}_stub", DC + V((sg * 0.034, 0, 0)), V((xo + sg * 0.012, DF_Y, DF_Z)), 0.0135, "shaft_steel", col, 20)]
    o.append(boxw(f"sg_{sn}_flat", (0.02, 0.004, 0.006), V((xo - sg * 0.015, DF_Y, DF_Z + 0.0135)), (X, (0, 1, 0), (0, 0, 1)), "gear_steel", col))
    under([part_mesh(f"part_diff_side_gear_{sn}", o, col)], ps)

# ================================================================== 2) direksiyon
rp = cal["rp"]
a_p = V((0, -math.sin(math.radians(PIN_TILT)), math.cos(math.radians(PIN_TILT))))   # pinyon ekseni, yukarı-geri (simide doğru)
n_c = V(X).cross(a_p)                                       # pinyon merkezinden kremayere birim yön
RACK_C = V((0, P["YR"], P["ZR"]))
R_BAR = 0.0115
P_C = V((PIN_X, P["YR"], P["ZR"])) - n_c * (R_BAR + rp)      # pinyon merkezi (hatve dairesi kremayer yüzeyinde)
U2 = P_C + a_p * 0.105
U1 = COL_END + COL_DIR * 0.028
ui = (U1 - U2).normalized()                                 # ara mil ekseni (yukarı, kolona doğru)

p_rack = piv("dt_slide_rack", tuple(RACK_C), {
    "kind": "slide", "source": "rack", "axis": [1, 0, 0],
    "travel_max_m": round(cal["umax"], 5), "pinion_radius_m": round(rp, 6),
    "per_rad_steering_m": round(rp, 6), "note": "kremayer_x = simit_açısı(rad, + sola) * per_rad_steering_m; doğrulanmadı"})
o = [rod("rk_bar", (-P["XI"], P["YR"], P["ZR"]), (P["XI"], P["YR"], P["ZR"]), R_BAR, "gear_steel", col, 20)]
for sg in (-1, 1):
    o.append(sphere(f"rk_socket_{sg}", 0.0165, (sg * P["XI"], P["YR"], P["ZR"]), "steel", col, 16))
pitch = 2 * math.pi * rp / 7
nt = int(0.17 / pitch)
for k in range(nt):
    x = PIN_X - 0.085 + k * pitch
    o.append(boxw(f"rk_tooth_{k}", (pitch * 0.45, 0.016, 0.0045), V((x, P["YR"], P["ZR"])) - n_c * (R_BAR + 0.001),
                  (X, X and V(X).cross(n_c), -n_c), "gear_steel", col))
rack = part_mesh("part_steering_rack", o, col)
under([rack], p_rack)
o = [lathe("rh_tube", [(0, -0.30), (0.021, -0.30), (0.023, -0.29), (0.023, 0.29), (0.021, 0.30), (0, 0.30)], RACK_C, X, "rack_alu", col, 28)]
for sg in (-1, 1):
    o.append(bellows(f"rh_boot_{sg}", [(sg * 0.298, P["YR"], P["ZR"]), (sg * 0.352, P["YR"], P["ZR"])], 0.021, "rubber", col, pitch=0.009, depth=0.28, plain_ends=0.006))
    o.append(boxw(f"rh_clamp_{sg}", (0.030, 0.064, 0.012), V((sg * 0.20, P["YR"], P["ZR"] + 0.026)), (X, (0, 1, 0), (0, 0, 1)), "steel", col))
    o.append(lathe(f"rh_bush_{sg}", [(0.024, -0.012), (0.027, -0.012), (0.027, 0.012), (0.024, 0.012)], V((sg * 0.20, P["YR"], P["ZR"])), X, "rubber", col, 24, closed=True))
rh = part_mesh("part_steering_rack_housing", o, col)
for k, (sg, dy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
    fast(f"fastener_steering_rack_housing_{k+1}", rh, (sg * 0.20, P["YR"] + dy * 0.026, P["ZR"] + 0.032), (0, 0, 1))
o = [lathe("ph_body", [(0, -0.026), (0.025, -0.026), (0.027, -0.018), (0.027, 0.045), (0.020, 0.055), (0.016, 0.060), (0.016, 0.078), (0, 0.078)], P_C, a_p, "rack_alu", col, 28),
     boxw("ph_valve", (0.05, 0.035, 0.03), P_C + a_p * 0.03 + V((0.035, 0, 0)), (X, a_p.cross(V(X)), a_p), "rack_alu", col)]
part_mesh("part_steering_pinion_housing", o, col)
anc("steering_rack", "pinion", tuple(P_C), col)
anc("steering_rack", "pressure_in", tuple(P_C + a_p * 0.03 + V((0.06, 0, 0))), col)

p_pin = piv("dt_rot_pinion", tuple(P_C), {"kind": "angle", "source": "steering_wheel", "axis": r4(a_p), "ratio": 1})
o = [gear("pn_gear", P_C, a_p, 7, 0.0062, 0.0098, -0.013, 0.013, "gear_steel", col, bore=0.0),
     rod("pn_shaft", P_C + a_p * 0.013, U2 - a_p * 0.010, 0.0085, "shaft_steel", col, 16)]
yk = U2 - a_p * 0.010
o.append(boxw("pn_yoke", (0.026, 0.010, 0.020), yk + a_p * 0.004, (X, a_p.cross(V(X)), a_p), "steel", col))
under([part_mesh("part_steering_pinion", o, col)], p_pin)

p_col = piv("dt_steer_column", tuple(COL_END), {"kind": "angle", "source": "steering_wheel", "axis": r4(-COL_DIR), "ratio": 1,
                                                 "note": "kolonun alt ucu (interior kolon borusu ile ara mil arası)"})
o = [rod("cl_stub", COL_END + COL_DIR * 0.002, U1 - COL_DIR * 0.010, 0.0095, "shaft_steel", col, 16),
     boxw("cl_yoke", (0.026, 0.010, 0.020), U1 - COL_DIR * 0.006, (X, COL_DIR.cross(V(X)), -COL_DIR), "steel", col)]
under([part_mesh("part_steering_column_lower_shaft", o, col)], p_col)
p_im = piv("dt_steer_intermediate", tuple(U1), {"kind": "angle", "source": "steering_wheel", "axis": r4(ui), "ratio": 1,
                                                 "note": "ara mil, iki kardan mafsal arası (sabit hız varsayımı)"})
mid = (U1 + U2) / 2
o = [rod("im_tube", U1 - ui * 0.012, mid - ui * 0.03, 0.0105, "shaft_steel", col, 16),
     rod("im_inner", mid + ui * 0.03, U2 + ui * 0.012, 0.0075, "shaft_steel", col, 16),
     boxw("im_yoke_1", (0.010, 0.026, 0.018), U1 - ui * 0.010, (X, ui.cross(V(X)), -ui), "steel", col),
     boxw("im_yoke_2", (0.010, 0.026, 0.018), U2 + ui * 0.010, (X, ui.cross(V(X)), ui), "steel", col)]
for k, (U, dvec) in enumerate(((U1, COL_DIR), (U2, -a_p))):
    o.append(rod(f"im_cross_a_{k}", U - V(X) * 0.014, U + V(X) * 0.014, 0.0035, "steel", col, 8))
    w = ui.cross(V(X)).normalized()
    o.append(rod(f"im_cross_b_{k}", U - w * 0.014, U + w * 0.014, 0.0035, "steel", col, 8))
under([part_mesh("part_steering_intermediate_shaft", o, col)], p_im)
anc("steering_column", "ujoint_upper", tuple(U1), col)
anc("steering_column", "ujoint_lower", tuple(U2), col)

# rot kolları (yerel uzay: orijin iç mafsalda, +X dış mafsala)
TIEROD = {}
for sn, s in (("left", -1), ("right", 1)):
    cn = G[s]
    I0, O = V(tuple(cn.I0)), V(tuple(cn.O)); L = cn.L
    d = (O - I0).normalized()
    ez = V((0, 0, 1)); ez = (ez - d * ez.dot(d)).normalized(); ey = ez.cross(d)
    R = Matrix((d, ey, ez)).transposed().to_4x4(); R.translation = I0
    anc(f"tierod_{sn}", "inner", tuple(I0), col, p_rack)
    pt = piv(f"dt_tierod_{sn}", tuple(I0), {"kind": "link", "from": f"anchor__tierod_{sn}__inner", "to": f"anchor__tierod_{sn}__outer",
                                            "length_m": round(L, 5), "rest_dir": r4(d), "local_axis": [1, 0, 0],
                                            "note": "pivot dönüşsüz; mesh yerel +X dinlenmede rest_dir yönünde"})
    o = [sphere("tr_ball_in", 0.0125, (0, 0, 0), "steel", None, 14),
         lathe("tr_sock", [(0, 0.004), (0.0145, 0.004), (0.0155, 0.015), (0.010, 0.040), (0, 0.040)], (0, 0, 0), X, "steel", None, 18),
         lathe("tr_rod", [(0, 0.038), (0.0078, 0.038), (0.0078, L - 0.072), (0, L - 0.072)], (0, 0, 0), X, "steel", None, 14),
         lathe("tr_nut", [(0, L - 0.082), (0.0125, L - 0.082), (0.0125, L - 0.070), (0, L - 0.070)], (0, 0, 0), X, "steel", None, 6),
         lathe("tr_end", [(0, L - 0.072), (0.011, L - 0.072), (0.0135, L - 0.035), (0.016, L - 0.018), (0, L - 0.018)], (0, 0, 0), X, "cast_iron", None, 18),
         lathe("tr_eye", [(0, -0.012), (0.0175, -0.012), (0.0185, 0.0), (0.0175, 0.010), (0, 0.010)], (L, 0, 0), (0, 0, 1), "cast_iron", None, 20),
         rod("tr_stud", (L, 0, -0.008), (L, 0, -0.030), 0.0065, "steel", None, 12)]
    for ob in o:
        link(ob, col)
    tr = part_mesh(f"part_tierod_{sn}", o, col)
    tr.matrix_world = R
    parent(tr, pt)
    bpy.context.view_layer.update()
    TIEROD[sn] = dict(I0=I0, O=O, L=L, d=d)

# ================================================================== 3) ön süspansiyon köşeleri + aks milleri
FRONT = {}
for sn, fx, s in (("left", "fl", -1), ("right", "fr", 1)):
    cn = G[s]
    BJw, TOPw, a = V(tuple(cn.BJ)), V(tuple(cn.TOP)), V(tuple(cn.a))
    O = V(tuple(cn.O))
    wheel_c = V((s * WXF, AF, WZ))
    pk = piv(f"dt_steer_knuckle_{fx}", tuple(BJw), {
        "kind": "steer", "axis": r4(a), "arm": f"anchor__knuckle_{fx}__tierod",
        "top": f"anchor__strut_{fx}__top", "balljoint": f"anchor__balljoint_{fx}",
        "arm_length_m": P["LARM"], "arm_inward_deg": round(math.degrees(cal["phi"]), 4),
        "tierod": f"dt_tierod_{sn}", "tierod_length_m": round(cn.L, 5),
        "caster_deg": CASTER, "kpi_deg": round(math.degrees(math.atan2(abs(a.x), a.z)), 3),
        "lock_inner_deg": round(cal["d_in"], 3), "lock_outer_deg": round(cal["d_out"], 3)})
    # --- taşıyıcı (aks taşıyıcısı / kulak)
    S0 = V((s * 0.599, 1.288, 0.40))
    sa = (TOPw - S0).normalized()
    Pz = lambda z: S0 + sa * ((z - S0.z) / sa.z)
    tz = lambda z: (z - S0.z) / sa.z
    boss_c = V((s * 0.646, AF, WZ))
    eye_c = O - V((0, 0, 0.024))
    o = [disc(f"kn_boss_{fx}", boss_c, X, 0.0, 0.050, -0.021, 0.021, "cast_iron", col, 32),
         bar(f"kn_up_{fx}", V((s * 0.645, AF - 0.004, WZ + 0.030)), Pz(0.392), 0.030, 0.034, "cast_iron", col, up=X),
         lathe(f"kn_clamp_{fx}", [(0, tz(0.378)), (0.033, tz(0.378)), (0.034, tz(0.385)), (0.034, tz(0.448)), (0.033, tz(0.455)), (0, tz(0.455))], S0, sa, "cast_iron", col, 24),
         bar(f"kn_ears_{fx}", Pz(0.385) - V((0, 0.040, 0)), Pz(0.448) - V((0, 0.040, 0)), 0.014, 0.022, "cast_iron", col, up=X),
         bar(f"kn_low_{fx}", V((s * 0.645, AF + 0.002, WZ - 0.030)), V((s * 0.656, BJw.y, 0.185)), 0.030, 0.026, "cast_iron", col, up=X),
         lathe(f"kn_bjc_{fx}", [(0, 0.0), (0.017, 0.0), (0.018, 0.003), (0.018, 0.013), (0, 0.013)], BJw, (0, 0, 1), "cast_iron", col, 20),
         bar(f"kn_arm_{fx}", V((s * 0.646, AF - 0.040, WZ - 0.030)), eye_c, 0.024, 0.020, "cast_iron", col),
         lathe(f"kn_eye_{fx}", [(0, -0.009), (0.016, -0.009), (0.017, 0.0), (0.016, 0.009), (0, 0.009)], eye_c, (0, 0, 1), "cast_iron", col, 20),
         bar(f"kn_cal1_{fx}", V((s * 0.655, AF - 0.030, WZ + 0.030)), V((s * 0.664, 1.222, 0.392)), 0.016, 0.022, "cast_iron", col, up=X),
         bar(f"kn_cal2_{fx}", V((s * 0.655, AF - 0.045, WZ - 0.005)), V((s * 0.664, 1.190, 0.318)), 0.016, 0.022, "cast_iron", col, up=X)]
    kn = part_mesh(f"part_front_knuckle_{fx}", o, col)
    parent(kn, pk)
    for k, z in enumerate((0.398, 0.435)):
        fast(f"fastener_front_knuckle_{fx}_{k+1}", kn, tuple(Pz(z) - V((0, 0.040, 0)) + V((-s * 0.012, 0, 0))), (-s, 0, 0), 0.012, 0.018)
    # --- amortisör + yay (McPherson; taşıyıcıyla birlikte döner)
    o = [rod(f"st_tube_{fx}", Pz(0.372), Pz(0.640), 0.026, "strut_black", col, 24),
         lathe(f"st_seat_lo_{fx}", [(0.026, tz(0.626)), (0.078, tz(0.633)), (0.080, tz(0.639)), (0.026, tz(0.639))], S0, sa, "strut_black", col, 32, closed=True),
         coil(f"st_spring_{fx}", S0, sa, 0.064, 0.0064, tz(0.646), tz(0.800), 4.6, "spring_black", col),
         lathe(f"st_seat_hi_{fx}", [(0.020, tz(0.803)), (0.080, tz(0.803)), (0.078, tz(0.811)), (0.020, tz(0.814))], S0, sa, "strut_black", col, 32, closed=True),
         lathe(f"st_mount_{fx}", [(0, tz(0.814)), (0.048, tz(0.817)), (0.050, tz(0.835)), (0.038, tz(0.852)), (0, tz(0.854))], S0, sa, "rubber", col, 28),
         rod(f"st_rod_{fx}", Pz(0.636), TOPw, 0.011, "chrome", col, 16),
         bellows(f"st_boot_{fx}", [tuple(Pz(0.645)), tuple(Pz(0.775))], 0.022, "rubber", col, pitch=0.012, depth=0.2, plain_ends=0.01),
         lathe(f"st_nut_{fx}", [(0, tz(TOP_Z) - 0.002), (0.012, tz(TOP_Z) - 0.002), (0.012, tz(TOP_Z) + 0.008), (0, tz(TOP_Z) + 0.008)], S0, sa, "steel", col, 6)]
    stb = part_mesh(f"part_front_strut_{fx}", o, col)
    parent(stb, pk)
    # --- göbek (taşıyıcının çocuğu) + dış homokinetik mafsal
    ph = piv(f"dt_rot_hub_{fx}", (s * 0.66, AF, WZ), {"kind": "spin", "source": f"wheel_{fx}", "axis": [-1, 0, 0], "ratio": 1, "frame": "parent"}, pk)
    o = [lathe(f"hb_{fx}", [(0, 0.615), (0.030, 0.615), (0.030, 0.672), (0.060, 0.672), (0.060, 0.6805), (0, 0.6805)],
               V((0, AF, WZ)), (s, 0, 0), "hub_steel", col, 36)]
    for k in range(4):
        aa = 2 * math.pi * k / 4 + math.pi / 4
        o.append(disc(f"hb_boss_{fx}_{k}", V((0, AF + 0.050 * math.cos(aa), WZ + 0.050 * math.sin(aa))), (s, 0, 0), 0, 0.009, 0.664, 0.672, "hub_steel", col, 12))
    under([part_mesh(f"part_wheel_hub_{fx}", o, col)], ph)
    J_out = V((s * 0.595, AF, WZ))
    o = [lathe(f"cv_{sn}", [(0.0, -0.032), (0.030, -0.032), (0.040, -0.024), (0.045, -0.008), (0.044, 0.012), (0.036, 0.026), (0.022, 0.032),
                             (0.0175, 0.034), (0.0175, 0.050), (0.0, 0.050)], J_out, (s, 0, 0), "shaft_steel", col, 32)]
    for k in range(6):   # bilye izleri: dönüş okunsun
        aa = 2 * math.pi * k / 6
        o.append(boxw(f"cv_groove_{sn}_{k}", (0.03, 0.004, 0.002), J_out + V((0, 0.0447 * math.cos(aa), 0.0447 * math.sin(aa))),
                      (X, (0, -math.sin(aa), math.cos(aa)), (0, math.cos(aa), math.sin(aa))), "steel", col))
    under([part_mesh(f"part_cv_joint_outer_{sn}", o, col)], ph)
    for nm, port, loc in ((f"balljoint_{fx}", None, BJw), (f"strut_{fx}", "top", TOPw), (f"knuckle_{fx}", "tierod", O),
                          (f"tierod_{sn}", "outer", O), (f"driveshaft_{sn}", "hub", V((s * 0.67, AF, WZ))),
                          (f"cv_joint_outer_{sn}", "center", J_out)):
        if port is None:
            e = bpy.data.objects.new(f"anchor__{nm}", None); e.empty_display_size = 0.01; e.location = loc; col.objects.link(e); parent(e, pk)
        else:
            anc(nm, port, tuple(loc), col, pk)
    # --- salıncak (alt kol) - sabit
    F1, R1 = V((s * 0.36, 1.385, 0.165)), V((s * 0.385, 1.075, 0.165))
    BJa = V((s * 0.648, BJw.y, 0.152))
    o = [bar(f"la_f_{fx}", BJa, F1, 0.050, 0.020, "chassis_black", col),
         bar(f"la_r_{fx}", BJa, R1, 0.045, 0.020, "chassis_black", col),
         plate(f"la_web_{fx}", [(BJa.x - s * 0.06, BJa.y + 0.01), (F1.x + s * 0.03, F1.y - 0.04), (R1.x + s * 0.03, R1.y + 0.06)], 0.152, 0.163, "chassis_black", col),
         lathe(f"la_fb_{fx}", [(0.012, -0.032), (0.028, -0.032), (0.028, 0.032), (0.012, 0.032)], F1, (0, 1, 0), "rubber", col, 24, closed=True),
         lathe(f"la_rb_{fx}", [(0.012, -0.022), (0.032, -0.022), (0.032, 0.022), (0.012, 0.022)], R1, (0, 0, 1), "rubber", col, 24, closed=True),
         lathe(f"la_bjh_{fx}", [(0, 0.137), (0.019, 0.137), (0.020, 0.145), (0.016, 0.155), (0, 0.155)], V((BJw.x, BJw.y, 0)), (0, 0, 1), "steel", col, 24),
         sphere(f"la_ball_{fx}", 0.0145, tuple(BJw), "steel", col, 16),
         lathe(f"la_bjboot_{fx}", [(0.008, 0.153), (0.018, 0.155), (0.016, 0.163), (0.008, 0.165)], V((BJw.x, BJw.y, 0)), (0, 0, 1), "rubber", col, 20, closed=True)]
    la = part_mesh(f"part_lower_control_arm_{fx}", o, col)
    fast(f"fastener_lower_control_arm_{fx}_1", la, tuple(F1 + V((0, 0.034, 0))), (0, 1, 0), 0.012, 0.018)
    fast(f"fastener_lower_control_arm_{fx}_2", la, tuple(R1 + V((0, 0, 0.024))), (0, 0, 1), 0.012, 0.018)
    anc(f"lower_control_arm_{fx}", "front_bush", tuple(F1), col, la)
    anc(f"lower_control_arm_{fx}", "rear_bush", tuple(R1), col, la)
    FRONT[fx] = dict(BJ=BJw, TOP=TOPw, a=a, O=O, J_out=J_out, S0=S0)

# aks milleri: iç tripod (şanzıman tarafı) + mil + dış homokinetik (göbekte)
SHAFT = {}
for sn, fx, s, xin in (("left", "fl", -1, -0.505), ("right", "fr", 1, -0.155)):
    J_in, J_out = V((xin, DF_Y, DF_Z)), FRONT[fx]["J_out"]
    e = (J_out - J_in).normalized(); Lsh = (J_out - J_in).length
    ax = e if e.x < 0 else -e
    pd = piv(f"dt_rot_driveshaft_{sn}", tuple(J_in), {"kind": "spin", "source": f"wheel_{fx}", "axis": r4(ax), "ratio": 1,
                                                       "inner": f"anchor__driveshaft_{sn}__inner", "outer": f"anchor__cv_joint_outer_{sn}__center",
                                                       "note": "dönerken mil iç mafsaldan dış mafsal merkezine yeniden yöneltilebilir (direksiyonda dış mafsal hafif yer değiştirir)"})
    anc(f"driveshaft_{sn}", "inner", tuple(J_in), col)
    o = [lathe(f"tp_{sn}", [(0, -0.040), (0.014, -0.040), (0.014, -0.024), (0.034, -0.022), (0.036, -0.010), (0.036, 0.016), (0.033, 0.022), (0.0, 0.022)], J_in, e, "shaft_steel", col, 32)]
    for k in range(3):
        aa = 2 * math.pi * k / 3
        f_, u_, v_ = frame(e)
        o.append(boxw(f"tp_rib_{sn}_{k}", (0.034, 0.010, 0.004), J_in + f_ * 0.0 + (u_ * math.cos(aa) + v_ * math.sin(aa)) * 0.0365,
                      (f_, -u_ * math.sin(aa) + v_ * math.cos(aa), u_ * math.cos(aa) + v_ * math.sin(aa)), "shaft_steel", col))
    under([part_mesh(f"part_tripod_joint_{sn}", o, col)], pd)
    r_sh = 0.0115 if sn == "left" else 0.0125
    o = [rod(f"ds_shaft_{sn}", J_in + e * 0.018, J_out - e * 0.024, r_sh, "shaft_steel", col, 18)]
    t_in, t_out = 0.022, Lsh - 0.032
    def boot(nm, t0, t1, r0, r1, pitch=0.011):
        p0, p1 = J_in + e * t0, J_in + e * t1
        Lb = (p1 - p0).length
        def rf(sx):
            f = min(max(sx / Lb, 0), 1); base = r0 + (r1 - r0) * f
            if sx < 0.006 or sx > Lb - 0.006:
                return base
            return base * (1 - 0.12 * 0.5 * (1 + math.cos(2 * math.pi * sx / pitch)))
        return sweep(nm, [tuple(p0), tuple(p1)], r0, "rubber", col, segs=16, n=max(8, int(Lb / pitch * 3)), rfun=rf)
    if t_out - t_in < 0.10:      # sol mil çok kısa: tek körük
        o.append(boot(f"ds_boot_{sn}", t_in, t_out, 0.033, 0.040))
    else:
        o.append(boot(f"ds_boot_in_{sn}", t_in, t_in + 0.10, 0.033, 0.016))
        o.append(boot(f"ds_boot_out_{sn}", t_out - 0.10, t_out, 0.017, 0.040))
    if sn == "right":   # titreşim sönümleyici: dış mafsaldan 332 mm (opelbook tekn. veri, 1.4/1.6)
        dm = J_out - e * 0.332
        o.append(lathe("ds_damper", [(r_sh, -0.04), (0.026, -0.038), (0.033, -0.030), (0.033, 0.030), (0.026, 0.038), (r_sh, 0.04)], dm, e, "chassis_black", col, 28, closed=True))
        anc("driveshaft_right", "damper", tuple(dm), col)
    under([part_mesh(f"part_driveshaft_{sn}", o, col)], pd)
    SHAFT[sn] = dict(J_in=J_in, J_out=J_out, L=Lsh, axis=ax)

# ================================================================== 4) arka aks (burulma kirişi, yay, amortisör, göbek)
o = [bar("rb_cross", V((-0.57, -1.16, 0.250)), V((0.57, -1.16, 0.250)), 0.070, 0.054, "chassis_black", col)]
REAR = {}
for sn, rx, s in (("left", "rl", -1), ("right", "rr", 1)):
    Pf = V((s * 0.585, -0.86, 0.240))
    o += [bar(f"ra_arm_{rx}", Pf - V((0, 0.02, 0)), V((s * 0.585, -1.14, 0.246)), 0.040, 0.046, "chassis_black", col),
          bar(f"ra_arm2_{rx}", V((s * 0.585, -1.12, 0.243)), V((s * 0.585, AR + 0.005, WZ - 0.005)), 0.040, 0.050, "chassis_black", col),
          bar(f"ra_ext_{rx}", V((s * 0.585, AR + 0.02, WZ - 0.01)), V((s * 0.572, -1.462, 0.246)), 0.036, 0.040, "chassis_black", col),
          lathe(f"ra_bush_{rx}", [(0.012, -0.026), (0.032, -0.026), (0.032, 0.026), (0.012, 0.026)], Pf, X, "rubber", col, 24, closed=True),
          lathe(f"ra_bushst_{rx}", [(0.032, -0.022), (0.036, -0.022), (0.036, 0.022), (0.032, 0.022)], Pf, X, "chassis_black", col, 24, closed=True),
          disc(f"ra_carrier_{rx}", V((0, AR, WZ)), (s, 0, 0), 0, 0.072, 0.594, 0.606, "chassis_black", col, 32),
          lathe(f"ra_stub_{rx}", [(0, 0.606), (0.018, 0.606), (0.018, 0.646), (0, 0.646)], V((0, AR, WZ)), (s, 0, 0), "steel", col, 20),
          bar(f"ra_seatbr_{rx}", V((s * 0.578, -1.28, 0.284)), V((s * 0.47, -1.28, 0.272)), 0.07, 0.012, "chassis_black", col),
          lathe(f"ra_seat_{rx}", [(0, 0.270), (0.064, 0.270), (0.066, 0.278), (0, 0.278)], V((s * 0.49, -1.28, 0)), (0, 0, 1), "chassis_black", col, 32),
          boxw(f"ra_shockbr_{rx}", (0.030, 0.040, 0.050), V((s * 0.548, -1.455, 0.250)), (X, (0, 1, 0), (0, 0, 1)), "chassis_black", col)]
    REAR[rx] = dict(Pf=Pf)
tb = part_mesh("part_rear_twist_beam", o, col)
for k, s in enumerate((-1, 1)):
    fast(f"fastener_rear_twist_beam_{k+1}", tb, (s * (0.585 + 0.03), -0.86, 0.240), (s, 0, 0), 0.012, 0.018)
    anc("rear_twist_beam", "pivot_" + ("left" if s < 0 else "right"), (s * 0.585, -0.86, 0.240), col, tb)
for sn, rx, s in (("left", "rl", -1), ("right", "rr", 1)):
    c = V((s * 0.49, -1.28, 0.278))
    o = [coil(f"rs_coil_{rx}", c, (0, 0, 1), 0.060, 0.0058, 0.0, 0.168, 5.0, "spring_black", col,
              rfun=lambda f: 0.72 + 0.28 * math.sin(math.pi * f) ** 0.6),
         lathe(f"rs_ins_{rx}", [(0, 0.168), (0.050, 0.168), (0.052, 0.178), (0, 0.180)], c, (0, 0, 1), "rubber", col, 28),
         lathe(f"rs_cup_{rx}", [(0, 0.180), (0.064, 0.180), (0.066, 0.188), (0, 0.188)], c, (0, 0, 1), "chassis_black", col, 28)]
    part_mesh(f"part_rear_spring_{rx}", o, col)
    Lo, Up = V((s * 0.548, -1.455, 0.250)), V((s * 0.535, -1.535, 0.555))
    e = (Up - Lo).normalized(); Ls = (Up - Lo).length
    o = [lathe(f"sh_body_{rx}", [(0, 0.020), (0.024, 0.024), (0.024, 0.205), (0.010, 0.212), (0, 0.212)], Lo, e, "strut_black", col, 24),
         rod(f"sh_rod_{rx}", Lo + e * 0.20, Up - e * 0.018, 0.0065, "chrome", col, 12),
         lathe(f"sh_cover_{rx}", [(0.0, 0.17), (0.028, 0.17), (0.028, 0.27), (0.0, 0.272)], Lo, e, "black_plastic", col, 24),
         disc(f"sh_eye_lo_{rx}", Lo, X, 0.006, 0.017, -0.016, 0.016, "steel", col, 18),
         disc(f"sh_eye_up_{rx}", Up, X, 0.006, 0.017, -0.016, 0.016, "steel", col, 18)]
    sh = part_mesh(f"part_rear_shock_{rx}", o, col)
    fast(f"fastener_rear_shock_{rx}_1", sh, tuple(Lo + V((-s * 0.018, 0, 0))), (-s, 0, 0))
    fast(f"fastener_rear_shock_{rx}_2", sh, tuple(Up + V((-s * 0.018, 0, 0))), (-s, 0, 0))
    anc(f"rear_shock_{rx}", "lower", tuple(Lo), col, sh)
    anc(f"rear_shock_{rx}", "upper", tuple(Up), col, sh)
    ph = piv(f"dt_rot_hub_{rx}", (s * 0.64, AR, WZ), {"kind": "spin", "source": f"wheel_{rx}", "axis": [-1, 0, 0], "ratio": 1})
    o = [lathe(f"hbr_{rx}", [(0, 0.606), (0.032, 0.606), (0.032, 0.640), (0.062, 0.640), (0.062, 0.648), (0, 0.648)],
               V((0, AR, WZ)), (s, 0, 0), "hub_steel", col, 32)]
    for k in range(4):
        aa = 2 * math.pi * k / 4 + math.pi / 4
        o.append(disc(f"hbr_boss_{rx}_{k}", V((0, AR + 0.050 * math.cos(aa), WZ + 0.050 * math.sin(aa))), (s, 0, 0), 0, 0.008, 0.633, 0.640, "hub_steel", col, 12))
    under([part_mesh(f"part_wheel_hub_{rx}", o, col)], ph)
    REAR[rx].update(spring=c, shock=(Lo, Up))

# ------------------------------------------------------------------ dışa aktarma
for ob in list(bpy.context.scene.collection.objects):
    link(ob, col)
bpy.context.view_layer.update()
bad = [o.name for o in col.all_objects if o.name.startswith("rot_")]
assert not bad, bad
path = export_glb(col, "chassis.glb")
write_manifest(col, "chassis.json")
geo = dict(P=P, CASTER=CASTER, cal=cal, FRONT=FRONT, SHAFT=SHAFT, TIEROD=TIEROD, REAR=REAR,
           rack=dict(center=RACK_C, pinion=P_C, pinion_axis=a_p, u1=U1, u2=U2, col_end=COL_END),
           gearbox=dict(crank=(CR_Y, CR_Z), diff=(DIFF_X, DF_Y, DF_Z), side_spider=SIDE_SPIDER))
data = chassis_data.write(ROOT, geo, PIV)
names = {o.name for o in col.all_objects}
parts = sorted(n for n in names if n.startswith("part_"))
nodata = [n for n in parts if n[5:] not in {d["id"] for d in data}]
missing = [d["mesh"] for d in data if d["mesh"] not in names]
print("PARTS_IN_GLB", len(parts), "PART_WITHOUT_DATA", nodata, "MISSING_MESH", missing)
print("PIVOTS", sorted(n for n in names if n.startswith("dt_")))
print("ANCHORS", len([n for n in names if n.startswith("anchor__")]), "FASTENERS", len([n for n in names if n.startswith("fastener_")]))
nv = sum(len(o.data.vertices) for o in col.all_objects if o.type == 'MESH')
print("VERTS", nv, "SIZE_MB", round(os.path.getsize(path) / 1e6, 2))

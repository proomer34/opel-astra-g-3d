"""Ajan C — orta konsol (vites seçici, el freni), koltuklar, kapı döşemeleri, taban, tavan, bagaj."""
import math, bpy, bmesh
from mathutils import Vector, Matrix
from interior_lib import *
import interior_lib as L

FLOOR_Z = 0.28
SEAT_X = 0.37


# =================================================================== TABAN, TÜNEL, EŞİKLER
def floor_section(y):
    lift = 0.0
    if y > 0.55:
        lift = (y - 0.55) / 0.27 * 0.20
    tun = 0.40 + max(0, (y - 0.4)) * 0.4
    return [(-0.69, 0.31 + lift), (-0.30, FLOOR_Z + lift), (-0.165, FLOOR_Z + lift), (-0.13, tun),
            (0.13, tun), (0.165, FLOOR_Z + lift), (0.30, FLOOR_Z + lift), (0.69, 0.31 + lift)]


def build_floor(root):
    ys = [-1.16, -0.9, -0.6, -0.3, 0.0, 0.3, 0.55, 0.65, 0.75, 0.83]
    secs = [[Vector((x, y, z)) for x, z in floor_section(y)] for y in ys]
    flo = obj_from_bm("part_floor_carpet", bm_loft(secs, uv_scale=4.0), L.tex_mat("carpet_tex", "carpet.png", rough=0.98), None, root)
    for side in (-1, 1):
        obj_from_bm(f"sill_trim_{'l' if side < 0 else 'r'}", bm_box(0.06, 1.95, 0.07, bevel=0.01, c=(side * 0.665, -0.18, 0.325)),
                    "black_plastic", None, root, smooth=True)
        obj_from_bm(f"footwell_side_{'l' if side < 0 else 'r'}", bm_box(0.03, 0.06, 0.38, c=(side * 0.675, 0.81, 0.52)), "black_plastic", None, root)
    # arka koltuk altı platform + topuk basamağı
    obj_from_bm("rear_seat_platform", bm_box(1.30, 0.52, 0.12, c=(0, -0.86, FLOOR_Z + 0.06)), "carpet_dark", None, root)
    # paspaslar (foto 4598/4599)
    for nm, x in (("floor_mat_fl", -0.40), ("floor_mat_fr", 0.40)):
        obj_from_bm(nm, bm_box(0.42, 0.62, 0.008, bevel=0.02, c=(x, 0.30, FLOOR_Z + 0.006)), "rubber", None, flo)


# =================================================================== ORTA KONSOL ALT, VİTES SEÇİCİ, EL FRENİ
def console_top(y):
    if y > 0.50:
        return 0.63
    if y > 0.40:
        return 0.47 + (y - 0.40) / 0.10 * 0.16
    if y > -0.02:
        return 0.43 + (y + 0.02) / 0.42 * 0.04
    return 0.40


def build_console(root):
    ys = [0.54, 0.50, 0.46, 0.42, 0.36, 0.25, 0.12, 0.0, -0.10, -0.20, -0.30, -0.36]
    secs = []
    for y in ys:
        t = console_top(y); w = 0.105
        secs.append([Vector(p) for p in ((-w, y, FLOOR_Z), (-w - 0.005, y, t - 0.035), (-w + 0.01, y, t), (w - 0.01, y, t),
                                          (w + 0.005, y, t - 0.035), (w, y, FLOOR_Z))])
    con = obj_from_bm("part_center_console", bm_loft(secs, closed=True, cap=True), "dash_grey", None, root)
    # kenar nervürleri (foto 4599: konsol yanlarında yükseltilmiş siyah kenar)
    for s in (-1, 1):
        path = [(s * 0.108, y, console_top(y) - 0.01) for y in (0.50, 0.42, 0.30, 0.10, -0.10, -0.30)]
        obj_from_bm(f"console_rib_{'l' if s < 0 else 'r'}", bm_sweep(path, 0.009, 8), "textured_black", None, con, smooth=True)
    # vites plakası (P..1 etiketleri), doku 90x200 mm
    gate_c = Vector((0.0, 0.255, 0.435))
    GF = frame(gate_c, (1, 0, 0), (0, 1, 0.10))
    textured_quad("gear_gate_plate", "gate_face.png", 0.09, 0.20, GF @ Matrix.Translation((0, 0, 0.002)), con)
    obj_from_bm("gear_gate_surround", bm_box(0.10, 0.215, 0.012, bevel=0.004, c=(0, 0, -0.004)), "textured_black", GF, con)
    # kış programı düğmesi (❄), kapının sağında N-D arası (foto 4599)
    wb = control("winter_button", at(GF, 0.033, 0.100 - 0.0735, 0.003), "push", [0, 0, -1],
                 [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.002)], "released", ["trans_winter_program"],
                 "Kış programı düğmesi (❄)", parent=con, momentary=True, toggles_mode="winter",
                 source="Foto 4599; el kitabı 4591 (Winterprogramm: P,R,N,D,3'te seçilebilir, 3. viteste kalkış)")
    obj_from_bm("winter_button_mesh", bm_cyl(0.0085, 0.006, 24, c=(0, 0, 0.002)), "black_plastic", wb.matrix_world, wb, smooth=True)
    decal("winter_button_icon", "ico_snow", 0.010, wb.matrix_world @ Matrix.Translation((0, 0, 0.0052)), wb, color=(0.45, 0.45, 0.45), mat_name="label_grey")
    anchor_at("ctl_winter_button", "out", wp(wb.matrix_world, 0, 0, -0.03), con)
    # ---- vites seçici kolu (AF13): pivot plakanın 0.21 m altında; P en önde
    piv = Vector((0.0, 0.255, 0.225))
    step = 5.73
    names = [("P", "P — Park"), ("R", "R — Geri"), ("N", "N — Boş"), ("D", "D — 1-4 vites"), ("3", "3 — 1-3 vites"),
             ("2", "2 — 1-2 vites"), ("1", "1 — yalnız 1. vites")]
    sel = control("gear_selector", Matrix.Translation(piv) @ Matrix.Rotation(math.radians(-3 * step), 4, 'X'), "lever", [1, 0, 0],
                  [st(s, lab, angle=i * step) for i, (s, lab) in enumerate(names)], "P",
                  ["reverse_lights", "starter_inhibit", "shift_lock_solenoid", "selector_position_sensor"], "Otomatik şanzıman vites seçici kolu (AF13)",
                  parent=root, circuit_map={"P": ["starter_inhibit"], "N": ["starter_inhibit"], "R": ["reverse_lights"]},
                  pivot_note="Dinlenme pozu = P (D dikey). Açı + = kol geriye.",
                  shift_lock_tr="P'den çıkış: kontak II + fren basılı + düğmeye bas. P/R ve 3→2→1 yönünde düğme gerekir (el kitabı 4590, opelbook)",
                  needs_button_from_to=[["P", "*"], ["*", "P"], ["N", "R"], ["D", "3"], ["3", "2"], ["2", "1"]],
                  source="Foto 4599 (P R N D 3 2 1), el kitabı 4590-4592, opelbook avtomaticheskaya-korobka")
    sel["mechanical"] = "selector_cable"
    # D'de dikey olacak şekilde: pivot P'de -17.2° (öne) -> R_x(-3*step)
    L_rod = 0.36
    rod = bm_cyl(0.008, L_rod, 12, c=(0, 0, L_rod / 2))
    obj_from_bm("gear_selector_rod", rod, "steel", sel.matrix_world, sel, smooth=True)
    gai = [(0, 0, 0.205), (0, 0, 0.23), (0, 0, 0.27), (0, 0, 0.31), (0, 0, 0.34)]
    gm = bm_sweep([Vector(p) for p in gai], lambda t: 0.034 - 0.022 * t, 14)
    obj_from_bm("gear_selector_gaiter", gm, "leather_black", sel.matrix_world, sel, smooth=True)
    knobM = sel.matrix_world @ Matrix.Translation((0, 0, 0.385))
    obj_from_bm("gear_selector_knob", bm_sphere(0.034, segs=24, scale=(1.12, 1.0, 0.95)), "textured_black", knobM, sel, smooth=True)
    obj_from_bm("gear_selector_knob_neck", bm_cyl(0.014, 0.04, 16, c=(0, 0, -0.03)), "textured_black", knobM, sel, smooth=True)
    # S düğmesi (sürücüye bakan yüzde, foto 4599) — sport programı
    SB = knobM @ Matrix.Translation((0.0, -0.030, 0.004)) @ Matrix.Rotation(math.radians(90), 4, 'X')
    sp = control("sport_button", SB, "push", [0, 0, -1], [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.002)],
                 "released", ["trans_sport_program"], "Sport programı düğmesi (S)", parent=sel, momentary=True, toggles_mode="sport",
                 source="Foto 4599; el kitabı 4591 (Taste S tippen)")
    obj_from_bm("sport_button_mesh", bm_cyl(0.0085, 0.006, 24, c=(0, 0, 0.001)), "black_plastic", SB, sp, smooth=True)
    decal("sport_button_s", "txt_s", 0.010, SB @ Matrix.Translation((0, 0, 0.0042)), sp)
    # kilit düğmesi (shift lock), topuzun sol yanında
    LB = knobM @ Matrix.Translation((-0.040, -0.004, 0.006)) @ Matrix.Rotation(math.radians(-90), 4, 'Y')
    lb = control("shift_lock_button", LB, "push", [0, 0, -1], [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.005)],
                 "released", [], "Vites kolu kilit düğmesi (topuz solunda)", parent=sel, momentary=True,
                 source="Foto 4599 (topuzun solunda çıkıntı), el kitabı 4590")
    obj_from_bm("shift_lock_button_mesh", bm_cyl(0.011, 0.014, 20, c=(0, 0, 0.0)), "textured_black", LB, lb, smooth=True)
    anchor_at("ctl_gear_selector", "out", piv + Vector((0.03, 0, 0)), con)
    # seçici kablosu kabin tarafı -> torpido duvarı (B2 ile buluşma)
    path = [piv + Vector((0, 0, -0.03)), Vector((0.0, 0.40, 0.245)), Vector((-0.02, 0.58, 0.32)), Vector((-0.05, 0.75, 0.45))]
    cab = obj_from_bm("part_selector_cable_cabin", bm_sweep(path, 0.0045, 8), "hose_black", None, root, smooth=True)
    obj_from_bm("selector_mechanism_base", bm_box(0.07, 0.16, 0.05, c=(0, 0.255, 0.215)), "cast_alu", None, cab)
    anchor_at("selector_cable", "cabin_end", (-0.05, 0.75, 0.45), cab)
    anchor_at("selector_cable", "lever_end", tuple(piv + Vector((0, 0, -0.03))), cab)
    # ---- el freni: pivot önde, kol arkaya; çekince arka uç yükselir
    hp = Vector((0.0, 0.03, 0.375))
    hb = control("handbrake", Matrix.Translation(hp), "lever", [1, 0, 0],
                 [st("released", "İndirilmiş", angle=0), st("applied", "Çekili", angle=-24)], "released", ["brake_warning"],
                 "El freni kolu", parent=root, circuit_map={"applied": ["brake_warning"]},
                 note_tr="Çekiliyken gösterge paneli fren lambası yanar (el kitabı 4560).")
    path = [hp + Vector((0, 0, 0)), hp + Vector((0, -0.12, 0.035)), hp + Vector((0, -0.25, 0.05))]
    obj_from_bm("handbrake_grip", bm_sweep(path, 0.019, 14, scale=(1.0, 0.85)), "textured_black", None, hb, smooth=True)
    obj_from_bm("handbrake_boot", bm_box(0.05, 0.22, 0.03, bevel=0.012, c=(0, -0.08, 0.395)), "leather_black", None, root, smooth=True)
    bt = control("handbrake_button", Matrix.Translation(hp + Vector((0, -0.262, 0.05))), "push", [0, 1, 0],
                 [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı (mandal açık)", travel=0.006)], "released", [],
                 "El freni bırakma düğmesi", parent=hb, momentary=True)
    obj_from_bm("handbrake_button_mesh", bm_cyl(0.008, 0.014, 16), "grey_plastic",
                bt.matrix_world @ Matrix.Rotation(math.radians(90), 4, 'X'), bt, smooth=True)
    anchor_at("handbrake_switch", "out", hp + Vector((0.03, 0.02, -0.04)), con)


# =================================================================== KOLTUKLAR
FAB_UV = 1.0 / 0.12      # seat_fabric.png karosu 0.12 m (8 sütun -> 1.5 cm desen adımı; denetim 08 / I12)


def seat_fabric():
    return L.tex_mat("seat_fabric_tex", "seat_fabric.png", rough=0.95)


def seat_plain():
    """Yanak ve başlık: düz koyu gri kumaş (foto 4598/4599)."""
    return L.tex_mat("seat_bolster_tex", "seat_bolster.png", rough=0.96)


def split_center(o, Minv, half):
    """Orta panel (|yerel x| < half, alt yüz hariç) desenli kumaş (malzeme 0), geri kalanı düz (malzeme 1)."""
    me = o.data
    Mw = o.matrix_world
    for p in me.polygons:
        c = Minv @ (Mw @ p.center)
        nz = (Mw.to_3x3() @ p.normal).z
        p.material_index = 0 if (abs(c.x) < half and nz > -0.5) else 1
    return o


def build_front_seat(root, side):
    sx = -1 if side == "l" else 1
    xc = sx * SEAT_X
    tag = "fl" if side == "l" else "fr"
    slide = control(f"seat_slide_{tag}", Matrix.Translation((xc, -0.10, FLOOR_Z)), "slider", [0, 1, 0],
                    [st("front", "En önde", travel=0.10), st("mid", "Orta (fotoğraftaki)", travel=0.0), st("rear", "En arkada", travel=-0.12)], "mid", [],
                    f"Ön koltuk ({'sürücü' if side == 'l' else 'yolcu'}) ileri-geri", parent=root, continuous=True, range=[-0.12, 0.10],
                    note_tr="Ön çubuk kaldırılınca kayar (ctl tüm koltuğu taşır). Mesafe doğrulanmadı.")
    fab = seat_fabric()
    hw = 0.25
    # orta panel ±0.145 (foto 4598/4599: desenli panel koltuk genişliğinin ~%60'ı); dikiş çizgisinde hafif çukur
    ring = [(-hw, 0), (-hw, 0.08), (-hw + 0.02, 0.135), (-hw + 0.05, 0.15), (-hw + 0.085, 0.128), (-0.145, 0.106), (-0.12, 0.112),
            (0, 0.108), (0.12, 0.112), (0.145, 0.106), (hw - 0.085, 0.128), (hw - 0.05, 0.15), (hw - 0.02, 0.135), (hw, 0.08), (hw, 0)]
    stations = [(-0.10, 1, 0, 1), (-0.05, 1, 0, 1), (0.05, 1, 0.005, 1), (0.15, 1, 0.015, 1), (0.25, 1, 0.028, 1),
                (0.31, 0.95, 0.033, 0.99), (0.345, 0.8, 0.034, 0.97), (0.365, 0.5, 0.03, 0.95), (0.372, 0.12, 0.03, 0.93)]
    secs = [[Vector((xc + x * ws, y, 0.42 + lift + z * zs)) for x, z in ring] for y, zs, lift, ws in stations]
    cu = obj_from_bm(f"seat_{tag}_cushion", bm_loft(secs, closed=True, uv_scale=FAB_UV), [fab, seat_plain()], None, slide, smooth=True)
    split_center(cu, Matrix.Translation((-xc, 0, 0)), 0.1455)
    obj_from_bm(f"seat_{tag}_base", bm_box(0.44, 0.44, 0.13, bevel=0.01, c=(xc, 0.13, 0.36)), "black_plastic", None, slide)
    for rx in (-0.17, 0.17):
        obj_from_bm(f"seat_{tag}_rail_{'a' if rx < 0 else 'b'}", bm_box(0.03, 0.62, 0.025, c=(xc + rx, 0.12, FLOOR_Z + 0.015)), "steel", None, root)
    obj_from_bm(f"seat_{tag}_side_shroud", bm_box(0.012, 0.36, 0.09, bevel=0.01, c=(xc + sx * 0.255, 0.08, 0.45)), "black_plastic", None, slide, smooth=True)
    # ileri-geri ayar çubuğu (ön alt)
    path = [(xc - 0.16, 0.37, 0.39), (xc - 0.12, 0.40, 0.385), (xc + 0.12, 0.40, 0.385), (xc + 0.16, 0.37, 0.39)]
    obj_from_bm(f"seat_{tag}_slide_bar", bm_sweep(path, 0.006, 8), "steel", None, slide, smooth=True)
    # sırtlık (pivot kalçada)
    rec = 20.0
    hinge = Vector((xc, -0.10, 0.50))
    BF = frame(hinge, (1, 0, 0), (0, -math.sin(math.radians(rec)), math.cos(math.radians(rec))))
    back = control(f"seat_back_{tag}", BF, "lever", [1, 0, 0],
                   [st("forward", "Öne katlı", angle=-40), st("upright", "Normal", angle=0), st("reclined", "Yatık", angle=25)], "upright", [],
                   f"Ön koltuk sırtlığı ({'sürücü' if side == 'l' else 'yolcu'}) eğim", parent=slide, continuous=True, range=[-40, 60])
    rb = [(-1, -0.05), (-1, 0.05), (-0.92, 0.11), (-0.80, 0.125), (-0.68, 0.09), (-0.58, 0.058), (-0.45, 0.065), (0, 0.06), (0.45, 0.065),
          (0.58, 0.058), (0.68, 0.09), (0.80, 0.125), (0.92, 0.11), (1, 0.05), (1, -0.05)]
    bst = [(0.0, 0.26, 1.0), (0.10, 0.26, 1.0), (0.30, 0.255, 1.0), (0.48, 0.245, 0.85), (0.58, 0.235, 0.6), (0.63, 0.22, 0.45),
           (0.66, 0.19, 0.4), (0.672, 0.12, 0.3)]
    secs = [[wp(BF, x * w, s, -(d * k if d > 0 else d * (1 if s < 0.6 else 0.7))) for x, d in rb] for s, w, k in bst]
    bk = obj_from_bm(f"seat_{tag}_backrest", bm_loft(secs, closed=True, uv_scale=FAB_UV), [fab, seat_plain()], None, back, smooth=True)
    split_center(bk, BF.inverted(), 0.58 * 0.26 + 0.001)
    hr = control(f"headrest_{tag}", at(BF, 0, 0.70, -0.01), "slider", [0, 1, 0],
                 [st("low", "Alt", travel=0.0), st("high", "Üst", travel=0.07)], "low", [], "Koltuk başlığı yükseklik", parent=back)
    obj_from_bm(f"headrest_{tag}_pad", bm_box(0.25, 0.17, 0.085, bevel=0.03, c=(0, 0.075, 0.0)), seat_plain(), hr.matrix_world, hr, smooth=True)
    for px in (-0.07, 0.07):
        obj_from_bm(f"headrest_{tag}_post_{'a' if px < 0 else 'b'}", bm_cyl(0.0055, 0.10, 10, c=(px, 0, 0)), "chrome",
                    hr.matrix_world @ Matrix.Rotation(math.radians(-90), 4, 'X'), hr)
    # eğim kolu (dış yan)
    rl = control(f"seat_recline_lever_{tag}", Matrix.Translation((xc + sx * 0.265, -0.06, 0.47)), "lever", [1, 0, 0],
                 [st("rest", "Serbest", angle=0), st("pulled", "Çekili (sırtlık serbest)", angle=-25, momentary=True)], "rest", [],
                 "Sırtlık eğim kolu", parent=slide)
    obj_from_bm(f"seat_{tag}_recline_handle", bm_box(0.015, 0.12, 0.03, bevel=0.008, c=(xc + sx * 0.265, -0.0, 0.47)), "black_plastic", None, rl, smooth=True)
    # kemer tokası (iç yan)
    obj_from_bm(f"seatbelt_buckle_{tag}", bm_box(0.03, 0.02, 0.10, bevel=0.006, c=(xc - sx * 0.27, -0.06, 0.55)), "black_plastic", None, slide, smooth=True)
    return slide


def build_rear_bench(root):
    fab = seat_fabric()
    g = empty("part_rear_seat", Matrix.Translation((0, -0.85, 0.40)), root)
    xs = [-0.63, -0.62, -0.58, -0.45, -0.30, -0.18, -0.10, 0.0, 0.10, 0.18, 0.30, 0.45, 0.58, 0.62, 0.63]
    def top(x):
        a = abs(x)
        return 0.17 - 0.012 * math.cos((a - 0.36) / 0.22 * math.pi / 2) if 0.14 < a < 0.58 else 0.17
    stations = [(-1.10, 1.0, 1.0), (-1.0, 1.0, 1.0), (-0.85, 1.0, 1.0), (-0.70, 1.02, 1.0), (-0.63, 0.95, 1.0), (-0.595, 0.75, 1.0), (-0.58, 0.35, 1.0)]
    secs = []
    for y, zs, ws in stations:
        sec = [Vector((-0.63, y, 0.40))] + [Vector((x, y, 0.40 + top(x) * zs)) for x in xs] + [Vector((0.63, y, 0.40))]
        secs.append(sec)
    cush = control("rear_seat_cushion", Matrix.Translation((0, -0.58, 0.40)), "lever", [1, 0, 0],
                   [st("down", "Normal", angle=0), st("up", "Öne kaldırılmış", angle=-95)], "down", [], "Arka koltuk minderi (öne kaldırılır)",
                   parent=g, note_tr="Caravan: minder öne kalkar, sırtlık katlanır (doğrulanmadı)")
    obj_from_bm("rear_seat_cushion_mesh", bm_loft(secs, closed=True, uv_scale=FAB_UV), fab, None, cush, smooth=True)
    # sırtlık 2/3 - 1/3 (bölünme yönü doğrulanmadı)
    rec = 14.0
    for nm, x0, x1 in (("left", -0.62, 0.205), ("right", 0.212, 0.62)):
        hinge = Vector(((x0 + x1) / 2, -1.08, 0.58))
        BF = frame(hinge, (1, 0, 0), (0, -math.sin(math.radians(rec)), math.cos(math.radians(rec))))
        bk = control(f"rear_backrest_{nm}", BF, "lever", [1, 0, 0],
                     [st("upright", "Dik", angle=0), st("folded", "Öne katlı (yük alanı)", angle=-88)], "upright", [],
                     f"Arka koltuk sırtlığı {'sol (2/3)' if nm == 'left' else 'sağ (1/3)'}", parent=g)
        hw = (x1 - x0) / 2
        rb = [(-hw, -0.05), (-hw, 0.05), (-hw + 0.03, 0.08), (0, 0.07), (hw - 0.03, 0.08), (hw, 0.05), (hw, -0.05)]
        bs = [(0.0, 1), (0.30, 1), (0.52, 0.95), (0.58, 0.7), (0.60, 0.3)]
        secs = [[wp(BF, x, s, -d * k) for x, d in rb] for s, k in bs]
        obj_from_bm(f"rear_backrest_{nm}_mesh", bm_loft(secs, closed=True, uv_scale=FAB_UV), fab, None, bk, smooth=True)
        rel = control(f"rear_backrest_release_{nm}", at(BF, (hw - 0.05) * (-1 if nm == "left" else 1), 0.60, -0.02), "push", [0, 1, 0],
                      [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı (kilit açık)", travel=-0.006)], "released", [],
                      f"Arka sırtlık kilit açma düğmesi ({nm})", parent=bk, momentary=True)
        obj_from_bm(f"rear_backrest_release_{nm}_mesh", bm_box(0.03, 0.012, 0.02, bevel=0.004), "red_plastic", rel.matrix_world, rel, smooth=True)
        hxs = [-0.42, 0.0] if nm == "left" else [0.42]
        for hx in hxs:
            obj_from_bm(f"rear_headrest_{'l' if hx < 0 else 'c' if hx == 0 else 'r'}", bm_box(0.22, 0.12, 0.07, bevel=0.025),
                        seat_plain(), at(BF, hx - (x0 + x1) / 2, 0.66, 0.0), bk, smooth=True)
    return g


# =================================================================== KAPI DÖŞEMELERİ (kapalı kapı pozunda)
def door_frame(side, xface):
    if side < 0:
        return frame((xface, 0, 0), (0, 1, 0), (0, 0, 1))     # yerel X = +y, Z = +x (kabine doğru)
    return frame((xface, 0, 0), (0, -1, 0), (0, 0, 1))        # yerel X = -y, Z = -x


def build_door_contacts(root):
    for tag, x, y in (("fl", -0.70, -0.20), ("fr", 0.70, -0.20), ("rl", -0.70, -1.02), ("rr", 0.70, -1.02)):
        c = control(f"door_contact_{tag}", Matrix.Translation((x, y, 0.55)), "push", [0, 1, 0],
                    [st("open", "Kapı açık (kontak kapalı devre)", travel=0.0), st("closed", "Kapı kapalı", travel=-0.006)], "closed",
                    ["interior_light_door"], f"Kapı kontak düğmesi ({tag})", parent=root, driven_by=f"door_{tag}",
                    note_tr="Kapı açılınca iç lamba (interior_light_switch 'door'). Konum yaklaşık.")
        obj_from_bm(f"door_contact_{tag}_plunger", bm_cyl(0.006, 0.02, 12), "rubber",
                    c.matrix_world @ Matrix.Rotation(math.radians(90), 4, 'X'), c, smooth=True)


def round_poly(pts, r=0.02, n=4):
    """2B çokgenin köşelerini r yarıçapla yuvarla (her köşeye n+1 nokta)."""
    out = []
    m = len(pts)
    for i in range(m):
        p0, p1, p2 = Vector((*pts[i - 1], 0)), Vector((*pts[i], 0)), Vector((*pts[(i + 1) % m], 0))
        a, b = (p0 - p1), (p2 - p1)
        la, lb = a.length, b.length
        rr = min(r, la * 0.45, lb * 0.45)
        a.normalize(); b.normalize()
        s, e = p1 + a * rr, p1 + b * rr
        for k in range(n + 1):
            t = k / n
            q = (1 - t) ** 2 * s + 2 * (1 - t) * t * p1 + t * t * e      # ikinci derece Bezier
            out.append((q.x, q.y))
    return out


# Denetim 08 / I14 (foto 4601, sol ön kapı; ölçek: döşeme boyu 1,035 m, ~1 mm/px):
#  - üstte boydan boya sert plastik pencere eşiği,
#  - arka üstte kumaş ekleme; altında kolçak, kolçak öne doğru çapraz yükselip çekme koluna dönüşür,
#  - çekme kolunun üst ucundan öne uzanan kabarık köprü: krom iç açma kolu siyah bir çanakta, önünde cam düğmesi,
#  - ortada geniş, açık gri kumaş alan; altta boydan boya harita cebi, ön altta yuvarlatılmış kare hoparlör ızgarası,
#  - ön üst köşede ayna üçgeninin altında koyu bir bölme.
# Arka kapıların fotoğrafı yok: aynı tasarım dili uygulanır (kolçak + çapraz çekme kolu + köprü + cep), kol ve kolu yerleri
# korunur, hoparlör eklenmez. Bu ayrıntılar doğrulanmadı.
# Arka kapı arka kenarı (gövde 10.10 sonrası, body.glb part_door_rl): kapanma çizgisi y≈-1.21'de z≈0.80'e kadar dik
# iner, sonra teker kemerine kıvrılır. (z, y) = döşeme kenarı, kapı dış kenarından ~1.2 cm içeride.
REAR_EDGE = [(0.33, -0.840), (0.36, -0.846), (0.44, -0.862), (0.52, -0.893), (0.56, -0.916), (0.60, -0.949), (0.64, -0.987),
             (0.68, -1.040), (0.72, -1.097), (0.76, -1.139), (0.80, -1.181), (0.84, -1.187), (0.965, -1.199)]


def rear_edge_y(z):
    for (z0, y0), (z1, y1) in zip(REAR_EDGE, REAR_EDGE[1:]):
        if z <= z1:
            return y0 + (y1 - y0) * (max(z, z0) - z0) / (z1 - z0)
    return REAR_EDGE[-1][1]


def _rear_inset(z0, z1, inset, n=6):
    return [(rear_edge_y(z) + inset, z) for z in [z0 + (z1 - z0) * i / n for i in range(n + 1)]]


DOOR_LAYOUT = {
    True: dict(insert=[(-0.095, 0.875), (0.300, 0.875), (0.252, 0.738), (-0.095, 0.738)],
               arm=(-0.105, 0.245), pull=[(0.225, 0.668, 0.040), (0.270, 0.700, 0.047), (0.315, 0.765, 0.049),
                                          (0.350, 0.835, 0.046), (0.375, 0.880, 0.034), (0.388, 0.898, 0.020)],
               bridge=(0.33, 0.52), handle_y=0.462, sw_y=0.600,
               mid=[(-0.030, 0.626), (0.240, 0.628), (0.365, 0.795), (0.665, 0.800), (0.835, 0.790), (0.842, 0.505),
                    (0.500, 0.492), (0.120, 0.515), (-0.030, 0.552)],
               pocket=(-0.110, 0.585), rail=(-0.170, 0.800)),
    False: dict(insert=[(-0.600, 0.875), (-0.648, 0.738)] + _rear_inset(0.738, 0.875, 0.070, 4),
                arm=(-0.965, -0.655), pull=[(-0.675, 0.668, 0.040), (-0.630, 0.700, 0.047), (-0.585, 0.765, 0.049),
                                            (-0.550, 0.835, 0.046), (-0.525, 0.880, 0.034), (-0.512, 0.898, 0.020)],
                bridge=(-0.365, -0.225), handle_y=-0.300, sw_y=-0.400,
                # arka uçta kolçak arkasından kumaş yeni şeridin içine, kenardan 3 cm içeride (z 0.52-0.735) uzanır
                mid=[(-0.900, 0.735), (-0.900, 0.628), (-0.660, 0.628), (-0.535, 0.795), (-0.225, 0.800), (-0.215, 0.505),
                     (-0.560, 0.492), (-0.800, 0.500)] + _rear_inset(0.52, 0.735, 0.030, 5),
                # cep minderin önünde (arka minder y>-0.58'e kadar, |x|<0.63) — fotoğraf yok, doğrulanmadı
                pocket=(-0.570, -0.235), rail=(-1.185, -0.215)),
}


def build_doorcard(root, tag):
    side = -1 if tag[1] == "l" else 1
    front = tag[0] == "f"
    xf = side * 0.665
    DF = door_frame(side, xf)
    sg = 1 if side < 0 else -1
    LY = DOOR_LAYOUT[front]

    def lp(y, z, d=0.0):
        return (y * sg, z, d)

    def W(y, z, d=0.0):
        return wp(DF, y * sg, z, d)

    def flat(name, pts, depth, d0, mat_, bevel=0.003, r=0.02):
        q = round_poly(pts, r) if r else pts
        q = [(y * sg, z) for y, z in q]
        if sg < 0:
            q = q[::-1]
        return obj_from_bm(name, bm_extrude(q, depth, d0, bevel=bevel), mat_, DF, grp)

    def loft_y(name, y0, y1, prof, mat_, n=10, taper0=0.4, taper1=0.4, smooth=True):
        """y boyunca (d,z) kesit süpürme; uçlarda derinlik 'taper' oranına iner."""
        secs = []
        for i in range(n + 1):
            t = i / n
            y = y0 + (y1 - y0) * t
            k = 1.0
            if t < 0.15:
                k = taper0 + (1 - taper0) * math.sin(t / 0.15 * math.pi / 2)
            elif t > 0.85:
                k = taper1 + (1 - taper1) * math.sin((1 - t) / 0.15 * math.pi / 2)
            secs.append([W(y, z, d * k) for d, z in prof])
        o = obj_from_bm(name, bm_loft(secs, closed=True, cap=True), mat_, None, grp)
        if smooth:
            smooth_by_angle(o, 50)
        return o

    if front:
        poly = [(-0.175, 0.33), (0.78, 0.33), (0.83, 0.42), (0.85, 0.80), (0.86, 0.965), (-0.175, 0.965)]
    else:
        poly = [(-0.20, 0.33)] + [(y, z) for z, y in REAR_EDGE] + [(-0.20, 0.965)]
    if sg < 0:
        poly = poly[::-1]
    cen = Vector((sum(p[0] for p in poly) / len(poly), 0, sum(p[1] for p in poly) / len(poly)))
    grp = empty(f"doorcard_{tag}", Matrix.Translation((xf, cen.x, cen.z)), root, 0.05)
    grp["note"] = "Kapı döşemesi grubu (kapalı kapı pozunda). Ajan D bunu door_" + tag + " pivotuna bağlar (dünya dönüşümünü koruyarak)."
    grp["attach_to"] = "door_" + tag          # denetim 08 / I17: hangi kapı pivotuna bağlanacağı (extras)
    pts = [(y * sg, z) for y, z in poly]
    obj_from_bm(f"doorcard_{tag}_panel", bm_extrude(pts, 0.03, -0.03, bevel=0.004), "dash_grey", DF, grp)
    # pencere eşiği (sert plastik, boydan boya)
    r0, r1 = LY["rail"]
    loft_y(f"doorcard_{tag}_sill_rail", r0, r1, [(0.0, 0.965), (0.018, 0.962), (0.027, 0.950), (0.026, 0.915), (0.016, 0.895),
                                                 (0.0, 0.888)], "dash_grey", n=12, taper0=0.6, taper1=0.6)
    # üst kumaş ekleme (kolçak ile eşik arasında, hafif gömük)
    flat(f"doorcard_{tag}_insert", LY["insert"], 0.004, 0.0, "fabric_grey", bevel=0.0015, r=0.03)
    # orta geniş kumaş alan (açık gri)
    flat(f"doorcard_{tag}_mid_field", LY["mid"], 0.005, 0.0, "fabric_grey", bevel=0.002, r=0.03)
    # kolçak: yatay yastık, öne doğru çekme koluna bağlanır
    a0, a1 = LY["arm"]
    arm_prof = [(0.0, 0.742), (0.026, 0.745), (0.052, 0.739), (0.064, 0.723), (0.066, 0.690), (0.060, 0.656), (0.041, 0.633), (0.0, 0.628)]
    loft_y(f"doorcard_{tag}_armrest", a0, a1, arm_prof, "dash_grey", n=12, taper0=0.35, taper1=0.85)
    # çapraz çekme kolu (kolçaktan köprüye yükselir) ve arkasındaki koyu tutma boşluğu
    path = [W(*p) for p in LY["pull"]]
    obj_from_bm(f"doorcard_{tag}_pull_handle", bm_sweep(path, 0.020, 12, scale=(0.9, 1.45)), "dash_grey", None, grp, smooth=True)
    pr = [W(y, z, 0.004) for y, z, d in LY["pull"]]
    obj_from_bm(f"doorcard_{tag}_pull_recess", bm_sweep(pr, 0.030, 8, scale=(0.15, 1.0)), "textured_black", None, grp, smooth=True)
    # köprü: çekme kolunun üst ucundan öne, krom kol çanağını taşır
    b0, b1 = LY["bridge"]
    br_prof = [(0.0, 0.905), (0.019, 0.903), (0.029, 0.893), (0.031, 0.860), (0.029, 0.818), (0.017, 0.802), (0.0, 0.798)]
    loft_y(f"doorcard_{tag}_bridge", min(b0, b1), max(b0, b1), br_prof, "dash_grey", n=10,
           taper0=0.9 if front else 0.35, taper1=0.35 if front else 0.9)
    # harita cebi (boydan boya, üstü açık) — alt sert plastik bölgede
    p0, p1 = LY["pocket"]
    pk = [(0.0, 0.350), (0.040, 0.356), (0.062, 0.388), (0.068, 0.440), (0.062, 0.487), (0.052, 0.503), (0.043, 0.500),
          (0.049, 0.470), (0.049, 0.430), (0.037, 0.405), (0.0, 0.400)]
    loft_y(f"doorcard_{tag}_pocket", p0, p1, pk, "textured_black", n=14, taper0=0.25, taper1=0.25 if not front else 0.55)
    if front:
        # yuvarlatılmış kare hoparlör ızgarası, cebin önünde (foto 4601)
        spk = [(0.588, 0.338), (0.776, 0.338), (0.776, 0.476), (0.588, 0.476)]
        flat(f"doorcard_{tag}_speaker_ring", spk, 0.024, 0.0, "dash_grey", bevel=0.006, r=0.04)
        spk_in = [(0.598, 0.348), (0.766, 0.348), (0.766, 0.466), (0.598, 0.466)]
        flat(f"doorcard_{tag}_speaker_grille", spk_in, 0.002, 0.024, "textured_black", bevel=0.0, r=0.032)
        # ön üst köşe: ayna üçgeninin altında koyu bölme (foto 4601)
        flat(f"doorcard_{tag}_front_trim", [(0.675, 0.812), (0.835, 0.812), (0.850, 0.930), (0.675, 0.930)], 0.008, 0.0,
             "textured_black", bevel=0.002, r=0.03)
        obj_from_bm(f"doorcard_{tag}_mirror_sail", bm_extrude([(p[0] * sg, p[1]) for p in ([(0.72, 0.965), (0.86, 0.965), (0.86, 1.06)] if sg > 0 else [(0.86, 1.06), (0.86, 0.965), (0.72, 0.965)])],
                    0.02, -0.01), "textured_black", DF, grp)
        conform(bpy.data.objects[f"doorcard_{tag}_mirror_sail"], 0.012)   # gövde v2: üst köşe A direği/cam kabuğunun içinde
        mj = control(f"mirror_adjust_{tag}", at(DF, 0.81 * sg, 1.0, 0.012), "lever", [1, 0, 0],
                     [st("up", "Yukarı", angle=-12), st("center", "Orta", angle=0), st("down", "Aşağı", angle=12)], "center", [],
                     f"Dış ayna ayar kolu ({'sol' if side < 0 else 'sağ'}, manuel kablolu)", parent=grp, mechanical="mirror_cable",
                     note_tr="İki eksenli joystick; ikinci eksen [0,1,0] ±12° (sol/sağ)", second_axis=[0, 1, 0], source="Foto 4601")
        obj_from_bm(f"mirror_adjust_{tag}_stick", bm_cyl(0.005, 0.03, 12, c=(0, 0, 0.015)), "black_plastic", mj.matrix_world, mj, smooth=True)
    # iç açma kolu (krom) köprü üzerindeki siyah çanakta
    handle_y, hz, dB = LY["handle_y"], 0.856, 0.031
    obj_from_bm(f"doorcard_{tag}_handle_recess", bm_box(0.128, 0.046, 0.010, bevel=0.009, c=lp(handle_y, hz, dB - 0.003)),
                "textured_black", DF, grp, smooth=True)
    hd = control(f"door_handle_{tag}", at(DF, (handle_y + 0.05) * sg, hz, dB + 0.004), "lever", [0, 1, 0],
                 [st("rest", "Serbest", angle=0), st("pulled", "Çekildi (kapı açılır)", angle=28 * sg, momentary=True)], "rest", [],
                 f"Kapı iç açma kolu ({tag})", parent=grp, mechanical="door_latch_" + tag)
    obj_from_bm(f"door_handle_{tag}_mesh", bm_box(0.100, 0.019, 0.011, bevel=0.0055, c=(-0.05 * sg, 0, 0.002)), "chrome", hd.matrix_world, hd, smooth=True)
    # kilit pimi (pencere eşiği üstü, arka)
    pin_y = -0.10 if front else -1.115     # arka: yeni arka kenarın ~8 cm önü (ön kapıdaki gibi)
    pn = control(f"door_lock_{tag}", Matrix.Translation((xf + side * -0.012, pin_y, 0.975)), "slider", [0, 0, 1],
                 [st("unlocked", "Açık (yukarı)", travel=0.0), st("locked", "Kilitli (aşağı)", travel=-0.012)], "unlocked",
                 ["central_locking"] if tag == "fl" else [], f"Kapı kilit pimi ({tag})", parent=grp,
                 note_tr="Merkezi kilit varsa tüm pimler birlikte hareket eder (doğrulanmadı)")
    obj_from_bm(f"door_lock_{tag}_pin", bm_cyl(0.005, 0.03, 12, c=(0, 0, 0.0)), "grey_plastic", pn.matrix_world, pn, smooth=True)
    # cam düğmesi (foto 4601: ön kapıda kolun önünde oval tuş). Arka kapılar: KOLLU cam (kullanıcı doğruladı 09.10.2026)
    sw_y = LY["sw_y"]
    if not front:
        cr = control(f"window_crank_{tag}", at(DF, sw_y * sg, hz - 0.024, 0.012), "rotary", [0, 0, 1],
                     [st("closed", "Cam kapalı", angle=0), st("half", "Yarı açık", angle=-1080), st("open", "Cam açık", angle=-2160)],
                     "closed", [], f"Cam kolu ({tag}, manuel)", parent=grp, mechanical="window_regulator_" + tag,
                     source="Kullanıcı doğrulaması 09.10.2026", verified=True,
                     note_tr="Arka camlar elle (manivela) açılır; elektrik devresi yok. Tur sayısı ve kolun döşemedeki yeri doğrulanmadı.")
        obj_from_bm(f"window_crank_{tag}_hub", bm_cyl(0.016, 0.012, 20, c=(0, 0, 0.006)), "black_plastic", cr.matrix_world, cr, smooth=True)
        obj_from_bm(f"window_crank_{tag}_arm", bm_box(0.075, 0.014, 0.008, bevel=0.004, c=(0.035, 0, 0.014)), "black_plastic", cr.matrix_world, cr, smooth=True)
        obj_from_bm(f"window_crank_{tag}_knob", bm_cyl(0.010, 0.028, 16, c=(0.068, 0, 0.030)), "grey_plastic", cr.matrix_world, cr, smooth=True)
        obj_from_bm(f"window_crank_{tag}_rosette", bm_cyl(0.024, 0.006, 24, c=lp(sw_y, hz - 0.024, 0.006)), "textured_black", DF, grp, smooth=True)
    else:
        obj_from_bm(f"doorcard_{tag}_switch_boss", bm_box(0.040, 0.062, 0.018, bevel=0.007, c=lp(sw_y, hz, 0.009)), "dash_grey", DF, grp, smooth=True)
        sw = control(f"window_switch_{tag}", at(DF, sw_y * sg, hz, 0.024), "toggle", [1, 0, 0],
                     [st("down", "Aşağı (alt yarıya bas)", angle=-9, momentary=True), st("off", "Nötr", angle=0),
                      st("up", "Yukarı (üst yarıyı çek)", angle=9, momentary=True)], "off",
                     [f"window_{tag}"], f"Elektrikli cam düğmesi ({tag})", parent=grp,
                     circuit_map={"up": [f"window_{tag}"], "down": [f"window_{tag}"]}, requires_tr="Kontak II",
                     source="Foto 4601", verified=True)
        obj_from_bm(f"window_switch_{tag}_rocker", bm_box(0.018, 0.032, 0.010, bevel=0.005, c=(0, 0, 0.004)), "black_plastic", sw.matrix_world, sw, smooth=True)
        obj_from_bm(f"window_switch_{tag}_bezel", bm_box(0.026, 0.044, 0.006, bevel=0.003, c=lp(sw_y, hz, 0.019)), "textured_black", DF, grp, smooth=True)
        anchor_at(f"door_{tag}", "window_motor", wp(DF, 0.30 * sg, 0.62, -0.06), grp)
    # gövde v2 kabuğu: döşeme parçaları kabuğun içinde kalsın
    for o in [o for o in grp.children_recursive if o.type == 'MESH' and o.name.startswith("doorcard_")]:
        conform(o, 0.012)
    return grp


# =================================================================== TAVAN, DİREKLER, AYNA, GÜNLÜK, LAMBA
# =================================================================== DİREK KAPLAMALARI (direk düzeltmesi 11.10)
# Eski kaplamalar kabuktan bağımsız eliptik borulardı: A direğinde boyalı sacın iç yüzü ve ön cam kenarı görünüyor,
# C kaplaması yan bagaj camının arkasında ayrı bir kolon gibi duruyordu. Yeni kaplamalar kabuk yüzeyinden türetilir:
# iki sınır eğrisi (cam kenarı / kapı açıklığı) arası body_shape.F yüzeyine izdüşürülür ve içe ötelenir. Böylece
# kaplama direği boydan boya, düz ve kesintisiz kaplar; cam kenarını ~0,5-1,2 cm örter. Sınırlar body_layout'tan.
import body_layout as BL


def _interp_line(pts, t, xi, yi):
    P = sorted(pts, key=lambda p: p[xi])
    if t <= P[0][xi]:
        a, b = P[0], P[1]
    elif t >= P[-1][xi]:
        a, b = P[-2], P[-1]
    else:
        a, b = next((a, b) for a, b in zip(P, P[1:]) if a[xi] <= t <= b[xi])
    u = (t - a[xi]) / (b[xi] - a[xi] + 1e-12)
    return a[yi] + u * (b[yi] - a[yi])


def _side_pt(s, y, z):
    """Yan kabuk noktası (x işareti s)."""
    lo, hi = 0.2, 1.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if skin_F((s * mid, y, z)) > 0: lo = mid
        else: hi = mid
    return Vector((s * 0.5 * (lo + hi), y, z))


def _to_skin(q, n):
    """q noktasını n doğrultusunda kabuk yüzeyine taşı."""
    a, b = q - n * 0.15, q + n * 0.15
    if skin_F(tuple(a)) <= 0:
        return q
    for _ in range(40):
        m = (a + b) * 0.5
        if skin_F(tuple(m)) > 0: a = m
        else: b = m
    return (a + b) * 0.5


def _pillar_panel(name, pairs, mat_, parent, d_vis, d_back, n_across=9, edge=0.006):
    """pairs: [(P_on, P_off)] kabuk üzerindeki sınır noktaları (kesit kesit). Kesit boyunca kabuğa izdüşürülüp
    içe ötelenmiş kapalı panel. d_vis/d_back: u (0..1) -> kabin yüzü / kabuk tarafı derinliği."""
    secs = []
    for P0, P1 in pairs:
        n0, n1 = skin_normal(tuple(P0)), skin_normal(tuple(P1))
        surf, nrm = [], []
        for k in range(n_across):
            u = k / (n_across - 1)
            nn = (n0 * (1 - u) + n1 * u).normalized()
            p = _to_skin(P0.lerp(P1, u), nn)
            surf.append(p); nrm.append(skin_normal(tuple(p)))
        us = [k / (n_across - 1) for k in range(n_across)]
        front = [p - nn * d_vis(u) for p, nn, u in zip(surf, nrm, us)]
        back = [p - nn * d_back(u) for p, nn, u in zip(surf, nrm, us)]
        secs.append(front + back[::-1])
    bm = bm_loft(secs, closed=True, cap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = obj_from_bm(name, bm, mat_, None, parent, smooth=True)
    smooth_by_angle(o, 50.0)
    conform(o, 0.010)
    return o


def _span(n, a, b):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def build_pillar_a_trim(s, root):
    """A direği: ön cam kenarından (camın 1,2 cm içi) ön kapı açıklığına (A_FRAME'in 0,8 cm önü), y 0,72 -> 0,215."""
    rear = list(BL.A_FRAME) + [(0.80, 0.972)]
    pairs = []
    for y in _span(16, 0.72, 0.215):
        xw, zw = BL.windscreen_edge(y, BL.WS_INSET + BL.WS_FRIT + 0.012)
        za = _interp_line(rear, y, 0, 1) + 0.008
        pairs.append((Vector((s * xw, y, zw)), _side_pt(s, y, za)))
    bow = lambda u: 0.018 + 0.010 * math.sin(math.pi * u)
    return _pillar_panel(f"pillar_a_trim_{'l' if s < 0 else 'r'}", pairs, "headliner_grey", root,
                         bow, lambda u: bow(u) - 0.008)


def build_pillar_b_trim(s, root):
    """B direği: iki kapı çerçevesinin iç yüzünün (6,5 cm) içinde, dikiş çizgisinin 4,5 cm önünden 7,5 cm arkasına."""
    pairs = []
    for z in _span(12, 0.95, 1.37):
        yb = _interp_line(BL.B_LINE, z, 1, 0)
        pairs.append((_side_pt(s, yb + 0.045, z), _side_pt(s, yb - 0.075, z)))
    bow = lambda u: 0.088 + 0.006 * math.sin(math.pi * u)
    return _pillar_panel(f"pillar_b_trim_{'l' if s < 0 else 'r'}", pairs, "grey_plastic", root, bow, lambda u: 0.076)


def build_pillar_c_trim(s, parent):
    """C direği: arka kapı havalandırma camının arka kenarından yan bagaj camının ön kenarına (camların 0,5 cm içi).
    Kapı çerçevesi (2,2 cm) ve gövde açıklık flanşının (5 cm) içinde kalır."""
    vent = [p for p in BL.VENT_GLASS if p[0] < -1.04]          # arka kenar
    qg = [BL.QUARTER_GLASS[0], BL.QUARTER_GLASS[-1]]           # ön kenar
    pairs = []
    for z in _span(12, 0.97, 1.36):
        y0 = _interp_line(vent, min(z, 1.33), 1, 0) - 0.005
        y1 = _interp_line(qg, min(z, 1.338), 1, 0) + 0.005
        pairs.append((_side_pt(s, y0, z), _side_pt(s, y1, z)))
    bow = lambda u: 0.060 + 0.008 * math.sin(math.pi * u)
    return _pillar_panel(f"pillar_c_trim_{'l' if s < 0 else 'r'}", pairs, "grey_plastic", parent, bow, lambda u: 0.056)


def build_pillar_d_trim(s, parent):
    """D direği: yan bagaj camının arka kenarından (0,5 cm içi) köşeyi dönüp bagaj kapağı açıklığına (0,8 cm dışı)."""
    q = BL.QUARTER_GLASS
    qrear = [p for p in q if p[0] < -1.75 and p[1] < 1.337]
    tg = [(x, z) for x, z in BL.TAILGATE_RZ if x > 0]
    pairs = []
    for z in _span(12, 0.98, 1.33):
        yq = _interp_line(qrear, z, 1, 0) + 0.005
        xt = _interp_line(tg, z, 1, 0) + 0.008
        pairs.append((_side_pt(s, yq, z), Vector((s * xt, rear_skin_y(s * xt, z), z))))
    bow = lambda u: 0.032 + 0.008 * math.sin(math.pi * u)
    return _pillar_panel(f"pillar_d_trim_{'l' if s < 0 else 'r'}", pairs, "grey_plastic", parent, bow, lambda u: bow(u) - 0.010)



def build_roof(root, roof_z):
    nx, ny = 17, 30
    xs = [-0.64 + 1.28 * i / (nx - 1) for i in range(nx)]
    ys = [-1.82 + 2.06 * j / (ny - 1) for j in range(ny)]     # gövde v2: arka uç bagaj kapağı açıklığında (arka camın önünde)
    secs = []
    for y in ys:
        secs.append([Vector((x, y, roof_z(x, y))) for x in xs])
    bm = bm_loft(secs)
    for f in bm.faces:
        if f.normal.z > 0:
            f.normal_flip()
    hl = obj_from_bm("part_headliner", bm, "headliner_grey", None, root, smooth=True)
    conform(hl, 0.012, max_edge=0.05)
    zf = lambda x, y: roof_z(x, y) - 0.012
    # iç lamba (ön, ayna arkasında) 3 konumlu
    lpz = zf(0, 0.10)
    LF = frame((0, 0.10, lpz), (1, 0, 0), (0, 1, 0)) @ Matrix.Rotation(math.radians(180), 4, 'Y')
    obj_from_bm("interior_light_housing", bm_box(0.12, 0.06, 0.015, bevel=0.006, c=(0, 0, 0.004)), "grey_plastic", LF, hl, smooth=True)
    lamp("interior_front", "tt_led", 0.08, LF @ Matrix.Translation((0, -0.005, 0.0122)), "white", hl, h=0.03)
    L.LAMPS_EXTRA.append({"id": "interior_front", "mesh": "lamp_interior_front", "symbol": "lamp", "color": "white", "location_tr": "Tavan ön",
                          "meaning_tr": "İç aydınlatma (kapı açılınca / sürekli)", "source": "El kitabı 4585"})
    il = control("interior_light_switch", LF @ Matrix.Translation((0, 0.020, 0.012)), "toggle", [1, 0, 0],
                 [st("on", "Sürekli açık", angle=-10), st("door", "Kapı kontağı", angle=0), st("off", "Kapalı", angle=10)], "door",
                 ["interior_light"], "İç lamba anahtarı (3 konum)", parent=hl,
                 circuit_map={"on": ["interior_light"], "door": ["interior_light_door"]}, note_tr="Konum sırası doğrulanmadı")
    obj_from_bm("interior_light_rocker", bm_box(0.022, 0.010, 0.006, bevel=0.002), "black_plastic", il.matrix_world, il, smooth=True)
    anchor_at("interior_lamp", "bulb", (0, 0.10, lpz - 0.01), hl)
    # iç dikiz aynası
    mz = zf(0, 0.20)
    mg = empty("part_rear_view_mirror", Matrix.Translation((0, 0.18, mz - 0.05)), root)
    obj_from_bm("mirror_stem", bm_sweep([(0, 0.215, mz + 0.01), (0, 0.20, mz - 0.03), (0, 0.185, mz - 0.05)], 0.007, 8), "black_plastic", None, mg, smooth=True)
    MF = frame((0, 0.178, mz - 0.075), (1, 0, 0), (0, 0.15, 1))
    dip = control("mirror_dip", MF, "toggle", [1, 0, 0],
                  [st("day", "Gündüz", angle=0), st("night", "Gece (karartma)", angle=-5)], "day", [], "İç ayna gece/gündüz tırnağı", parent=mg)
    obj_from_bm("mirror_housing", bm_box(0.24, 0.065, 0.03, bevel=0.012, c=(0, 0, 0.0)), "black_plastic", MF, dip, smooth=True)
    obj_from_bm("mirror_glass", bm_box(0.22, 0.052, 0.002, c=(0, 0, -0.0155)), "mirror_glass", MF, dip)
    # güneşlikler
    for s, nm in ((-1, "left"), (1, "right")):
        sz = zf(s * 0.33, 0.17)
        vf = frame((s * 0.33, 0.17, sz - 0.012), (1, 0, 0), (0, 1, 0))
        sv = control(f"sunvisor_{nm}", vf, "lever", [1, 0, 0],
                     [st("up", "Yukarıda", angle=0), st("down", "İndirilmiş", angle=80)], "up", [], f"Güneşlik ({'sürücü' if s < 0 else 'yolcu'})",
                     parent=hl, continuous=True, range=[0, 90])
        obj_from_bm(f"sunvisor_{nm}_panel", bm_box(0.38, 0.16, 0.022, bevel=0.01, c=(s * 0.0, -0.085, -0.012)), "headliner_grey", vf, sv, smooth=True)
    # tutamaklar
    for nm, x, y in (("fr", 0.58, 0.0), ("rl", -0.58, -0.75), ("rr", 0.58, -0.75)):
        z = zf(x, y) - 0.02
        s = 1 if x > 0 else -1
        obj_from_bm(f"grab_handle_{nm}", bm_sweep([(x, y - 0.13, z + 0.01), (x - s * 0.04, y - 0.10, z - 0.03), (x - s * 0.045, y, z - 0.035),
                                                   (x - s * 0.04, y + 0.10, z - 0.03), (x, y + 0.13, z + 0.01)], 0.011, 10), "grey_plastic", None, hl, smooth=True)
    # direk kaplamaları
    for s in (-1, 1):
        build_pillar_a_trim(s, root)                                  # direk düzeltmesi 11.10: kabuktan türetilen panel
        pb = build_pillar_b_trim(s, root)
        # emniyet kemeri (ön)
        tag = "fl" if s < 0 else "fr"
        x0 = s * 0.64
        belt = [(x0, -0.21, 1.22), (s * 0.645, -0.205, 0.95), (s * 0.645, -0.20, 0.60), (s * 0.635, -0.19, 0.40)]
        bg = obj_from_bm(f"part_seatbelt_{tag}", bm_sweep(belt, 0.024, 6, scale=(0.08, 1.0)), "belt_grey", None, root, smooth=True)
        bg["note"] = "Kemer boştayken B direği boyunca sarılı (takılı kemer pozu yok)"
        obj_from_bm(f"seatbelt_{tag}_upper_anchor", bm_box(0.02, 0.05, 0.07, bevel=0.008, c=(x0, -0.21, 1.22)), "black_plastic", None, bg, smooth=True)
    return hl


# =================================================================== BAGAJ (Caravan)
def build_boot(root, roof_z):
    BZ = 0.60
    g = empty("part_load_area", Matrix.Translation((0, -1.65, BZ)), root)
    obj_from_bm("load_floor_front", bm_box(1.20, 0.08, 0.02, c=(0, -1.30, BZ)), "carpet_dark", None, g)
    fl = control("boot_floor_cover", Matrix.Translation((0, -1.34, BZ + 0.01)), "lever", [1, 0, 0],
                 [st("closed", "Kapalı", angle=0), st("open", "Kaldırılmış (stepne yuvası)", angle=-70)], "closed", [],
                 "Bagaj taban kapağı (stepne yuvası)", parent=g)
    obj_from_bm("boot_floor_cover_panel", bm_box(1.06, 0.68, 0.018, c=(0, -1.69, BZ)), L.tex_mat("carpet_tex", "carpet.png"), None, fl)
    obj_from_bm("boot_floor_handle", bm_box(0.10, 0.02, 0.006, c=(0, -2.0, BZ + 0.011)), "black_plastic", None, fl)
    obj_from_bm("spare_wheel_well", bm_cyl(0.33, 0.20, 32, c=(0, -1.70, BZ - 0.12)), "bay_dark", None, g)
    obj_from_bm("spare_wheel", bm_cyl(0.30, 0.17, 32, c=(0, -1.70, BZ - 0.12)), "rubber", None, g, smooth=True)
    obj_from_bm("load_sill_trim", bm_box(1.10, 0.05, 0.08, bevel=0.01, c=(0, -2.035, BZ - 0.02)), "black_plastic", None, g, smooth=True)
    for s in (-1, 1):
        nm = "l" if s < 0 else "r"
        conform(obj_from_bm(f"boot_side_trim_{nm}", bm_box(0.03, 0.80, 0.40, c=(s * 0.635, -1.62, BZ + 0.20)), "dash_grey", None, g), 0.012)
        obj_from_bm(f"boot_wheel_arch_{nm}", bm_box(0.14, 0.62, 0.22, bevel=0.04, c=(s * 0.56, -1.33, BZ + 0.11)), "dash_grey", None, g, smooth=True)
        # Sütun kaplamaları gövdenin içe eğimini izler (entegrasyon: gövde iç yarı genişliği
        # y=-1.15'te z0.95→0.765, z1.35→0.534; y=-2.0'de z0.95→0.591 ölçüldü)
        # Gövde v2 (09.10): body_shape.F ile ölçüldü. y=-1.15'te iç yarı genişlik z0.96→0.759, z1.10→0.689,
        # z1.24→0.656, z1.35→0.61. Kaplama y boyunca geniş (±0.11), kabuğa dik yönde ince (±0.0175); ekseni kabuktan ~3,5 cm içeride.
        # Gövde 10.10: arka kapı çerçevesinin arka kenarı z0.96 y-1.211 -> z1.38 y-1.142; çeyrek cam hemen arkasında
        # (z1.01 y-1.229 -> z1.31 y-1.172). Kaplama kapı kenarının 1 cm arkasından başlar, ~7 cm geniş (y boyunca).
        # Direk düzeltmesi 11.10: C ve D kaplamaları kabuktan türetilir (build_pillar_c_trim / build_pillar_d_trim).
        build_pillar_c_trim(s, g)
        build_pillar_d_trim(s, g)
    lamp("luggage", "tt_led", 0.05, frame((-0.615, -1.75, BZ + 0.33), (0, -1, 0), (0, 0, 1)), "white", g, h=0.02)
    anchor_at("luggage_lamp", "bulb", (-0.62, -1.75, BZ + 0.33), g)
    L.LAMPS_EXTRA.append({"id": "luggage", "mesh": "lamp_luggage", "symbol": "lamp", "color": "white", "location_tr": "Bagaj sol yan",
                          "meaning_tr": "Bagaj lambası (bagaj kapağı açıkken)", "source": "El kitabı 4585 (Gepäckraumbeleuchtung)"})
    # bagaj örtüsü (sarmal): kaset arka sırtlığın arkasında
    cz = 0.99
    obj_from_bm("cargo_cover_cassette", bm_cyl(0.035, 1.18, 20, c=(0, 0, 0)), "grey_plastic",
                Matrix.Translation((0, -1.25, cz)) @ Matrix.Rotation(math.radians(90), 4, 'Y'), g, smooth=True)
    cv = control("cargo_cover", Matrix.Translation((0, -1.27, cz)), "slider", [0, -1, 0],
                 [st("retracted", "Sarılı", travel=0.0, scale_y=0.02), st("extended", "Çekili (yükü örter)", travel=0.0, scale_y=1.0)], "extended", [],
                 "Bagaj örtüsü (sarmal perde)", parent=g, mode="scale",
                 note_tr="Web: perde mesh'inin yerel Y ölçeği 1→0.02 (kaset tarafına sarılır).")
    obj_from_bm("cargo_cover_blind", bm_box(1.12, 0.70, 0.004, c=(0, -0.35, 0)), "black_plastic", cv.matrix_world, cv)

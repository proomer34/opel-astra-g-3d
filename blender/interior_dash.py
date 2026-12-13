"""Ajan C — torpido, gösterge paneli, direksiyon, kollar, orta konsol üst (TID, radyo, klima), torpido gözü, sigorta kutusu, pedallar.
Ölçüler: foto 4598/4599/4600, el kitabı 4551/4560, gövde kesitleri (astra.glb)."""
import math, json, os, bpy, bmesh
from mathutils import Vector, Matrix
from interior_lib import *
import interior_lib as L

# ---------------------------------------------------------------- ana konumlar (Blender m)
WHEEL_C = Vector((-0.37, 0.40, 0.93))     # direksiyon merkezi (gövde kesitine göre; görevdeki y=0.30 yerine 0.40, rapora bak)
COL_ANG = 22.0                             # kolon eğimi (yataydan)
CLUSTER_C = Vector((-0.37, 0.665, 0.968))   # gösterge yüzü merkezi
CLUSTER_TILT = 15.0
STACK_O = Vector((0.0, 0.555, 0.88))       # orta konsol yüz çerçevesi orijini (radyo merkezi)
STACK_TILT = 12.0
DCOL = Vector((0, -math.cos(math.radians(COL_ANG)), math.sin(math.radians(COL_ANG))))   # kolondan sürücüye


def P_col(s):
    """Kolon ekseninde direksiyon merkezinden s metre ileride nokta."""
    return WHEEL_C - DCOL * s


# =================================================================== TORPİDO GÖVDESİ
# Denetim 08 / I2 (foto 4598): yolcu tarafı tek parça, bombeli bir yüzey. Üst yüzey ön camın iç yüzüne kadar uzanır,
# öne doğru dolgun bir eğriyle (süperelips) aşağı kıvrılır ve torpido gözünün hemen üstündeki kırım çizgisinde biter.
# Kırım yüksekliği orta konsolun yanında radyonun üst kenarı hizasında, sağ uçtaki menfez yuvasına doğru yükselir.
# Sürücü tarafında kırım daha yüksek (sol menfez/far anahtarı modülü ve gösterge kaşı). Üst yükseklik ve ön kenar her
# x için gövde kabuğundan (body_shape.F) okunur: ön cam iç yüzünün 1.2-1.5 cm içinde kalır.
_SKIN_TOP = {}


def skin_top_z(x, y, z0=0.8, z1=1.5):
    k = (round(x, 3), round(y, 3))
    if k not in _SKIN_TOP:
        lo, hi = z0, z1
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if skin_F((x, y, mid)) > 0: lo = mid
            else: hi = mid
        _SKIN_TOP[k] = lo
    return _SKIN_TOP[k]


def dash_crease_z(x):
    """Bombeli üst yüzeyin alt kırım çizgisi (yolcu: torpido gözü üstü; sürücü: menfez/gösterge yüzü)."""
    if x < -0.20:
        return 0.945
    if x < -0.12:
        return 0.945 + (0.905 - 0.945) * (x + 0.20) / 0.08
    e = abs(x)
    if e < 0.15:
        return 0.905
    if e < 0.45:
        return 0.905 + (e - 0.15) / 0.30 * 0.02
    return min(0.955, 0.925 + (e - 0.45) / 0.10 * 0.03)


DASH_N_TOP = 12


def dash_profile(x):
    """(y,z) kapalı kesit: ön cam dibi -> bombe -> kırım -> yüz -> alt -> torpido duvarı -> ön cam dibi."""
    e = abs(x)
    zt = min(1.045, skin_top_z(x, 0.78) - 0.035)
    yf = 0.70
    for yy in [0.70 + 0.005 * i for i in range(61)]:
        if skin_top_z(x, yy) < zt + 0.015:
            break
        yf = yy
    zc = dash_crease_z(x)
    yc, yk = 0.548, min(0.80, yf - 0.06)
    a, b, n = yk - yc, zt - zc, 2.6
    top = [(yf, zt - 0.004), (0.5 * (yf + yk), zt)]
    for i in range(DASH_N_TOP):            # süperelips çeyreği: (yk, zt) -> (yc, zc), merkez (yk, zc)
        th = (i + 1) / DASH_N_TOP * math.pi / 2
        cy, sy = math.cos(th), math.sin(th)
        top.append((yk - a * sy ** (2 / n), zc + b * cy ** (2 / n)))
    drv = 1.0 if x < -0.12 else 0.0
    low = 0.665 + 0.02 * drv
    face = [(0.549, zc - 0.012), (0.553, zc - 0.035), (0.557, min(0.80, zc - 0.07)), (0.568, 0.72), (0.58, low),
            (0.64, low - 0.012), (0.75, low - 0.005), (0.86, 0.70), (0.875, 0.85), (yf - 0.01, zt - 0.03)]
    return top + face


def build_dash(root):
    xs = [-0.655, -0.645, -0.625, -0.60, -0.56, -0.50, -0.43, -0.37, -0.30, -0.24, -0.20, -0.16, -0.12, -0.08, -0.04, 0.0,
          0.04, 0.08, 0.12, 0.16, 0.20, 0.26, 0.33, 0.40, 0.45, 0.50, 0.55, 0.60, 0.625, 0.645, 0.655]
    secs = []
    for x in xs:
        pr = dash_profile(x)
        e = abs(x)
        sh = 0.0 if e < 0.62 else (e - 0.62) * 0.5       # uçlarda hafif içe çekme (kapı döşemesi |x|=0.665'te)
        secs.append([Vector((x, y + sh, z - sh * 0.5)) for y, z in pr])
    bm = bm_loft(secs, closed=True, cap=True)
    dash = obj_from_bm("part_dashboard", bm, "dash_grey", parent=root, smooth=False)
    conform(dash, 0.012, max_edge=0.03)
    # kesimler: gösterge yuvası, torpido gözü, sol göz, orta konsol (konsol çerçevesiyle aynı daralan çevre)
    cuts = []
    CF = tilt_frame(CLUSTER_C, CLUSTER_TILT)
    cuts.append(obj_from_bm("_cut1", bm_box(0.335, 0.17, 0.25, c=(0, 0, 0.11)), "dash_grey", CF))
    cuts.append(obj_from_bm("_cut2", bm_box(0.44, 0.10, 0.19, c=(0.355, 0.56, 0.7825)), "dash_grey"))
    cuts.append(obj_from_bm("_cut3", bm_box(0.18, 0.10, 0.055, c=(-0.53, 0.56, 0.69)), "dash_grey"))
    cuts.append(obj_from_bm("_cut4", bm_extrude(stack_outline(-0.004, top=0.235), 0.30, -0.006), "dash_grey", SF()))
    for c in cuts:
        mod = dash.modifiers.new("b", 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = c; mod.solver = 'EXACT'
        bpy.context.view_layer.objects.active = dash
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(c)
    smooth_by_angle(dash, 38)
    weighted_normals(dash)
    # gösterge siperi (hood)
    secs = []
    hx = [-0.565, -0.55, -0.52, -0.45, -0.37, -0.29, -0.22, -0.19, -0.175]
    for x in hx:
        f = min(1.0, (min(x + 0.565, -0.175 - x)) / 0.045)
        dz = -0.075 * (1 - f)
        prof = [(0.72, 0.998), (0.66, 1.075), (0.60, 1.092), (0.548, 1.086), (0.528, 1.066), (0.538, 1.058),
                (0.585, 1.072), (0.645, 1.060), (0.69, 0.990)]
        secs.append([Vector((x, y, z + dz * (1 if z > 1.0 else 0.3))) for y, z in prof])
    smooth_by_angle(obj_from_bm("dash_cluster_hood", bm_loft(secs, closed=True), "dash_grey", parent=dash), 40)
    # ön cam dibi defrost ızgaraları (üst yüzeyin ön kenarında)
    for x in (-0.45, 0.0, 0.45):
        yy = dash_profile(x)[1][0] - 0.01
        zz = min(1.045, skin_top_z(x, 0.78) - 0.035) + 0.001
        obj_from_bm(f"dash_defrost_grille_{'lcr'[[-0.45, 0, 0.45].index(x)]}", bm_box(0.30 if x == 0 else 0.16, 0.025, 0.004,
                    c=(x, yy, zz)), "textured_black", parent=dash)
    # yolcu tarafı yan menfez yuvası (foto 4598: sağ menfez bombeden çıkan ayrı bir çıkıntıda)
    RPF = tilt_frame((0.598, 0.542, 0.905), 4, yaw_deg=-15)
    obj_from_bm("dash_vent_pod_right", bm_box(0.115, 0.092, 0.05, bevel=0.012, c=(0, 0, -0.022)), "dash_grey", RPF, dash, smooth=True)
    # alt diz paneli (sürücü) ve yolcu altı kapak
    obj_from_bm("dash_knee_panel_driver", bm_box(0.52, 0.04, 0.10, bevel=0.01, c=(-0.42, 0.60, 0.635)), "dash_grey", parent=dash)
    obj_from_bm("dash_lower_cover_passenger", bm_box(0.50, 0.30, 0.02, c=(0.40, 0.72, 0.64)), "dash_grey", parent=dash)
    # torpido duvarı yalıtımı (iç taraf)
    obj_from_bm("firewall_insulation", bm_box(1.30, 0.02, 0.30, c=(0, 0.835, 0.62)), "carpet_dark", parent=root)
    return dash


# =================================================================== GÖSTERGE PANELİ (ayrılabilir)
LAMPS = []   # (id, symbol_key, color, mm_x, mm_y, size_mm, meaning)


def mmc(x, y):
    """yüz mm (sol üst 0,0; 330x165) -> yerel metre"""
    return (x - 165) / 1000.0, (82.5 - y) / 1000.0


def build_cluster(root):
    lay = json.load(open(os.path.join(L.TEX, "layout.json")))
    CF = tilt_frame(CLUSTER_C, CLUSTER_TILT)
    grp = empty("part_instrument_cluster", CF, root, 0.03)
    grp["removal_axis"] = [0, 0, 1]
    grp["removal_travel"] = 0.12
    grp["note"] = "Gösterge paneli öne (yerel +Z, sürücüye) çekilerek çıkar. Soğuk lehim: PCB faz 7'de."
    # gövde
    obj_from_bm("cluster_housing", bm_box(0.335, 0.168, 0.075, bevel=0.008, c=(0, 0, -0.042)), "black_plastic", CF, grp)
    textured_quad("cluster_face", "cluster_face.png", 0.330, 0.165, CF, grp, rough=0.5)
    # çerçeve (bezel)
    bm = bmesh.new()
    def ring(w, h, z, r):
        pts = []
        for k in range(32):
            a = 2 * math.pi * k / 32
            cx, cy = math.cos(a), math.sin(a)
            pts.append(bm.verts.new((max(-1, min(1, cx * 1.5)) * (w / 2 - r) + cx * r, max(-1, min(1, cy * 1.5)) * (h / 2 - r) + cy * r, z)))
        return pts
    o1, i1, o2, i2 = ring(0.346, 0.178, 0.0, 0.03), ring(0.326, 0.160, 0.0, 0.025), ring(0.346, 0.178, 0.01, 0.03), ring(0.326, 0.160, 0.01, 0.025)
    for a, b in ((o1, i1), (o2, i2), (o1, o2), (i1, i2)):
        for k in range(32):
            bm.faces.new((a[k], a[(k + 1) % 32], b[(k + 1) % 32], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    obj_from_bm("cluster_bezel", bm, "black_plastic", CF, grp)
    lens = obj_from_bm("cluster_lens", bm_box(0.328, 0.162, 0.002, c=(0, 0, 0.013)), L.lens_mat(), CF, grp)
    # ibreler
    GA = lay["gauges"]
    specs = {"tach": (-135, 135, 0.040, "rpm", 0, 7000), "speedo": (-135, 135, 0.042, "km/h", 0, 220),
             "coolant": (-50, 50, 0.016, "°C", 50, 130), "fuel": (-50, 50, 0.016, "doluluk", 0, 1)}
    names = {"tach": "tacho", "speedo": "speedo", "coolant": "coolant", "fuel": "fuel"}
    gauges = []
    for k, (a0, a1, ln, unit, vmin, vmax) in specs.items():
        cx, cy, r = GA[k]
        x, y = mmc(cx, cy)
        pv = empty(f"gauge_{names[k]}_needle", at(CF, x, y, 0.004, rz=-a0), grp, 0.01)
        pv["axis"] = [0, 0, -1]
        pv["sweep_deg"] = a1 - a0; pv["min"] = vmin; pv["max"] = vmax; pv["unit"] = unit
        pv["note"] = "rest = minimum değer; açı = (değer-min)/(max-min)*sweep, yerel eksen etrafında (sürücüden bakınca saat yönü +)"
        w = 0.0032 if ln > 0.03 else 0.0024
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in ((-w / 2, -0.012, 0), (w / 2, -0.012, 0), (w * 0.15, ln, 0), (-w * 0.15, ln, 0),
                                         (-w / 2, -0.012, 0.0015), (w / 2, -0.012, 0.0015), (w * 0.15, ln, 0.0015), (-w * 0.15, ln, 0.0015))]
        for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
            bm.faces.new([vs[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        obj_from_bm(f"needle_{k}", bm, "needle_white", pv.matrix_world, pv)
        obj_from_bm(f"needle_cap_{k}", bm_cyl(0.0075 if ln > 0.03 else 0.0045, 0.004, 20, c=(0, 0, 0.002)), "knob_black",
                    pv.matrix_world, pv, smooth=True)
        gauges.append({"id": names[k], "mesh": f"gauge_{names[k]}_needle", "type": "gauge", "axis": [0, 0, -1],
                       "unit": unit, "min": vmin, "max": vmax, "sweep_deg": a1 - a0, "dial_angle_min": a0, "dial_angle_max": a1,
                       "rest": "min", "verified": False,
                       "source": "El kitabı 4560 (13161 T) çizimi ve foto 4598; ölçek uçları fotoğraftan, açılar yaklaşık"})
    gauges[0]["note_tr"] = "Devir 0-7000 d/d, kırmızı bölge 6300'den (doğrulanmadı). Rölanti 828 d/d (docs/02) = %.1f°" % (828 / 7000 * 270)
    # LCD (km sayacı) ve trip düğmesi
    x, y = mmc(222, 103.5)
    od = obj_from_bm("display_odometer", bm_quad(0.028, 0.011), "display_lcd", at(CF, x, y, 0.001), grp)
    tx, ty = mmc(250, 118)
    # trip düğmesi lens içinden çıkar
    c = control("trip_reset", at(CF, tx, ty, 0.014), "push", [0, 0, -1],
                [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.003)], "released",
                ["cluster_trip_reset"], "Günlük km sıfırlama / saat ayar düğmesi (Stellknopf)", parent=grp, momentary=True)
    obj_from_bm("trip_reset_knob", bm_cyl(0.0035, 0.012, 16, c=(0, 0, 0.002)), "knob_black", c.matrix_world, c, smooth=True)
    # ikaz lambaları (el kitabı 4560-4562, 13161 T benzinli düzen)
    T = [("fog_front", "ico_fog_front", "green", 156, 11, 7, "Ön sis farı açık (bu araçta ön sis farı tuşu boş — takılı olmayabilir)"),
         ("high_beam", "ico_highbeam", "blue", 165, 11, 7, "Uzun far / selektör"),
         ("fog_rear", "ico_fog_rear", "amber", 174, 11, 7, "Arka sis lambası açık"),
         ("turn_left", "ico_turn_left", "green", 159.5, 18.5, 7, "Sol sinyal (hızlı yanıp sönme: ampul arızası)"),
         ("turn_right", "ico_turn_right", "green", 170.5, 18.5, 7, "Sağ sinyal"),
         ("headlamp_range_fault", "tt_range_fault", "amber", 31, 61, 7, "Otomatik far yükseklik ayarı arızası (yalnız xenon; bu araçta kullanılmıyor)"),
         ("trans_winter", "tt_winter", "amber", 288, 57, 7, "Otomatik şanzıman kış programı (❄) etkin [konum doğrulanmadı]"),
         ("trans_sport", "tt_sport", "amber", 300, 57, 7, "Otomatik şanzıman sport programı (S) etkin"),
         ("engine_cooling", "tt_cooling_ctrl", "amber", 96, 96, 7, "Elektronik kontrollü motor soğutma / klima soğutma devresi arızası"),
         ("glow_plug", "tt_glow", "amber", 108, 96, 7, "Kızdırma bujisi (dizel; Z16XE'de kullanılmaz)"),
         ("gearbox", "tt_immo", "amber", 120, 96, 7, "Motor elektroniği / şanzıman elektroniği / immobilizer arızası; yanıp sönerse immobilizer"),
         ("charge", "tt_battery", "red", 96, 105, 7, "Şarj (alternatör) — motor çalışınca söner"),
         ("engine", "tt_engine", "amber", 108, 105, 7, "Egzoz emisyon / motor arıza lambası (MIL)"),
         ("oil_pressure", "tt_oil", "red", 120, 105, 7, "Yağ basıncı — motor çalışınca söner"),
         ("airbag", "tt_airbag", "red", 22, 135, 7, "Hava yastığı / kemer gergisi sistemi"),
         ("seatbelt", "tt_seatbelt", "red", 33, 135, 7, "Emniyet kemeri takılmadı"),
         ("brake", "tt_brake", "red", 60, 135, 7, "Fren sistemi: el freni çekili veya hidrolik seviyesi düşük"),
         ("tc", "tt_tc", "amber", 266, 131, 7, "Çekiş kontrolü (TC) — donanıma bağlı"),
         ("abs", "tt_abs", "amber", 280, 131, 7, "ABS arızası"),
         ("fuel_reserve", "tt_fuel", "amber", 294, 131, 7, "Yakıt rezervi (yanıp sönerse yakıt bitti)"),
         ("trailer_turn", "tt_trailer", "green", 309, 131, 7, "Römork sinyali")]
    for lid, key, color, mx, my, sz, meaning in T:
        x, y = mmc(mx, my)
        lamp(lid, key, sz / 1000.0, at(CF, x, y, 0.0012), color, grp)
        LAMPS.append({"id": lid, "mesh": "lamp_" + lid, "symbol": key, "color": color, "location_tr": "Gösterge paneli",
                      "meaning_tr": meaning, "source": "El kitabı foto 4560-4562 (13161 T)"})
    # PCB yer tutucu + bağlantı (faz 7'de ayrıntılandırılacak)
    pcb = obj_from_bm("part_cluster_pcb", bm_box(0.30, 0.13, 0.0016, c=(0, 0, -0.012)), "pcb_green", CF, grp)
    pcb["note"] = "Yer tutucu. Soğuk lehim noktaları faz 7'de modellenecek."
    obj_from_bm("cluster_connector", bm_box(0.05, 0.018, 0.02, c=(0.02, -0.04, -0.088)), "black_plastic", CF, grp)
    anchor_at("instrument_cluster", "conn", wp(CF, 0.02, -0.04, -0.10), grp)
    return grp, gauges


# =================================================================== DİREKSİYON, KOLON, KOLLAR, KONTAK
def build_steering(root):
    WF = tilt_frame(WHEEL_C, COL_ANG)
    # kolon ve kaplama
    colgrp = empty("part_steering_column", WF, root)
    obj_from_bm("steering_column_tube", bm_cyl(0.022, 0.42, 20, c=(0, 0, -0.25)), "steel", WF, colgrp, smooth=True)
    sh = bm_box(0.105, 0.115, 0.20, bevel=0.025, c=(0, -0.018, -0.165))
    obj_from_bm("steering_column_shroud", sh, "textured_black", WF, colgrp, smooth=True)
    # direksiyon simidi
    wheel = control("steering_wheel", WF, "rotary", [0, 0, -1],
                    [st("left_lock", "Sol sonuna kadar", angle=-520), st("center", "Düz", angle=0),
                     st("right_lock", "Sağ sonuna kadar", angle=520)], "center", [],
                    "Direksiyon simidi (deri, 3 kollu, sürücü hava yastıklı)", parent=root,
                    range=[-520, 520], continuous=True,
                    note_tr="Kilitten kilide ~2,9 tur (doğrulanmadı). Kontak 0'da direksiyon kilidi devrede.")
    R = 0.185
    ring = [(math.cos(2 * math.pi * k / 72) * R, math.sin(2 * math.pi * k / 72) * R, 0.035) for k in range(72)]
    obj_from_bm("steering_rim", bm_sweep(ring, 0.018, 14, closed=True, scale=(1, 1.12)), "leather_black", WF, wheel, smooth=True)
    for nm, ang in (("l", 188), ("r", -8), ("b", 270)):
        a = math.radians(ang)
        p0 = (math.cos(a) * 0.07, math.sin(a) * 0.07 - 0.01, 0.03); p1 = (math.cos(a) * 0.175, math.sin(a) * 0.175, 0.035)
        obj_from_bm(f"steering_spoke_{nm}", bm_sweep([p0, p1], 0.013, 10, scale=(1, 1.9)), "leather_black", WF, wheel, smooth=True)
    hub_pts = []
    for ang, rr in ((150, 0.105), (165, 0.11), (180, 0.105), (200, 0.085), (230, 0.075), (260, 0.105), (270, 0.115),
                    (280, 0.105), (310, 0.075), (340, 0.085), (0, 0.105), (15, 0.11), (30, 0.105), (60, 0.07), (90, 0.06), (120, 0.07)):
        a = math.radians(ang); hub_pts.append((math.cos(a) * rr * 1.06, math.sin(a) * rr * 1.06 - 0.01))
    hub = obj_from_bm("part_airbag_driver", bm_extrude(hub_pts, 0.05, 0.03, bevel=0.016), "leather_black", WF, wheel, smooth=True)
    decal("airbag_logo_opel", "ico_opel", 0.042, at(WF, 0, 0.0, 0.0812), hub, mat_name="label_chrome", color=(0.8, 0.8, 0.82))
    decal("airbag_text", "txt_airbag", 0.05, at(WF, 0.045, -0.05, 0.0812, rz=55), hub)
    hb = control("horn", at(WF, 0, 0, 0.078), "push", [0, 0, -1],
                 [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.003)], "released", ["horn"],
                 "Korna düğmeleri (göbeğin sol ve sağ üst köşesi; ikisi de aynı devre)", parent=wheel, momentary=True,
                 source="El kitabı 4554 (12379 T), foto 4598")
    for side, sx in (("left", -1), ("right", 1)):
        bm_ = at(WF, sx * 0.083, 0.035, 0.078, rz=sx * -20)
        obj_from_bm(f"horn_button_{side}", bm_box(0.026, 0.022, 0.008, bevel=0.004), "leather_black", bm_, hb, smooth=True)
        decal(f"horn_icon_{side}", "ico_horn", 0.012, bm_ @ Matrix.Translation((0, 0, 0.0042)), hb, color=(0.25, 0.25, 0.25), mat_name="label_dark")
    # ---- sol kol: sinyal + far (el kitabı 4551 no.4)
    base_s = 0.085
    for side in ("left", "right"):
        sx = -1 if side == "left" else 1
        base = P_col(base_s) + Vector((sx * 0.052, 0, 0.012))
        PF = tilt_frame(base, COL_ANG)                      # yerel Z = kolon (sürücüye), Y = kolon yukarı
        if side == "left":
            p2 = control("indicator_stalk", PF, "lever", [0, 0, 1],
                         [st("left", "Sol sinyal (aşağı)", angle=12), st("left_lane", "Sol şerit değiştirme (yaylı)", angle=6, momentary=True),
                          st("neutral", "Nötr (kısa far)", angle=0), st("right_lane", "Sağ şerit değiştirme (yaylı)", angle=-6, momentary=True),
                          st("right", "Sağ sinyal (yukarı)", angle=-12),
                          st("main", "Uzun far (ileri it)", angle=0, angle2=-8),
                          st("flash", "Selektör (kendine çek, yaylı)", angle=0, angle2=6, momentary=True)], "neutral",
                         ["turn_left", "turn_right", "high_beam", "headlight_flash"], "Sinyal / far kolu (sol)", parent=colgrp,
                         axis2=[0, 1, 0], pose_rule="R(axis, angle) * R(axis2, angle2), ikisi de aynı pivotta",
                         circuit_map={"left": ["turn_left"], "left_lane": ["turn_left"], "right": ["turn_right"], "right_lane": ["turn_right"],
                                      "main": ["high_beam"], "flash": ["headlight_flash"]},
                         note_tr="Uzun far yalnız far anahtarı 'kısa far'dayken; selektör her zaman.",
                         source="opelbook vyklyuchateli-i-knopki; foto 4598")
            dec_key = "ico_stalk_turn"
        else:
            p2 = control("wiper_stalk", PF, "lever", [0, 0, 1],
                         [st("single", "Tek silme (aşağı, yaylı) [doğrulanmadı]", angle=-8, momentary=True), st("off", "Kapalı (0)", angle=0),
                          st("int", "Aralıklı", angle=8), st("slow", "Yavaş", angle=16), st("fast", "Hızlı", angle=24),
                          st("wash", "Ön cam yıkama (kendine çek, yaylı)", angle=0, angle2=-7, momentary=True),
                          st("rear", "Arka silecek (ileri, kilitli)", angle=0, angle2=8),
                          st("rear_wash", "Arka yıkama (ileri basılı tut)", angle=0, angle2=14, momentary=True)], "off",
                         ["wiper_front_interval", "wiper_front_slow", "wiper_front_fast", "washer_front", "wiper_rear", "washer_rear"],
                         "Silecek / yıkama kolu (sağ)", parent=colgrp, axis2=[0, 1, 0],
                         pose_rule="R(axis, angle) * R(axis2, angle2), ikisi de aynı pivotta",
                         circuit_map={"single": ["wiper_front_slow"], "int": ["wiper_front_interval"], "slow": ["wiper_front_slow"], "fast": ["wiper_front_fast"],
                                      "wash": ["washer_front", "wiper_front_slow"], "rear": ["wiper_rear"], "rear_wash": ["wiper_rear", "washer_rear"]},
                         source="El kitabı foto 4554 (14055 H, 14056 H, 14057 H)")
            dec_key = "ico_wiper"
        # kol gövdesi: dışarı (sx*X), hafif sürücüye ve yukarı
        d = Vector((sx * 1.0, -0.22, 0.10)).normalized()
        pts = [base + d * t for t in (0.0, 0.05, 0.10, 0.135)]
        obj_from_bm(f"{side}_stalk_body", bm_sweep(pts, lambda t: 0.0085 - 0.002 * t, 12), "black_plastic", None, p2, smooth=True)
        tipM = frame(base + d * 0.135, d, (0, 0, 1))
        obj_from_bm(f"{side}_stalk_tip", bm_cyl(0.0105, 0.04, 16, c=(0, 0, 0)), "black_plastic",
                    tipM @ Matrix.Rotation(math.radians(90), 4, 'Y') @ Matrix.Translation((0, 0, 0.0)), p2, smooth=True)
        du = d if sx > 0 else -d
        decal(f"{side}_stalk_symbol", dec_key, 0.022, frame(base + d * 0.130 + Vector((0, -0.0112, 0.0)), du, (0, 0, 1)), p2)
    # ---- kontak kilidi (kolonun sağı) — el kitabı: 0 / I / II / III
    lock_c = P_col(0.115) + Vector((0.062, 0.0, 0.010))
    kdir = Vector((0.55, -0.78, 0.30)).normalized()
    ku = Vector((0, 0, 1)).cross(kdir).normalized()
    KF = frame(lock_c, ku, kdir.cross(ku))          # yerel Z = kdir (anahtar ekseni, sürücüye/sağa)
    ign = empty("part_ignition_switch", KF, colgrp)
    obj_from_bm("ignition_lock_bezel", bm_cyl(0.017, 0.012, 24, c=(0, 0, -0.004)), "chrome", KF, ign, smooth=True)
    obj_from_bm("ignition_lock_face", bm_cyl(0.0125, 0.004, 24, c=(0, 0, 0.003)), "black_plastic", KF, ign, smooth=True)
    key = control("ignition_key", KF, "key", [0, 0, -1],
                  [st("0", "0 — Kontak kapalı, direksiyon kilitli, anahtar çıkar", angle=0),
                   st("I", "I — Direksiyon kilidi açık, aksesuar (radyo)", angle=30),
                   st("II", "II — Kontak açık (ikaz lambaları, yakıt pompası ön basınç)", angle=60),
                   st("III", "III — Marş (bırakınca II'ye döner)", angle=90, momentary=True, returns_to="II")], "0",
                  ["accessory", "ignition_on", "starter"], "Kontak anahtarı ve direksiyon kilidi", parent=ign,
                  circuit_map={"I": ["accessory"], "II": ["accessory", "ignition_on"], "III": ["ignition_on", "starter"]},
                  removable_in=["0"], source="opelbook zamok-zazhiganiya; docs/05 §7",
                  note_tr="Açılar doğrulanmadı (tipik 0/30/60/90°). Marş yalnız vites kolu P veya N'deyken (starter_inhibit).")
    blade = bm_box(0.0025, 0.009, 0.030, c=(0, 0, 0.004))
    bow = bm_box(0.004, 0.030, 0.032, bevel=0.006, c=(0, 0, 0.034))
    obj_from_bm("ignition_key_mesh", join_bms(blade, bow), "black_plastic", KF, key, smooth=True)
    obj_from_bm("ignition_key_blade", bm_box(0.0022, 0.0085, 0.022, c=(0, 0, 0.008)), "steel", KF, key)
    anchor_at("ctl_ignition_key", "in", wp(KF, 0, 0, -0.05), ign)
    anchor_at("ctl_ignition_key", "out", wp(KF, 0.008, 0, -0.05), ign)
    anchor_at("ctl_ignition_key", "out_15a", wp(KF, -0.008, 0, -0.05), ign)
    anchor_at("ctl_ignition_key", "out_50", wp(KF, 0, 0.008, -0.05), ign)
    return wheel


# =================================================================== FAR ANAHTARI MODÜLÜ + SOL KANAL
def build_left_pod(root, dash):
    MF = at(tilt_frame((-0.600, 0.538, 0.812), 6, yaw_deg=15), 0, 0, 0)
    pod = empty("part_light_switch", MF, root)
    obj_from_bm("light_switch_housing", bm_box(0.074, 0.090, 0.030, bevel=0.004, c=(0, 0, -0.016)), "textured_black", MF, pod)
    textured_quad("light_switch_face", "lightswitch_face.png", 0.068, 0.084, MF, pod)
    # çekme (iç aydınlatma sürekli) -> döndürme
    pull = control("light_switch_pull", at(MF, 0, 0.012, 0), "toggle", [0, 0, 1],
                   [st("in", "İçeride", travel=0.0), st("out", "Çekili — iç aydınlatma sürekli açık", travel=0.006)], "in",
                   ["interior_light"], "Far anahtarı çekme konumu (iç aydınlatma sürekli)", parent=pod,
                   circuit_map={"out": ["interior_light"]}, source="El kitabı foto 4585 (Innenbeleuchtung: Dauerbetrieb Lichtschalter ziehen)")
    rot = control("light_switch", at(MF, 0, 0.012, 0, rz=30), "rotary", [0, 0, -1],
                  [st("off", "0 — Kapalı", angle=0), st("park", "Park (Standlicht)", angle=30),
                   st("dipped", "Kısa far (Abblendlicht)", angle=60)], "off",
                  ["parking_light_left", "parking_light_right", "tail_light_left", "tail_light_right", "licence_plate_light",
                   "instrument_illumination", "dipped_beam_left", "dipped_beam_right"],
                  "Far anahtarı (döner)", parent=pull,
                  circuit_map={"park": ["parking_light_left", "parking_light_right", "tail_light_left", "tail_light_right", "licence_plate_light", "instrument_illumination"],
                               "dipped": ["parking_light_left", "parking_light_right", "tail_light_left", "tail_light_right", "licence_plate_light", "instrument_illumination", "dipped_beam_left", "dipped_beam_right"]},
                  source="Foto 4600 (O / park / kısa far, düğme 11 yönünde = 0), el kitabı 4584")
    obj_from_bm("light_switch_knob", bm_cyl(0.020, 0.012, 32, c=(0, 0, 0.006), bevel=0.002), "knob_black", rot.matrix_world, rot, smooth=True)
    obj_from_bm("light_switch_grip", bm_box(0.009, 0.040, 0.008, bevel=0.003, c=(0, 0, 0.015)), "knob_black", rot.matrix_world, rot, smooth=True)
    decal("light_switch_knob_mark", "ico_bulb_knob", 0.011, rot.matrix_world @ Matrix.Translation((0, 0.008, 0.0192)), rot)
    decal("light_switch_knob_line", "ico_wedge_dimmer", 0.004, rot.matrix_world @ Matrix.Translation((0, 0.0165, 0.0192)), rot, h=0.006)
    anchor_at("ctl_light_switch", "out", wp(MF, 0, 0.012, -0.03), pod)
    # alt sıra: far yükseklik tekeri, ön sis (boş tuş), arka sis, gösterge aydınlatma tekeri
    yrow = -0.0255
    rng = control("headlight_range", at(MF, -0.0265, yrow, 0.0), "rotary", [1, 0, 0],
                  [st("0", "0 — Ön koltuklar dolu", angle=0), st("1", "1 — Tüm koltuklar dolu", angle=25),
                   st("2", "2 — Tüm koltuklar + bagaj yüklü", angle=50), st("3", "3 — Sürücü + bagaj tam yüklü", angle=75)], "0",
                  ["headlight_range"], "Far yükseklik ayar tekerleği (manuel)", parent=pod,
                  source="El kitabı foto 4584 (Caravan tablosu); muayene 2024: sağ far ayarı çalışmıyordu (docs/02)")
    obj_from_bm("headlight_range_wheel", bm_cyl(0.011, 0.007, 24, c=(0, 0, 0)), "knob_black",
                rng.matrix_world @ Matrix.Rotation(math.radians(90), 4, 'Y'), rng, smooth=True)
    dim = control("dimmer", at(MF, 0.0265, yrow, 0.0), "rotary", [1, 0, 0],
                  [st("min", "En karanlık", angle=-40), st("mid", "Orta", angle=0), st("max", "En parlak", angle=40)], "mid",
                  ["instrument_illumination"], "Gösterge/ekran aydınlatma tekerleği (Rändelrad)", parent=pod, range=[-40, 40], continuous=True,
                  source="Foto 4600; el kitabı 4585 (Instrumentenbeleuchtung)")
    obj_from_bm("dimmer_wheel", bm_cyl(0.011, 0.007, 24, c=(0, 0, 0)), "knob_black",
                dim.matrix_world @ Matrix.Rotation(math.radians(90), 4, 'Y'), dim, smooth=True)
    for cid, xo, key, circ, nm, note in (
            ("fog_front", -0.0085, None, [], "Boş tuş (ön sis farı yok)",
             "Kullanıcı doğruladı (09.10.2026): araçta ön sis farı YOK. Sol tuş kör tapa, devresi yok."),
            ("fog_rear", 0.0095, "ico_fog_rear", ["fog_rear"], "Arka sis lambası düğmesi", "Foto 4600; el kitabı 4584")):
        b = control(cid, at(MF, xo, yrow, 0.0), "toggle", [0, 0, -1],
                    [st("off", "Kapalı", travel=0.0), st("on", "Açık (basılı kalır değil; her basışta değişir)", travel=0.0025)], "off",
                    circ, nm, parent=pod, note_tr=note, latching=True,
                    requires_tr="Ön sis: park/kısa far açık; arka sis: kısa far veya ön sis açık")
        obj_from_bm(f"{cid}_button", bm_box(0.0175, 0.022, 0.008, bevel=0.002, c=(0, 0, 0.003)), "black_plastic", b.matrix_world, b, smooth=True)
        if key:
            decal(f"{cid}_symbol", key, 0.010, b.matrix_world @ Matrix.Translation((0, -0.003, 0.0072)), b)
        anchor_at("ctl_" + cid, "out", wp(MF, xo, yrow, -0.03), pod)
    # sol yan havalandırma
    build_vent(root, "left", tilt_frame((-0.600, 0.534, 0.905), 4, yaw_deg=15), wheel_side=1, h=0.064, wr=0.027)
    build_vent(root, "right", tilt_frame((0.600, 0.534, 0.905), 4, yaw_deg=-15), wheel_side=-1, h=0.064, wr=0.027)
    # denetim 08 / I11 (foto 4600): menfez ve far anahtarı tek, belirgin çıkıntılı siyah bir modülde; anahtar paneli
    # modülün içinde hafif gömük. Dış kenar |x| <= 0.658 (kapı döşemesi 0.665'te).
    PF = tilt_frame((-0.596, 0.538, 0.858), 5, yaw_deg=15)
    pod_s = obj_from_bm("light_switch_pod_surround", bm_box(0.126, 0.214, 0.038, bevel=0.012, segs=3, c=(0, 0, -0.011)), "dash_grey", PF, dash)
    for i, (cx, cy, w_, h_) in enumerate(((0.0, 0.047, 0.114, 0.078), (-0.004, -0.046, 0.080, 0.096))):
        c = obj_from_bm(f"_ps{i}", bm_box(w_, h_, 0.08, c=(cx, cy, 0.0)), "dash_grey", PF)
        mod = pod_s.modifiers.new("b", 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = c; mod.solver = 'EXACT'
        bpy.context.view_layer.objects.active = pod_s
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(c)
    smooth_by_angle(pod_s, 40)
    weighted_normals(pod_s)
    # sürücü altı saklama gözü (arkasında kabin sigorta kutusu) — el kitabı 4551 no.27
    TF = tilt_frame((-0.53, 0.583, 0.665), 3)
    tray = control("storage_left", TF, "lever", [1, 0, 0],
                   [st("closed", "Kapalı", angle=0), st("open", "Açık (sigorta kutusuna erişim)", angle=75)], "closed", [],
                   "Sol saklama gözü / sigorta kutusu kapağı (Ablagefach, Sicherungskasten)", parent=root,
                   source="El kitabı 4551 no.27; opelbook predohraniteli (gözü aç, yan dilleri bastır, geri katla)")
    obj_from_bm("storage_left_lid", bm_box(0.172, 0.050, 0.010, bevel=0.003, c=(0, 0.025, 0.004)), "dash_grey", TF, tray, smooth=True)
    obj_from_bm("storage_left_handle", bm_box(0.05, 0.007, 0.006, bevel=0.002, c=(0.0, 0.041, 0.010)), "textured_black", TF, tray)
    obj_from_bm("storage_left_bin", bm_box(0.165, 0.045, 0.05, c=(0, 0.025, -0.022)), "textured_black", TF, tray)
    build_fuse_box(root)
    # kaput açma kolu (el kitabı no.28)
    HF = frame((-0.62, 0.60, 0.60), (1, 0, 0), (0, 0, 1))
    hood = control("hood_release", HF, "lever", [1, 0, 0],
                   [st("rest", "Serbest", angle=0), st("pulled", "Çekildi (kaput kilidi açılır)", angle=-25, momentary=True)], "rest", [],
                   "Kaput açma kolu", parent=root, mechanical="hood_latch", source="El kitabı 4551 no.28")
    obj_from_bm("hood_release_handle", bm_box(0.022, 0.05, 0.016, bevel=0.005, c=(0, -0.03, -0.012)), "black_plastic", HF, hood, smooth=True)


def build_vent(root, side, VF, wheel_side=1, w=0.085, h=0.060, name=None, wr=0.017):
    nm = name or f"vent_{side}"
    g = empty("part_" + nm, VF, root)
    obj_from_bm(nm + "_bezel", bm_box(w + 0.012, h + 0.010, 0.012, bevel=0.003, c=(0, 0, -0.004)), "textured_black", VF, g)
    obj_from_bm(nm + "_duct", bm_open_box(w, h, 0.03, c=(0, 0, -0.016)), "black_plastic", VF, g)
    lv = control(nm + "_louvres", VF, "lever", [1, 0, 0],
                 [st("down", "Aşağı", angle=-25), st("mid", "Orta", angle=0), st("up", "Yukarı", angle=25)], "mid", [],
                 f"Havalandırma ızgarası ({side}) yön", parent=g, range=[-25, 25], continuous=True)
    for i in range(5):
        y = -h / 2 + h * (i + 0.5) / 5
        obj_from_bm(f"{nm}_slat_{i}", bm_box(w - 0.012, 0.0035, 0.012, bevel=0.0012, c=(0, y, -0.002)), "black_plastic", VF, lv)
    obj_from_bm(nm + "_tab", bm_box(0.012, 0.004, 0.006, c=(0, 0.0, 0.006)), "black_plastic", VF, lv)
    wh = control(nm + "_wheel", at(VF, wheel_side * (w / 2 + 0.002 + (0.004 if wr > 0.02 else 0.0)), 0, 0.0), "rotary", [1, 0, 0],
                 [st("closed", "Kapalı", angle=-60), st("open", "Açık", angle=0)], "open", [],
                 f"Havalandırma aç/kapa tekerleği ({side})", parent=g)
    # tırtıllı silindir teker (foto 4599/4600: menfez yüksekliğine yakın, dış yanda)
    wb = bm_cyl(wr, 0.010 if wr > 0.02 else 0.008, 40)
    for v in wb.verts:
        rr = math.hypot(v.co.x, v.co.y)
        if rr > wr * 0.98:
            k = 1.0 - 0.06 * (0.5 + 0.5 * math.cos(math.atan2(v.co.y, v.co.x) * 20))
            v.co.x *= k; v.co.y *= k
    obj_from_bm(nm + "_wheel_mesh", wb, "knob_black",
                wh.matrix_world @ Matrix.Translation((0, 0, -wr * 0.45 if wr > 0.02 else 0.0)) @ Matrix.Rotation(math.radians(90), 4, 'Y'), wh, smooth=False)
    return g


FUSES = {1: (None, "Boş"), 2: (30, "Fanlar, koltuk ısıtma"), 3: (40, "Arka cam ısıtma"), 4: (None, "Boş"), 5: (None, "Boş"),
         6: (10, "Kısa far sağ, far ayarı"), 7: (10, "Park lambası sağ, plaka lambası"), 8: (10, "Uzun far sağ"),
         9: (30, "Far yıkama"), 10: (15, "Korna"), 11: (20, "Merkezi kilit"), 12: (15, "Ön sis farları"), 13: (7.5, "Ekran (TID)"),
         14: (30, "Silecekler"), 15: (10, "Elektrikli camlar, sunroof, alarm, aynalar"), 16: (10, "Arka sis lambası"),
         17: (30, "Elektrikli camlar"), 18: (10, "Plaka lambası, far ayarı"), 19: (None, "Boş"), 20: (30, "Elektrikli camlar"),
         21: (7.5, "Kontak kilidi, alarm, radyo, navigasyon"), 22: (15, "Dörtlü flaşör, ekran, yol bilgisayarı, ikaz lambaları"),
         23: (10, "ABS, direksiyon"), 24: (10, "Kısa far sol, far ayarı"), 25: (10, "Park lambası sol, plaka lambası"),
         26: (10, "Uzun far sol"), 27: (None, "Boş"), 28: (7.5, "Kapı lambası (iç aydınlatma)"),
         29: (10, "Dörtlü flaşör, kapı lambası, otomatik şanzıman"), 30: (30, "Sunroof"), 31: (None, "Boş"),
         32: (20, "Far ikaz, alarm"), 33: (20, "Terminal 30: römork beslemesi"), 34: (20, "CD değiştirici, radyo, navigasyon"),
         35: (10, "Otomatik şanzıman, motor soğutma, klima"), 36: (20, "Ön koltuk ısıtma"), 37: (None, "Boş"),
         38: (10, "Fren lambaları, otomatik şanzıman, ekran, hız sabitleyici"), 39: (7.5, "Otomatik şanzıman, motor soğutma, klima"),
         40: (7.5, "Motor soğutma, klima"), 41: (10, "Ayna ısıtma")}
FUSE_COL = {7.5: "wire_brown", 10: "label_red", 15: "lens_clear", 20: "yellow_cap", 30: "emissive_green", 40: "lens_amber"}


def build_fuse_box(root):
    FF = tilt_frame((-0.530, 0.628, 0.668), 3)
    g = empty("part_fuse_box_cabin", FF, root)
    obj_from_bm("fuse_box_cabin_body", bm_box(0.160, 0.072, 0.045, bevel=0.003, c=(0, 0, -0.023)), "grey_plastic", FF, g)
    anchor_at("fuse_box_cabin", "feed", wp(FF, 0.06, 0.03, -0.05), g)
    for i, r in enumerate(("fog_front", "fog_rear", "high_beam", "horn", "indicator_left", "indicator_right", "rear_window_heat", "rear_wiper", "wiper")):
        rx = -0.06 + i * 0.015
        obj_from_bm(f"relay_cabin_{r}", bm_box(0.012, 0.014, 0.012, c=(0, 0, 0.006)), "black_plastic", at(FF, rx, -0.030, -0.045 + 0.0), g)
        anchor_at("fuse_box_cabin", f"relay_{r}", wp(FF, rx, -0.030, -0.03), g)
    mats = {}
    for n, (amp, desc) in FUSES.items():
        if n <= 5:
            x = -0.070 + (0.0 if n in (1, 3) else 0.012 if n in (2, 4) else 0.024); y = 0.018 if n <= 2 else -0.016
            size = (0.009, 0.016, 0.006)
        else:
            i = (n - 6) % 18; row = 0 if n <= 23 else 1
            x = -0.037 + i * 0.0060; y = 0.012 if row == 0 else -0.014; size = (0.0042, 0.011, 0.007)
        if amp is None:
            anchor_at("fuse_box_cabin", f"f{n}", wp(FF, x, y, 0.004), g)
            continue
        m = "fuse_%s" % str(amp).replace(".", "_")
        if m not in L._M:
            mm = bpy.data.materials.new(m); mm.use_nodes = True
            rgb = {7.5: (0.25, 0.12, 0.04), 10: (0.7, 0.04, 0.03), 15: (0.05, 0.15, 0.7), 20: (0.85, 0.7, 0.03),
                   30: (0.05, 0.45, 0.08), 40: (0.9, 0.35, 0.02)}[amp]
            mm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
            L._M[m] = mm
        o = obj_from_bm(f"fuse_cabin_f{n}", bm_box(*size, c=(0, 0, size[2] / 2)), m, at(FF, x, y, 0.0), g)
        o["rating_a"] = amp; o["desc_tr"] = desc
        anchor_at("fuse_box_cabin", f"f{n}", wp(FF, x, y, size[2]), g)


# =================================================================== ORTA KONSOL ÜST (TID, havalandırma, dörtlü, radyo, klima)
def SF(x=0.0, y=0.0, z=0.0, rz=0.0):
    return at(tilt_frame(STACK_O, STACK_TILT), x, y, z, rz=rz)


# Denetim 08 / I3 (foto 4599, radyo genişliği 180 mm ölçek alınarak): gri çerçeve aşağı doğru daralır.
# Yarım genişlik (m), yüz çerçevesinde yerel y'ye göre: tepside ~15 cm, klimada ~18 cm, radyoda ~21 cm,
# menfezlerde ~23,5 cm, TID kaputunda ~25 cm. (Denetimdeki "~26 cm" kaputun dış ölçüsüne karşılık geliyor.)
STACK_W = [(-0.165, 0.077), (-0.130, 0.080), (-0.095, 0.086), (-0.050, 0.093), (0.0, 0.103), (0.040, 0.110),
           (0.080, 0.116), (0.140, 0.119)]
HOOD_TILT = 22.0      # TID kaputu yüz çerçevesine göre geriye yatık (üst kenar uzaklaşır)
HOOD_W = 0.244     # çerçevenin üst genişliğiyle (0.238) sürekli U çerçeve


def stack_half_w(ly):
    if ly <= STACK_W[0][0]:
        return STACK_W[0][1]
    for (y0, w0), (y1, w1) in zip(STACK_W, STACK_W[1:]):
        if ly <= y1:
            return w0 + (w1 - w0) * (ly - y0) / (y1 - y0)
    return STACK_W[-1][1]


def stack_outline(off=0.0, top=None, bottom=None):
    """Çerçeve dış çevresi (yerel x,y), saat yönü tersine. off<0: içe kaydır. top: üst kenarı uzat (kesim için)."""
    ys = [w[0] for w in STACK_W]
    if bottom is not None:
        ys[0] = bottom
    if top is not None:
        ys = ys + [top]
    right = [(stack_half_w(y) + off, y + (off if y == ys[0] else 0.0)) for y in ys]
    right[-1] = (right[-1][0], ys[-1] + off)
    left = [(-x, y) for x, y in right[::-1]]
    return right + left


def HF0():
    """TID kaputu çerçevesi: yüz çerçevesinde menfezlerin üstünden geriye yatık."""
    return SF(0, 0.138, 0.0) @ Matrix.Rotation(math.radians(-HOOD_TILT), 4, 'X')


def bm_open_box(sx, sy, sz, c=(0, 0, 0)):
    """+Z yüzü açık kutu (iç astar)."""
    bm = bm_box(sx, sy, sz, c=c)
    top = [f for f in bm.faces if f.normal.z > 0.9]
    bmesh.ops.delete(bm, geom=top, context='FACES')
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return bm


def build_stack(root):
    g = empty("part_center_stack", SF(), root)
    # gri çerçeve plakası: aşağı doğru daralan, radyo ve tepsi için delikli
    bez = obj_from_bm("center_stack_bezel", bm_extrude(stack_outline(), 0.012, -0.010, bevel=0.003), "stack_grey", SF(), g)
    holes = [obj_from_bm("_h1", bm_box(0.189, 0.059, 0.05, c=(0, 0, 0)), "stack_grey", SF()),
             obj_from_bm("_h2", bm_box(0.142, 0.046, 0.05, c=(0, -0.130, 0)), "stack_grey", SF())]
    for c in holes:
        mod = bez.modifiers.new("b", 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = c; mod.solver = 'EXACT'
        bpy.context.view_layer.objects.active = bez
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(c)
    smooth_by_angle(bez, 40)
    weighted_normals(bez)
    # gövde: çerçeveyle aynı daralan prizma, torpidonun içine doğru
    obj_from_bm("center_stack_body", bm_extrude(stack_outline(-0.004), 0.10, -0.108), "dash_grey", SF(), g)
    # TID kaputu (kaş): menfezlerin üstünde, geriye yatık; TID kaşın altında gömülü (foto 4598, 4599)
    H = HF0()
    hood = obj_from_bm("tid_hood", bm_box(HOOD_W, 0.082, 0.080, bevel=0.016, segs=3, c=(0, 0.037, -0.034)), "stack_grey", H, g)
    cav = obj_from_bm("_hc", bm_box(0.206, 0.050, 0.080, c=(0, 0.036, 0.0)), "stack_grey", H)
    mod = hood.modifiers.new("b", 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = cav; mod.solver = 'EXACT'
    bpy.context.view_layer.objects.active = hood
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cav)
    smooth_by_angle(hood, 40)
    weighted_normals(hood)
    # kaşın öne taşan dudağı
    lip = [(-0.108, 0.066, 0.000), (-0.06, 0.067, 0.004), (0.0, 0.0675, 0.005), (0.06, 0.067, 0.004), (0.108, 0.066, 0.000)]
    obj_from_bm("tid_brow", bm_sweep([wp(H, *p) for p in lip], 0.0085, 10, scale=(1.0, 0.75)), "stack_grey", None, g, smooth=True)
    obj_from_bm("tid_recess", bm_open_box(0.204, 0.048, 0.040, c=(0, 0.036, -0.020)), "textured_black", H, g)
    TP = H @ Matrix.Translation((0, 0.034, -0.030))
    tid = empty("part_tid", TP, g)
    obj_from_bm("tid_housing", bm_box(0.13, 0.038, 0.02, bevel=0.003, c=(0, 0, -0.008)), "black_plastic", TP, tid)
    d = obj_from_bm("display_tid", bm_quad(0.075, 0.025), "display_lcd", TP @ Matrix.Translation((-0.012, 0, 0.0025)), tid)
    d["note"] = "Triple-Info-Display: saat, dış sıcaklık, radyo bilgisi (CAR 300'ün kendi ekranı yok). UV 0..1, web canvas doku basabilir."
    for i, (yy, key) in enumerate(((0.007, "ico_clock"), (-0.006, "ico_dot"))):
        b = control(f"tid_button_{i + 1}", TP @ Matrix.Translation((0.043, yy, 0.002)), "push", [0, 0, -1],
                    [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.002)], "released", ["tid_display"],
                    f"TID ayar düğmesi {i + 1} ({'saat/menü' if i == 0 else 'ayar'})", parent=tid, momentary=True,
                    source="Foto 4598/4599 (ekranın sağında iki yuvarlak düğme)")
        obj_from_bm(f"tid_button_{i + 1}_mesh", bm_cyl(0.0042, 0.004, 16, c=(0, 0, 0.001)), "black_plastic", b.matrix_world, b, smooth=True)
        decal(f"tid_button_{i + 1}_icon", key, 0.006, b.matrix_world @ Matrix.Translation((0, 0, 0.0032)), b)
    anchor_at("tid", "conn", wp(TP, 0, 0, -0.03), tid)
    # orta havalandırmalar + dörtlü flaşör (foto 4599: menfezler kare yakın, dış yanlarında uzun tırtıllı tekerler)
    build_vent(root, "center_left", SF(-0.056, 0.090, 0.004), wheel_side=-1, w=0.072, h=0.068, name="vent_center_left", wr=0.029)
    build_vent(root, "center_right", SF(0.056, 0.090, 0.004), wheel_side=1, w=0.072, h=0.068, name="vent_center_right", wr=0.029)
    hz = control("hazard_switch", SF(0, 0.090, 0.006), "toggle", [0, 0, -1],
                 [st("off", "Kapalı", travel=0.0), st("on", "Açık (dörtlü flaşör)", travel=0.003)], "off", ["hazard"],
                 "Dörtlü flaşör düğmesi", parent=g, latching=True, source="Foto 4599; opelbook vyklyuchateli-i-knopki",
                 note_tr="Kontak açıkken düğmedeki kırmızı nokta yanar; flaşörde sinyalle senkron yanıp söner.")
    obj_from_bm("hazard_button_mesh", bm_box(0.020, 0.026, 0.010, bevel=0.002, c=(0, 0, 0.002)), "red_plastic", hz.matrix_world, hz, smooth=True)
    obj_from_bm("hazard_surround", bm_box(0.028, 0.068, 0.012, bevel=0.003, c=(0, 0, -0.004)), "textured_black", SF(0, 0.090, 0.004), g)
    decal("hazard_symbol", "ico_hazard", 0.013, hz.matrix_world @ Matrix.Translation((0, 0.002, 0.0072)), hz)
    lamp("hazard", "tt_hazard_btn", 0.004, hz.matrix_world @ Matrix.Translation((0, -0.0075, 0.0073)), "red", hz)
    LAMPS.append({"id": "hazard", "mesh": "lamp_hazard", "symbol": "dot", "color": "red", "location_tr": "Dörtlü düğmesi",
                  "meaning_tr": "Kontak açık göstergesi / flaşör ritmi", "source": "opelbook vyklyuchateli-i-knopki"})
    anchor_at("ctl_hazard_switch", "out", wp(SF(0, 0.090, -0.03)), g)
    build_radio(root, g)
    build_hvac(root, g)
    # klimanın altındaki açık, derin saklama gözü (foto 4599, denetim I7): çerçevedeki delikten içeri
    obj_from_bm("stack_tray", bm_open_box(0.140, 0.044, 0.085, c=(0, -0.130, -0.0405)), "textured_black", SF(), g)
    obj_from_bm("stack_tray_mat", bm_box(0.13, 0.002, 0.075, c=(0, -0.151, -0.045)), "rubber", SF(), g)
    # çerçevenin altı: konsol ön paneli (koyu), küllük kapağı ve çakmak/12 V priz (foto 4599)
    obj_from_bm("console_front_panel", bm_extrude([(-0.090, -0.258), (0.090, -0.258), (0.082, -0.163), (-0.082, -0.163)], 0.09, -0.088,
                bevel=0.004), "dash_grey", SF(), g)
    ash = control("ashtray", SF(-0.02, -0.207, 0.0), "slider", [0, 0, 1],
                  [st("closed", "Kapalı", travel=0.0), st("open", "Açık", travel=0.06)], "closed", [], "Küllük (çekmece)", parent=g)
    obj_from_bm("ashtray_front", bm_box(0.13, 0.040, 0.010, bevel=0.003, c=(0, 0, 0.0)), "dash_grey", ash.matrix_world, ash, smooth=True)
    obj_from_bm("ashtray_grip", bm_box(0.05, 0.008, 0.004, c=(0, 0.012, 0.006)), "textured_black", ash.matrix_world, ash)
    obj_from_bm("ashtray_box", bm_box(0.12, 0.036, 0.07, c=(0, 0, -0.04)), "black_plastic", ash.matrix_world, ash)
    lt = control("cigarette_lighter", SF(0.068, -0.207, 0.003), "push", [0, 0, -1],
                 [st("released", "Normal", travel=0.0), st("pressed", "Bastırıldı (ısıtılıyor, kendiliğinden çıkar)", travel=0.008)], "released",
                 ["cigarette_lighter"], "Çakmak / 12 V priz", parent=g, momentary=False, source="El kitabı 4551 no.17; foto 4599")
    obj_from_bm("lighter_ring", bm_cyl(0.0125, 0.006, 24, c=(0, 0, -0.002)), "chrome", lt.matrix_world, g, smooth=True)
    obj_from_bm("lighter_knob", bm_cyl(0.0095, 0.012, 24, c=(0, 0, 0.002)), "black_plastic", lt.matrix_world, lt, smooth=True)
    anchor_at("cigarette_lighter", "conn", wp(SF(0.068, -0.207, -0.05)), g)
    return g


RADIO_BTNS = [  # id, label key, x0,x1,y0,y1 (mm, plaka sol üst), circuits, ad
    ("radio_band", "txt_uml", 55.6, 71.5, 27.6, 36.2, "UML — dalga bandı (FM/MW/LW) değiştir"),
    ("radio_autostore", "txt_as", 72.1, 88.0, 27.6, 36.2, "AS — Travelstore / otomatik istasyon kaydı"),
    ("radio_seek_down", "ico_tri_left", 88.7, 107.8, 27.0, 35.8, "◄ — aşağı istasyon arama"),
    ("radio_seek_up", "ico_tri_right", 107.8, 127.0, 27.0, 35.8, "► — yukarı istasyon arama"),
    ("radio_tp", "txt_tp", 128.4, 143.6, 24.0, 32.7, "TP — trafik programı"),
    ("radio_rds", "txt_rds", 144.9, 160.8, 24.0, 32.7, "RDS — RDS aç/kapa"),
] + [(f"radio_preset_{i + 1}", f"txt_{i + 1}", c - 7, c + 7, 39.3, 44.9, f"Hafıza tuşu {i + 1}")
     for i, c in enumerate((66.2, 83.4, 100.6, 117.8, 135.0, 152.2))]


def build_radio(root, stack):
    RF = SF(0, 0.0, -0.004)      # denetim I5: çerçeve deliğinin ~6 mm içinde
    g = empty("part_radio", RF, stack)
    g["model"] = "Opel CAR 300 (Blaupunkt), kaset, RDS"
    obj_from_bm("radio_chassis", bm_box(0.180, 0.050, 0.16, c=(0, 0, -0.082)), "steel", RF, g)
    obj_from_bm("radio_trim", bm_box(0.186, 0.056, 0.008, bevel=0.002, c=(0, 0, -0.003)), "textured_black", RF, g)
    textured_quad("radio_face", "radio_face.png", 0.180, 0.050, RF @ Matrix.Translation((0, 0, 0.0012)), g, rough=0.45)

    def rm(x, y):
        return (x - 90) / 1000.0, (25 - y) / 1000.0
    for cid, key, x0, x1, y0, y1, nm in RADIO_BTNS:
        cx, cy = rm((x0 + x1) / 2, (y0 + y1) / 2); w = (x1 - x0 - 0.8) / 1000; h = (y1 - y0 - 0.8) / 1000
        b = control(cid, at(RF, cx, cy, 0.0012), "push", [0, 0, -1],
                    [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.0015)], "released",
                    ["radio_power"], nm, parent=g, momentary=True, requires_tr="Radyo açık", source="Foto 4599 (CAR 300 ön paneli)")
        obj_from_bm(cid + "_cap", bm_box(w, h, 0.004, bevel=0.0012, c=(0, 0, 0.002)), "black_plastic", b.matrix_world, b, smooth=True)
        decal(cid + "_label", key, min(w * 0.75, h * 1.2) if key.startswith("txt") else h * 0.8,
              b.matrix_world @ Matrix.Translation((0, 0, 0.0041)), b)
    # kaset kapağı (içe basılır) ve sarma/çıkarma klavyesi
    cx, cy = rm(91.2, 16.5)
    fl = control("radio_cassette_flap", at(RF, cx, cy, 0.0016), "push", [0, 0, -1],
                 [st("closed", "Kapalı", travel=0.0), st("cassette_in", "Kaset takılı (kapak içeride)", travel=0.006)], "closed",
                 ["radio_power"], "Kaset yuvası kapağı", parent=g)
    textured_quad("radio_cassette_flap_mesh", "radio_face.png", 0.0645, 0.0087, fl.matrix_world, fl,
                  uv=(59 / 180, 1 - 20.9 / 50, 123.5 / 180, 1 - 12.2 / 50))
    for cid, key, xc, nm in (("radio_cassette_rew", "ico_rew", 141.0, "<< — kaset geri sar (ikisi birden: çıkar)"),
                             ("radio_cassette_ff", "ico_ff", 148.8, ">> — kaset ileri sar (ikisi birden: çıkar)")):
        cx, cy = rm(xc, 13.0)
        b = control(cid, at(RF, cx, cy, 0.0012), "push", [0, 0, -1],
                    [st("released", "Bırakıldı", travel=0.0), st("pressed", "Basılı", travel=0.002)], "released",
                    ["radio_power"], nm, parent=g, momentary=True)
        obj_from_bm(cid + "_cap", bm_box(0.0076, 0.0115, 0.006, bevel=0.0015, c=(0, 0, 0.003)), "black_plastic", b.matrix_world, b, smooth=True)
        decal(cid + "_label", key, 0.0065, b.matrix_world @ Matrix.Translation((0, 0.0015, 0.0061)), b)
    # ses / güç düğmesi: bas = aç/kapa, çevir = ses
    cx, cy = rm(29.8, 39.8)
    pw = control("radio_power", at(RF, cx, cy, 0.0012), "toggle", [0, 0, -1],
                 [st("off", "Kapalı", travel=0.0), st("on", "Açık", travel=0.002)], "off", ["radio_power"],
                 "Radyo aç/kapa (ses düğmesine bas)", parent=g, latching=False, momentary_mechanical=True,
                 requires_tr="Kontak I veya II (ya da anahtar yokken 1 saat çalışma) [doğrulanmadı]")
    vol = control("radio_volume", pw.matrix_world, "rotary", [0, 0, -1],
                  [st("min", "Kısık", angle=-150), st("mid", "Orta", angle=0), st("max", "Yüksek", angle=150)], "mid",
                  ["radio_power"], "Ses seviyesi", parent=pw, range=[-150, 150], continuous=True, endless=True)
    obj_from_bm("radio_volume_knob", bm_cyl(0.0097, 0.012, 32, c=(0, 0, 0.006), bevel=0.0015), "knob_black", vol.matrix_world, vol, smooth=True)
    for cid, xc, nm in (("radio_balance", 19.2, "Balans / fader (çekip çevir)"), ("radio_tone", 33.0, "Bas / tiz (çekip çevir)")):
        cx, cy = rm(xc, 18.7)
        pl = control(cid + "_pull", at(RF, cx, cy, 0.0012), "toggle", [0, 0, 1],
                     [st("in", "İçeride", travel=0.0), st("out", "Dışarı çekili", travel=0.005)], "in", [],
                     nm + " — çekme", parent=g)
        ro = control(cid, pl.matrix_world, "rotary", [0, 0, -1],
                     [st("left", "Sol/bas", angle=-120), st("center", "Orta", angle=0), st("right", "Sağ/tiz", angle=120)], "center", [],
                     nm, parent=pl, range=[-120, 120], continuous=True)
        obj_from_bm(cid + "_knob", bm_cyl(0.0042, 0.008, 20, c=(0, 0, 0.004)), "knob_black", ro.matrix_world, ro, smooth=True)
    obj_from_bm("radio_code_led_lens", bm_cyl(0.0012, 0.001, 12), "black_plastic", at(RF, *rm(171.2, 27.7), 0.0013), g)
    lamp("radio_code", "tt_hazard_btn", 0.0028, at(RF, *rm(171.2, 27.7), 0.0019), "red", g)
    LAMPS.append({"id": "radio_code", "mesh": "lamp_radio_code", "symbol": "dot", "color": "red", "location_tr": "Radyo ön paneli",
                  "meaning_tr": "Hırsızlık koruması: kontak kapalıyken yanıp söner (radyo kodlu)", "source": "Foto 4599 'CODE'"})
    anchor_at("radio", "conn", wp(RF, 0.06, 0, -0.165), g)
    anchor_at("radio", "power_permanent", wp(RF, 0.05, 0, -0.165), g)
    anchor_at("radio", "gnd", wp(RF, 0.04, 0, -0.165), g)
    anchor_at("radio", "antenna", wp(RF, -0.07, 0, -0.165), g)
    anchor_at("radio", "speakers", wp(RF, -0.02, 0, -0.165), g)
    anchor_at("radio", "tid_data", wp(RF, 0.0, 0.01, -0.165), g)


HVAC_S = 0.9   # foto 4599: düğme aralığı radyo genişliğine (180 mm) göre ~53 mm; çerçeve burada ~18 cm


def build_hvac(root, stack):
    HF = SF(0, -0.072, 0.003)
    g = empty("part_hvac_panel", HF, stack)
    textured_quad("hvac_face", "hvac_face.png", 0.190 * HVAC_S, 0.062 * HVAC_S, HF, g, rough=0.55)

    def hm(x, y):
        return (x - 95) * HVAC_S / 1000.0, (31 - y) * HVAC_S / 1000.0
    knobs = [("hvac_temp", 36, 26, -90,
              [st("cold", "En soğuk (mavi)", angle=-135), st("mid", "Ilık", angle=0), st("hot", "En sıcak (kırmızı)", angle=105)], "mid",
              ["hvac_temp_flap"], "Sıcaklık ayar düğmesi", {"range": [-135, 105], "continuous": True,
                                                                 "note_tr": "Foto 4599: mavi alt bölge, kırmızı sol-üst; rest = saat 9 yönü"}),
             ("fan_knob", 95, 24, -68,
              [st("0", "0 — Fan kapalı", angle=0), st("1", "1", angle=29), st("2", "2", angle=62), st("3", "3", angle=95), st("4", "4", angle=127)], "0",
              ["fan_speed_1", "fan_speed_2", "fan_speed_3", "fan_speed_4"], "Fan hız düğmesi (0-4)",
              {"circuit_map": {"1": ["fan_speed_1"], "2": ["fan_speed_2"], "3": ["fan_speed_3"], "4": ["fan_speed_4"]},
               "requires_tr": "Kontak II"}),
             ("hvac_distribution", 154, 26, -37,
              [st("face", "Yüz (orta+yan menfezler)", angle=0), st("face_feet", "Yüz + ayak", angle=-73), st("feet", "Ayak", angle=-139),
               st("feet_defrost", "Ayak + ön cam", angle=-218), st("defrost", "Ön cam buz çözme", angle=-286)], "face",
              ["hvac_air_distribution"], "Hava dağıtım düğmesi", {"note_tr": "Simge açıları foto 4599'dan ölçüldü (±10°)"})]
    for cid, mx, my, rest, states, dflt, circ, nm, extra in knobs:
        x, y = hm(mx, my)
        k = control(cid, at(HF, x, y, 0.0, rz=-rest), "rotary", [0, 0, -1], states, dflt, circ, nm, parent=g,
                    source="Foto 4599 (manuel klima paneli, RPO C60)", **extra)
        obj_from_bm(cid + "_knob", bm_cyl(0.0145, 0.010, 32, c=(0, 0, 0.005), bevel=0.0015), "knob_black", k.matrix_world, k, smooth=True)
        obj_from_bm(cid + "_grip", bm_box(0.009, 0.031, 0.010, bevel=0.003, c=(0, 0, 0.012)), "knob_black", k.matrix_world, k, smooth=True)
        decal(cid + "_pointer", "tt_led", 0.0022, k.matrix_world @ Matrix.Translation((0, 0.0115, 0.0171)), k, h=0.005)
        anchor_at("ctl_" + cid, "out", wp(HF, x, y, -0.04), g)
    # alt düğme sırası: MAX devirdaim, AC, arka cam ısıtma
    for i, (cid, key, key2, circ, nm, lid, col) in enumerate((
            ("hvac_recirc", "ico_recirc", "txt_max", ["recirculation"], "Devirdaim (MAX)", "hvac_recirc", "amber"),
            ("ac_button", "ico_snow", "txt_ac", ["ac_compressor"], "Klima (A/C) düğmesi", "ac", "amber"),
            ("rear_window_heat", "ico_rear_defrost", None, ["rear_window_heater"], "Arka cam ısıtma düğmesi", "rear_window_heat", "amber"))):
        x, y = hm(95 + (i - 1) * 25.5, 52.5)
        b = control(cid, at(HF, x, y, 0.0), "toggle", [0, 0, -1],
                    [st("off", "Kapalı", travel=0.0), st("on", "Açık (LED yanar)", travel=0.0015)], "off", circ, nm, parent=g,
                    latching=True, source="Foto 4599", requires_tr="Kontak II" + ("; fan ≥1" if cid == "ac_button" else ""),
                    **({"note_tr": "Arka cam ısıtma ~15 dk sonra kendiliğinden kapanır (el kitabı 4555)"} if cid == "rear_window_heat" else {}))
        obj_from_bm(cid + "_cap", bm_box(0.0245, 0.0125, 0.006, bevel=0.0015, c=(0, 0, 0.003)), "black_plastic", b.matrix_world, b, smooth=True)
        decal(cid + "_icon", key, 0.0085, b.matrix_world @ Matrix.Translation((0.002 if key2 else 0, 0.0015, 0.0061)), b)
        if key2:
            decal(cid + "_txt", key2, 0.0055, b.matrix_world @ Matrix.Translation((-0.0075 if key2 == "txt_ac" else 0.0085, 0.0035, 0.0061)), b)
        lamp(lid, "tt_led", 0.006, b.matrix_world @ Matrix.Translation((0, -0.0043, 0.0062)), col, b, h=0.0012)
        LAMPS.append({"id": lid, "mesh": "lamp_" + lid, "symbol": "led", "color": col, "location_tr": "Klima düğmesi",
                      "meaning_tr": nm + " açık", "source": "Foto 4599"})
        anchor_at("ctl_" + cid, "out", wp(HF, x, y, -0.04), g)
    anchor_at("hvac_panel", "conn", wp(HF, 0, 0, -0.06), g)
    anchor_at("hvac_panel", "ac_module", wp(HF, 0.03, 0, -0.06), g)


# =================================================================== TORPİDO GÖZÜ, ÜFLEYİCİ
def build_glovebox(root):
    GF = tilt_frame((0.355, 0.583, 0.692), 6)
    gb = control("glovebox", GF, "lever", [1, 0, 0],
                 [st("closed", "Kapalı", angle=0), st("open", "Açık", angle=80)], "closed", ["glovebox_light"],
                 "Torpido gözü kapağı", parent=root, circuit_map={"open": ["glovebox_light"]}, mesh_name="glovebox", open_deg=80,
                 source="Foto 4598 (tutamak üst ortada); el kitabı 4551 no.13")
    obj_from_bm("glovebox_door", bm_box(0.432, 0.180, 0.016, bevel=0.006, c=(0, 0.092, 0.0)), "dash_grey", GF, gb, smooth=True)
    obj_from_bm("glovebox_handle_recess", bm_box(0.075, 0.022, 0.004, c=(0, 0.158, 0.008)), "textured_black", GF, gb)
    hd = control("glovebox_handle", at(GF, 0, 0.165, 0.009), "lever", [1, 0, 0],
                 [st("rest", "Serbest", angle=0), st("pulled", "Çekildi (kilit açılır)", angle=20, momentary=True)], "rest", [],
                 "Torpido gözü açma kolu", parent=gb)
    obj_from_bm("glovebox_handle_mesh", bm_box(0.07, 0.016, 0.005, bevel=0.002, c=(0, -0.006, 0.002)), "textured_black", hd.matrix_world, hd)
    # kutu (sabit)
    obj_from_bm("glovebox_bin", bm_box(0.40, 0.17, 0.20, c=(0.355, 0.69, 0.785)), "black_plastic", None, root)
    lamp("glovebox", "tt_led", 0.03, frame((0.355, 0.69, 0.874), (1, 0, 0), (0, 1, 0)) @ Matrix.Rotation(math.radians(180), 4, 'X'), "white", root, h=0.008)
    LAMPS.append({"id": "glovebox", "mesh": "lamp_glovebox", "symbol": "lamp", "color": "white", "location_tr": "Torpido gözü içi",
                  "meaning_tr": "Torpido gözü lambası (kapak açık + kontak)", "source": "El kitabı 4585"})
    bl = obj_from_bm("part_blower_motor", bm_cyl(0.075, 0.08, 28, c=(0.33, 0.76, 0.60)), "black_plastic", None, root, smooth=True)
    bl["note"] = "Kalorifer fanı — yolcu tarafı torpido altı (konum yaklaşık)"
    anchor_at("heater_blower", "motor", (0.30, 0.74, 0.60), bl)
    rs = obj_from_bm("part_blower_resistor", bm_box(0.04, 0.03, 0.02, c=(0.22, 0.74, 0.62)), "grey_plastic", None, root)
    anchor_at("heater_blower", "resistor", (0.21, 0.73, 0.62), rs)


# =================================================================== PEDALLAR
def build_pedals(root):
    PB = empty("part_pedal_box", Matrix.Translation((-0.28, 0.76, 0.70)), root)
    obj_from_bm("pedal_bracket", bm_box(0.22, 0.08, 0.10, c=(-0.28, 0.77, 0.72)), "cast_iron", None, PB)
    br = control("brake_pedal", Matrix.Translation((-0.335, 0.745, 0.705)), "lever", [1, 0, 0],
                 [st("released", "Serbest", angle=0), st("pressed", "Basılı", angle=14)], "released", ["brake_lights"],
                 "Fren pedalı (otomatikte geniş)", parent=PB, circuit_map={"pressed": ["brake_lights"]},
                 note_tr="Vites kolunu P'den çıkarmak için fren basılı olmalı (shift lock).", continuous=True, range=[0, 14])
    arm = [(-0.335, 0.745, 0.705), (-0.335, 0.735, 0.60), (-0.335, 0.705, 0.48), (-0.335, 0.68, 0.43)]
    obj_from_bm("brake_pedal_arm", bm_sweep(arm, 0.009, 8, scale=(0.6, 1.4)), "steel", None, br, smooth=True)
    obj_from_bm("brake_pedal_pad", bm_box(0.110, 0.018, 0.070, bevel=0.006, c=(0, 0, 0)), "rubber",
                frame((-0.335, 0.672, 0.415), (1, 0, 0), (0, 0.35, 1)), br, smooth=True)
    anchor_at("brake_light_switch", "conn", (-0.335, 0.76, 0.72), PB)
    ac = control("accelerator", Matrix.Translation((-0.195, 0.775, 0.625)), "lever", [1, 0, 0],
                 [st("idle", "Rölanti", angle=0), st("full", "Tam gaz (kickdown)", angle=12)], "idle", ["accelerator_pedal_sensor"],
                 "Gaz pedalı (asılı tip, elektronik pedal sensörlü)", parent=PB, continuous=True, range=[0, 12],
                 note_tr="Z16XE elektronik gaz (E-Gas): pedal sensörü -> ECU -> kelebek motoru (docs/06). Tam basışta kickdown (el kitabı 4591).")
    anchor_at("accelerator_pedal", "sensor", (-0.195, 0.79, 0.64), PB)
    arm = [(-0.195, 0.775, 0.625), (-0.195, 0.765, 0.50), (-0.195, 0.74, 0.40)]
    obj_from_bm("accelerator_arm", bm_sweep(arm, 0.006, 8), "steel", None, ac, smooth=True)
    obj_from_bm("accelerator_pad", bm_box(0.05, 0.012, 0.12, bevel=0.005), "rubber",
                frame((-0.195, 0.735, 0.355), (1, 0, 0), (0, 0.45, 1)), ac, smooth=True)

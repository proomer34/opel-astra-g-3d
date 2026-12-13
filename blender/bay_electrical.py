"""Akü, tabla, kelepçe, kutup başları, ana kablolar, motor bölmesi sigorta kutusu (maxi Ef1–Ef8),
röle kutusu, akü önündeki küçük bağlantı kutusu, kablo demetleri."""
import math
from bay_lib import *

# Akü: uzun kenar Y boyunca (foto 4602/4604 + opelbook astra_0739), kutuplar dış (sol) kenarda.
# Denetim 08 B9 'X boyunca' dedi; 4602 ve 4604 yakın planları (etiket şeridi ve iki kutup aynı uzun kenarda,
# artı arkada) Y yönünü doğruluyor, yön değiştirilmedi. Bkz. docs/07 'Motor bölmesi düzeltmeleri'.
BX0, BX1, BY0, BY1, BZ0, BZ1 = -0.535, -0.360, 1.500, 1.742, 0.555, 0.745
POS_T = (-0.508, 1.532, BZ1 + 0.018)
NEG_T = (-0.508, 1.708, BZ1 + 0.018)

# Maxi sigortalar (fuseandrelay.com, doğrulanmadı): id, amper, renk
MAXI = [("f1", 60, "fuse_blue"), ("f2", 60, "fuse_blue"), ("f3", 60, "fuse_blue"), ("f4", 20, "fuse_yellow"),
        ("f5", 60, "fuse_blue"), ("f6", 30, "fuse_green"), ("f7", 80, "fuse_clear"), ("f8", 40, "fuse_orange")]
# docs/06 F1–F9 kullanır; opelbook 'en fazla 8 sigorta' der -> f9 boş yuva (yalnız anchor)
FB = dict(x0=-0.545, x1=-0.435, y0=0.955, y1=1.085, z0=0.755, z1=0.845)   # sigorta kutusu (dodik yanında)
RB = dict(x0=-0.420, x1=-0.300, y0=0.960, y1=1.065, z0=0.765, z1=0.850)   # röle kutusu (6 yuva kapağı)
RELAYS = [("pos2", True), ("fuel_pump_relay", True), ("pos4", False), ("pos5", False), ("pos6", True), ("pos7", False)]


def build(col):
    cx, cy = (BX0 + BX1) / 2, (BY0 + BY1) / 2
    # ---------------- akü ----------------
    case = rbox("bat_case", (BX1 - BX0, BY1 - BY0, BZ1 - BZ0 - 0.01), (cx, cy, (BZ0 + BZ1 - 0.01) / 2), "battery_case", col, 0.004)
    lid = rbox("bat_lid", (BX1 - BX0 + 0.002, BY1 - BY0 + 0.002, 0.012), (cx, cy, BZ1 - 0.006), "battery_case", col, 0.003)
    step = box("bat_step", (0.05, BY1 - BY0 - 0.01, 0.006), (BX0 + 0.03, cy, BZ1 - 0.002), "battery_case", col)
    label = box("bat_label", (0.10, 0.20, 0.0008), (cx + 0.025, cy, BZ1 + 0.0004), "label_red", col)
    label2 = box("bat_label_in", (0.094, 0.194, 0.0010), (cx + 0.025, cy, BZ1 + 0.0006), "battery_case", col)
    txt = text_mesh("bat_text", "ENERGY plus", (cx + 0.05, cy + 0.04, BZ1 + 0.0012), 0.016, "label_white", col,
                    rot=(0, 0, math.pi / 2))
    # beyaz kâğıt etiket: tel ile kabloya bağlı, dış (sol) yan yüze sarkıyor (foto 4602/4604)
    paper = box("bat_paper_tag", (0.0006, 0.065, 0.085), (BX0 - 0.0035, cy - 0.005, BZ1 - 0.035), "label_white", col,
                rot=(0.12, 0, 0))
    plus_sq = box("bat_plus_square", (0.016, 0.016, 0.0008), (cx + 0.05, cy - 0.055, BZ1 + 0.0011), "label_yellow", col)
    posts = [cyl("bat_post_pos", 0.0095, 0.02, (POS_T[0], POS_T[1], BZ1 + 0.008), "lead", col, verts=16),
             cyl("bat_post_neg", 0.0085, 0.02, (NEG_T[0], NEG_T[1], BZ1 + 0.008), "lead", col, verts=16)]
    plus = text_mesh("bat_plus", "+", (POS_T[0] + 0.03, POS_T[1], BZ1 + 0.001), 0.012, "label_red", col)
    bat = part_mesh("part_battery", [case, lid, step, label, label2, txt, paper, plus, plus_sq] + posts, col)
    anc("battery", "pos", POS_T, col, bat)
    anc("battery", "neg", NEG_T, col, bat)
    # tutucu kelepçe (alt kenarda) — fastener_battery_1 kelepçe, _2 cıvata
    clamp = box("fastener_battery_1", (0.02, 0.20, 0.012), (BX1 + 0.004, cy, BZ0 + 0.012), "black_plastic", col)
    parent(clamp, bat)
    fastener("fastener_battery_2", bat, (BX1 + 0.012, cy, BZ0 + 0.018), col=col)

    # tabla
    # denetim 08 (B9/B15): tabla foto 4602/4604'te geniş siyah plastik; akünün önüne ve motor tarafına taşar,
    # iç (motor) tarafında yüksek bir duvarı var. Altındaki AF13 gövdesi bu yüzden görünmez.
    TX0, TX1, TY0, TY1 = BX0 - 0.018, BX1 + 0.02, BY0 - 0.012, BY1 + 0.07   # iç kenar ATF çubuğu borusuna değmez
    tcx, tcy = (TX0 + TX1) / 2, (TY0 + TY1) / 2
    tb = rbox("tray_base", (TX1 - TX0, TY1 - TY0, 0.02), (tcx, tcy, BZ0 - 0.01), "black_plastic", col, 0.003)
    walls = [box("tray_lip_f", (TX1 - TX0, 0.006, 0.03), (tcx, TY1, BZ0 + 0.005), "black_plastic", col),
             box("tray_lip_r", (TX1 - TX0, 0.006, 0.03), (tcx, TY0, BZ0 + 0.005), "black_plastic", col),
             box("tray_lip_o", (0.006, TY1 - TY0, 0.03), (TX0, tcy, BZ0 + 0.005), "black_plastic", col),
             box("tray_wall_i", (0.006, TY1 - TY0, 0.11), (TX1, tcy, BZ0 + 0.035), "black_plastic", col),
             box("tray_skirt_i", (0.006, TY1 - TY0, 0.16), (TX1, tcy, BZ0 - 0.09), "black_plastic", col)]
    # şasi uyumu: tabla artık sol şasi kolunun (x -0.565…-0.505, üst z 0.531) üstüne oturur; eski çelik ayak
    # (x -0.59…-0.54, z 0.445–0.535) kolun içinde kalıyordu, kaldırıldı. Cıvatalar tablayı kola bağlar.
    tray = part_mesh("part_battery_tray", [tb] + walls, col)
    for i, y in enumerate((BY0 + 0.02, BY1 - 0.02)):
        fastener(f"fastener_battery_tray_{i+1}", tray, (BX0 - 0.010, y, BZ0), col=col)

    # kutup başları
    for pol, T, capm in (("pos", POS_T, "cable_red_cap"), ("neg", NEG_T, "black_plastic")):
        ring = cyl(f"term_ring_{pol}", 0.014, 0.016, (T[0], T[1], T[2] - 0.006), "lead", col, verts=16)
        lug = box(f"term_lug_{pol}", (0.03, 0.016, 0.006), (T[0] - 0.02, T[1], T[2] - 0.006), "lead", col)
        objs = [ring, lug]
        if pol == "pos":
            # foto 4602/4604: artı kutupta büyük kapak yok; pabuçtan çıkan kabloda kısa kırmızı makaron
            objs.append(sweep("term_cap_pos", [(T[0] - 0.026, T[1], T[2] - 0.006), (T[0] - 0.037, T[1] - 0.012, T[2] - 0.004),
                                               (T[0] - 0.044, T[1] - 0.03, T[2])], 0.0088, capm, col, segs=12, n=4))
        t = part_mesh(f"part_battery_terminal_{pol}", objs, col)
        fastener(f"fastener_battery_terminal_{pol}_1", t, (T[0] + 0.005, T[1] + 0.017, T[2] - 0.006), (0, 1, 0), d=0.006, head=0.01, col=col)

    # ana kablolar
    # şasi uyumu: dodik kulesi artık y≈1.27'de; kablo kulenin iç (motor) yanından sigorta kutusuna gider
    # (foto 4602: + kutbundan arkaya, genleşme kabı hortumunun üstünden)
    sweep("wire_battery_pos_1", [(POS_T[0] - 0.03, POS_T[1], POS_T[2] - 0.006), (-0.552, 1.50, 0.768), (-0.535, 1.45, 0.80),
                                 (-0.49, 1.39, 0.81), (-0.455, 1.30, 0.805), (-0.45, 1.20, 0.80), (-0.47, 1.12, 0.795),
                                 (-0.49, 1.085, 0.79)], 0.0065, "wire_black", col, segs=10)
    sweep("wire_battery_pos_2", [(POS_T[0] - 0.03, POS_T[1], POS_T[2] - 0.006), (-0.52, 1.485, 0.745), (-0.45, 1.455, 0.665),
                                 (-0.40, 1.44, 0.60),
                                 (-0.22, 1.22, 0.57), (-0.05, 1.20, 0.50), (0.016, 1.205, 0.452)], 0.0075, "wire_black", col, segs=10)
    anc("battery", "starter_cable_end", (0.016, 1.205, 0.452), col)
    sweep("wire_battery_neg_1", [(NEG_T[0] - 0.03, NEG_T[1], NEG_T[2] - 0.006), (-0.57, 1.74, 0.72), (-0.64, 1.76, 0.64),
                                 (-0.70, 1.72, 0.62)], 0.0065, "wire_black", col, segs=10)
    gb = cyl_ax("gnd_bolt_body", 0.008, 0.012, (-0.712, 1.72, 0.62), (1, 0, 0), "steel", col, 6)
    anc("battery", "gnd_body", (-0.712, 1.72, 0.62), col)
    anc("body", "gnd_e1", (-0.712, 1.72, 0.62), col)
    sweep("wire_battery_neg_2", [(NEG_T[0] - 0.03, NEG_T[1], NEG_T[2] - 0.006), (-0.56, 1.76, 0.66), (-0.45, 1.76, 0.665),
                                 (-0.34, 1.72, 0.668), (-0.25, 1.62, 0.58), (-0.13, 1.53, 0.50)], 0.006, "wire_black", col, segs=10)
    anc("battery", "engine_gnd_end", (-0.13, 1.53, 0.50), col)

    # ---------------- motor bölmesi sigorta kutusu (maxi) ----------------
    f = FB
    fx, fy = (f["x0"] + f["x1"]) / 2, (f["y0"] + f["y1"]) / 2
    base = rbox("fb_base", (f["x1"] - f["x0"], f["y1"] - f["y0"], f["z1"] - f["z0"]), (fx, fy, (f["z0"] + f["z1"]) / 2), "black_plastic", col, 0.004)
    brk = box("fb_bracket", (0.10, 0.12, 0.10), (fx, fy, f["z0"] - 0.05), "steel", col)
    fb = part_mesh("part_fuse_box_engine", [base, brk], col)
    for i, y in enumerate((f["y0"] + 0.015, f["y1"] - 0.015)):
        fastener(f"fastener_fuse_box_engine_{i+1}", fb, (f["x0"] - 0.004, y, f["z0"] + 0.02), (-1, 0, 0), col=col)
    lidm = rbox("part_fuse_box_engine_lid", (f["x1"] - f["x0"] + 0.006, f["y1"] - f["y0"] + 0.006, 0.03),
                (fx, fy, f["z1"] + 0.014), "black_plastic", col, 0.005)
    parent(lidm, fb)
    clip("fastener_fuse_box_engine_lid_1", lidm, (f["x1"] + 0.004, fy, f["z1"] + 0.005), (0.006, 0.02, 0.02), "black_plastic", col)
    clip("fastener_fuse_box_engine_lid_2", lidm, (f["x0"] - 0.004, fy, f["z1"] + 0.005), (0.006, 0.02, 0.02), "black_plastic", col)
    anc("fuse_box_engine", "in", (fx, f["y1"], f["z0"] + 0.03), col, fb)
    for i, (fid, amp, mat) in enumerate(MAXI):
        y = f["y0"] + 0.012 + i * 0.0152
        body = box(f"mf_{fid}_body", (0.029, 0.009, 0.024), (fx, y, f["z1"] - 0.004), mat, col)
        legs = box(f"mf_{fid}_legs", (0.02, 0.004, 0.01), (fx, y, f["z1"] - 0.021), "zinc", col)
        fu = part_mesh(f"part_fuse_{fid}", [body, legs], col)
        parent(fu, fb)
        anc("fuse_box_engine", fid, (fx, y, f["z1"] + 0.009), col, fu)
    anc("fuse_box_engine", "f9", (fx, f["y1"] - 0.004, f["z1"] - 0.004), col, fb)

    # ---------------- röle kutusu ----------------
    r = RB
    rx, ry = (r["x0"] + r["x1"]) / 2, (r["y0"] + r["y1"]) / 2
    rbase = rbox("rb_base", (r["x1"] - r["x0"], r["y1"] - r["y0"], r["z1"] - r["z0"]), (rx, ry, (r["z0"] + r["z1"]) / 2), "black_plastic", col, 0.004)
    rcon = box("rb_connector_red", (0.018, 0.012, 0.02), (rx + 0.02, r["y1"] + 0.008, r["z0"] + 0.02), "label_red", col)
    rb = part_mesh("part_relay_box", [rbase, rcon], col)
    fastener("fastener_relay_box_1", rb, (r["x1"] + 0.004, ry, r["z0"] + 0.02), (1, 0, 0), col=col)
    rlid_objs = [rbox("rb_lid", (r["x1"] - r["x0"] + 0.006, r["y1"] - r["y0"] + 0.006, 0.026), (rx, ry, r["z1"] + 0.012), "textured_black", col, 0.004)]
    for i in range(6):
        gx = rx - 0.03 + (i % 3) * 0.03; gy = ry - 0.02 + (i // 3) * 0.04
        rlid_objs.append(box(f"rb_lid_sq_{i}", (0.022, 0.03, 0.002), (gx, gy, r["z1"] + 0.026), "black_plastic", col))
    rlid = part_mesh("part_relay_box_lid", rlid_objs, col)
    parent(rlid, rb)
    clip("fastener_relay_box_lid_1", rlid, (rx, r["y1"] + 0.004, r["z1"] + 0.004), (0.02, 0.006, 0.02), "black_plastic", col)
    clip("fastener_relay_box_lid_2", rlid, (rx, r["y0"] - 0.004, r["z1"] + 0.004), (0.02, 0.006, 0.02), "black_plastic", col)
    for i, (rid, present) in enumerate(RELAYS):
        gx = rx - 0.03 + (i % 3) * 0.03; gy = ry - 0.02 + (i // 3) * 0.04
        if present:
            rel = box(f"part_relay_{rid}", (0.024, 0.026, 0.026), (gx, gy, r["z1"] - 0.010), "black_plastic", col)
            parent(rel, rb)
            anc("relay_box", rid, (gx, gy, r["z1"] + 0.004), col, rel)
        else:
            sock = box(f"rb_socket_{rid}", (0.024, 0.026, 0.002), (gx, gy, r["z1"] - 0.012), "bay_dark", col)
            parent(sock, rb)
            anc("relay_box", rid, (gx, gy, r["z1"] - 0.01), col, rb)

    # ---------------- akünün önündeki küçük kutu ----------------
    # denetim 08: kutu genişletilen akü tablasının ön uzantısına oturur (foto 4604), 4 cm yukarı
    jb = rbox("part_junction_box_front", (0.12, 0.05, 0.06), (-0.55, 1.785, 0.59), "black_plastic", col, 0.004)
    clip("fastener_junction_box_front_1", jb, (-0.55, 1.812, 0.615), (0.02, 0.006, 0.015), "black_plastic", col)
    anc("junction_box_front", "in", (-0.55, 1.76, 0.59), col, jb)

    # ---------------- kablo demetleri (genel siyah körüklü kılıf) ----------------
    L = 0.011
    harness = {
        # sigorta/röle kutusundan sol fara. Şasi uyumu: kulenin iç yanından, akü ile genleşme kabı arasından
        # (akünün dış yan yüzü boyunca) öne iner; eski yol kulenin ve kabın içinden geçiyordu.
        "wire_harness_front_left": [(-0.40, 0.99, 0.765), (-0.405, 1.04, 0.745), (-0.415, 1.10, 0.742), (-0.44, 1.20, 0.75),
                                    (-0.44, 1.33, 0.75), (-0.475, 1.41, 0.74), (-0.52, 1.46, 0.70), (-0.548, 1.505, 0.648),
                                    (-0.551, 1.56, 0.632), (-0.551, 1.68, 0.632), (-0.59, 1.725, 0.62), (-0.625, 1.755, 0.615),
                                    (-0.625, 1.795, 0.62)],
        # ön travers boyunca sağ fara + fana + kornaya
        "wire_harness_front_cross": [(-0.60, 1.79, 0.585), (-0.40, 1.87, 0.69), (0.0, 1.885, 0.70), (0.40, 1.87, 0.69),
                                     (0.52, 1.84, 0.62), (0.56, 1.82, 0.63)],
        # röle kutusundan fana
        "wire_harness_fan": [(-0.36, 1.06, 0.765), (-0.34, 1.30, 0.66), (-0.30, 1.60, 0.62), (-0.24, 1.80, 0.60),
                             (-0.20, 1.835, 0.55)],
        # motor kablo demeti girişi (torpido duvarından)
        "wire_harness_engine": [(-0.42, 0.81, 0.70), (-0.38, 0.95, 0.74), (-0.30, 1.10, 0.74), (-0.15, 1.20, 0.72),
                                (0.00, 1.22, 0.70)],
        # akü önü kutusuna. Şasi uyumu: kulenin iç yanından geçip akünün dış yan yüzü boyunca öne iner
        # (foto 4602: kahverengi kablolar akü ile kap arasından öne gider)
        "wire_harness_battery_front": [(-0.49, 1.07, 0.76), (-0.48, 1.12, 0.758), (-0.47, 1.22, 0.748), (-0.47, 1.33, 0.745),
                                       (-0.505, 1.40, 0.712), (-0.538, 1.455, 0.655), (-0.551, 1.505, 0.604), (-0.551, 1.56, 0.597),
                                       (-0.551, 1.70, 0.597), (-0.555, 1.745, 0.592), (-0.56, 1.762, 0.59)],
    }
    for nm, pts in harness.items():
        bellows(nm, pts, L, "hose_black", col, pitch=0.008, depth=0.15, plain_ends=0.0)
    anc("wire_harness_engine", "engine_end", (0.00, 1.22, 0.70), col)
    anc("wire_harness_engine", "firewall", (-0.42, 0.81, 0.70), col)

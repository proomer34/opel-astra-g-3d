"""AF13 (Aisin AW 50-40LE) 4 ileri otomatik şanzıman: gövde, seçici mil kolu, seçici kablo + burç + klipsler,
ATF çubuğu, ATF soğutucu boruları, aks çıkışları, şanzıman takozu."""
import math
from bay_lib import *

CRANK = (1.40, 0.38)      # krank ekseni (y, z) — sözleşme §5
DIFF = (1.29, 0.30)       # diferansiyel / aks ekseni (ön aks y=1.3055, tekerlek z=0.3075)
PIVOT = Vector((-0.45, 1.262, 0.565))   # seçici mil ekseni (X boyunca)
PIN = Vector((-0.45, 1.25, 0.610))      # kolun kablo pimi


def build(col):
    cy, cz = CRANK; dy, dz = DIFF
    o = [cyl_ax("tr_flange", 0.178, 0.012, (-0.186, cy, cz), (1, 0, 0), "af13_cast", col, 40),
         cyl_ax("tr_bell", 0.165, 0.14, (-0.25, cy, cz), (1, 0, 0), "af13_cast", col, 40),
         # şasi uyumu: ana gövde r 0.13 (z 0.40) -> r 0.11 (z 0.38); üstünden sol şasi kolu geçer (z≥0.50).
         # İçindeki planet seti (chassis.glb, r≈0.086, krank ekseninde) hâlâ kasanın içinde.
         cyl_ax("tr_main", 0.11, 0.215, (-0.4275, cy, cz), (1, 0, 0), "af13_cast", col, 36),
         cyl_ax("tr_end", 0.10, 0.025, (-0.5475, cy, cz), (1, 0, 0), "af13_cast", col, 32),
         cyl_ax("tr_diff", 0.095, 0.29, (-0.335, dy, dz), (1, 0, 0), "af13_cast", col, 32),
         box("tr_valve_cover", (0.19, 0.04, 0.16), (-0.43, 1.53, 0.37), "af13_cast", col, bevel=0.006),
         box("tr_pan", (0.18, 0.13, 0.03), (-0.43, 1.44, 0.26), "steel", col),
         box("tr_pedestal", (0.04, 0.07, 0.17), (-0.45, 1.262, 0.475), "af13_cast", col),
         cyl_ax("tr_shaft", 0.008, 0.06, (-0.45, PIVOT.y, PIVOT.z), (1, 0, 0), "steel", col, 12),
         box("tr_cable_bracket", (0.03, 0.012, 0.06), (-0.44, 1.165, 0.57), "steel", col),
         box("tr_nsw", (0.025, 0.05, 0.05), (-0.48, 1.262, 0.535), "black_plastic", col),
         box("tr_nsw_conn", (0.02, 0.02, 0.015), (-0.49, 1.29, 0.565), "black_plastic", col)]
    for k in range(10):   # çan muhafazası cıvata boynu
        a = 2 * math.pi * k / 10
        o.append(cyl_ax(f"tr_boss_{k}", 0.008, 0.02, (-0.192, cy + 0.168 * math.cos(a), cz + 0.168 * math.sin(a)), (1, 0, 0), "af13_cast", col, 8))
    tr = part_mesh("part_transmission", o, col)
    for k in range(6):
        a = math.radians(20 + 60 * k)
        fastener(f"fastener_transmission_{k+1}", tr, (-0.18, cy + 0.168 * math.cos(a), cz + 0.168 * math.sin(a)), (1, 0, 0), col=col)
    anc("transmission", "engine_flange", (-0.18, cy, cz), col, tr)
    anc("transmission", "atf_cooler_out", (-0.50, 1.55, 0.42), col, tr)
    anc("transmission", "atf_cooler_in", (-0.47, 1.55, 0.40), col, tr)
    anc("transmission", "drive_left", (-0.48, dy, dz), col, tr)
    anc("transmission", "drive_right", (-0.19, dy, dz), col, tr)
    anc("transmission", "selector_shaft", tuple(PIVOT), col, tr)
    anc("selector_switch", "conn", (-0.49, 1.30, 0.575), col, tr)

    # takozlar
    # şasi uyumu: takoz sol şasi kolunun üstüne oturur (kol üstü z 0.56); şanzıman kolu kasadan takoza çıkar
    m1 = [box("tm_l_rubber", (0.05, 0.07, 0.035), (-0.535, 1.40, 0.5785), "rubber", col),
          box("tm_l_bracket", (0.03, 0.05, 0.104), (-0.485, 1.40, 0.545), "steel", col)]
    mt = part_mesh("part_transmission_mount", m1, col)
    for i, y in enumerate((1.375, 1.425)):
        fastener(f"fastener_transmission_mount_{i+1}", mt, (-0.535, y, 0.596), col=col)

    # aks milleri (part_driveshaft_left/right) chassis.glb'ye taşındı (Ajan B3, docs/09 §2)

    # seçici kolu (pivot = seçici mil ekseni, X ekseni etrafında döner)
    arm = beam("sl_arm", PIVOT, PIN, 0.006, 0.022, "steel", col)
    hub = cyl_ax("sl_hub", 0.014, 0.012, tuple(PIVOT), (1, 0, 0), "steel", col, 16)
    pin = cyl_ax("sl_pin", 0.0045, 0.022, tuple(PIN), (1, 0, 0), "steel", col, 10)
    lever = part_mesh("part_selector_lever", [arm, hub, pin], col)
    set_origin(lever, PIVOT)
    fastener("fastener_selector_lever_1", lever, (-0.432, PIVOT.y, PIVOT.z), (1, 0, 0), d=0.008, head=0.012, col=col)
    anc("selector_lever", "pin", tuple(PIN), col, lever)
    # burç (kullanıcı tarafından değiştirildi) + kablo ucu gözü
    bush = cyl_ax("part_selector_cable_bush", 0.009, 0.014, (PIN.x + 0.002, PIN.y, PIN.z), (1, 0, 0), "rubber", col, 16)
    set_origin(bush, (PIN.x + 0.002, PIN.y, PIN.z))
    parent(bush, lever)
    eye = [cyl_ax("sc_eye", 0.0125, 0.008, (PIN.x + 0.012, PIN.y, PIN.z), (1, 0, 0), "black_plastic", col, 16),
           beam("sc_eye_rod", (PIN.x + 0.012, PIN.y - 0.012, PIN.z), (PIN.x + 0.012, PIN.y - 0.05, PIN.z - 0.004), 0.007, 0.007, "steel", col)]
    cab = sweep("sc_cable", [(PIN.x + 0.012, PIN.y - 0.05, PIN.z - 0.004), (-0.438, 1.17, 0.575), (-0.43, 1.07, 0.55),
                             (-0.30, 0.93, 0.50), (-0.18, 0.806, 0.47), (-0.10, 0.775, 0.455), (-0.05, 0.75, 0.45)],
                0.0045, "black_plastic", col, segs=10)
    sleeve = cyl_ax("sc_sleeve_end", 0.0075, 0.035, (-0.439, 1.165, 0.574), (0, 1, 0.1), "zinc", col, 12)
    cable = part_mesh("part_selector_cable", eye + [cab, sleeve], col)
    # klipsler: 1 = burç/göz emniyet klipsi (pim), 2 = dış kılıf braket klipsi
    c1 = sweep("fastener_selector_cable_1", [(PIN.x + 0.019, PIN.y - 0.008, PIN.z), (PIN.x + 0.020, PIN.y, PIN.z + 0.009),
                                             (PIN.x + 0.019, PIN.y + 0.008, PIN.z)], 0.0012, "steel", col, segs=5, n=3)
    parent(c1, cable)
    c2 = box("fastener_selector_cable_2", (0.034, 0.006, 0.02), (-0.44, 1.158, 0.574), "yellow_cap", col)
    parent(c2, cable)
    anc("selector_cable", "lever_end", (PIN.x + 0.012, PIN.y, PIN.z), col, cable)
    anc("selector_cable", "firewall", (-0.18, 0.806, 0.47), col, cable)
    anc("selector_cable", "cabin_end", (-0.05, 0.75, 0.45), col, cable)

    # ATF çubuğu
    tube = sweep("atf_tube", [(-0.33, 1.475, 0.467), (-0.327, 1.48, 0.57), (-0.325, 1.48, 0.62), (-0.32, 1.47, 0.69)], 0.006, "steel", col, segs=10)
    tb = part_mesh("part_atf_dipstick_tube", [tube], col)
    dh = [box("atf_handle", (0.03, 0.008, 0.035), (-0.32, 1.47, 0.715), "atf_red", col, bevel=0.003),
          cyl("atf_stem", 0.004, 0.02, (-0.32, 1.47, 0.695), "atf_red", col, verts=8)]
    ds = part_mesh("part_atf_dipstick", dh, col)
    parent(ds, tb)
    anc("atf_dipstick", "handle", (-0.32, 1.47, 0.735), col, ds)

    # ATF soğutucu boruları (radyatör sol tankına)
    # şasi uyumu: sol şasi kolunun (x ≤ -0.505) iç yanından geçer
    sweep("pipe_atf_cooler_feed", [(-0.50, 1.55, 0.42), (-0.495, 1.66, 0.42), (-0.485, 1.80, 0.44), (-0.465, 1.88, 0.45), (-0.45, 1.90, 0.45)],
          0.0042, "steel", col, segs=8)
    sweep("pipe_atf_cooler_return", [(-0.47, 1.55, 0.40), (-0.475, 1.66, 0.39), (-0.465, 1.80, 0.39), (-0.455, 1.88, 0.39), (-0.45, 1.90, 0.39)],
          0.0042, "steel", col, segs=8)

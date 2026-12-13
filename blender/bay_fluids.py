"""Soğutma (radyatör, fan, hortumlar, genleşme kabı), klima (kondenser, kurutucu, borular), korna,
cam suyu, fren (hazne, ana merkez, servo, vakum hortumu, borular, ABS), hava emiş (filtre kutusu,
filtre, emiş ağzı, körük, rezonatör)."""
import math
from bay_lib import *


def _plate_with_hole(name, w, h, center, hole_c, hole_r, thick, mat, col):
    p = box(name, (w, thick, h), center, mat, col)
    cut = cyl_ax(name + "_cut", hole_r, thick * 4, hole_c, (0, 1, 0), None, col, verts=40)
    m = p.modifiers.new("hole", 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = cut; m.solver = 'EXACT'
    bpy.context.view_layer.objects.active = p
    for ob in bpy.context.selected_objects: ob.select_set(False)
    p.select_set(True)
    bpy.ops.object.modifier_apply(modifier="hole")
    bpy.data.objects.remove(cut, do_unlink=True)
    return p


def cooling(col):
    # ---------------- radyatör ----------------
    core = box("rad_core", (0.72, 0.026, 0.36), (0, 1.907, 0.48), "rad_core", col)
    fins = []
    for i in range(18):
        z = 0.31 + i * 0.02
        fins.append(box(f"rad_fin_{i}", (0.72, 0.028, 0.002), (0, 1.907, z), "rad_core", col))
    tanks = [rbox("rad_tank_l", (0.07, 0.045, 0.38), (-0.395, 1.907, 0.48), "black_plastic", col, 0.008),
             rbox("rad_tank_r", (0.07, 0.045, 0.38), (0.395, 1.907, 0.48), "black_plastic", col, 0.008)]
    stubs = [cyl_ax("rad_inlet", 0.018, 0.03, (0.40, 1.89, 0.555), (0, 1, 0), "black_plastic", col),
             cyl_ax("rad_outlet", 0.018, 0.04, (0.405, 1.873, 0.34), (0, 1, 0), "black_plastic", col),
             cyl("rad_vent", 0.005, 0.02, (-0.40, 1.90, 0.678), "black_plastic", col, verts=10),
             cyl_ax("rad_atf_in", 0.007, 0.03, (-0.435, 1.90, 0.45), (1, 0, 0), "steel", col, 10),
             cyl_ax("rad_atf_out", 0.007, 0.03, (-0.435, 1.90, 0.39), (1, 0, 0), "steel", col, 10),
             cyl_ax("rad_drain", 0.008, 0.015, (-0.40, 1.92, 0.29), (0, 0, 1), "yellow_cap", col, 10)]
    rad = part_mesh("part_radiator", [core] + fins + tanks + stubs, col)
    for i, x in enumerate((-0.395, 0.395)):
        clip(f"fastener_radiator_{i+1}", rad, (x, 1.907, 0.68), (0.03, 0.03, 0.012), "rubber", col)
    anc("radiator", "in", (0.40, 1.875, 0.555), col, rad)
    anc("radiator", "out", (0.405, 1.853, 0.34), col, rad)
    anc("radiator", "vent", (-0.40, 1.90, 0.69), col, rad)
    anc("radiator", "atf_in", (-0.45, 1.90, 0.45), col, rad)
    anc("radiator", "atf_out", (-0.45, 1.90, 0.39), col, rad)

    # ---------------- fan + davlumbaz ----------------
    FC = Vector((-0.06, 1.852, 0.48))
    shroud = _plate_with_hole("fs_plate", 0.72, 0.36, (0, 1.875, 0.48), FC, 0.172, 0.006, "black_plastic", col)
    ring = sweep("fs_ring", [(FC.x, 1.872, FC.z), (FC.x, 1.842, FC.z)], 0.175, "black_plastic", col, segs=40, n=1, caps=False)
    struts = []
    for k in range(4):
        a = math.radians(45 + 90 * k)
        p0 = (FC.x + 0.05 * math.cos(a), 1.835, FC.z + 0.05 * math.sin(a))
        p1 = (FC.x + 0.172 * math.cos(a), 1.842, FC.z + 0.172 * math.sin(a))
        struts.append(beam(f"fs_strut_{k}", p0, p1, 0.012, 0.006, "black_plastic", col))
    res = rbox("fs_resistor", (0.05, 0.02, 0.03), (0.25, 1.866, 0.62), "cast_alu", col, 0.002)
    part_mesh("part_fan_shroud", [shroud, ring] + struts, col)
    part_mesh("part_fan_resistor", [res], col)
    fan = empty("part_cooling_fan", FC, col)
    motor = cyl_ax("fan_motor", 0.045, 0.06, (FC.x, 1.815, FC.z), (0, 1, 0), "steel", col, 24)
    mcon = box("fan_motor_connector", (0.02, 0.015, 0.015), (FC.x + 0.05, 1.81, FC.z + 0.02), "black_plastic", col)
    mot = part_mesh("fan_motor_body", [motor, mcon], col)
    parent(mot, fan)
    blades = [cyl_ax("fan_hub", 0.05, 0.035, (FC.x, 1.858, FC.z), (0, 1, 0), "black_plastic", col, 24)]
    for k in range(7):
        a = 2 * math.pi * k / 7
        b = box(f"fan_blade_{k}", (0.11, 0.003, 0.055), (0, 0, 0), "black_plastic", col)
        b.rotation_euler = (0, -a, 0)
        b.rotation_euler.rotate_axis('X', math.radians(28))
        b.location = (FC.x + 0.105 * math.cos(a), 1.858, FC.z + 0.105 * math.sin(a))
        blades.append(b)
    rotor = part_mesh("rotor_cooling_fan", blades, col)
    parent(rotor, fan)
    for i, (x, z) in enumerate(((-0.33, 0.64), (0.33, 0.64))):
        fastener(f"fastener_cooling_fan_{i+1}", fan, (x, 1.871, z), (0, -1, 0), col=col)
    anc("radiator_fan", "motor", (FC.x + 0.05, 1.80, FC.z + 0.02), col, fan)
    anc("radiator_fan", "gnd", (FC.x + 0.05, 1.80, FC.z + 0.005), col, fan)
    # fan kontrol ünitesi (klimalı Astra G: sol ön tamponun arkası — docs/06)
    fcu = [rbox("fcu_body", (0.08, 0.025, 0.07), (-0.40, 1.99, 0.50), "cast_alu", col, 0.003),
           box("fcu_conn", (0.025, 0.02, 0.02), (-0.40, 1.97, 0.54), "black_plastic", col)]
    fc = part_mesh("part_fan_control_unit", fcu, col)
    fastener("fastener_fan_control_unit_1", fc, (-0.43, 1.977, 0.50), (0, -1, 0), col=col)
    anc("fan_control_unit", "conn", (-0.40, 1.96, 0.54), col, fc)

    # ---------------- radyatör hortumları ----------------
    lo = sweep("part_radiator_hose_lower", [(0.405, 1.86, 0.34), (0.42, 1.76, 0.30), (0.45, 1.58, 0.30), (0.44, 1.38, 0.38),
                                            (0.34, 1.23, 0.46), (0.30, 1.20, 0.47)], 0.0175, "hose_black", col, segs=14)
    anc("radiator_hose_lower", "engine_end", (0.30, 1.20, 0.47), col, lo)
    anc("radiator_hose_lower", "radiator_end", (0.405, 1.853, 0.34), col, lo)

    # ---------------- genleşme kabı ----------------
    # Şasi uyumu (docs/07 "Şasi uyumu düzeltmeleri"): dodik kulesi y≈1.27'ye taşındı; kap kulenin hemen önüne
    # alındı (foto 4602/4604: kapak kabın arka-iç köşesinde, kulenin dibinde). Eski gövde y 1.31–1.53, z 0.657–0.817.
    # Yeni gövde: x -0.69…-0.567, y 1.385–1.60. Alt yüzü tekerlek davlumbazı kemerini izler (kama biçimi; önü derin),
    # üst yüzü kaput iç sacının altında. Dış yanda kaput açma teli ve cam suyu hortumları için boşluk kalır.
    CT_X0, CT_X1 = -0.69, -0.567
    prof = [(1.385, 0.724), (1.45, 0.700), (1.50, 0.686), (1.55, 0.652), (1.60, 0.606), (1.60, 0.795), (1.385, 0.812)]
    tk = prism("ct_body", prof, 'x', CT_X0, CT_X1, "coolant_tank", col)
    bev = tk.modifiers.new("bev", 'BEVEL'); bev.width = 0.010; bev.segments = 3; bev.limit_method = 'ANGLE'
    bpy.context.view_layer.objects.active = tk
    for ob in bpy.context.selected_objects: ob.select_set(False)
    tk.select_set(True)
    bpy.ops.object.modifier_apply(modifier="bev")

    def ztop(y):
        return 0.812 + (0.795 - 0.812) * (y - 1.385) / 0.215
    CAPX, CAPY = -0.625, 1.42
    neck = cyl("ct_neck", 0.024, 0.024, (CAPX, CAPY, 0.812), "coolant_tank", col, verts=20)
    nip = [cyl_ax("ct_nip_front", 0.006, 0.025, (-0.61, 1.6075, 0.78), (0, 1, 0), "coolant_tank", col, 10),
           cyl_ax("ct_nip_rear", 0.006, 0.025, (-0.557, 1.41, 0.785), (1, 0, 0), "coolant_tank", col, 10),
           cyl_ax("ct_nip_bottom", 0.009, 0.03, (-0.64, 1.605, 0.625), (0, 1, 0), "coolant_tank", col, 12)]
    marks = [box("ct_max", (0.002, 0.04, 0.002), (-0.566, 1.50, 0.77), "black_plastic", col),
             box("ct_min", (0.002, 0.04, 0.002), (-0.566, 1.50, 0.725), "black_plastic", col)]
    note = text_mesh("ct_note", "-38°C 4/10", (-0.640, 1.53, ztop(1.53) + 0.0035), 0.012, "black_plastic", col,
                     rot=(math.atan2(0.017, 0.215), 0, math.pi / 2))
    ct = part_mesh("part_coolant_tank", [tk, neck, note] + nip + marks, col)
    fastener("fastener_coolant_tank_1", ct, (-0.69, 1.46, 0.745), (-1, 0, 0), col=col)
    cap = cyl("part_coolant_tank_cap", 0.034, 0.022, (CAPX, CAPY, 0.835), "yellow_cap", col, verts=24, bevel=0.004)
    parent(cap, ct)
    anc("expansion_tank", "cap", (CAPX, CAPY, 0.847), col, cap)
    anc("expansion_tank", "out", (-0.64, 1.62, 0.625), col, ct)
    anc("expansion_tank", "vent_in", (-0.545, 1.41, 0.785), col, ct)
    anc("expansion_tank", "vent_radiator", (-0.61, 1.62, 0.78), col, ct)
    # radyatör hava alma hortumu: akünün ön-dış köşesinin üstünden kabın ön nipeline
    sweep("hose_coolant_radiator_vent", [(-0.40, 1.90, 0.688), (-0.42, 1.84, 0.70), (-0.47, 1.775, 0.745), (-0.53, 1.73, 0.787),
                                         (-0.575, 1.665, 0.792), (-0.61, 1.62, 0.78)], 0.0045, "hose_black", col, segs=8)
    # motor hava alma hortumu: kabın arka-iç nipelinden akünün arkası boyunca motora (foto 4602)
    sweep("hose_coolant_engine_vent", [(-0.544, 1.41, 0.785), (-0.532, 1.411, 0.784), (-0.50, 1.425, 0.776), (-0.42, 1.44, 0.772), (-0.30, 1.42, 0.775),
                                       (-0.17, 1.36, 0.76), (-0.12, 1.34, 0.74)], 0.006, "hose_black", col, segs=8)
    anc("hose_coolant_engine_vent", "engine_end", (-0.12, 1.34, 0.74), col)
    # besleme hortumu: kabın ön-alt çıkışından, şasi kolu ile cam suyu deposu arasından inip kolun ön ucunun
    # üstünden ve ATF boruları arasından geçer, fanın altından su pompası tarafına
    sweep("hose_coolant_tank_feed", [(-0.64, 1.62, 0.625), (-0.62, 1.685, 0.57), (-0.576, 1.755, 0.49), (-0.575, 1.80, 0.45),
                                     (-0.555, 1.84, 0.418), (-0.50, 1.845, 0.416), (-0.455, 1.842, 0.415), (-0.40, 1.83, 0.36), (-0.30, 1.80, 0.31),
                                     (-0.10, 1.79, 0.30), (0.20, 1.79, 0.31), (0.33, 1.79, 0.33), (0.42, 1.70, 0.30)],
          0.008, "hose_black", col, segs=10)
    anc("hose_coolant_tank_feed", "pump_side_end", (0.42, 1.70, 0.30), col)

    # ---------------- klima ----------------
    cond = [box("ac_cond_core", (0.76, 0.016, 0.34), (0, 1.95, 0.47), "cond_black", col),
            box("ac_cond_hdr_l", (0.022, 0.022, 0.35), (-0.39, 1.95, 0.47), "cond_black", col),
            box("ac_cond_hdr_r", (0.022, 0.022, 0.35), (0.39, 1.95, 0.47), "cond_black", col)]
    part_mesh("part_ac_condenser", cond, col)
    drier = cyl("part_ac_receiver_drier", 0.024, 0.18, (0.42, 1.955, 0.47), "aluminium", col, verts=20)
    # şasi uyumu: sağ şasi kolunun (x ≥ 0.505) ve yeni motor takozunun iç yanından, dodik kulesinin önünden geçer
    sweep("pipe_ac_liquid", [(0.42, 1.955, 0.38), (0.425, 1.90, 0.37), (0.45, 1.84, 0.37), (0.475, 1.70, 0.42), (0.48, 1.50, 0.47),
                             (0.475, 1.38, 0.53), (0.47, 1.20, 0.62), (0.46, 1.08, 0.76), (0.42, 0.95, 0.78), (0.40, 0.81, 0.74)],
          0.0045, "aluminium", col, segs=8)
    sweep("pipe_ac_suction", [(0.36, 0.81, 0.70), (0.40, 1.0, 0.68), (0.44, 1.20, 0.55), (0.40, 1.50, 0.42),
                              (0.30, 1.62, 0.31), (0.25, 1.60, 0.30)], 0.008, "aluminium", col, segs=10)
    sweep("pipe_ac_discharge", [(0.29, 1.60, 0.30), (0.36, 1.75, 0.29), (0.40, 1.95, 0.33)], 0.0055, "aluminium", col, segs=8)
    anc("ac_condenser", "in", (0.40, 1.95, 0.33), col)
    anc("ac_condenser", "out", (0.40, 1.95, 0.40), col)
    anc("ac_receiver_drier", "out", (0.42, 1.955, 0.38), col)
    anc("ac_expansion_valve", "in", (0.40, 0.81, 0.74), col)
    anc("ac_evaporator", "out", (0.36, 0.81, 0.70), col)

    # ---------------- korna ----------------
    # gövde v2: tampon kabuğu daha geride -> korna 7 cm geri, 2 cm içe (traversin önü, tamponun arkası)
    hd = cyl_ax("horn_disc", 0.045, 0.03, (0.53, 1.925, 0.33), (0, 1, 0), "black_plastic", col, 28)
    hb = box("horn_bracket", (0.012, 0.004, 0.07), (0.53, 1.905, 0.35), "steel", col)
    horn = part_mesh("part_horn", [hd, hb], col)
    fastener("fastener_horn_1", horn, (0.53, 1.903, 0.385), (0, -1, 0), col=col)
    anc("horn", "conn", (0.55, 1.91, 0.31), col, horn)
    anc("horn", "conn_2", (0.51, 1.91, 0.31), col, horn)


def washer(col):
    # gövde v2: kap tekerlek davlumbazı (y≈1.73) ile tampon kabuğu arasına sığdırıldı, ön-dış köşesi tampona uydu
    res = rbox("ws_body", (0.15, 0.155, 0.24), (-0.66, 1.8125, 0.40), "washer_tank", col, 0.015)
    conform(res, 0.008, max_edge=0.02)
    neck = sweep("ws_neck", [(-0.67, 1.64, 0.69), (-0.67, 1.67, 0.60), (-0.67, 1.75, 0.51)], 0.016, "washer_tank", col, segs=16)
    wr = part_mesh("part_washer_reservoir", [res, neck], col)
    fastener("fastener_washer_reservoir_1", wr, (-0.585, 1.75, 0.50), (1, 0, 0), col=col)
    cap = cyl("part_washer_cap", 0.024, 0.022, (-0.67, 1.64, 0.70), "yellow_cap", col, verts=20, bevel=0.003)
    parent(cap, wr)
    pb = cyl_ax("wp_body", 0.016, 0.07, (-0.572, 1.87, 0.33), (1, 0, 0), "black_plastic", col, 16)
    pc = box("wp_conn", (0.02, 0.02, 0.02), (-0.535, 1.87, 0.33), "black_plastic", col)
    po1 = cyl("wp_out_front", 0.004, 0.02, (-0.56, 1.865, 0.36), "black_plastic", col, verts=8)
    po2 = cyl("wp_out_rear", 0.004, 0.02, (-0.56, 1.877, 0.36), "black_plastic", col, verts=8)
    pump = part_mesh("part_washer_pump", [pb, pc, po1, po2], col)
    anc("washer_pump", "conn", (-0.53, 1.87, 0.33), col, pump)
    anc("washer_reservoir", "pump_out", (-0.56, 1.87, 0.37), col, pump)
    anc("washer_reservoir", "neck", (-0.67, 1.64, 0.71), col, wr)
    sweep("hose_washer_front", [(-0.56, 1.865, 0.37), (-0.62, 1.78, 0.48), (-0.70, 1.62, 0.62), (-0.705, 1.30, 0.76),
                                (-0.69, 1.02, 0.84), (-0.60, 0.97, 0.945), (-0.45, 0.955, 0.978)], 0.0035, "hose_black", col, segs=6)
    sweep("hose_washer_rear", [(-0.56, 1.877, 0.37), (-0.625, 1.785, 0.475), (-0.708, 1.62, 0.615), (-0.712, 1.30, 0.755),
                               (-0.71, 1.00, 0.80), (-0.70, 0.84, 0.82)], 0.0035, "hose_black", col, segs=6)
    anc("washer_pump", "to_jets", (-0.45, 0.955, 0.978), col)
    anc("washer_pump", "to_rear", (-0.70, 0.84, 0.82), col)


def brakes(col):
    SX = -0.22
    srv = [cyl_ax("bs_drum", 0.115, 0.13, (SX, 0.875, 0.70), (0, 1, 0), "cast_iron", col, 40),
           sweep("bs_rim", [(SX, 0.81, 0.70), (SX, 0.81 + 0.001, 0.70)], 0.116, "steel", col, segs=40, n=1)]
    servo = part_mesh("part_brake_servo", srv, col)
    for i, a in enumerate((30, 150)):
        fastener(f"fastener_brake_servo_{i+1}", servo, (SX + 0.06 * math.cos(math.radians(a)), 0.942, 0.70 + 0.06 * math.sin(math.radians(a))), (0, 1, 0), col=col)
    cv = cyl_ax("bs_check_valve", 0.012, 0.03, (SX - 0.07, 0.955, 0.76), (0, 1, 0), "black_plastic", col, 14)
    anc("brake_servo", "check_valve", (SX - 0.07, 0.97, 0.76), col, servo)
    vh = sweep("vac_hose", [(SX - 0.07, 0.968, 0.76), (SX - 0.06, 1.02, 0.80), (-0.15, 1.10, 0.76), (-0.07, 1.13, 0.66),
                            (-0.05, 1.12, 0.615)], 0.0065, "hose_black", col, segs=10)
    vac = part_mesh("part_brake_vacuum_hose", [cv, vh], col)
    anc("brake_servo", "vacuum", (-0.05, 1.12, 0.615), col, vac)

    mc = [cyl_ax("mc_body", 0.027, 0.18, (SX, 1.03, 0.72), (0, 1, 0), "cast_alu", col, 20),
          box("mc_flange", (0.10, 0.012, 0.05), (SX, 0.952, 0.72), "cast_alu", col),
          cyl("mc_port_1", 0.007, 0.02, (SX - 0.03, 1.00, 0.735), "steel", col, verts=6),
          cyl("mc_port_2", 0.007, 0.02, (SX - 0.03, 1.07, 0.735), "steel", col, verts=6)]
    mcyl = part_mesh("part_brake_master_cylinder", mc, col)
    for i, x in enumerate((SX - 0.04, SX + 0.04)):
        fastener(f"fastener_brake_master_cylinder_{i+1}", mcyl, (x, 0.96, 0.72), (0, 1, 0), col=col)
    rv = [rbox("bfr_body", (0.11, 0.095, 0.085), (SX, 1.03, 0.80), "brake_tank", col, 0.012),
          cyl("bfr_neck", 0.02, 0.03, (SX + 0.02, 1.01, 0.855), "brake_tank", col, verts=16),
          box("bfr_max", (0.03, 0.002, 0.002), (SX, 1.078, 0.82), "black_plastic", col),
          box("bfr_min", (0.03, 0.002, 0.002), (SX, 1.078, 0.795), "black_plastic", col),
          box("bfr_lucas", (0.04, 0.001, 0.012), (SX - 0.02, 1.078, 0.835), "label_white", col)]
    resv = part_mesh("part_brake_fluid_reservoir", rv, col)
    bcap = [cyl("bfr_cap", 0.028, 0.022, (SX + 0.02, 1.01, 0.88), "black_plastic", col, verts=20),
            box("bfr_sensor_conn", (0.02, 0.016, 0.016), (SX + 0.02, 1.01, 0.898), "black_plastic", col)]
    bc = part_mesh("part_brake_fluid_cap", bcap, col)
    parent(bc, resv)
    lbl = box("part_brake_fluid_label", (0.04, 0.05, 0.002), (SX + 0.085, 1.03, 0.86), "black_plastic", col)
    anc("brake_fluid_level_sensor", "conn", (SX + 0.02, 1.01, 0.906), col, bc)
    anc("brake_reservoir", "out", (SX, 1.03, 0.757), col, resv)
    anc("brake_master_cylinder", "out", (SX - 0.03, 1.00, 0.745), col, mcyl)

    # ABS hidrolik ünitesi (akü/röle paneli altında, opelbook ABS sökme talimatı)
    ab = [box("abs_block", (0.09, 0.08, 0.07), (-0.365, 1.05, 0.67), "cast_alu", col),
          rbox("abs_ecu", (0.10, 0.03, 0.08), (-0.365, 1.10, 0.665), "black_plastic", col, 0.004),
          cyl_ax("abs_motor", 0.03, 0.06, (-0.365, 0.99, 0.66), (0, 1, 0), "steel", col, 16),
          box("abs_bracket", (0.12, 0.10, 0.006), (-0.365, 1.05, 0.62), "steel", col)]
    abs_u = part_mesh("part_abs_unit", ab, col)
    for i, x in enumerate((-0.41, -0.32)):
        fastener(f"fastener_abs_unit_{i+1}", abs_u, (x, 1.05, 0.616), (0, 0, -1), col=col)
    anc("abs_unit", "in", (-0.385, 1.03, 0.705), col, abs_u)
    anc("abs_unit", "in_2", (-0.345, 1.03, 0.705), col, abs_u)
    anc("abs_unit", "out", (-0.41, 1.06, 0.705), col, abs_u)
    lines = {
        "pipe_brake_mc_1": [(SX - 0.03, 1.00, 0.745), (-0.30, 1.00, 0.76), (-0.385, 1.03, 0.705)],
        "pipe_brake_mc_2": [(SX - 0.03, 1.07, 0.745), (-0.30, 1.07, 0.76), (-0.345, 1.04, 0.705)],
        "pipe_brake_fl": [(-0.41, 1.06, 0.705), (-0.50, 1.15, 0.68), (-0.60, 1.20, 0.60), (-0.62, 1.25, 0.50)],
        "pipe_brake_fr": [(-0.39, 1.05, 0.635), (-0.36, 0.95, 0.58), (-0.25, 0.83, 0.56), (0.30, 0.83, 0.56),
                          (0.50, 0.95, 0.585), (0.59, 1.20, 0.58), (0.62, 1.25, 0.50)],   # şasi uyumu: sağ kolun üstünden
        "pipe_brake_rl": [(-0.34, 1.05, 0.635), (-0.36, 0.90, 0.50), (-0.38, 0.83, 0.30), (-0.38, 0.72, 0.18)],
        "pipe_brake_rr": [(-0.33, 1.05, 0.635), (-0.35, 0.90, 0.50), (-0.37, 0.83, 0.30), (-0.37, 0.72, 0.18)],
    }
    for nm, pts in lines.items():
        sweep(nm, pts, 0.0024, "steel", col, segs=6)
    anc("pipe_brake_fl", "wheel_end", (-0.62, 1.25, 0.50), col)
    anc("pipe_brake_fr", "wheel_end", (0.62, 1.25, 0.50), col)
    anc("pipe_brake_rl", "rear_end", (-0.38, 0.72, 0.18), col)
    anc("pipe_brake_rr", "rear_end", (-0.37, 0.72, 0.18), col)


def intake(col):
    # Ajan A tekerlek davlumbazı (x>0.57, y<1.65, üst z≈0.65) ve kaput altı (≈0.77–0.88) arasına sığdırıldı
    lower = rbox("ab_lower", (0.26, 0.36, 0.09), (0.49, 1.58, 0.70), "black_plastic", col, 0.008)
    sump = rbox("ab_sump", (0.20, 0.10, 0.12), (0.50, 1.71, 0.61), "black_plastic", col, 0.008)
    mount = box("ab_mount", (0.03, 0.06, 0.03), (0.61, 1.50, 0.66), "rubber", col)
    box_ = part_mesh("part_air_box", [lower, sump, mount], col)
    lid_objs = [prism("ab_lid", [(1.40, 0.745), (1.76, 0.745), (1.76, 0.765), (1.40, 0.83)], 'x', 0.36, 0.62, "black_plastic", col)]
    for i in range(8):
        x = 0.38 + i * 0.03
        lid_objs.append(prism(f"ab_rib_{i}", [(1.42, 0.825), (1.74, 0.764), (1.74, 0.771), (1.42, 0.832)], 'x', x, x + 0.005, "black_plastic", col))
    # çıkış ağzı kapağın arka yüzünde, geriye bakar (denetim 08: kalın hortum triger kapağının dışından geçer)
    lid_objs.append(cyl_ax("ab_outlet", 0.040, 0.03, (0.45, 1.39, 0.795), (0, 1, 0), "black_plastic", col, 28))
    lid = part_mesh("part_air_box_lid", lid_objs, col)
    parent(lid, box_)
    for i, p in enumerate(((0.623, 1.48, 0.745), (0.623, 1.68, 0.745), (0.44, 1.763, 0.745), (0.56, 1.763, 0.745))):
        rot = (0, 0, 0) if p[0] > 0.6 else (0, 0, math.pi / 2)
        clip(f"fastener_air_box_{i+1}", lid, p, (0.006, 0.02, 0.03), "steel", col, rot=rot)
    fe = [box("fe_frame", (0.24, 0.32, 0.008), (0.49, 1.58, 0.742), "rubber", col)]
    for i in range(22):
        fe.append(prism(f"fe_pleat_{i}", [(1.43 + i * 0.0136, 0.712), (1.4368 + i * 0.0136, 0.742), (1.4436 + i * 0.0136, 0.712)],
                        'x', 0.38, 0.60, "filter_paper", col))
    fel = part_mesh("part_air_filter_element", fe, col)
    parent(fel, box_)
    sn = bellows("part_air_intake_snorkel", [(0.52, 1.75, 0.58), (0.52, 1.84, 0.55), (0.52, 1.93, 0.54)], 0.03, "black_plastic", col, pitch=0.012)
    anc("air_intake", "inlet", (0.52, 1.93, 0.54), col, sn)
    anc("air_filter_box", "in", (0.52, 1.75, 0.58), col, box_)
    anc("air_filter_box", "out", (0.45, 1.375, 0.795), col, lid)
    # denetim 08 B7: ~8 cm çaplı kalın kauçuk hortum (foto 4602/4603). Filtre çıkışından yükselip geriye gider,
    # ortasında körüklü bölüm var, rezonatöre yandan girer. Üst yüzü kaput iç sacının altında kalır (conform).
    # şasi uyumu: sağ dodik kulesi y≈1.27'de; hortum kule ile triger kapağı arasından geçer (her iki yana ~1–2 mm)
    DPTS = [(0.45, 1.378, 0.795), (0.452, 1.33, 0.81), (0.449, 1.26, 0.826), (0.405, 1.19, 0.842), (0.31, 1.14, 0.855),
            (0.22, 1.11, 0.86), (0.172, 1.10, 0.86)]
    RD = 0.038

    def drf(sv):
        if 0.20 < sv < 0.38:       # körük (enine bölüm, foto 4602/4603)
            return RD * (1.06 - 0.10 * 0.5 * (1 + math.cos(2 * math.pi * (sv - 0.20) / 0.016)))
        if sv < 0.03:              # filtre çıkış ağzı (kelepçe yeri)
            return RD * 0.97
        return RD
    duct = sweep("part_intake_duct", DPTS, RD, "hose_black", col, segs=20, n=24, rfun=drf)
    conform(duct, 0.034, max_edge=0.02)
    for i, (p, ax) in enumerate((((0.45, 1.366, 0.798), (0, -1, 0.25)), ((0.185, 1.104, 0.86), (1, 0.3, 0)))):
        ax = Vector(ax).normalized()
        c = sweep(f"fastener_intake_duct_{i+1}", [Vector(p) - ax * 0.006, Vector(p) + ax * 0.006], RD + 0.004, "steel", col, segs=20, n=1)
        parent(c, duct)
    rz = [rbox("rz_box", (0.19, 0.16, 0.12), (0.075, 1.08, 0.86), "black_plastic", col, 0.015),
          box("rz_pad", (0.12, 0.10, 0.002), (0.075, 1.08, 0.921), "textured_black", col)]
    rzo = part_mesh("part_intake_resonator", rz, col)
    fastener("fastener_intake_resonator_1", rzo, (-0.01, 1.01, 0.82), (0, -1, 0), col=col)
    anc("resonator", "in", (0.17, 1.10, 0.86), col, rzo)
    el = sweep("part_intake_elbow", [(0.14, 1.13, 0.80), (0.27, 1.13, 0.76), (0.34, 1.12, 0.66), (0.33, 1.115, 0.575),
                                     (0.30, 1.115, 0.552), (0.283, 1.115, 0.55)], 0.03, "black_plastic", col, segs=16)
    c = sweep("fastener_intake_elbow_1", [(0.295, 1.115, 0.55), (0.305, 1.115, 0.551)], 0.034, "steel", col, segs=16, n=1)
    parent(c, el)
    anc("intake_duct", "to_throttle", (0.281, 1.115, 0.55), col, el)
    anc("intake_duct", "from_air_box", (0.45, 1.375, 0.795), col, duct)


def power_steering(col):
    """Elektro-hidrolik direksiyon pompası (EHPS). Kaynak: opelbook chassis/suspension obschie-svedeniya
    ("pompa direksiyon kutusuna yerleşik, ayrılmaz ünite"), chassis/steering rulevoy-mehanizm (madde 7: pompa
    direksiyon kutusundan besleme deposu ve borularıyla birlikte sökülür), elektronasos (pompa, braketi ve
    deposuyla birlikte; önce alt travers/subframe sökülür) ve şekil 21.8 (pompa bağlantı cıvatası, kremayer
    körüğünün hemen yanında). Konum: alt traverste, direksiyon kutusunun arkasında, sol (pinyon/valf) körüğün
    yanında. Taraf ve ölçüler doğrulanmadı. Eski konum (akü altı, y 1.66) kaynakla çelişiyordu (docs/07)."""
    PX, PY, PZ = -0.40, 1.03, 0.30           # motor ekseni (X boyunca)
    o = [cyl_ax("ps_motor", 0.045, 0.12, (PX, PY, PZ), (1, 0, 0), "steel", col, 24),
         cyl_ax("ps_pump", 0.038, 0.045, (PX + 0.0825, PY, PZ), (1, 0, 0), "cast_alu", col, 20),
         cyl("ps_tank", 0.032, 0.06, (PX - 0.02, PY, PZ + 0.075), "black_plastic", col, verts=20),
         cyl("ps_cap", 0.022, 0.012, (PX - 0.02, PY, PZ + 0.111), "black_plastic", col, verts=16),
         box("ps_bracket", (0.20, 0.09, 0.006), (PX + 0.01, PY, 0.248), "steel", col),
         box("ps_conn", (0.025, 0.02, 0.02), (PX - 0.07, PY - 0.03, PZ + 0.01), "black_plastic", col)]
    ps = part_mesh("part_power_steering_pump", o, col)
    for i, x in enumerate((PX - 0.07, PX + 0.09)):
        fastener(f"fastener_power_steering_pump_{i+1}", ps, (x, PY, 0.251), col=col)
    anc("power_steering_pump", "conn", (PX - 0.075, PY - 0.045, PZ + 0.01), col, ps)
    anc("power_steering_pump", "pressure_out", (PX + 0.10, PY + 0.02, PZ + 0.03), col, ps)
    # basınç borusu: pompa kafasından pinyon gövdesindeki giriş ağzına (chassis anchor__steering_rack__pressure_in)
    sweep("pipe_power_steering_pressure", [(PX + 0.10, PY + 0.02, PZ + 0.03), (-0.25, 1.045, 0.338), (-0.188, 1.075, 0.336),
                                           (-0.186, 1.112, 0.33), (-0.207, 1.124, 0.323)], 0.004, "steel", col, segs=8)
    # dönüş hortumu: valf gövdesinin arkasından pompanın deposuna
    sweep("hose_power_steering_return", [(-0.235, 1.081, 0.345), (-0.265, 1.02, 0.362), (-0.33, 0.99, 0.385),
                                         (-0.385, 0.998, 0.39), (-0.40, 1.005, 0.39)], 0.006, "hose_black", col, segs=8)
    anc("power_steering_pump", "to_rack", (-0.207, 1.124, 0.323), col)


def build(col):
    cooling(col)
    washer(col)
    brakes(col)
    intake(col)
    power_steering(col)

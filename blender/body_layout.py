"""Agent A v2 — panel shut lines, openings, glass and lamp outlines (Blender metres, +X right, +Y fwd, +Z up).

Measured on the-blueprints.com Astra G Caravan drawing (side view calibrated on wheelbase 2611 mm,
rear overhang compressed 2.2 % so overall length = 4288 mm; front/rear views calibrated on width 1709 mm),
cross-checked with user photos 4606/4609/4611/4612. Accuracy ~1 cm (drawing resolution 5.8 mm/px).

Side-view polygons (y, z) are for the RIGHT side; the left side uses the same (y, z) at x<0.
Front/rear-view polygons (x, z) are right halves or full outlines as noted.
"""
import math

AXLE_F, AXLE_R, WHEEL_Z = 1.3055, -1.3055, 0.3075
ARCH_CUT_R = 0.392        # wheel opening (lip) radius — photo 4606 (tyre-to-lip gap ~8 cm); blueprint draws larger tyres
ARCH_R = 0.455            # door shut lines keep this clearance around the arch
TRACK_F, TRACK_R = 1.464, 1.452


def _arc(cy, cz, r, a0, a1, n=10):
    return [(cy + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ------------------------------------------------------------------ doors (side view)
DOOR_BOTTOM = 0.322
ROOF_DRIP = 1.400                 # top of the black door frames / start of body-colour roof
FD_FRONT = [(0.62, 0.985), (0.80, 0.972), (0.835, 0.880), (0.846, 0.700), (0.848, 0.560), (0.842, 0.420),
            (0.832, DOOR_BOTTOM)]
# A-pillar frame line (front edge of the front door frame), bottom -> top.
# Direk düzeltmesi (11.10): eski çizgi ön kapı camının ön kenarıyla çakışıyordu (kapı çerçevesi 0 cm, cam fitili A
# direğinin üstüne taşıyordu). Yeni çizgi FRONT_GLASS ön/üst kenarının 3,2 cm dışında (1,2 cm fitil + 2 cm boyalı
# kapı çerçevesi, foto 4601); tepede eski çizgiye (tavan oluğu) bağlanır.
A_FRAME = [(0.62, 0.985), (0.590, 1.052), (0.518, 1.106), (0.418, 1.176), (0.317, 1.243), (0.215, 1.304),
           (0.109, 1.351), (0.00, 1.372), (-0.10, 1.388), (-0.22, ROOF_DRIP)]
# B direği dikişi: ön kapı camının arka kenarına ve arka kapı camının ön kenarına paralel düz çizgi (eski z 1,20'de kırık).
B_LINE = [(-0.200, DOOR_BOTTOM), (-0.197, 0.700), (-0.195, 0.990), (-0.235, 1.195), (-0.275, ROOF_DRIP)]
# Rear door rear shut line (top -> arch). Denetim 08 / foto 4606 (çözülmüş kamera, ışın izleme).
# Direk düzeltmesi (11.10): foto 4606'dan ışın izlemeyle (y, z): (-1,152 1,392) (-1,168 1,317) (-1,184 1,184)
# (-1,205 1,021) (-1,216 0,961) -> tavandan kemerin altına kadar DÜZ bir çizgi (eğim 0,147). Eski çizgi z 1,20'de
# kırılıyor, kemer altında öne-arkaya S çiziyordu (dalgalı görünüm). Alt kısım kavise yumuşak iner.
RD_REAR_TOP = [(-1.1505, ROOF_DRIP), (-1.1800, 1.200), (-1.2045, 1.030), (-1.2185, 0.935), (-1.2140, 0.870),
               (-1.1930, 0.800), (-1.1500, 0.744), (-1.092, 0.709)]          # last point lies on the ARCH_R circle (62°)


def front_door_poly():
    return FD_FRONT[::-1][:-1] + A_FRAME + B_LINE[::-1][1:]    # bottom-front -> sail -> A frame -> top -> B line down


def rear_door_poly():
    a0 = math.degrees(math.acos((RD_REAR_TOP[-1][0] - AXLE_R) / ARCH_R))
    a1 = math.degrees(math.asin((DOOR_BOTTOM - WHEEL_Z) / ARCH_R))
    arc = _arc(AXLE_R, WHEEL_Z, ARCH_R, a0, a1, 12)
    return list(B_LINE) + RD_REAR_TOP[:-1] + arc


# ------------------------------------------------------------------ glasshouse (side view)
BELT = [(0.70, 0.958), (0.55, 0.961), (0.0, 0.971), (-0.50, 0.982), (-0.95, 0.996), (-1.31, 1.016),
        (-1.75, 1.046), (-1.98, 1.058)]          # top of the outer door skin = bottom of the black seal
DLO = ([(0.66, 0.978)] + A_FRAME[1:] + [(-1.00, ROOF_DRIP), (-1.80, ROOF_DRIP), (-1.862, 1.392), (-1.905, 1.350),
       (-1.935, 1.250), (-1.955, 1.150), (-1.968, 1.064)] + [(y, z + 0.004) for y, z in BELT[::-1][1:-1]] + [(0.66, 0.966)])
FRONT_GLASS = [(0.565, 0.985), (0.20, 0.990), (-0.165, 1.000), (-0.232, 1.335), (0.00, 1.338), (0.10, 1.320),
               (0.20, 1.276), (0.30, 1.216), (0.40, 1.150), (0.50, 1.080), (0.565, 1.034)]
REAR_GLASS = [(-0.275, 1.006), (-0.60, 1.012), (-0.935, 1.022), (-0.995, 1.335), (-0.60, 1.338), (-0.342, 1.338)]
VENT_GLASS = [(-0.960, 1.024), (-1.135, 1.032), (-1.090, 1.290), (-1.072, 1.330), (-1.050, 1.335),
              (-1.018, 1.335)]           # rear edge 7 cm ahead of the shut line (foto 4606: boyalı kapı çerçevesi)
# Ön kenar arka kapı dikişine paralel (foto 4606 ışın izleme: (-1,232 1,04) (-1,192 1,319)); eski üst köşe -1,172
# dikişe 1,3 cm yaklaşıyor, 1,8 cm'lik fitil dikişin üstüne taşıyordu.
QUARTER_GLASS = [(-1.233, 1.036), (-1.500, 1.042), (-1.915, 1.058), (-1.905, 1.150), (-1.880, 1.240),
                 (-1.840, 1.305), (-1.790, 1.336), (-1.400, 1.338), (-1.191, 1.338)]
SAIL = [(0.565, 0.985), (0.66, 0.978), (0.605, 1.020), (0.588, 1.054), (0.565, 1.060)]

# windscreen / rear window
# Direk düzeltmesi (11.10): blueprint ön görünüşte (tbp_caravan) A direği cam kenarından gövde dış hattına ~7,6-8 cm;
# modelde 3,2-3,5 cm idi (cam direğin üstüne taşıyordu). Ön cam dış hattı (siyah serigrafi bandının dış kenarı)
# artık direk kırımından 7,2 cm içeride; serigrafi bandı (WS_FRIT) bu hattın İÇİNDE, cam onun içinde.
WS_TOP_Z = 1.392                  # top edge of the windscreen outline (front view)
WS_INSET = 0.072                  # outline inset from the A-pillar crease (x)
WS_FRIT = 0.018                   # black frit band inside the outline
REAR_FRIT = 0.020                 # rear window: frit band inside REAR_WINDOW_RZ (foto 4609: dış hat = koyu bandın dış kenarı)
REAR_WINDOW_RZ = [(-0.600, 1.036), (0.600, 1.036), (0.622, 1.065), (0.620, 1.150), (0.606, 1.250), (0.582, 1.320),
                  (0.545, 1.362), (0.490, 1.380), (-0.490, 1.380), (-0.545, 1.362), (-0.582, 1.320), (-0.606, 1.250),
                  (-0.620, 1.150), (-0.622, 1.065)]

# ------------------------------------------------------------------ hood (top view x, y) and front view lines
HOOD_SIDE = [(0.645, 0.950), (0.652, 1.150), (0.662, 1.400), (0.680, 1.600), (0.705, 1.740), (0.735, 1.840),
             (0.760, 1.900)]
HOOD_REAR = [(0.000, 1.165), (0.200, 1.152), (0.400, 1.110), (0.500, 1.072), (0.580, 1.012), (0.640, 0.960),
             (0.700, 0.930)]
# hood front edge, front view (x, z), right half: grille bottom in the middle, headlamp top edge outside
HOOD_FRONT = [(0.000, 0.670), (0.250, 0.670), (0.300, 0.676), (0.335, 0.690), (0.360, 0.716), (0.420, 0.744),
              (0.500, 0.762), (0.600, 0.772), (0.700, 0.780), (0.780, 0.784), (0.900, 0.792)]   # = headlamp top edge
GRILLE = [(-0.300, 0.682), (0.300, 0.682), (0.322, 0.700), (0.330, 0.735), (0.322, 0.760), (0.300, 0.768),
          (-0.300, 0.768), (-0.322, 0.760), (-0.330, 0.735), (-0.322, 0.700)]


def hood_rear_y(x):
    x = abs(x)
    for (x0, y0), (x1, y1) in zip(HOOD_REAR, HOOD_REAR[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return HOOD_REAR[-1][1]


# ------------------------------------------------------------------ headlamps (front view x, z, right)
HEADLAMP = [(0.330, 0.664), (0.420, 0.652), (0.560, 0.648), (0.700, 0.652), (0.790, 0.666), (0.830, 0.700),
            (0.820, 0.760), (0.780, 0.784), (0.700, 0.780), (0.600, 0.772), (0.500, 0.762), (0.420, 0.744),
            (0.360, 0.716), (0.335, 0.690)]

# ------------------------------------------------------------------ bumpers
BUMPER_F_LINE = [(0.000, 0.670), (0.250, 0.670), (0.300, 0.668), (0.330, 0.664), (0.420, 0.652), (0.560, 0.648),
                 (0.700, 0.652), (0.790, 0.666), (0.830, 0.700), (0.900, 0.700)]     # front view (x, z): bumper top = headlamp bottom
BUMPER_F_SIDE = [(1.715, 0.20), (1.715, 0.590), (1.760, 0.625), (1.830, 0.650)]   # side view rear edge at the arch
BUMPER_R_TOP = 0.592
BUMPER_R_FRONT_Y = -1.745
FRONT_INTAKE = [(-0.680, 0.335), (0.680, 0.335), (0.700, 0.360), (0.700, 0.425), (0.680, 0.452), (-0.680, 0.452),
                (-0.700, 0.425), (-0.700, 0.360)]
FRONT_LIP_Z = 0.278               # bumper lower lip (black) below this height

# ------------------------------------------------------------------ tailgate + rear lamps (rear view x, z)
_TG_EDGE = [(0.612, BUMPER_R_TOP), (0.620, 0.800), (0.632, 0.950), (0.645, 1.045)]
TAILGATE_RZ = ([(-x, z) for x, z in _TG_EDGE[::-1]] + _TG_EDGE + [(0.641, 1.100), (0.630, 1.200), (0.612, 1.300),
               (0.580, 1.390), (0.550, 1.460), (-0.550, 1.460), (-0.580, 1.390), (-0.612, 1.300), (-0.630, 1.200),
               (-0.641, 1.100)])
TAILGATE_TOP_Y = -1.865           # hinge line on the roof
TAIL_LAMP_RZ = _TG_EDGE + [(0.700, 1.075), (0.800, 1.068), (0.950, 1.000), (0.950, BUMPER_R_TOP)]
TAIL_LAMP_SIDE_Y = -1.905
# Bölme sınırları foto 4609'dan (çözülmüş kamera, sol lamba iç kenarı): kırmızı/turuncu 0,888, turuncu/şeffaf 0,804,
# şeffaf/kırmızı 0,722 (denetim 08 D30: turuncu bant ~2 cm yukarıda).
TAIL_SPLITS = [(BUMPER_R_TOP, 0.720, "tail", "lens_red", "emissive_red"),
               (0.720, 0.803, "reverse", "lens_clear", "emissive_white"),
               (0.803, 0.887, "indicator_rear", "lens_amber", "emissive_amber"),
               (0.887, 1.080, "brake", "lens_red", "emissive_red")]


def tail_splits(side):
    """Left lamp: the lower red section is split into rear fog (bottom) + tail (top)."""
    if side == 'left':
        return [(BUMPER_R_TOP, 0.655, "fog_rear", "lens_red", "emissive_red"),
                (0.655, 0.720, "tail", "lens_red", "emissive_red")] + TAIL_SPLITS[1:]
    return TAIL_SPLITS


# ------------------------------------------------------------------ small items
FUEL_FLAP = (-1.665, 0.815, 0.078)       # right rear quarter (y, z, r) — photo 4612 (rel. to bumper/arch junction and belt), +-3 cm
REPEATER = (1.100, 0.790, 0.030, 0.012)  # front fender side repeater (y, z, ry, rz) — blueprint; z foto 4606 (+1,5 cm)
REAR_PLATE = (0.0, 0.755, 0.520, 0.110)  # (x, z, w, h) on the tailgate — photo 4609
FRONT_PLATE = (0.0, 0.530, 0.520, 0.110)
HANDLES = {'front': (-0.060, 0.832), 'rear': (-0.962, 0.842)}     # door handle centres (y, z) — foto 4606 ışın izleme
RUB_Z = (0.462, 0.506)                   # door rubbing strip band (photo 4607: black strip just below mid-door)

# window seals (denetim 08 D13/D15, foto 4606): kapı cam çerçeveleri gövde renginde; siyah olan yalnız camın çevresindeki
# ~1,2 cm fitil, cam altındaki kemer fitili ve yan bagaj camının ~1,8 cm serigrafi/fitil bandı.
GLASS_SEAL = 0.012
QUARTER_SEAL = 0.018
BELT_SEAL = 0.018                       # black belt weatherstrip height above BELT (+0.004)


# ------------------------------------------------------------------ windscreen side edge (shared with interior trims)
def a_pillar_crease_x(y):
    """x of the A-pillar crease (side surface meets the windscreen/roof surface) at y — from body_shape."""
    import numpy as np
    import body_shape as BS
    xs = np.linspace(0.30, 0.85, 400)
    z = BS.Ztop(xs, np.full_like(xs, y))
    m = BS.W(np.full_like(xs, y), z) - xs
    i = int(np.argmax(m < 0))
    return float(xs[max(i - 1, 0)])


def windscreen_edge(y, inset=None):
    """(x, z) of the windscreen outline (inset=None) or of any line inset from the crease, at y (right side)."""
    import numpy as np
    import body_shape as BS
    x = a_pillar_crease_x(y) - (WS_INSET if inset is None else inset)
    return x, float(BS.Ztop(np.array([x]), np.array([y]))[0])

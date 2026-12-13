"""Ajan C — iç mekan dokuları (sistem python3 + PIL ile çalışır, Blender DEĞİL).
    python3 blender/interior_textures.py
Çıktı: work/interior_tex/*.png + atlas.json  (interior_build.py bunu otomatik çağırır)

Kaynaklar: foto 4598/4599/4600 (gerçek panel), el kitabı 4560-4563 (gösterge düzeni 13161 T),
4584-4585 (far anahtarı), 4554 (silecek kolu). Simgeler basitleştirilmiş çizimlerdir.
"""
import os, math, json
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "work", "interior_tex")
os.makedirs(OUT, exist_ok=True)
FD = "/System/Library/Fonts/Supplemental/"


def font(sz, bold=True, narrow=False):
    names = (["Arial Narrow Bold.ttf"] if narrow else []) + (["Arial Bold.ttf"] if bold else ["Arial.ttf"])
    for n in names:
        p = FD + n
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def ctext(d, xy, s, f, fill):
    b = d.textbbox((0, 0), s, font=f)
    d.text((xy[0] - (b[2] + b[0]) / 2, xy[1] - (b[3] + b[1]) / 2), s, font=f, fill=fill)


W = (255, 255, 255, 255)

# =====================================================================  ATLAS
CELL, N = 128, 16
atlas = Image.new("RGBA", (CELL * N, CELL * N), (0, 0, 0, 0))
amap = {}
_slot = [0]


class Cell:
    """0..1 kutuda çizim; y aşağı."""
    def __init__(self, name, w=1):
        i = _slot[0]; _slot[0] += w
        cx, cy = (i % N), (i // N)
        if cx + w > N:                     # satır sonu taşmasın
            _slot[0] = (cy + 1) * N + w; cx, cy = 0, cy + 1
        self.x0, self.y0, self.w = cx * CELL, cy * CELL, w * CELL
        self.d = ImageDraw.Draw(atlas)
        amap[name] = [self.x0 / atlas.width, 1 - (self.y0 + CELL) / atlas.height,
                      (self.x0 + self.w) / atlas.width, 1 - self.y0 / atlas.height]

    def P(self, x, y):
        return (self.x0 + x * self.w, self.y0 + y * CELL)

    def line(self, pts, wd=0.06, fill=W):
        self.d.line([self.P(*p) for p in pts], fill=fill, width=max(1, int(wd * CELL)), joint="curve")

    def poly(self, pts, fill=W, outline=None, wd=0.05):
        self.d.polygon([self.P(*p) for p in pts], fill=fill, outline=outline,
                       width=max(1, int(wd * CELL)) if outline else 1)

    def ell(self, x0, y0, x1, y1, fill=None, outline=W, wd=0.06):
        self.d.ellipse([self.P(x0, y0), self.P(x1, y1)], fill=fill, outline=outline,
                       width=max(1, int(wd * CELL)))

    def arc(self, x0, y0, x1, y1, a0, a1, wd=0.06, fill=W):
        self.d.arc([self.P(x0, y0), self.P(x1, y1)], a0, a1, fill=fill, width=max(1, int(wd * CELL)))

    def rect(self, x0, y0, x1, y1, fill=None, outline=W, wd=0.05):
        self.d.rectangle([self.P(x0, y0), self.P(x1, y1)], fill=fill, outline=outline,
                         width=max(1, int(wd * CELL)) if outline else 0)

    def text(self, s, sz=0.6, x=0.5, y=0.5, fill=W, narrow=False):
        ctext(self.d, self.P(x, y), s, font(int(sz * CELL), narrow=narrow), fill)


def T(name, s, sz=0.6, w=1, narrow=False, fill=W):
    c = Cell(name, w); c.text(s, sz, narrow=narrow, fill=fill); return c


# --- metin etiketleri
for s in ["UML", "AS", "TP", "RDS"]:
    T("txt_" + s.lower(), s, 0.42 if len(s) > 2 else 0.5)
for s in "123456":
    T("txt_" + s, s, 0.55)
for s in "PRND":
    T("txt_" + s.lower(), s, 0.7)
T("txt_s", "S", 0.62)
T("txt_0", "0", 0.6)
T("txt_max", "MAX", 0.36)
T("txt_ac", "AC", 0.4)
T("txt_airbag", "AIRBAG", 0.30, w=2)
T("txt_code", "CODE", 0.42, w=2, fill=(220, 40, 30, 255))


# --- ikonlar
def ico_tri_left(c): c.poly([(0.65, 0.25), (0.65, 0.75), (0.3, 0.5)])
def ico_tri_right(c): c.poly([(0.35, 0.25), (0.35, 0.75), (0.7, 0.5)])


def ico_rew(c):
    for dx in (0, 0.2):
        c.line([(0.5 + dx, 0.3), (0.3 + dx, 0.5), (0.5 + dx, 0.7)], 0.07)


def ico_ff(c):
    for dx in (0, 0.2):
        c.line([(0.3 + dx, 0.3), (0.5 + dx, 0.5), (0.3 + dx, 0.7)], 0.07)


def ico_hazard(c):
    c.poly([(0.5, 0.18), (0.85, 0.8), (0.15, 0.8)], fill=None, outline=W, wd=0.07)
    c.poly([(0.5, 0.40), (0.66, 0.69), (0.34, 0.69)], fill=None, outline=W, wd=0.05)


def snow(c, cx=0.5, cy=0.5, r=0.32, wd=0.06):
    for k in range(3):
        a = math.radians(90 + k * 60)
        dx, dy = math.cos(a) * r, math.sin(a) * r
        c.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], wd)
        for s in (-1, 1):
            px, py = cx + s * dx * 0.6, cy + s * dy * 0.6
            for b in (-1, 1):
                aa = a + b * math.radians(40)
                c.line([(px, py), (px + s * math.cos(aa) * r * 0.3, py + s * math.sin(aa) * r * 0.3)], wd * 0.7)


def ico_snow(c): snow(c)


def car_side(c, x0=0.15, y0=0.35, s=0.7, wd=0.05):
    pts = [(0, 0.5), (0.05, 0.3), (0.28, 0.28), (0.42, 0.05), (0.75, 0.05), (0.9, 0.3), (1.0, 0.35), (1.0, 0.5), (0, 0.5)]
    c.line([(x0 + px * s, y0 + py * s) for px, py in pts], wd)
    for wx in (0.22, 0.78):
        c.ell(x0 + (wx - 0.09) * s, y0 + 0.42 * s, x0 + (wx + 0.09) * s, y0 + 0.6 * s, fill=(0, 0, 0, 0), wd=wd)


def ico_recirc(c):
    car_side(c, 0.12, 0.42, 0.62)
    c.arc(0.28, 0.12, 0.68, 0.52, 200, 340, 0.05)
    c.poly([(0.66, 0.24), (0.74, 0.34), (0.6, 0.36)])


def ico_rear_defrost(c):
    c.rect(0.18, 0.25, 0.82, 0.68, wd=0.05)
    for x in (0.34, 0.5, 0.66):
        c.line([(x, 0.62), (x - 0.04, 0.5), (x + 0.04, 0.4), (x, 0.3)], 0.045)
    c.line([(0.3, 0.78), (0.7, 0.78)], 0.04)


def ico_front_defrost(c):
    c.arc(0.12, 0.25, 0.88, 1.0, 200, 340, 0.05)
    c.line([(0.2, 0.62), (0.8, 0.62)], 0.05)
    for x in (0.36, 0.5, 0.64):
        c.line([(x, 0.58), (x - 0.03, 0.48), (x + 0.03, 0.38)], 0.04)


def ico_fan(c):
    for k in range(4):
        a = math.radians(45 + k * 90)
        cx, cy = 0.5 + math.cos(a) * 0.17, 0.5 + math.sin(a) * 0.17
        c.ell(cx - 0.14, cy - 0.14, cx + 0.14, cy + 0.14, fill=W, outline=W)
    c.ell(0.45, 0.45, 0.55, 0.55, fill=(0, 0, 0, 0), outline=(0, 0, 0, 0))


def person(c, x=0.42, wd=0.05):
    c.ell(x - 0.06, 0.2, x + 0.06, 0.32, fill=W)
    c.line([(x, 0.35), (x - 0.03, 0.6), (x + 0.15, 0.62), (x + 0.12, 0.85)], wd)


def ico_dist_face(c):
    person(c); c.line([(0.9, 0.3), (0.58, 0.3)], 0.05); c.poly([(0.56, 0.3), (0.64, 0.24), (0.64, 0.36)])


def ico_dist_feet(c):
    person(c); c.line([(0.9, 0.86), (0.62, 0.86)], 0.05); c.poly([(0.58, 0.86), (0.66, 0.8), (0.66, 0.92)])


def ico_dist_face_feet(c):
    ico_dist_face(c); c.line([(0.9, 0.86), (0.62, 0.86)], 0.05); c.poly([(0.58, 0.86), (0.66, 0.8), (0.66, 0.92)])


def ico_dist_feet_defrost(c):
    ico_dist_feet(c); c.arc(0.55, 0.05, 1.0, 0.45, 200, 340, 0.04)
    c.line([(0.62, 0.22), (0.95, 0.22)], 0.04)


def ico_bulb_knob(c):    # far anahtarı düğmesindeki lamba/güneş
    c.ell(0.36, 0.36, 0.64, 0.64, wd=0.05); c.rect(0.45, 0.28, 0.55, 0.36, wd=0.04)
    for k in range(7):
        a = math.radians(90 + 40 + k * 280 / 6)
        c.line([(0.5 + math.cos(a) * 0.2, 0.5 + math.sin(a) * 0.2), (0.5 + math.cos(a) * 0.3, 0.5 + math.sin(a) * 0.3)], 0.04)


def ico_off(c): c.ell(0.37, 0.25, 0.63, 0.75, wd=0.07)


def ico_sidelights(c):
    for s in (-1, 1):
        cx = 0.5 + s * 0.12
        c.arc(cx - 0.1, 0.35, cx + 0.1, 0.65, 90 - 90 * s + 0, 270 - 90 * s, 0.05) if False else None
    c.arc(0.28, 0.36, 0.48, 0.64, 270, 90, 0.05); c.line([(0.38, 0.36), (0.38, 0.64)], 0.05)
    c.arc(0.52, 0.36, 0.72, 0.64, 90, 270, 0.05); c.line([(0.62, 0.36), (0.62, 0.64)], 0.05)
    for y in (0.38, 0.5, 0.62):
        c.line([(0.08, y), (0.24, y)], 0.04); c.line([(0.76, y), (0.92, y)], 0.04)


def lowbeam(c, x0=0.3, diag=True, wd=0.055):
    c.arc(x0 + 0.1, 0.28, x0 + 0.5, 0.72, 270, 90, wd); c.line([(x0 + 0.3, 0.28), (x0 + 0.3, 0.72)], wd)
    for y in (0.34, 0.46, 0.58, 0.70):
        c.line([(x0 + 0.24, y), (x0 - 0.02, y + (0.08 if diag else 0))], wd * 0.8)


def ico_dipped(c): lowbeam(c, 0.3)


def ico_highbeam(c): lowbeam(c, 0.3, diag=False)


def ico_range(c):     # far yükseklik ayarı
    lowbeam(c, 0.32); c.line([(0.12, 0.2), (0.12, 0.85)], 0.04)
    c.poly([(0.06, 0.32), (0.18, 0.32), (0.12, 0.2)]); c.poly([(0.06, 0.73), (0.18, 0.73), (0.12, 0.85)])


def ico_dimmer(c):    # gösterge aydınlatma
    c.arc(0.2, 0.2, 0.8, 0.8, 140, 400, 0.05); c.line([(0.5, 0.5), (0.3, 0.68)], 0.05)
    c.ell(0.45, 0.45, 0.55, 0.55, fill=W)
    for k in range(5):
        c.line([(0.3 + k * 0.1, 0.84), (0.3 + k * 0.1, 0.94)], 0.03)


def ico_fog_front(c):
    c.arc(0.42, 0.28, 0.82, 0.72, 270, 90, 0.055); c.line([(0.62, 0.28), (0.62, 0.72)], 0.055)
    for y in (0.36, 0.5, 0.64):
        c.line([(0.54, y), (0.2, y + 0.08)], 0.045)
    c.line([(0.38, 0.22), (0.33, 0.4), (0.4, 0.6), (0.35, 0.8)], 0.04)


def ico_fog_rear(c):
    c.arc(0.18, 0.28, 0.58, 0.72, 90, 270, 0.055); c.line([(0.38, 0.28), (0.38, 0.72)], 0.055)
    for y in (0.36, 0.5, 0.64):
        c.line([(0.46, y), (0.82, y)], 0.045)
    c.line([(0.64, 0.22), (0.59, 0.4), (0.66, 0.6), (0.61, 0.8)], 0.04)


def arrow(c, s, filled=True):
    pts = [(0.5 - 0.35 * s, 0.5), (0.5 - 0.05 * s, 0.22), (0.5 - 0.05 * s, 0.38), (0.5 + 0.32 * s, 0.38),
           (0.5 + 0.32 * s, 0.62), (0.5 - 0.05 * s, 0.62), (0.5 - 0.05 * s, 0.78)]
    c.poly(pts, fill=W if filled else None, outline=None if filled else W, wd=0.05)


def ico_turn_left(c): arrow(c, 1)
def ico_turn_right(c): arrow(c, -1)


def ico_stalk_turn(c):   # sinyal kolu ucu "| ⇦⇨"
    c.line([(0.12, 0.2), (0.12, 0.8)], 0.06)
    for s, x in ((1, 0.42), (-1, 0.78)):
        cx = x
        pts = [(cx - 0.17 * s, 0.5), (cx, 0.3), (cx, 0.42), (cx + 0.12 * s, 0.42), (cx + 0.12 * s, 0.58), (cx, 0.58), (cx, 0.7)]
        c.poly(pts, fill=None, outline=W, wd=0.035)


def ico_wiper(c):
    c.arc(0.12, 0.2, 0.88, 0.95, 200, 340, 0.05); c.line([(0.5, 0.75), (0.3, 0.35)], 0.05)
    c.line([(0.2, 0.75), (0.8, 0.75)], 0.04)


def ico_wiper_rear(c):
    c.rect(0.15, 0.25, 0.85, 0.8, wd=0.05); c.line([(0.5, 0.75), (0.28, 0.38)], 0.05)


def ico_washer(c):
    ico_wiper(c)
    for x in (0.4, 0.5, 0.6):
        c.line([(0.5, 0.88), (x, 0.55)], 0.03)


def ico_horn(c):
    c.poly([(0.2, 0.42), (0.38, 0.42), (0.7, 0.2), (0.7, 0.8), (0.38, 0.58), (0.2, 0.58)], fill=None, outline=W, wd=0.05)
    c.arc(0.55, 0.35, 0.95, 0.65, 300, 60, 0.05)


def ico_clock(c):
    c.ell(0.2, 0.2, 0.8, 0.8, wd=0.07); c.line([(0.5, 0.5), (0.5, 0.3)], 0.06); c.line([(0.5, 0.5), (0.65, 0.58)], 0.06)


def ico_dot(c): c.ell(0.3, 0.3, 0.7, 0.7, wd=0.08)


def ico_balance(c):    # sol küçük düğme (balans/fader) simgesi
    c.poly([(0.25, 0.2), (0.75, 0.2), (0.6, 0.8), (0.4, 0.8)], fill=W)
    c.poly([(0.38, 0.32), (0.62, 0.32), (0.55, 0.62), (0.45, 0.62)], fill=(0, 0, 0, 0))


def ico_note(c):
    c.line([(0.38, 0.72), (0.38, 0.22), (0.72, 0.16), (0.72, 0.66)], 0.06)
    c.ell(0.22, 0.64, 0.4, 0.8, fill=W); c.ell(0.56, 0.58, 0.74, 0.74, fill=W)


def ico_vol_wedge(c):
    c.poly([(0.05, 0.62), (0.95, 0.38), (0.95, 0.62)])


def ico_vol_wedge2(c):
    c.poly([(0.05, 0.38), (0.95, 0.38), (0.6, 0.62), (0.05, 0.62)])


def ico_opel(c):
    c.ell(0.1, 0.1, 0.9, 0.9, wd=0.09)
    c.poly([(0.14, 0.52), (0.55, 0.4), (0.5, 0.48), (0.86, 0.48), (0.45, 0.6), (0.5, 0.52)])


def ico_oi(c): c.text("OI", 0.5)


def ico_wedge_dimmer(c): c.poly([(0.4, 0.05), (0.6, 0.05), (0.52, 0.95), (0.48, 0.95)])


# --- ikaz lambası simgeleri
def tt_battery(c):
    c.rect(0.18, 0.32, 0.82, 0.75, wd=0.06); c.rect(0.28, 0.24, 0.36, 0.32, fill=W); c.rect(0.64, 0.24, 0.72, 0.32, fill=W)
    c.line([(0.28, 0.46), (0.4, 0.46)], 0.05); c.line([(0.6, 0.46), (0.72, 0.46)], 0.05); c.line([(0.66, 0.4), (0.66, 0.52)], 0.05)


def tt_oil(c):
    c.poly([(0.15, 0.45), (0.3, 0.38), (0.62, 0.38), (0.82, 0.3), (0.88, 0.34), (0.68, 0.62), (0.22, 0.62)], fill=None, outline=W, wd=0.055)
    c.line([(0.4, 0.38), (0.4, 0.3)], 0.05); c.line([(0.33, 0.3), (0.47, 0.3)], 0.05)
    c.ell(0.86, 0.5, 0.92, 0.6, fill=W)


def tt_engine(c):
    c.poly([(0.12, 0.42), (0.2, 0.42), (0.2, 0.34), (0.3, 0.34), (0.3, 0.26), (0.62, 0.26), (0.62, 0.34), (0.74, 0.34),
            (0.8, 0.42), (0.9, 0.36), (0.9, 0.7), (0.8, 0.64), (0.72, 0.74), (0.3, 0.74), (0.2, 0.64), (0.12, 0.64)],
           fill=None, outline=W, wd=0.055)


def tt_brake(c):
    c.ell(0.22, 0.22, 0.78, 0.78, wd=0.06); c.arc(0.1, 0.18, 0.4, 0.82, 120, 240, 0.05); c.arc(0.6, 0.18, 0.9, 0.82, 300, 60, 0.05)
    c.line([(0.5, 0.32), (0.5, 0.56)], 0.07); c.ell(0.46, 0.62, 0.54, 0.7, fill=W)


def tt_abs(c):
    c.ell(0.22, 0.22, 0.78, 0.78, wd=0.05); c.arc(0.1, 0.18, 0.4, 0.82, 120, 240, 0.05); c.arc(0.6, 0.18, 0.9, 0.82, 300, 60, 0.05)
    c.text("ABS", 0.2)


def tt_airbag(c):
    c.ell(0.22, 0.16, 0.36, 0.3, fill=W)
    c.line([(0.28, 0.34), (0.32, 0.6), (0.55, 0.62), (0.55, 0.86)], 0.07); c.line([(0.3, 0.45), (0.5, 0.42)], 0.05)
    c.ell(0.55, 0.22, 0.88, 0.55, fill=W)


def tt_seatbelt(c):
    c.ell(0.42, 0.12, 0.58, 0.28, fill=W)
    c.poly([(0.36, 0.32), (0.64, 0.32), (0.7, 0.62), (0.62, 0.62), (0.62, 0.88), (0.38, 0.88), (0.38, 0.62), (0.3, 0.62)], fill=W)
    c.line([(0.34, 0.34), (0.68, 0.8)], 0.06, fill=(0, 0, 0, 0))
    c.line([(0.6, 0.32), (0.36, 0.78)], 0.05, fill=(0, 0, 0, 255))


def tt_fuel(c):
    c.rect(0.25, 0.22, 0.6, 0.82, wd=0.06); c.rect(0.3, 0.28, 0.55, 0.45, fill=W)
    c.line([(0.6, 0.4), (0.74, 0.46), (0.74, 0.72), (0.8, 0.72), (0.8, 0.34), (0.7, 0.24)], 0.05)


def tt_coolant(c):
    c.line([(0.5, 0.15), (0.5, 0.62)], 0.07)
    for y in (0.25, 0.37, 0.49):
        c.line([(0.5, y), (0.66, y)], 0.04)
    c.ell(0.42, 0.58, 0.58, 0.72, fill=W)
    for x0 in (0.12, 0.6):
        c.line([(x0, 0.8), (x0 + 0.07, 0.75), (x0 + 0.14, 0.8), (x0 + 0.21, 0.75), (x0 + 0.28, 0.8)], 0.04)


def tt_cooling_ctrl(c):   # elektronik kontrollü motor soğutma: kutu içinde yıldız
    c.rect(0.18, 0.2, 0.82, 0.8, wd=0.055); snow(c, 0.5, 0.5, 0.22, 0.05)


def tt_glow(c):
    for x in (0.3, 0.55):
        c.arc(x - 0.12, 0.25, x + 0.12, 0.55, 180, 360, 0.05); c.line([(x - 0.12, 0.4), (x - 0.12, 0.75)], 0.05); c.line([(x + 0.12, 0.4), (x + 0.12, 0.75)], 0.05)


def tt_immo(c):    # motor/şanzıman elektroniği, immobilizer: araba + anahtar
    car_side(c, 0.08, 0.38, 0.58, 0.045)
    c.ell(0.62, 0.18, 0.78, 0.34, wd=0.045); c.line([(0.74, 0.3), (0.92, 0.52)], 0.045); c.line([(0.86, 0.45), (0.8, 0.5)], 0.04)


def tt_range_fault(c): ico_range(c)


def tt_sport(c):
    c.ell(0.18, 0.18, 0.82, 0.82, wd=0.05)
    for k in range(8):
        a = math.radians(k * 45)
        c.line([(0.5 + math.cos(a) * 0.32, 0.5 + math.sin(a) * 0.32), (0.5 + math.cos(a) * 0.42, 0.5 + math.sin(a) * 0.42)], 0.07)
    c.text("S", 0.34)


def tt_winter(c):
    c.ell(0.18, 0.18, 0.82, 0.82, wd=0.05)
    for k in range(8):
        a = math.radians(k * 45)
        c.line([(0.5 + math.cos(a) * 0.32, 0.5 + math.sin(a) * 0.32), (0.5 + math.cos(a) * 0.42, 0.5 + math.sin(a) * 0.42)], 0.07)
    snow(c, 0.5, 0.5, 0.17, 0.04)


def tt_tc(c):
    car_side(c, 0.2, 0.15, 0.6, 0.045)
    for s in (-1, 1):
        c.line([(0.5 + s * 0.12, 0.6), (0.5 + s * 0.2, 0.72), (0.5 + s * 0.1, 0.84), (0.5 + s * 0.18, 0.95)], 0.04)


def tt_trailer(c):
    c.line([(0.1, 0.62), (0.62, 0.62), (0.72, 0.5), (0.72, 0.38)], 0.07); c.ell(0.64, 0.24, 0.8, 0.4, wd=0.05)


def tt_hazard_btn(c): c.ell(0.25, 0.25, 0.75, 0.75, fill=W)


def tt_led(c): c.rect(0.1, 0.35, 0.9, 0.65, fill=W, outline=None)


ICONS = {k[4:]: v for k, v in list(globals().items()) if k.startswith("ico_")}
TTS = {k[3:]: v for k, v in list(globals().items()) if k.startswith("tt_")}
for n, f in ICONS.items():
    f(Cell("ico_" + n))
for n, f in TTS.items():
    f(Cell("tt_" + n))
atlas.save(os.path.join(OUT, "atlas.png"))
json.dump(amap, open(os.path.join(OUT, "atlas.json"), "w"), indent=0)


# =====================================================================  GÖSTERGE YÜZÜ
# Yüz 0.330 x 0.165 m -> 2048 x 1024. Düzen: el kitabı 13161 T (benzinli). Koordinat mm, (0,0)=sol üst.
GW, GH = 2048, 1024
PX = GW / 330.0
face = Image.new("RGBA", (GW, GH), (14, 14, 16, 255))
d = ImageDraw.Draw(face)
GA = {"tach": (108, 78, 47), "speedo": (222, 76, 49), "coolant": (38, 104, 20), "fuel": (294, 100, 20)}
LAY = {"gauges": {}, "lamps": {}}


def mm(x, y): return (x * PX, y * PX)


def dial(cx, cy, r, vmin, vmax, a0, a1, major, minor, labels, fsz, red_from=None, chrome=True):
    X, Y = mm(cx, cy); R = r * PX
    if chrome:
        d.ellipse([X - R - 14, Y - R - 14, X + R + 14, Y + R + 14], fill=(170, 172, 176, 255))
        d.ellipse([X - R - 6, Y - R - 6, X + R + 6, Y + R + 6], fill=(60, 60, 64, 255))
    d.ellipse([X - R, Y - R, X + R, Y + R], fill=(6, 6, 7, 255))

    def ang(v): return math.radians(a0 + (a1 - a0) * (v - vmin) / (vmax - vmin))
    v = vmin
    while v <= vmax + 1e-6:
        a = ang(v); maj = abs((v - vmin) / major - round((v - vmin) / major)) < 1e-6
        r0 = R * (0.80 if maj else 0.87)
        col = (220, 40, 30, 255) if red_from is not None and v >= red_from else W
        d.line([(X + math.sin(a) * r0, Y - math.cos(a) * r0), (X + math.sin(a) * R * 0.96, Y - math.cos(a) * R * 0.96)],
               fill=col, width=int(PX * (0.9 if maj else 0.5)))
        v += minor
    for val, s in labels:
        a = ang(val); rr = R * 0.64
        ctext(d, (X + math.sin(a) * rr, Y - math.cos(a) * rr), s, font(int(fsz * PX)), W)
    return X, Y


# devir: 0..7000 d/d, -135°..+135° (12 yönünden saat yönü). Kırmızı bölge 6300'den [doğrulanmadı]
dial(*GA["tach"], 0, 70, -135, 135, 10, 2.5, [(v, str(v)) for v in range(0, 71, 10)], 7.0, red_from=63)
X, Y = mm(108, 78); ctext(d, (X, Y + 13 * PX), "x100", font(int(3 * PX), False), W); ctext(d, (X, Y + 17 * PX), "min-1", font(int(3 * PX), False), W)
# hız: 0..220 km/s, -135°..+135°
dial(*GA["speedo"], 0, 220, -135, 135, 20, 10, [(v, str(v)) for v in range(20, 221, 20)], 6.0)
X, Y = mm(222, 76); ctext(d, (X, Y - 14 * PX), "km/h", font(int(3.4 * PX), False), W)
d.rectangle([*mm(208, 98), *mm(236, 109)], fill=(2, 3, 2, 255))                      # LCD penceresi
ctext(d, mm(222, 112), "km", font(int(2.4 * PX), False), W)
# hararet: -50°..+50° (soğuk..sıcak); 80, 100 işaretleri, sağda kırmızı
X, Y = dial(*GA["coolant"], 50, 130, -50, 50, 20, 10, [], 3, red_from=120, chrome=False)
ctext(d, mm(30, 98), "°C", font(int(3.2 * PX)), W)
for val, s in ((80, "80"), (100, "100")):
    a = math.radians(-50 + 100 * (val - 50) / 80); ctext(d, (X + math.sin(a) * 12 * PX, Y - math.cos(a) * 12 * PX), s, font(int(3.0 * PX)), W)
# yakıt: -50°..+50° (boş..dolu)
X, Y = dial(*GA["fuel"], 0, 4, -50, 50, 1, 0.5, [], 3, chrome=False)
for val, s in ((2, "1/2"), (4, "1/1")):
    a = math.radians(-50 + 25 * val); ctext(d, (X + math.sin(a) * 12.5 * PX, Y - math.cos(a) * 12.5 * PX), s, font(int(2.8 * PX)), W)
d.arc([X - 18.5 * PX, Y - 18.5 * PX, X + 18.5 * PX, Y + 18.5 * PX], 270 - 50, 270 - 38, fill=(220, 40, 30, 255), width=int(PX * 1.5))
# ikaz pencereleri (koyu kutular)
BOXES = {"top": (149, 6, 181, 23), "left": (24, 56, 50, 66), "right": (281, 52, 307, 62),
         "bl": (14, 130, 70, 140), "br": (258, 126, 318, 136)}
for b in BOXES.values():
    d.rounded_rectangle([*mm(b[0], b[1]), *mm(b[2], b[3])], radius=int(PX * 2), fill=(4, 4, 5, 255))
face.save(os.path.join(OUT, "cluster_face.png"))

# =====================================================================  RADYO CAR 300 ön plakası (180 x 50 mm)
RW, RH = 1440, 400
RP = RW / 180.0
rad = Image.new("RGBA", (RW, RH), (10, 10, 11, 255)); d = ImageDraw.Draw(rad)


def rm(x, y): return (x * RP, y * RP)


d.rounded_rectangle([*rm(49, 5.7), *rm(165, 22.5)], radius=int(RP * 2.5), fill=(4, 4, 5, 255))   # kaset bölmesi çerçevesi
d.rectangle([*rm(59, 12.2), *rm(123.5, 20.9)], fill=(0, 0, 0, 255))                          # kaset kapağı penceresi
d.ellipse([*rm(61, 15), *rm(63, 17)], fill=(60, 140, 230, 255))
ctext(d, rm(76, 14.6), "BLAUPUNKT", ImageFont.truetype(FD + "Arial Bold Italic.ttf", int(2.8 * RP)), W)
ctext(d, rm(73, 18.6), "CAR 300", font(int(3.0 * RP), False), W)
ctext(d, rm(98, 16.5), "AUTOSTORE", font(int(2.0 * RP)), W)
d.ellipse([*rm(112.5, 12.8), *rm(118, 16.6)], outline=W, width=int(RP * 0.5))
ctext(d, rm(115.3, 18.0), "RDS", font(int(2.0 * RP)), W); ctext(d, rm(115.3, 20.0), "EON", font(int(1.1 * RP)), W)
ctext(d, rm(168, 23), "CODE", font(int(2.4 * RP)), (215, 60, 50, 255))
for sx, sy in ((6.5, 18), (172.5, 12), (7, 43), (172.5, 39)):
    d.ellipse([*rm(sx - 1.2, sy - 1.2), *rm(sx + 1.2, sy + 1.2)], fill=(40, 40, 42, 255), outline=(90, 90, 90, 255))
ctext(d, rm(19.2, 11.2), "", font(10), W)
ctext(d, rm(17, 30.6), "OI", font(int(3.2 * RP)), W)
d.polygon([rm(21, 28.6), rm(30, 27.2), rm(30, 28.6)], fill=W)
d.polygon([rm(33, 27.2), rm(43, 27.2), rm(39, 29.0), rm(33, 29.0)], fill=W)
for name, cx in (("ico_balance", 19.2), ("ico_note", 33)):
    u0, v0, u1, v1 = amap[name]
    src = atlas.crop((int(u0 * atlas.width), int((1 - v1) * atlas.height), int(u1 * atlas.width), int((1 - v0) * atlas.height))).resize((int(3.2 * RP), int(3.2 * RP)))
    rad.alpha_composite(src, (int((cx - 1.6) * RP), int((11.0 - 1.6) * RP)))
rad.save(os.path.join(OUT, "radio_face.png"))

# =====================================================================  KLİMA/KALORİFER paneli (190 x 62 mm)
HW_, HH_ = 1520, 496
HP = HW_ / 190.0
hv = Image.new("RGBA", (HW_, HH_), (67, 68, 72, 255)); d = ImageDraw.Draw(hv)   # = stack_grey (lineer 0.055)


def hm(x, y): return (x * HP, y * HP)


KN = [(36, 26), (95, 24), (154, 26)]       # düğme merkezleri (mm), foto 4599
for cx, cy in KN:
    d.ellipse([*hm(cx - 20, cy - 20), *hm(cx + 20, cy + 20)], fill=(8, 8, 9, 255))
cx, cy = KN[0]
d.arc([*hm(cx - 17, cy - 17), *hm(cx + 17, cy + 17)], 182, 290, fill=(215, 45, 35, 255), width=int(HP * 2.4))   # sıcak (sol üst)
d.arc([*hm(cx - 17, cy - 17), *hm(cx + 17, cy + 17)], 45, 178, fill=(40, 90, 220, 255), width=int(HP * 2.4))    # soğuk (sol alt)


def hico(name, cx, cy, s):
    u0, v0, u1, v1 = amap[name]
    src = atlas.crop((int(u0 * atlas.width), int((1 - v1) * atlas.height), int(u1 * atlas.width), int((1 - v0) * atlas.height)))
    src = src.resize((int(s * HP), int(s * HP)))
    hv.alpha_composite(src, (int((cx - s / 2) * HP), int((cy - s / 2) * HP)))


# fan: 0 (fan simgesi, sol) .. 4 (sağ). Konumlar: -110°(0), -55, -15, 25, 65
cx, cy = KN[1]
for i, a in enumerate((-68, -39, -6, 27, 59)):
    rr = 16.5; x, y = cx + math.sin(math.radians(a)) * rr, cy - math.cos(math.radians(a)) * rr
    if i == 0:
        hico("ico_fan", x, y, 7)
    else:
        ctext(d, hm(x, y), str(i), font(int(5 * HP)), W)
# dağıtım: yüz(-50) ... cam(+50) dairesel sırası foto 4599: sol-üst yüz, sol yüz+ayak, alt ayak, sağ ayak+cam, sağ-üst cam
cx, cy = KN[2]
for name, a in (("ico_dist_face", -37), ("ico_dist_face_feet", -110), ("ico_dist_feet", 184),
                ("ico_dist_feet_defrost", 105), ("ico_front_defrost", 37)):
    rr = 16; x, y = cx + math.sin(math.radians(a)) * rr, cy - math.cos(math.radians(a)) * rr
    hico(name, x, y, 7)
hv.save(os.path.join(OUT, "hvac_face.png"))

# =====================================================================  FAR ANAHTARI modülü (68 x 84 mm), foto 4600
LW_, LH_ = 544, 672
LP = LW_ / 68.0
ls = Image.new("RGBA", (LW_, LH_), (12, 12, 13, 255)); d = ImageDraw.Draw(ls)


def lico(name, cx, cy, s, img=ls, P=LP):
    u0, v0, u1, v1 = amap[name]
    src = atlas.crop((int(u0 * atlas.width), int((1 - v1) * atlas.height), int(u1 * atlas.width), int((1 - v0) * atlas.height)))
    src = src.resize((int(s * P * (u1 - u0) / (v1 - v0)), int(s * P)))
    img.alpha_composite(src, (int(cx * P - src.width / 2), int(cy * P - src.height / 2)))


lico("ico_off", 22, 9, 9); lico("ico_sidelights", 34, 9, 9); lico("ico_dipped", 46, 9, 9)
lico("ico_range", 10, 46, 9); lico("ico_dimmer", 58, 46, 9)
for i, s in enumerate("0123"):
    ctext(d, (17.5 * LP, (58 + i * 5.5) * LP), s, font(int(4.5 * LP)), W)
d.polygon([(52 * LP, 57 * LP), (54.5 * LP, 57 * LP), (53.5 * LP, 78 * LP), (53 * LP, 78 * LP)], fill=W)
ls.save(os.path.join(OUT, "lightswitch_face.png"))

# =====================================================================  VİTES PLAKASI (90 x 200 mm)
GWp, GHp = 360, 800
GP = GWp / 90.0
gp = Image.new("RGBA", (GWp, GHp), (16, 16, 17, 255)); d = ImageDraw.Draw(gp)
GATE_Y = [30 + i * 21 for i in range(7)]     # mm: P,R,N,D,3,2,1
for s, y in zip("PRND321", GATE_Y):
    ctext(d, (14 * GP, y * GP), s, font(int(11 * GP)), W)
d.rounded_rectangle([30 * GP, 10 * GP, 62 * GP, 190 * GP], radius=int(8 * GP), fill=(6, 6, 6, 255), outline=(30, 30, 30, 255), width=4)
gp.save(os.path.join(OUT, "gate_face.png"))

# =====================================================================  KOLTUK KUMAŞI (denetim 08 / I12, foto 4598-4599)
# Orta panel: koyu mavimsi gri zemin, yarım kaydırmalı sıralarda küçük yuvarlatılmış kareler (ileri-geri yönde
# hafif uzun). Karo 256 px = 0.12 m (interior_cabin.FAB_UV = 1/0.12): 8 sütun -> 1.5 cm adım. Düşük kontrast.
# Yanaklar ve başlık: düz koyu gri (seat_bolster.png, yalnız ince dokuma gürültüsü).
import random
random.seed(7)
fb = Image.new("RGB", (256, 256), (40, 44, 54)); d = ImageDraw.Draw(fb)
for j in range(8):
    for i in range(9):
        x = i * 32 + (16 if j % 2 else 0) - 16; y = j * 32
        for ox in ((0, 256, -256) if x < 0 or x > 224 else (0,)):
            d.rounded_rectangle([x + ox + 6, y + 3, x + ox + 26, y + 29], radius=8, fill=(60, 66, 80))
for _ in range(9000):     # dokuma gürültüsü
    x, y = random.randrange(256), random.randrange(256); r, g, b = fb.getpixel((x, y)); k = random.randrange(-5, 6)
    fb.putpixel((x, y), (max(0, r + k), max(0, g + k), max(0, b + k)))
fb.save(os.path.join(OUT, "seat_fabric.png"))
sb = Image.new("RGB", (128, 128), (52, 55, 60))
for _ in range(5000):
    x, y = random.randrange(128), random.randrange(128); k = random.randrange(-6, 7)
    sb.putpixel((x, y), (52 + k, 55 + k, 60 + k))
sb.save(os.path.join(OUT, "seat_bolster.png"))
cp = Image.new("RGB", (128, 128), (28, 28, 30)); d = ImageDraw.Draw(cp)
import random
random.seed(3)
for _ in range(2500):
    x, y = random.randrange(128), random.randrange(128); g = random.randrange(20, 44); d.point((x, y), (g, g, g + 2))
cp.save(os.path.join(OUT, "carpet.png"))

json.dump({"gauges": GA, "boxes": BOXES, "px_per_mm": PX, "gate_y_mm": GATE_Y, "hvac_knobs_mm": KN},
          open(os.path.join(OUT, "layout.json"), "w"), indent=1)
print("TEXTURES OK", OUT, "atlas cells", _slot[0])

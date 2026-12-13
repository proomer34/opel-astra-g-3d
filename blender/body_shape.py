"""Astra G Caravan — analytic body solid (pure numpy, no bpy).

The outer skin is the zero set of F(x,y,z) > 0 (inside), built from three smooth "margins":
  side  : W(y,z) - |x|   (W = key-section loft S(z;y) x plan taper at the nose/tail + arch flares)
  top   : Ztop(x,y) - z  (roof / windscreen / hood centre profile with camber and plan sweep)
  bottom: z - Zbot(y)
joined by polynomial smooth-min (rounded edges). Coordinates: Blender metres, +X right, +Y fwd, +Z up.
Sources: the-blueprints.com Astra G Caravan side/front/rear (calibrated: wheelbase 2611, width 1709),
hum2D top view, CC-BY STL sections (shape only), user photos 4602-4612.
"""
import numpy as np

AXLE_F, AXLE_R, WHEEL_Z = 1.3055, -1.3055, 0.3075


# ---------------------------------------------------------------- 1-D monotone cubic (PCHIP)
def _slopes(x, y):
    h = np.diff(x); d = np.diff(y) / h
    m = np.zeros_like(y)
    for i in range(1, len(y) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0] = d[0]; m[-1] = d[-1]
    return m


def pchip(xk, yk, x):
    xk = np.asarray(xk, float); yk = np.asarray(yk, float); x = np.asarray(x, float)
    m = _slopes(xk, yk)
    i = np.clip(np.searchsorted(xk, x) - 1, 0, len(xk) - 2)
    h = xk[i + 1] - xk[i]
    t = np.clip((x - xk[i]) / h, 0, 1)
    t2, t3 = t * t, t * t * t
    v = ((2 * t3 - 3 * t2 + 1) * yk[i] + (t3 - 2 * t2 + t) * h * m[i]
         + (-2 * t3 + 3 * t2) * yk[i + 1] + (t3 - t2) * h * m[i + 1])
    # linear extrapolation outside
    v = np.where(x < xk[0], yk[0] + m[0] * (x - xk[0]), v)
    v = np.where(x > xk[-1], yk[-1] + m[-1] * (x - xk[-1]), v)
    return v


def T(pts):
    a = np.asarray(pts, float)
    return a[:, 0], a[:, 1]


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h - k * h * (1 - h)


# ---------------------------------------------------------------- centreline top profile (side view)
ZC = [(2.30, 0.50), (2.12, 0.66), (2.04, 0.742), (2.00, 0.772), (1.95, 0.800), (1.90, 0.821),
      (1.80, 0.851), (1.70, 0.874), (1.60, 0.893), (1.50, 0.909), (1.40, 0.924), (1.30, 0.938),
      (1.20, 0.951), (1.12, 0.962), (1.08, 0.974), (1.04, 0.994), (0.95, 1.043), (0.85, 1.097),
      (0.75, 1.165), (0.60, 1.243), (0.45, 1.320), (0.35, 1.367), (0.25, 1.401), (0.15, 1.423),
      (0.00, 1.436), (-0.30, 1.443), (-0.60, 1.446), (-1.00, 1.444),
      (-1.40, 1.440), (-1.70, 1.434), (-1.85, 1.428), (-1.93, 1.418), (-2.00, 1.38), (-2.10, 1.28),
      (-2.30, 1.05)]
# plan sweep of top contours (y shift = -KP*x^2) and transverse camber (z drop = CAM*x^2)
KP = [(-2.3, 0.0), (-1.6, 0.0), (0.0, 0.03), (0.22, 0.12), (0.45, 0.36), (1.02, 0.42), (1.17, 0.08),
      (1.6, 0.06), (2.3, 0.06)]
CAM = [(-2.3, 0.10), (-1.0, 0.095), (0.10, 0.095), (0.28, 0.03), (0.45, 0.0), (1.08, 0.0), (1.22, 0.06),
       (1.9, 0.075), (2.3, 0.07)]

# ---------------------------------------------------------------- underside
ZB = [(2.30, 0.50), (2.12, 0.33), (2.06, 0.26), (1.95, 0.238), (1.80, 0.240), (1.60, 0.25),
      (1.20, 0.23), (0.90, 0.215), (-0.95, 0.215), (-1.30, 0.24), (-1.65, 0.300), (-1.80, 0.315),
      (-2.05, 0.33), (-2.15, 0.36), (-2.30, 0.48)]

# ---------------------------------------------------------------- key half-sections (z, x); same count each
KEY = {
    -2.30: [(0.17, 0.62), (0.25, 0.7), (0.32, 0.772), (0.4, 0.8), (0.5, 0.812), (0.58, 0.81), (0.66, 0.786), (0.8, 0.774), (0.918, 0.765), (0.94, 0.76), (0.99, 0.738), (1.04, 0.712), (1.055, 0.698), (1.2, 0.652), (1.375, 0.58), (1.42, 0.534), (1.55, 0.39)],
    -1.75: [(0.17, 0.62), (0.25, 0.7), (0.32, 0.772), (0.4, 0.8), (0.5, 0.812), (0.58, 0.81), (0.66, 0.786), (0.8, 0.784), (0.918, 0.778), (0.94, 0.773), (0.99, 0.746), (1.04, 0.712), (1.055, 0.698), (1.2, 0.652), (1.375, 0.58), (1.42, 0.534), (1.55, 0.39)],
    -1.31: [(0.17, 0.68), (0.235, 0.765), (0.32, 0.79), (0.4, 0.8), (0.5, 0.808), (0.62, 0.815), (0.7, 0.814), (0.8, 0.816), (0.893, 0.804), (0.915, 0.799), (0.968, 0.76), (1.01, 0.727), (1.025, 0.712), (1.2, 0.667), (1.375, 0.594), (1.42, 0.55), (1.55, 0.4)],
    -0.95: [(0.17, 0.7), (0.235, 0.772), (0.32, 0.797), (0.4, 0.805), (0.5, 0.814), (0.62, 0.822), (0.7, 0.822), (0.8, 0.823), (0.878, 0.81), (0.9, 0.805), (0.95, 0.764), (0.99, 0.73), (1.005, 0.715), (1.2, 0.674), (1.375, 0.599), (1.42, 0.554), (1.55, 0.41)],
    0.00: [(0.17, 0.7), (0.235, 0.774), (0.32, 0.8), (0.4, 0.808), (0.5, 0.818), (0.62, 0.827), (0.7, 0.827), (0.8, 0.828), (0.858, 0.816), (0.88, 0.811), (0.927, 0.77), (0.965, 0.736), (0.98, 0.721), (1.2, 0.68), (1.375, 0.604), (1.42, 0.558), (1.55, 0.41)],
    0.55: [(0.17, 0.7), (0.235, 0.774), (0.32, 0.8), (0.4, 0.809), (0.5, 0.82), (0.62, 0.829), (0.7, 0.829), (0.8, 0.83), (0.848, 0.818), (0.87, 0.813), (0.917, 0.772), (0.955, 0.738), (0.97, 0.723), (1.2, 0.68), (1.375, 0.604), (1.42, 0.558), (1.55, 0.41)],
    1.00: [(0.17, 0.7), (0.235, 0.774), (0.32, 0.8), (0.4, 0.81), (0.5, 0.822), (0.62, 0.83), (0.7, 0.829), (0.8, 0.828), (0.843, 0.814), (0.865, 0.809), (0.912, 0.768), (0.95, 0.736), (0.965, 0.721), (1.2, 0.68), (1.375, 0.604), (1.42, 0.558), (1.55, 0.41)],
    1.31: [(0.17, 0.66), (0.235, 0.74), (0.32, 0.775), (0.4, 0.795), (0.5, 0.81), (0.62, 0.823), (0.7, 0.823), (0.8, 0.82), (0.828, 0.806), (0.85, 0.801), (0.9, 0.756), (0.94, 0.718), (0.955, 0.705), (1.2, 0.667), (1.375, 0.597), (1.42, 0.552), (1.55, 0.4)],
    1.75: [(0.17, 0.62), (0.235, 0.7), (0.32, 0.748), (0.4, 0.766), (0.5, 0.774), (0.6, 0.776), (0.66, 0.77), (0.72, 0.756), (0.758, 0.733), (0.78, 0.728), (0.83, 0.686), (0.87, 0.655), (0.885, 0.64), (1.2, 0.612), (1.375, 0.562), (1.42, 0.522), (1.55, 0.38)],
    2.30: [(0.17, 0.62), (0.235, 0.7), (0.32, 0.748), (0.4, 0.766), (0.5, 0.774), (0.6, 0.776), (0.66, 0.77), (0.72, 0.756), (0.758, 0.733), (0.78, 0.728), (0.83, 0.686), (0.87, 0.655), (0.885, 0.64), (1.2, 0.612), (1.375, 0.562), (1.42, 0.522), (1.55, 0.38)],
}

# ---------------------------------------------------------------- plan taper at the nose / tail, per height z
# (z, y_end at centreline, y_start of taper, exponent m, exponent n):  x = S * (1 - u^m)^(1/n)
NOSE = [(0.10, 1.98, 1.72, 2.4, 2.4), (0.22, 2.02, 1.72, 2.4, 2.4), (0.30, 2.068, 1.70, 2.5, 2.4),
        (0.40, 2.090, 1.70, 2.6, 2.4), (0.50, 2.093, 1.70, 2.6, 2.4), (0.58, 2.085, 1.70, 2.6, 2.4),
        (0.635, 2.066, 1.68, 2.6, 2.4), (0.665, 2.035, 1.65, 2.6, 2.4), (0.72, 2.020, 1.62, 2.6, 2.4),
        (0.78, 2.000, 1.60, 2.6, 2.4), (0.85, 1.960, 1.55, 2.4, 2.2), (1.00, 1.90, 1.45, 2.2, 2.0),
        (1.60, 1.80, 1.30, 2.2, 2.0)]
TAIL = [(0.10, -2.06, -1.72, 4.0, 2.0), (0.25, -2.10, -1.72, 4.0, 2.0), (0.33, -2.165, -1.70, 4.2, 2.0),
        (0.42, -2.192, -1.70, 4.3, 2.0), (0.52, -2.180, -1.70, 4.3, 2.0), (0.585, -2.150, -1.70, 4.3, 2.0),
        (0.625, -2.118, -1.72, 4.3, 2.0), (0.70, -2.112, -1.74, 4.3, 2.0), (0.80, -2.130, -1.76, 4.3, 2.0),
        (0.90, -2.122, -1.78, 4.3, 2.0), (1.00, -2.095, -1.80, 4.3, 2.0),
        # Direk düzeltmesi (11.10): cam hattının üstünde arka köşe planda çok yuvarlaktı (m 4,3, n 2,0). Yan bagaj camının
        # arka kenarı (yan görünüş y≈-1,90) ile arka camın yan kenarı (arka görünüş x≈0,61) aynı köşe noktasına düşüyor,
        # D direği hiç kalmıyordu. Blueprint yan görünüşünde cam çerçevesinden dış hatta ~8-10 cm boyalı D direği var
        # (tbp_caravan, z 1,05-1,25), foto 4606'da bagaj kapağı dikişi köşede yandan görünüyor. Köşe kareleştirildi;
        # merkez profili (ye) ve z<=1,00 değişmedi.
        (1.10, -2.035, -1.75, 7.0, 3.0), (1.20, -1.990, -1.72, 10.0, 4.0), (1.30, -1.945, -1.68, 10.0, 4.0),
        (1.40, -1.912, -1.64, 9.0, 3.5), (1.60, -1.88, -1.58, 9.0, 3.5)]

FLARE = 0.020          # wheel-arch flare (outward), fades with distance from the arch
ARCH_R = 0.405         # wheel opening radius (lip)

K_TOP = [(-2.3, 0.035), (-1.95, 0.035), (-1.7, 0.024), (0.2, 0.024), (0.95, 0.03), (1.2, 0.025), (2.3, 0.03)]
K_BOT = 0.025


# ---------------------------------------------------------------- precomputed loft on a y grid
_YG = np.linspace(-2.45, 2.45, 2451)
_KY = sorted(KEY)
_KZ = np.array([[p[0] for p in KEY[k]] for k in _KY])        # (nkey, K)
_KX = np.array([[p[1] for p in KEY[k]] for k in _KY])
_FZ = np.stack([pchip(_KY, _KZ[:, j], _YG) for j in range(_KZ.shape[1])], 1)   # (ny, K)
_FX = np.stack([pchip(_KY, _KX[:, j], _YG) for j in range(_KX.shape[1])], 1)


def _row_slopes(Z, X):
    h = np.diff(Z, axis=1); d = np.diff(X, axis=1) / h
    m = np.zeros_like(X)
    w1 = 2 * h[:, 1:] + h[:, :-1]; w2 = h[:, 1:] + 2 * h[:, :-1]
    same = d[:, :-1] * d[:, 1:] > 0
    with np.errstate(divide='ignore', invalid='ignore'):
        hm = (w1 + w2) / (w1 / d[:, :-1] + w2 / d[:, 1:])
    m[:, 1:-1] = np.where(same, hm, 0.0)
    m[:, 0] = d[:, 0]; m[:, -1] = d[:, -1]
    return m


_FM = _row_slopes(_FZ, _FX)


def section_x(y, z):
    """Key-section loft half-width S(z; y) (no taper, no flare)."""
    iy = np.clip(np.round((y - _YG[0]) / (_YG[1] - _YG[0])).astype(int), 0, len(_YG) - 1)
    Zk, Xk, Mk = _FZ[iy], _FX[iy], _FM[iy]
    n = Zk.shape[1]
    i = np.clip((z[..., None] > Zk).sum(-1) - 1, 0, n - 2)
    take = lambda A, j: np.take_along_axis(A, j[..., None], -1)[..., 0]
    z0, z1 = take(Zk, i), take(Zk, i + 1)
    x0, x1 = take(Xk, i), take(Xk, i + 1)
    m0, m1 = take(Mk, i), take(Mk, i + 1)
    h = z1 - z0
    t = (z - z0) / h
    tc = np.clip(t, 0, 1)
    t2, t3 = tc * tc, tc ** 3
    v = (2 * t3 - 3 * t2 + 1) * x0 + (t3 - 2 * t2 + tc) * h * m0 + (-2 * t3 + 3 * t2) * x1 + (t3 - t2) * h * m1
    v = np.where(t < 0, x0 + m0 * (z - z0), v)
    v = np.where(t > 1, x1 + m1 * (z - z1), v)
    return v


def _taper_tab(tab, z):
    a = np.asarray(tab, float)
    return [pchip(a[:, 0], a[:, j], z) for j in range(1, 5)]


def taper(y, z):
    """Plan taper factor in [0,1]; negative beyond the ends."""
    ye, ys, m, n = _taper_tab(NOSE, z)
    u = (y - ys) / (ye - ys)
    tf = np.where(u <= 0, 1.0, np.where(u >= 1, -(u - 1) * 4.0,
                  np.power(np.clip(1 - np.power(np.clip(u, 0, 1), m), 0, 1), 1 / n)))
    ye, ys, m, n = _taper_tab(TAIL, z)
    u = (ys - y) / (ys - ye)
    tr = np.where(u <= 0, 1.0, np.where(u >= 1, -(u - 1) * 4.0,
                  np.power(np.clip(1 - np.power(np.clip(u, 0, 1), m), 0, 1), 1 / n)))
    return np.minimum(tf, tr)


def flare(y, z):
    out = np.zeros_like(y)
    for ay in (AXLE_F, AXLE_R):
        r = np.hypot(y - ay, z - WHEEL_Z)
        s = np.clip((0.60 - r) / 0.17, 0, 1)
        s = s * s * (3 - 2 * s)
        lip = np.clip((0.437 - r) / 0.012, 0, 1)          # raised lip band around the opening (photo 4612)
        out += (FLARE * s + 0.006 * lip) * np.clip((z - 0.20) / 0.1, 0, 1)
    return out


def W(y, z):
    t = taper(y, z)
    s = section_x(y, z) + flare(y, z)
    return np.where(t >= 0, s * t, t)


def Ztop(x, y):
    kp = pchip(*T(KP), y); cam = pchip(*T(CAM), y)
    zx, zy = T(ZC)
    order = np.argsort(zx)
    return pchip(zx[order], zy[order], y + kp * x * x) - cam * x * x


def Zbot(y):
    a, b = T(ZB); o = np.argsort(a)
    return pchip(a[o], b[o], y)


def F(x, y, z):
    """>0 inside the body."""
    side = W(y, z) - np.abs(x)
    top = Ztop(x, y) - z
    bot = z - Zbot(y)
    kt = pchip(*T(K_TOP), y)
    f = smin(side, top, kt)
    return smin(f, bot, K_BOT)


# ---------------------------------------------------------------- ray sampling (capsule parametrisation)
AX_R = np.array([0.0, -1.78, 0.74])     # rear cap centre
AX_F = np.array([0.0, 1.80, 0.56])      # front cap centre


def raycast(O, D, tmax=2.2, step=0.012, iters=14):
    """First inside->outside crossing along rays O + t D (arrays (...,3))."""
    O = np.asarray(O, float); D = np.asarray(D, float)
    shp = O.shape[:-1]
    O = O.reshape(-1, 3); D = D.reshape(-1, 3)
    n = O.shape[0]
    lo = np.zeros(n); hi = np.full(n, np.nan)
    t = 0.0
    prev = np.zeros(n)
    while t < tmax:
        t += step
        P = O + D * t
        f = F(P[:, 0], P[:, 1], P[:, 2])
        newo = np.isnan(hi) & (f <= 0)
        hi[newo] = t; lo[newo] = t - step
        if not np.isnan(hi).any():
            break
    hi = np.where(np.isnan(hi), tmax, hi)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        P = O + D * mid[:, None]
        f = F(P[:, 0], P[:, 1], P[:, 2])
        ins = f > 0
        lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
    tt = 0.5 * (lo + hi)
    return (O + D * tt[:, None]).reshape(shp + (3,))

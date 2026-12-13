"""Ajan A — gövde kesim araçları: panelleri gerçek derz çizgilerinden temiz düzlem kesimleriyle ayırır.

Bir derz çizgisi 2B bir çoklu çizgidir. Bir izdüşüm ekseninde tanımlanır:
  'x' -> yan görünüş (y, z)   'y' -> ön/arka görünüş (x, z)   'z' -> üst görünüş (x, y)
Her doğru parçası, parçayı ve izdüşüm eksenini içeren bir düzlemle bisect edilir. Böylece kesik
kenarlar tam olarak derz çizgisi üzerine düşer (zikzak yok).
"""
import bmesh, math
from mathutils import Vector

AX = {'x': (1, 2, 0), 'y': (0, 2, 1), 'z': (0, 1, 2)}


def P(co, axis):
    i, j, _ = AX[axis]
    return (co[i], co[j])


def embed(a, b, axis, c=0.0):
    i, j, k = AX[axis]
    v = [0.0, 0.0, 0.0]; v[i] = a; v[j] = b; v[k] = c
    return Vector(v)


def catmull(pts, closed=True, n=8):
    """Köşe noktalarından yumuşak eğri (Catmull-Rom)."""
    out = []
    m = len(pts)
    rng = range(m) if closed else range(m - 1)
    for i in rng:
        p0 = Vector(pts[(i - 1) % m] if closed or i > 0 else pts[0])
        p1 = Vector(pts[i]); p2 = Vector(pts[(i + 1) % m])
        p3 = Vector(pts[(i + 2) % m] if closed or i + 2 < m else pts[-1])
        for s in range(n):
            t = s / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                                    + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


def rounded_rect(c0, c1, r, n=5):
    """(a0,b0)-(a1,b1) köşeleri r yarıçaplı yuvarlatılmış dikdörtgen."""
    a0, b0 = c0; a1, b1 = c1
    pts = []
    for (ca, cb, ang0) in ((a1 - r, b0 + r, -90), (a1 - r, b1 - r, 0), (a0 + r, b1 - r, 90), (a0 + r, b0 + r, 180)):
        for s in range(n + 1):
            a = math.radians(ang0 + 90 * s / n)
            pts.append((ca + r * math.cos(a), cb + r * math.sin(a)))
    return pts


def ellipse(c, ra, rb, n=28, rot=0.0):
    pts = []
    for s in range(n):
        a = 2 * math.pi * s / n
        x, y = ra * math.cos(a), rb * math.sin(a)
        cr, sr = math.cos(rot), math.sin(rot)
        pts.append((c[0] + x * cr - y * sr, c[1] + x * sr + y * cr))
    return pts


def offset_poly(poly, d):
    """Kapalı çokgeni d kadar dışa (d>0) ötele (köşe açıortayıyla, basit)."""
    m = len(poly)
    # yön: saat yönü tersine ise dış normal = (dy,-dx)
    area = sum(poly[i][0] * poly[(i + 1) % m][1] - poly[(i + 1) % m][0] * poly[i][1] for i in range(m))
    sgn = 1 if area > 0 else -1
    out = []
    for i in range(m):
        p0, p1, p2 = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % m])
        e1 = (p1 - p0); e2 = (p2 - p1)
        if e1.length < 1e-9: e1 = e2
        if e2.length < 1e-9: e2 = e1
        e1.normalize(); e2.normalize()
        n1 = Vector((e1.y, -e1.x)) * sgn; n2 = Vector((e2.y, -e2.x)) * sgn
        nb = (n1 + n2)
        if nb.length < 1e-6:
            nb = n1
        nb.normalize()
        cosh = max(nb.dot(n1), 0.35)
        out.append(tuple(p1 + nb * (d / cosh)))
    return out


def inside(pt, poly):
    x, y = pt; c = False; m = len(poly)
    j = m - 1
    for i in range(m):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-30) + xi:
            c = not c
        j = i
    return c


def _fbox(f, axis):
    xs = [P(v.co, axis) for v in f.verts]
    return (min(a for a, b in xs), min(b for a, b in xs), max(a for a, b in xs), max(b for a, b in xs))


def bisect_polyline(bm, pts, axis, filt=None, closed=True, margin=0.03, snap=0.0):
    """Ağı çoklu çizgi boyunca kes. filt(co) True olan yüzler kesilir (ör. yalnız sağ taraf)."""
    m = len(pts)
    segs = [(Vector(pts[i]), Vector(pts[(i + 1) % m])) for i in range(m if closed else m - 1)]
    A0 = min(p[0] for p in pts) - margin; A1 = max(p[0] for p in pts) + margin
    B0 = min(p[1] for p in pts) - margin; B1 = max(p[1] for p in pts) + margin
    cand = set()
    for f in bm.faces:
        a0, b0, a1, b1 = _fbox(f, axis)
        if a1 < A0 or a0 > A1 or b1 < B0 or b0 > B1:
            continue
        if filt and not filt(f.calc_center_median()):
            continue
        cand.add(f)
    for p, q in segs:
        d = q - p
        if d.length < 1e-6:
            continue
        nn = Vector((-d.y, d.x)).normalized()
        lo = (min(p.x, q.x) - margin, min(p.y, q.y) - margin)
        hi = (max(p.x, q.x) + margin, max(p.y, q.y) + margin)
        faces = []
        for f in cand:
            if not f.is_valid:
                continue
            a0, b0, a1, b1 = _fbox(f, axis)
            if a1 < lo[0] or a0 > hi[0] or b1 < lo[1] or b0 > hi[1]:
                continue
            faces.append(f)
        if not faces:
            continue
        edges = {e for f in faces for e in f.edges}
        verts = {v for f in faces for v in f.verts}
        if snap > 0:                      # pull near-plane vertices onto the cut: avoids sliver triangles
            pc = embed(p.x, p.y, axis); pn = embed(nn.x, nn.y, axis)
            dl = d.length; du = d / dl
            for v in verts:
                dist = (v.co - pc).dot(pn)
                if 1e-5 < abs(dist) < snap:
                    q = Vector(P(v.co, axis)) - p
                    t = q.dot(du)
                    if -snap < t < dl + snap:
                        v.co -= pn * dist
        res = bmesh.ops.bisect_plane(bm, geom=list(verts) + list(edges) + faces,
                                     plane_co=embed(p.x, p.y, axis), plane_no=embed(nn.x, nn.y, axis), dist=1e-5)
        cand = {f for f in cand if f.is_valid}
        cand.update(g for g in res['geom'] if isinstance(g, bmesh.types.BMFace))


def cut_regions(bm, regions):
    """regions: [(poly, axis, filt)] -> hepsini sırayla kes."""
    for poly, axis, filt in regions:
        bisect_polyline(bm, poly, axis, filt)


def faces_where(bm, pred):
    return [f for f in bm.faces if pred(f.calc_center_median(), f.normal)]


def split_off(bm, faces):
    """faces'i bm'den çıkar, yeni bmesh olarak döndür (malzeme indeksleri korunur)."""
    new = bmesh.new(); vmap = {}
    for f in faces:
        vs = []
        for v in f.verts:
            if v not in vmap:
                nv = new.verts.new(v.co); vmap[v] = nv
            vs.append(vmap[v])
        try:
            nf = new.faces.new(vs); nf.material_index = f.material_index; nf.smooth = f.smooth
        except ValueError:
            pass
    bmesh.ops.delete(bm, geom=list(faces), context='FACES')
    new.normal_update()
    return new


def boundary_loops_dirs(bm):
    """Sınır köşeleri için (normal, içe teğet yön)."""
    bm.normal_update()
    inward = {}
    for e in bm.edges:
        if len(e.link_faces) != 1:
            continue
        f = e.link_faces[0]
        a, b = e.verts
        mid = (a.co + b.co) / 2
        t = (b.co - a.co).normalized()
        n = f.normal
        w = n.cross(t)
        if w.dot(f.calc_center_median() - mid) < 0:
            w = -w
        for v in (a, b):
            inward[v] = inward.get(v, Vector()) + w
    return {v: w.normalized() for v, w in inward.items() if w.length > 1e-9}


def gap_and_rim(bm, gap=0.0018, depth=0.02, rim_mat=None, normals=None, steps=1):
    """Sınırı 'gap' kadar içe çek, sonra yüzey normaline ters yönde 'depth' kadar flanş çıkar.
    Derz görünümü: iki komşu panel arasında ~2*gap boşluk ve koyu derinlik.
    Dönüş: flanş iç kenar köşeleri listesi."""
    inward = boundary_loops_dirs(bm)
    nrm = {}
    for v in inward:
        nrm[v] = (normals.get(v) if normals else None) or v.normal.copy()
    for v, w in inward.items():
        v.co += w * gap
    bnd_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    layer = {v: v for v in inward}
    new_faces = []
    for s in range(steps):
        frac = (s + 1) / steps
        nxt = {}
        for v in inward:
            base = layer[v]
            # yuvarlatılmış kenar: ilk adım biraz içe doğru da kayar
            nxt[v] = bm.verts.new(v.co - nrm[v] * depth * frac + inward[v] * (0.0 if s else 0.0))
        for e in bnd_edges:
            l = e.link_loops[0]
            a, b = l.vert, l.link_loop_next.vert
            if a not in layer or b not in layer:
                continue
            try:
                f = bm.faces.new((layer[b], layer[a], nxt[a], nxt[b]))
                if rim_mat is not None:
                    f.material_index = rim_mat
                f.smooth = False
                new_faces.append(f)
            except ValueError:
                pass
        layer = nxt
        bnd_edges = None
        break
    return [layer[v] for v in inward], new_faces


def offset_copy(bm_src, depth, mat_index=None, flip=True):
    """Yüzeyin -normal yönünde 'depth' kadar ötelenmiş, ters çevrilmiş kopyası (kapı iç sacı)."""
    c = bm_src.copy()
    c.normal_update()
    for v in c.verts:
        v.co -= v.normal * depth
    if flip:
        bmesh.ops.reverse_faces(c, faces=c.faces[:])
    if mat_index is not None:
        for f in c.faces:
            f.material_index = mat_index
    return c


def merge_into(dst, src):
    """src bmesh'i dst içine ekle."""
    vmap = {}
    for v in src.verts:
        vmap[v] = dst.verts.new(v.co)
    for f in src.faces:
        try:
            nf = dst.faces.new([vmap[v] for v in f.verts])
            nf.material_index = f.material_index; nf.smooth = f.smooth
        except ValueError:
            pass

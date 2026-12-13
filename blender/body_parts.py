"""Agent A v2 — body accessories and opening pivots. Called by build_car.py: build(col, objs, surf, bc)."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
from common import cyl, box, tube, cyl_between, anchor
import body_layout as L

PIVOTS = {}
_BC = None


def _bc():
    return _BC


def mat(o, name):
    o.data.materials.clear()
    o.data.materials.append(_bc().material(name))
    return o


def parent(child, par):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = par
    child.matrix_world = mw


def empty(name, loc, col, size=0.06):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    e.location = loc
    col.objects.link(e)
    return e


def pivot(name, loc, axis, deg, col, children, extra=None):
    e = empty(name, loc, col, 0.1)
    ax = Vector(axis).normalized()
    e["axis"] = [round(a, 4) for a in ax]
    e["open_deg"] = deg
    e["verified"] = False
    for k, v in (extra or {}).items():
        e[k] = v
    for c in children:
        if c is not None:
            parent(c, e)
    PIVOTS[name] = (tuple(round(a, 4) for a in loc), e["axis"], deg)
    return e


def orient(o, xdir, ydir, loc):
    x = Vector(xdir).normalized(); y = Vector(ydir).normalized(); z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(loc)
    o.matrix_world = m


def text_mesh(name, body, size, col, matname, extrude=0.0015, font='bold'):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body; cu.size = size; cu.extrude = extrude
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    o = bpy.data.objects.new(name, cu)
    col.objects.link(o)
    bpy.context.view_layer.objects.active = o
    for s in bpy.context.selected_objects:
        s.select_set(False)
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.active_object
    o.name = name; o.data.name = name
    mat(o, matname)
    return o


def bm_obj(name, bm, col, matname, smooth=True):
    bm.normal_update()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    for p in o.data.polygons:
        p.use_smooth = smooth
    if matname:
        mat(o, matname)
    return o


def grid_surface(name, rows, col, matname, closed_u=False, cap=False):
    """rows: list of lists of Vectors (same length) -> quad strip surface."""
    bm = bmesh.new()
    V = [[bm.verts.new(p) for p in r] for r in rows]
    n = len(rows[0])
    for a, b in zip(V, V[1:]):
        for k in range(n if closed_u else n - 1):
            k2 = (k + 1) % n
            try:
                bm.faces.new((a[k], a[k2], b[k2], b[k]))
            except ValueError:
                pass
    if cap:
        for r in (V[0], V[-1][::-1]):
            try:
                bm.faces.new(r)
            except ValueError:
                pass
    return bm_obj(name, bm, col, matname)


def superellipsoid(name, c, size, col, matname, e=0.35, nu=32, nv=16, flat_back=None):
    """Rounded box (superellipsoid). flat_back: y-plane offset (relative) cutting the -y side flat."""
    rows = []
    for j in range(nv + 1):
        v = -math.pi / 2 + math.pi * j / nv
        r = []
        for i in range(nu):
            u = 2 * math.pi * i / nu
            cv, sv, cu, su = math.cos(v), math.sin(v), math.cos(u), math.sin(u)
            f = lambda t: math.copysign(abs(t) ** e, t)
            x, y, z = f(cv) * f(cu), f(cv) * f(su), f(sv)
            if flat_back is not None and y < flat_back:
                y = flat_back + (y - flat_back) * 0.15
            r.append(Vector((c[0] + x * size[0], c[1] + y * size[1], c[2] + z * size[2])))
        rows.append(r)
    return grid_surface(name, rows, col, matname, closed_u=True)


def surface_strip(name, surf, sgn, y0, y1, z0, z1, thick, col, matname, step=0.012):
    """Profile strip glued to the side skin (door rubbing strip)."""
    rows = []
    n = max(2, int(abs(y1 - y0) / step))
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        taper = min(1.0, min(i, n - i) / 2.5 + 0.3)
        pts = []
        for z in (z0, z0 + 0.005, z1 - 0.005, z1):
            loc, nr = surf.side(sgn, y, z)
            if loc is None:
                loc, nr = Vector((sgn * 0.82, y, z)), Vector((sgn, 0, 0))
            pts.append((loc, nr))
        rows.append([pts[0][0] + pts[0][1] * 0.0006, pts[1][0] + pts[1][1] * thick * taper,
                     pts[2][0] + pts[2][1] * thick * taper, pts[3][0] + pts[3][1] * 0.0006])
    if sgn * (y1 - y0) < 0:
        rows = rows[::-1]
    return grid_surface(name, rows, col, matname, cap=True)


# ------------------------------------------------------------------ wheel (photo 4606/4612: 7-spoke 15" alloy, 4 nuts, Opel cap)
def lathe(name, prof, col, segs=64, matname='rubber'):
    rows = []
    for k in range(segs + 1):
        a = 2 * math.pi * k / segs
        rows.append([Vector((x, r * math.cos(a), r * math.sin(a))) for x, r in prof])
    return grid_surface(name, rows, col, matname)


def spoke_face(tag, k, n, face_x, col):
    """One spoke (denetim 08 D23, foto 4606/4612): wide, flat-faced arm that widens slightly towards the rim and ends
    in a V-notch (two prongs) at the rim. Shallow dish: the face drops only ~1 cm from hub to rim."""
    a = 2 * math.pi * k / n + math.pi / 2
    er = Vector((0, math.cos(a), math.sin(a))); et = Vector((0, -math.sin(a), math.cos(a)))
    # (r, half-width, face offset dx, notch half-width)
    prof = [(0.062, 0.0205, 0.011, 0.0), (0.095, 0.0240, 0.009, 0.0), (0.128, 0.0280, 0.006, 0.0),
            (0.150, 0.0310, 0.004, 0.0), (0.163, 0.0335, 0.002, 0.0040), (0.172, 0.0355, 0.001, 0.0080),
            (0.180, 0.0375, 0.000, 0.0120)]
    bm = bmesh.new()

    def q(*vs):
        try:
            return bm.faces.new(vs)
        except ValueError:
            return None
    for side in (-1, 1):
        top, bot = [], []
        for r, hw, dx, nh in prof:
            rowt, rowb = [], []
            for u in (0.0, 0.5, 1.0):
                t = side * (nh + (hw - nh) * u)
                p = er * r + et * t
                rowt.append(bm.verts.new((face_x + dx, p.y, p.z)))
                rowb.append(bm.verts.new((face_x + dx - 0.030, p.y, p.z)))
            top.append(rowt); bot.append(rowb)
        for i in range(len(prof) - 1):
            for j in range(2):
                q(top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1])
            q(top[i][0], bot[i][0], bot[i + 1][0], top[i + 1][0])        # notch / centre wall
            q(top[i + 1][2], bot[i + 1][2], bot[i][2], top[i][2])        # outer wall
        q(top[-1][0], top[-1][1], top[-1][2], bot[-1][2], bot[-1][1], bot[-1][0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm_obj(f'spoke_{tag}_{k}', bm, col, 'rim_silver', smooth=False)


def wheel(tag, x, y, col, front):
    sgn = 1 if x > 0 else -1
    R = L.WHEEL_Z
    tyre_prof = [(-0.083, 0.192), (-0.092, 0.204), (-0.098, 0.232), (-0.0995, 0.262), (-0.096, 0.284),
                 (-0.087, 0.299), (-0.070, 0.3062), (-0.040, 0.3074), (0.0, 0.3078), (0.040, 0.3074),
                 (0.070, 0.3062), (0.087, 0.299), (0.096, 0.284), (0.0995, 0.262), (0.098, 0.232),
                 (0.092, 0.204), (0.083, 0.192), (0.060, 0.189), (-0.060, 0.189), (-0.083, 0.192)]
    tyre = lathe(f'part_tyre_{tag}', tyre_prof, col, 72, 'tyre_rubber')
    face_x = 0.050
    # shallow dish (denetim 08 D23): flange lip only ~1,4 cm proud of the spoke ends
    rim_prof = [(face_x + 0.010, 0.193), (face_x + 0.014, 0.188), (face_x + 0.010, 0.179), (face_x - 0.004, 0.174),
                (face_x - 0.020, 0.173), (-0.060, 0.178), (-0.076, 0.190), (-0.082, 0.186)]
    parts = [lathe(f'rim_barrel_{tag}', rim_prof, col, 64, 'rim_silver')]
    # flat centre disc carrying the 4 nut pockets and the Opel cap (foto 4606)
    parts.append(lathe(f'rim_hub_{tag}', [(face_x - 0.02, 0.073), (face_x + 0.009, 0.073), (face_x + 0.013, 0.068),
                                          (face_x + 0.014, 0.0)], col, 48, 'rim_silver'))
    for k in range(7):
        parts.append(spoke_face(tag, k, 7, face_x, col))
    # inner dark disc behind the spokes (brake shadow / hub carrier)
    parts.append(cyl(f'rim_back_{tag}', 0.17, 0.004, (face_x - 0.045, 0, 0), 'cast_iron', col,
                     rot=(0, math.pi / 2, 0), verts=40))
    for k in range(4):
        a = 2 * math.pi * k / 4 + math.pi / 4
        cy_, cz_ = 0.05 * math.cos(a), 0.05 * math.sin(a)
        parts.append(cyl(f'nut_pocket_{tag}_{k}', 0.0115, 0.004, (face_x + 0.0135, cy_, cz_), 'cast_iron', col,
                         rot=(0, math.pi / 2, 0), verts=20))
        parts.append(cyl(f'nut_{tag}_{k}', 0.0085, 0.006, (face_x + 0.0140, cy_, cz_), 'chrome', col,
                         rot=(0, math.pi / 2, 0), verts=6))
    parts.append(cyl(f'cap_{tag}', 0.029, 0.006, (face_x + 0.016, 0, 0), 'rim_silver', col, rot=(0, math.pi / 2, 0),
                     verts=32))
    parts.append(cyl(f'cap_logo_{tag}', 0.017, 0.002, (face_x + 0.0195, 0, 0), 'chrome', col, rot=(0, math.pi / 2, 0),
                     verts=24))
    bpy.context.view_layer.update()
    rim = _bc().join_objs(f'part_rim_{tag}', parts)
    if front:
        disc = cyl(f'part_brake_disc_{tag}', 0.128, 0.024, (-0.035, 0, 0), 'cast_iron', col, rot=(0, math.pi / 2, 0),
                   verts=48)
    else:
        disc = cyl(f'part_brake_drum_{tag}', 0.118, 0.06, (-0.045, 0, 0), 'cast_iron', col, rot=(0, math.pi / 2, 0),
                   verts=48)
    e = empty(f'part_wheel_{tag}', (x, y, R), col, 0.35)
    e["spin_axis"] = [1.0, 0.0, 0.0]
    for o in (tyre, rim, disc):
        if sgn < 0:
            o.matrix_world = Matrix.Rotation(math.pi, 4, 'Z') @ o.matrix_world
        o.location = Vector(o.location) + Vector((x, y, R))
    bpy.context.view_layer.update()
    for o in (tyre, rim, disc):
        parent(o, e)
    if front:
        box(f'part_brake_caliper_{tag}', (0.05, 0.07, 0.11), (x - sgn * 0.035, y - 0.10, R + 0.05), 'cast_iron',
            col, bevel=0.008)
    return e


def wheelhouse(name, ay, sgn, surf, col):
    """Black liner: arched band from the inner wall (|x|=0.565) to the skin + inner wall disc.
    Denetim 08 D22: the rear liners used to hang below the bumper as a black wing (foto 4606/4612). The rear arch now
    ends at 176° (z≈0,34, above the bumper bottom) and no sample reaches past the skin."""
    Rl = L.ARCH_CUT_R + 0.012
    a0, a1 = (-12.0, 192.0) if ay > 0 else (-12.0, 176.0)
    angs = [math.radians(a0 + (a1 - a0) * k / 40) for k in range(41)]
    rows = []
    for a in angs:
        y, z = ay + Rl * math.cos(a), L.WHEEL_Z + Rl * math.sin(a)
        loc, nr = surf.side(sgn, y, z)
        xo = (abs(loc.x) - 0.006) if loc is not None and abs(loc.x) > 0.60 else 0.62
        rows.append([Vector((sgn * 0.565, y, z)), Vector((sgn * xo, y, z))])
    band = grid_surface(name + '_band', rows, col, 'textured_black')
    bm = bmesh.new()
    ring = [bm.verts.new((sgn * 0.565, ay + Rl * math.cos(a), L.WHEEL_Z + Rl * math.sin(a))) for a in angs]
    bm.faces.new(ring)
    wall = bm_obj(name + '_wall', bm, col, 'textured_black', smooth=False)
    return _bc().join_objs(name, [band, wall])


def multi_mat(o, names):
    o.data.materials.clear()
    for n in names:
        o.data.materials.append(_bc().material(n))
    return o


def mirror_head(name, c, size, sgn, col, nu=40, nv=20, e=0.55):
    """Mirror head (denetim 08 D18, foto 4606/4607): wide, flat teardrop. The outboard end is lower at the bottom
    (rounded trapezoid seen from behind) and the cap thins towards the outboard end (teardrop in plan view).
    Material 0 = body-colour cap (front + top + ends), 1 = black lower housing and rear rim."""
    sx, sy, sz = size
    f = lambda t: math.copysign(abs(t) ** e, t)
    bm = bmesh.new()
    rows = []
    for j in range(nv + 1):
        v = -math.pi / 2 + math.pi * j / nv
        r = []
        for i in range(nu):
            u = 2 * math.pi * i / nu
            x, y, z = f(math.cos(v)) * f(math.cos(u)), f(math.cos(v)) * f(math.sin(u)), f(math.sin(v))
            t = (x + 1) / 2                                  # 0 inboard .. 1 outboard
            if z < 0:
                z *= 1.0 - 0.28 * t                          # bottom rises outboard
            if y > 0:
                y *= 1.0 - 0.35 * t * t                      # cap thins outboard (teardrop)
            else:
                y = max(y, -0.55) + (min(y, -0.55) + 0.55) * 0.15   # flat glass side
            r.append((x, y, z))
        rows.append(r)
    V = [[bm.verts.new((c[0] + sgn * x * sx, c[1] + y * sy, c[2] + z * sz)) for x, y, z in r] for r in rows]
    for j in range(nv):
        for i in range(nu):
            i2 = (i + 1) % nu
            fc = bm.faces.new((V[j][i], V[j][i2], V[j + 1][i2], V[j + 1][i]) if sgn > 0 else
                              (V[j][i], V[j + 1][i], V[j + 1][i2], V[j][i2]))
            x, y, z = [sum(rows[jj][ii][k] for jj, ii in ((j, i), (j, i2), (j + 1, i), (j + 1, i2))) / 4
                       for k in range(3)]
            cap = y > -0.30 and z > -0.45            # lower ~third of the head is black (foto 4607)
            fc.material_index = 0 if cap else 1
            fc.smooth = True
    bm.normal_update()
    idx = [fc.material_index for fc in bm.faces]
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    multi_mat(o, ['paint_4AU', 'textured_black'])
    me.polygons.foreach_set('material_index', idx)       # materials.clear() drops the index attribute
    me.update()
    return o


def sail_pad(name, sgn, poly, surf, col, h=0.010):
    """Black mirror base: a pad following the skin over the window sail triangle (foto 4607)."""
    bm = bmesh.new()
    pts = []
    for y, z in poly:
        loc, nr = surf.side(sgn, y, z)
        if loc is None:
            continue
        pts.append((loc, nr))
    lo = [bm.verts.new(l + n * 0.0008) for l, n in pts]
    hi = [bm.verts.new(l + n * h) for l, n in pts]
    m = len(pts)
    bm.faces.new(hi if sgn > 0 else hi[::-1])
    bm.faces.new(lo[::-1] if sgn > 0 else lo)
    for i in range(m):
        i2 = (i + 1) % m
        bm.faces.new((lo[i], lo[i2], hi[i2], hi[i]) if sgn > 0 else (lo[i], hi[i], hi[i2], lo[i2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm_obj(name, bm, col, 'textured_black', smooth=False)


def mirror(sd, sgn, col, surf=None):
    """Door mirror (denetim 08 D18; foto 4606, 4607): body-colour cap, black lower housing, black arm and black
    triangular base on the window sail. Head ~20 x 12 cm, flat teardrop."""
    c = (sgn * 0.922, 0.572, 1.030)
    head = mirror_head(f'mirror_housing_{sd}', c, (0.100, 0.052, 0.062), sgn, col)
    glass = superellipsoid(f'mirror_glass_{sd}', (c[0] + sgn * 0.002, c[1] - 0.0335, c[2] + 0.005),
                           (0.086, 0.003, 0.045), col, 'chrome', e=0.4, nu=24, nv=8)
    arm = superellipsoid(f'mirror_arm_{sd}', (sgn * 0.808, 0.586, 0.992), (0.052, 0.040, 0.026), col,
                         'textured_black', e=0.5, nu=20, nv=10)
    parts = [head, glass, arm]
    if surf is not None:
        # large black triangle: from the fender/door seam along the belt to the glass, up the A-pillar (foto 4607)
        tri = [(0.565, 0.960), (0.700, 0.960), (0.795, 0.962), (0.740, 0.985), (0.680, 1.012), (0.620, 1.038),
               (0.565, 1.060)]
        parts.append(sail_pad(f'mirror_base_{sd}', sgn, tri, surf, col))
    else:
        parts.append(superellipsoid(f'mirror_base_{sd}', (sgn * 0.745, 0.610, 1.000), (0.020, 0.050, 0.035), col,
                                    'textured_black', e=0.5, nu=20, nv=10))
    return _bc().join_objs(f'part_mirror_{sd}', parts)


def door_handle(name, sgn, loc, nr, col, lock):
    """Door handle (denetim 08 D17, foto 4606): body-colour bezel, dark recess, body-colour pull bar; lock cylinder
    at the rear end of the front-door handles only."""
    bez = superellipsoid(name + '_bezel', (0, 0, 0), (0.008, 0.080, 0.029), _bc_col(col), 'paint_4AU', e=0.25,
                         nu=32, nv=12)
    rec = superellipsoid(name + '_recess', (0.0035, 0.0, -0.001), (0.006, 0.062, 0.017), col, 'black_plastic',
                         e=0.3, nu=28, nv=10)
    pull = superellipsoid(name + '_pull', (0.0085, 0.006, 0.004), (0.0045, 0.054, 0.0085), col, 'paint_4AU',
                          e=0.3, nu=28, nv=10)
    parts = [bez, rec, pull]
    if lock:
        ry = -0.064 * sgn                     # rear end (local +y = world +y on the right side, -y on the left)
        parts.append(cyl(name + '_lock', 0.0085, 0.010, (0.006, ry, -0.012), 'chrome', col,
                         rot=(0, math.pi / 2, 0), verts=20))
        parts.append(box(name + '_key', (0.002, 0.0015, 0.007), (0.0112, ry, -0.012), 'black_plastic', col))
    o = _bc().join_objs(name, parts)
    o.rotation_euler = (0, 0, math.atan2(nr.y, nr.x))
    o.location = loc + nr * 0.003
    return o


def _bc_col(col):
    return col


def blitz(name, ri, col, matname='chrome', t=0.004):
    """Opel 'Blitz' lightning bolt (point-symmetric), lying in local XY, extruded along +Z. ri = ring inner radius."""
    P = [(-0.97, 0.13), (-0.10, 0.03), (-0.36, -0.21), (0.97, -0.13), (0.10, -0.03), (0.36, 0.21)]
    bm = bmesh.new()
    vs = [bm.verts.new((x * ri, y * ri, -t / 2)) for x, y in P]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]:
        v.co.z += t
    bmesh.ops.triangulate(bm, faces=bm.faces[:], ngon_method='EAR_CLIP')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm_obj(name, bm, col, matname, smooth=False)


def badge_ring(name, r_out, r_in, depth, col, matname='chrome'):
    """Flat chrome ring around the Opel Blitz (foto 4609: body colour visible inside the ring). Axis = local Z."""
    bm = bmesh.new()
    n = 48
    rows = []
    for zz, rr in ((0.0, r_out), (depth, r_out - 0.0008), (depth, r_in + 0.0008), (0.0, r_in)):
        rows.append([bm.verts.new((rr * math.cos(2 * math.pi * k / n), rr * math.sin(2 * math.pi * k / n), zz))
                     for k in range(n)])
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((a[k], a[k2], b[k2], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm_obj(name, bm, col, matname)


def glyph(name, ch, col, matname, extrude):
    """One character as a mesh, size 1, left/baseline aligned (so '.' keeps its baseline)."""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = ch; cu.size = 1.0; cu.extrude = extrude
    cu.align_x = 'LEFT'; cu.align_y = 'BOTTOM_BASELINE'
    o = bpy.data.objects.new(name, cu)
    col.objects.link(o)
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.active_object
    o.name = name; o.data.name = name
    mat(o, matname)
    return o


def surface_text(name, text, width, cap_h, x_c, z_c, surf, col, matname='chrome', gap=0.32, extrude=0.0013):
    """Badge lettering placed letter by letter on the curved rear skin (denetim 08 D32: the flat ASTRA badge used to
    sink into the tailgate, 'ASTP'). width = total width, cap_h = capital height (m)."""
    chars = []
    for i, ch in enumerate(text):
        if ch == ' ':
            chars.append(None); continue
        o = glyph(f'{name}_{i}', ch, col, matname, extrude)
        xs = [v.co.x for v in o.data.vertices]; zs = [v.co.y for v in o.data.vertices]
        chars.append((o, min(xs), max(xs), min(zs), max(zs)))
    caps = [c for c in chars if c and c[4] - c[3] > 0.5]
    hmax = max(c[4] - c[3] for c in caps) if caps else 0.7
    sc = cap_h / hmax
    adv = [(c[2] - c[1]) * sc if c else 0.25 * cap_h for c in chars]
    total = sum(adv) + gap * cap_h * (len(chars) - 1)
    sc *= width / total if total > 0 else 1
    adv = [a * width / total for a in adv]
    g = gap * cap_h * width / total
    x = x_c - width / 2
    outs = []
    for c, a in zip(chars, adv):
        if c:
            o, x0, x1, z0, z1 = c
            cx = x + a / 2
            loc, nr = surf.back(cx, z_c)
            if loc is None:
                loc, nr = Vector((cx, -2.08, z_c)), Vector((0, -1, 0))
            me = o.data
            # recentre the glyph horizontally, keep baseline at the cap centre
            for v in me.vertices:                       # baseline is y=0 for every glyph
                v.co.x = (v.co.x - (x0 + x1) / 2) * sc
                v.co.y = (v.co.y - hmax / 2) * sc
            t = Vector((-nr.y, nr.x, 0)).normalized()
            orient(o, t, (0, 0, 1), loc + nr * (extrude + 0.0004))
            outs.append(o)
        x += a + g
    return _bc().join_objs(name, outs)


# ------------------------------------------------------------------ main
def build(col, objs, surf, bc):
    global _BC
    _BC = bc
    created = {}

    def keep(o):
        created[o.name] = o
        return o

    mirrors, handles, strips, badges = {}, {}, {}, {}
    for sgn, sd in ((1, 'right'), (-1, 'left')):
        mirrors[sd] = keep(mirror(sd, sgn, col, surf))
        for tag, (cy, cz) in L.HANDLES.items():
            loc, nr = surf.side(sgn, cy, cz)
            if loc is None:
                continue
            o = door_handle(f'part_door_handle_{tag}_{sd}', sgn, loc, nr, col, lock=(tag == 'front'))
            handles[(tag, sd)] = keep(o)
        z0, z1 = L.RUB_Z
        strips[('front', sd)] = keep(surface_strip(f'part_rub_strip_front_{sd}', surf, sgn, 0.825, -0.188, z0, z1,
                                                   0.008, col, 'sill_grey'))
        strips[('rear', sd)] = keep(surface_strip(f'part_rub_strip_rear_{sd}', surf, sgn, -0.212, -0.985, z0, z1,
                                                  0.008, col, 'sill_grey'))     # koyu gri, dokulu (foto 4607)
        loc, nr = surf.side(sgn, 0.725, 0.545)
        t = keep(text_mesh(f'badge_njoy_{sd}', 'NJOY', 0.036, col, 'chrome'))
        orient(t, (0, sgn, 0), (0, 0, 1), loc + nr * 0.0015)
        badges[sd] = t

    # ---------- door hinge pivots: along the front edge, slightly inboard
    def side_pt(sgn, y, z, inset=0.03):
        loc, nr = surf.side(sgn, y, z)
        return Vector((loc.x - sgn * inset, y, z))

    def interp_y(line, z):
        P = sorted(line, key=lambda p: p[1])
        for a, b in zip(P, P[1:]):
            if a[1] <= z <= b[1]:
                return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
        return P[0][0]

    dm = objs['_door_meshes']
    names = {"door_fl": "Sol ön kapı", "door_fr": "Sağ ön kapı", "door_rl": "Sol arka kapı", "door_rr": "Sağ arka kapı"}
    for sgn, sd, fd, rd in ((1, 'right', 'door_fr', 'door_rr'), (-1, 'left', 'door_fl', 'door_rl')):
        for dname, line, glass, extra in (
                (fd, L.FD_FRONT, [f'glass_front_{sd}'], [mirrors.get(sd), handles.get(('front', sd)),
                                                         strips.get(('front', sd)), badges.get(sd)]),
                (rd, L.B_LINE, [f'glass_rear_{sd}', f'glass_vent_{sd}'], [handles.get(('rear', sd)),
                                                                           strips.get(('rear', sd))])):
            pb = side_pt(sgn, interp_y(line, 0.45) - 0.012, 0.45)
            pt = side_pt(sgn, interp_y(line, 0.86) - 0.012, 0.86, inset=0.035)
            ax = (pt - pb).normalized() * sgn
            pivot(dname, pb, ax, 68 if dname == fd else 70, col, [dm[dname]] + [objs.get(g) for g in glass] + extra,
                  {"name_tr": names[dname]})

    # ---------- grille (on the hood): black slatted backing, chrome centre bar, Opel badge
    import body_cut as Cu
    yz = [(z, surf.front(0.0, z)[0].y) for z in (0.690, 0.725, 0.760)]
    y_at = lambda z: yz[0][1] + (yz[-1][1] - yz[0][1]) * (z - yz[0][0]) / (yz[-1][0] - yz[0][0])
    xe = [(x, surf.front(x, 0.725)[0].y - yz[1][1]) for x in (0.0, 0.15, 0.30)]
    dy_x = lambda x: xe[0][1] + (xe[2][1] - xe[0][1]) * (abs(x) / 0.30) ** 2
    gy = lambda x, z, d: y_at(z) + dy_x(x) - d
    gpoly = Cu.offset_poly(L.GRILLE, 0.008)
    gb = bmesh.new()
    xs = [i * 0.02 - 0.34 for i in range(35)]; zs = [0.674 + j * 0.006 for j in range(18)]
    grid = {(i, j): gb.verts.new((x, gy(x, z, 0.020), z)) for i, x in enumerate(xs) for j, z in enumerate(zs)}
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            if Cu.inside(((xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2), gpoly):
                gb.faces.new((grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]))
    bmesh.ops.delete(gb, geom=[v for v in gb.verts if not v.link_faces], context='VERTS')
    gobj = keep(bm_obj('part_grille', gb, col, 'textured_black'))
    grille_objs = [gobj]
    for k, z in enumerate((0.700, 0.744)):
        pts = [Vector((x, gy(x, z, 0.012), z)) for x in [0.29 * (i / 6 - 1) for i in range(13)]]
        grille_objs.append(keep(tube(f'grille_slat_{k}', pts, 0.0035, 'black_plastic', col, res=6)))
    pts = [Vector((x, gy(x, 0.722, 0.004), 0.722)) for x in [0.305 * (i / 8 - 1) for i in range(17)]]
    grille_objs.append(keep(tube('grille_bar_chrome', pts, 0.0065, 'chrome', col, res=8)))
    ring = badge_ring('badge_opel_front', 0.036, 0.0295, 0.006, col)
    orient(ring, (-1, 0, 0), (0, 0, 1), (0, gy(0, 0.722, -0.002), 0.722))
    bolt = blitz('badge_opel_front_bolt', 0.0295, col)
    orient(bolt, (-1, 0, 0), (0, 0, 1), (0, gy(0, 0.722, -0.0042), 0.722))
    grille_objs += [keep(ring), keep(bolt)]

    # ---------- front bumper lower intake insert (blueprint front view: black grille with horizontal bars)
    ipoly = Cu.offset_poly(L.FRONT_INTAKE, 0.006)
    ib = bmesh.new()
    xs = [i * 0.02 - 0.72 for i in range(73)]; zs = [0.325 + j * 0.0075 for j in range(19)]
    def iy(x, z, d):
        h = surf.front(x, z)[0]
        return (h.y if h is not None else 1.95) - d
    grid = {}
    for i, x in enumerate(xs):
        for j, z in enumerate(zs):
            grid[(i, j)] = ib.verts.new((x, iy(x, z, 0.024), z))
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            if Cu.inside(((xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2), ipoly):
                ib.faces.new((grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]))
    bmesh.ops.delete(ib, geom=[v for v in ib.verts if not v.link_faces], context='VERTS')
    ins = [bm_obj('intake_back', ib, col, 'textured_black')]
    for k, z in enumerate((0.365, 0.395, 0.425)):
        pts = [Vector((x, iy(x, z, 0.012), z)) for x in [0.66 * (i / 10 - 1) for i in range(21)]]
        ins.append(tube(f'intake_bar_{k}', pts, 0.005, 'black_plastic', col, res=6))
    bc.join_objs('part_bumper_intake', ins)

    # ---------- hood pivot (hinges at the rear corners)
    hz = surf.top(0.60, 1.0)[0].z
    hinge = Vector((0.0, 1.000, round(hz - 0.012, 4)))
    pivot('hood', hinge, (1, 0, 0), 75, col, [objs['_hood_mesh'], objs.get('_hood_inner')] + grille_objs, {"name_tr": "Motor kaputu"})

    # ---------- rear: plate, handle strip, plate lamps, badges, high brake lamp, rear wiper
    tg = [objs['_tailgate_mesh'], objs.get('glass_rear')]
    px, pz, pw, ph = L.REAR_PLATE
    ly = surf.back(0, pz)[0].y
    tg.append(keep(box('part_plate_rear', (pw, 0.003, ph), (0, ly - 0.004, pz), 'plate_white', col, bevel=0.003)))
    pt = keep(text_mesh('plate_text_rear', 'B 600CLJ', 0.075, col, 'black_plastic', extrude=0.0008))
    orient(pt, (1, 0, 0), (0, 0, 1), (0.018, ly - 0.0065, pz - 0.002))
    tg += [pt, keep(box('plate_eu_rear', (0.04, 0.002, ph - 0.008), (-pw / 2 + 0.024, ly - 0.0062, pz), 'plate_blue', col))]
    ro = keep(text_mesh('plate_ro_rear', 'RO', 0.022, col, 'plate_white', extrude=0.0006))   # foto 4609
    orient(ro, (1, 0, 0), (0, 0, 1), (-pw / 2 + 0.024, ly - 0.0076, pz - 0.030))
    tg.append(ro)
    hz_ = pz + ph / 2 + 0.040
    sy = surf.back(0, hz_)[0].y
    # denetim 08 D31 (foto 4609): tutamak gövde renginde, alt ortasında kilit göbeği
    hnd = superellipsoid('part_tailgate_handle', (0, sy - 0.006, hz_), (0.310, 0.012, 0.029), col,
                         'paint_4AU', e=0.25, nu=40, nv=10)
    lk = cyl('tailgate_lock_ring', 0.0135, 0.010, (0, sy - 0.017, hz_ - 0.016), 'chrome', col,
             rot=(math.pi / 2, 0, 0), verts=28)
    lkc = cyl('tailgate_lock_core', 0.0085, 0.004, (0, sy - 0.0215, hz_ - 0.016), 'black_plastic', col,
              rot=(math.pi / 2, 0, 0), verts=20)
    tg.append(keep(bc.join_objs('part_tailgate_handle', [hnd, lk, lkc])))
    for sgn, sd in ((1, 'right'), (-1, 'left')):
        tg.append(keep(box(f'lamp_plate_{sd}', (0.05, 0.012, 0.005), (sgn * 0.14, sy - 0.006, hz_ - 0.024),
                           'lamp_clear', col)))
    loc = surf.back(0, 0.925)[0]
    rring = badge_ring('badge_opel_rear', 0.038, 0.0315, 0.006, col)
    orient(rring, (1, 0, 0), (0, 0, 1), loc + Vector((0, -0.0005, 0)))
    tg.append(keep(rring))
    rb = keep(blitz('badge_opel_rear_bolt', 0.0315, col))
    orient(rb, (1, 0, 0), (0, 0, 1), loc + Vector((0, -0.0025, 0)))
    tg.append(rb)
    # ASTRA ve 1.6: foto 4609/4610/4611 ışın izleme. ASTRA x -0,62..-0,50, z≈0,92, ~12 cm; 1.6 ~4 cm, lamba yanında
    tg.append(keep(surface_text('badge_astra', 'ASTRA', 0.116, 0.0175, -0.561, 0.922, surf, col)))
    tg.append(keep(surface_text('badge_16', '1.6', 0.040, 0.0175, 0.598, 0.922, surf, col, gap=0.15)))
    # bayi etiketi (foto 4609/4610): ASTRA'nın altında 'OPEL GIERATHS' plakası
    dl, dn = surf.back(-0.561, 0.897)
    if dl is not None:
        dp = box('badge_dealer_plate', (0.088, 0.024, 0.0016), (0, 0, 0), 'dealer_plate', col, bevel=0.0006)
        orient(dp, Vector((-dn.y, dn.x, 0)).normalized(), (0, 0, 1), dl + dn * 0.0009)
        dt = text_mesh('badge_dealer_text', 'GIERATHS', 0.0125, col, 'black_plastic', extrude=0.0003)
        orient(dt, Vector((-dn.y, dn.x, 0)).normalized(), (0, 0, 1), dl + dn * 0.0019 + Vector((0, 0, -0.002)))
        tg.append(keep(bc.join_objs('badge_dealer_gieraths', [dp, dt])))
    lc = surf.back(0, 1.355)[0]
    tg.append(keep(box('lamp_brake_high', (0.24, 0.02, 0.022), (0, lc.y + 0.05, 1.352), 'lamp_red', col, bevel=0.004)))
    pc = surf.back(0.0, 1.0)[0] + Vector((0, -0.012, 0))
    blade_pts = [surf.back(xx, 1.02)[0] + Vector((0, -0.012, 0)) for xx in (-0.03, -0.20, -0.40)]
    arm = keep(tube('wiper_rear_arm', [pc, blade_pts[1] + Vector((0, -0.006, 0))], 0.006, 'black_plastic', col, res=6))
    blade = keep(tube('wiper_rear_blade', blade_pts, 0.006, 'rubber', col, res=6))
    wr = empty('part_wiper_rear', pc, col)
    wr["axis"] = [0, -1, 0]; wr["sweep_deg"] = 150
    parent(arm, wr); parent(blade, wr)
    tg.append(wr)
    tz = surf.top(0, L.TAILGATE_TOP_Y)[0].z
    pivot('tailgate', Vector((0, L.TAILGATE_TOP_Y + 0.01, round(tz - 0.012, 4))), (-1, 0, 0), 85, col, tg,
          {"name_tr": "Bagaj kapağı"})

    # ---------- fuel flap (right rear quarter)
    fy, fz, fr = L.FUEL_FLAP
    fl = surf.side(1, fy + fr, fz)[0]          # hinge on the FRONT edge (finger recess at the rear edge, photo 4612)
    fc = surf.side(1, fy, fz)[0]
    keep(cyl('fuel_filler_cup', fr + 0.004, 0.004, (fc.x - 0.048, fy, fz), 'textured_black', col,
             rot=(0, math.pi / 2, 0), verts=32))
    keep(cyl('part_fuel_cap', 0.031, 0.022, (fc.x - 0.035, fy, fz), 'black_plastic', col, rot=(0, math.pi / 2, 0),
             verts=24, bevel=0.003))
    # denetim 08 D28 (foto 4612): kapağın arka-alt kenarında damla biçimli parmak tırnağı
    ta = math.radians(200)
    tyy, tzz = fy + 0.054 * math.cos(ta), fz + 0.054 * math.sin(ta)
    tl, tn = surf.side(1, tyy, tzz)
    tab = superellipsoid('fuel_flap_tab', (0, 0, 0), (0.0045, 0.023, 0.0125), col, 'paint_4AU', e=0.7, nu=28, nv=12)
    for v in tab.data.vertices:                 # teardrop: round head at the flap edge, tapering towards the centre
        u = (v.co.y / 0.023 + 1) / 2            # 0 edge .. 1 centre
        v.co.z *= 1.0 - 0.6 * u
        v.co.x *= 1.0 - 0.4 * u
    d = Vector((0, math.cos(ta + math.pi), math.sin(ta + math.pi)))   # axis from rear-low towards the centre
    tab.rotation_euler = (math.atan2(d.z, d.y), 0, 0)
    tab.location = tl + tn * 0.0035
    flap = bc.join_objs('part_fuel_flap', [objs['_flap_mesh'], keep(tab)])
    objs['_flap_mesh'] = flap
    pivot('fuel_flap', Vector((fl.x - 0.004, fy + fr - 0.004, fz)), (0, 0, 1), 85, col, [flap],
          {"name_tr": "Yakıt depo kapağı"})

    # ---------- front wipers (LHD tandem, parked on the cowl)
    for tag, x0, length in (('left', -0.40, 0.56), ('right', 0.10, 0.47)):
        yb = L.hood_rear_y(x0) - 0.035
        p0 = surf.top(x0, yb)[0] + Vector((0, 0, 0.018))
        bp = []
        for k in range(5):
            xx = x0 + 0.06 + length * k / 4
            yy = 1.078 - 0.42 * xx * xx - 0.03
            bp.append(surf.top(xx, yy)[0] + Vector((0, 0, 0.012)))
        arm = keep(tube(f'wiper_front_arm_{tag}', [p0, bp[2] + Vector((0, 0, 0.008))], 0.006, 'black_plastic', col, res=6))
        bl = keep(tube(f'wiper_front_blade_{tag}', bp, 0.007, 'rubber', col, res=6))
        sp = keep(cyl(f'wiper_spindle_{tag}', 0.014, 0.03, p0 - Vector((0, 0, 0.01)), 'black_plastic', col, verts=16))
        w = empty(f'part_wiper_front_{tag}', p0, col)
        w["axis"] = [0.0, -0.44, -0.898]; w["sweep_deg"] = 85 if tag == 'left' else 95
        for o in (arm, bl, sp):
            parent(o, w)

    # ---------- roof rails (photo 4606/4609: black)
    for sgn, sd in ((1, 'right'), (-1, 'left')):
        xr = sgn * 0.470
        ys = [0.30, 0.26] + [0.18 - i * 0.16 for i in range(13)] + [-1.86, -1.90]
        pts = []
        for y in ys:
            z = surf.top(xr, y)[0].z
            lift = 0.010 if y in (0.30, -1.90) else 0.050
            pts.append(Vector((xr, y, z + lift)))
        rail = keep(tube(f'rail_bar_{sd}', pts, 0.014, 'rail_anthracite', col, res=10))   # koyu antrasit (foto 4606)
        feet = []
        for y in (0.27, -0.80, -1.87):
            z = surf.top(xr, y)[0].z
            feet.append(keep(box(f'rail_foot_{sd}_{len(feet)}', (0.032, 0.10, 0.05), (xr, y, z + 0.022),
                                 'rail_anthracite', col, bevel=0.010)))
        bc.join_objs(f'part_roof_rail_{sd}', [rail] + feet)

    # ---------- antenna (photo 4609: roof rear centre, short mast)
    az = surf.top(0, -1.74)[0].z
    base = box('antenna_base', (0.04, 0.08, 0.03), (0, -1.74, az + 0.012), 'black_plastic', col, bevel=0.01)
    mast = cyl_between('antenna_mast', (0, -1.74, az + 0.02), (0, -1.86, az + 0.33), 0.003, 'black_plastic', col, verts=8)
    bc.join_objs('part_antenna', [base, mast])

    # ---------- front plate
    px, pz, pw, ph = L.FRONT_PLATE
    fy0 = surf.front(0, pz)[0].y
    fp = box('part_plate_front_base', (pw, 0.003, ph), (0, fy0 + 0.004, pz), 'plate_white', col, bevel=0.003)
    ft = text_mesh('plate_text_front', 'B 600CLJ', 0.075, col, 'black_plastic', extrude=0.0008)
    orient(ft, (-1, 0, 0), (0, 0, 1), (-0.018, fy0 + 0.0065, pz - 0.002))
    feu = box('plate_eu_front', (0.04, 0.002, ph - 0.008), (pw / 2 - 0.024, fy0 + 0.0062, pz), 'plate_blue', col)
    bc.join_objs('part_plate_front', [fp, ft, feu])

    # ---------- wheels, brakes, wheelhouse liners
    for tag, x, y, front in (('fl', -L.TRACK_F / 2, L.AXLE_F, True), ('fr', L.TRACK_F / 2, L.AXLE_F, True),
                             ('rl', -L.TRACK_R / 2, L.AXLE_R, False), ('rr', L.TRACK_R / 2, L.AXLE_R, False)):
        wheel(tag, x, y, col, front)
        wheelhouse(f'part_wheelhouse_{tag}', y, 1 if x > 0 else -1, surf, col)

    # ---------- exhaust tail pipe (denetim 08 D36, foto 4609): sol arka, tamponun altından görünen düz boru ucu.
    # engine.glb egzozu katalizörde (y≈0,42) bitiyor; arka susturucu ve ara boru modelde yok, yalnız görünen uç burada.
    # uç merkezi foto 4609 pikselinden geri izdüşüm: x≈-0,41, y≈-2,04, z≈0,24 (tamponun alt kenarının altında)
    p0, p1 = Vector((-0.400, -1.80, 0.258)), Vector((-0.413, -2.040, 0.237))
    dv = (p1 - p0).normalized()
    pipe = cyl_between('exhaust_tip_pipe', p0, p1, 0.0235, 'exhaust_tip_steel', col, verts=24)
    inner = cyl_between('exhaust_tip_inner', p1 - dv * 0.012, p1 + dv * 0.0004, 0.0200, 'black_plastic', col, verts=24)
    keep(bc.join_objs('part_exhaust_tail_pipe', [pipe, inner]))

    # ---------- anchors (Agent E circuits)
    for sgn, sd in ((1, 'right'), (-1, 'left')):
        lamp_o = bpy.data.objects.get(f'part_tail_lamp_{sd}')
        for port, z in (('brake', 0.93), ('indicator', 0.82), ('reverse', 0.745), ('tail', 0.66), ('fog', 0.625),
                        ('gnd', 0.70)):
            loc = surf.back(sgn * 0.70, z)[0] or Vector((sgn * 0.70, -2.06, z))
            a = anchor('tail_lamp_' + sd, port, loc + Vector((0, 0.06, 0)), col)
            if lamp_o:
                parent(a, lamp_o)
        a = anchor('plate_lamp_' + sd, 'bulb', Vector((sgn * 0.14, sy + 0.006, hz_ - 0.020)), col)
        parent(a, bpy.data.objects['tailgate'])
        ry, rz = L.REPEATER[0], L.REPEATER[1]
        loc = surf.side(sgn, ry, rz)[0]
        anchor('side_repeater_' + sd, 'bulb', loc - Vector((sgn * 0.02, 0, 0)), col)
    a = anchor('brake_lamp_high', 'bulb', Vector((0, lc.y + 0.065, 1.352)), col)
    parent(a, bpy.data.objects['tailgate'])
    for d, (yy, sgn) in {'door_fl': (0.35, -1), 'door_fr': (0.35, 1)}.items():   # rear windows are manual (user)
        loc = surf.side(sgn, yy, 0.75)[0]
        a = anchor(d, 'window_motor', loc - Vector((sgn * 0.05, 0, 0)), col)
        parent(a, bpy.data.objects[d])
    return PIVOTS

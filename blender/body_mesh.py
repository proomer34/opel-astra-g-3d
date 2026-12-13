"""Astra G body skin: samples body_shape.F along capsule rays -> closed quad mesh (both halves)."""
import numpy as np
import body_shape as B


def _frame():
    A = B.AX_F - B.AX_R
    L = np.linalg.norm(A); A = A / L
    N = np.array([0.0, -A[2], A[1]]); N /= np.linalg.norm(N)
    return A, N, L


def _dirs(theta):
    A, N, L = _frame()
    X = np.array([1.0, 0, 0])
    return np.cos(theta)[:, None] * X + np.sin(theta)[:, None] * N


def ring_rays(s, theta):
    """s: ring parameter in [0, L + pi] (rear cap alpha 0..pi/2, cylinder, front cap). Returns O, D (n_s, n_t, 3)."""
    A, N, L = _frame()
    q = _dirs(theta)                               # (nt,3) perpendicular dirs
    O = np.zeros((len(s), len(theta), 3)); D = np.zeros_like(O)
    for i, si in enumerate(s):
        if si < np.pi / 2:                         # rear cap
            a = si
            O[i] = B.AX_R; D[i] = np.cos(a) * (-A) + np.sin(a) * q
        elif si <= np.pi / 2 + L:
            O[i] = B.AX_R + A * (si - np.pi / 2); D[i] = q
        else:
            a = np.pi / 2 + L + np.pi / 2 - si          # front cap: pi/2 -> 0
            O[i] = B.AX_F; D[i] = np.cos(a) * A + np.sin(a) * q
    return O, D


def _resample(param, pts, target, weights=None):
    """choose parameter values giving ~uniform spacing (max over several polylines)."""
    seg = np.zeros(len(param) - 1)
    for p in pts:
        seg = np.maximum(seg, np.linalg.norm(np.diff(p, axis=0), axis=1))
    if weights is not None:
        seg = seg * weights
    cum = np.concatenate([[0], np.cumsum(seg)])
    n = max(int(np.ceil(cum[-1] / target)), 4)
    return np.interp(np.linspace(0, cum[-1], n + 1), cum, param)


def sample(target=0.014):
    A, N, L = _frame()
    stot = L + np.pi
    # theta table from a few representative stations
    th_f = np.linspace(-np.pi / 2, np.pi / 2, 721)
    probe_s = [np.pi / 2 + L * f for f in (0.15, 0.5, 0.8)]
    O, D = ring_rays(np.array(probe_s), th_f)
    P = B.raycast(O, D)
    w = np.where(th_f < -0.9, 0.35, 1.0)[:-1]      # underside coarser
    theta = _resample(th_f, list(P), target, w)
    # ring table: probe meridians
    s_f = np.linspace(0, stot, 1601)
    O, D = ring_rays(s_f, np.array([-0.3, 0.0, 0.35, 0.8, np.pi / 2 - 0.02]))
    P = B.raycast(O, D)
    s = _resample(s_f, [P[:, j] for j in range(P.shape[1])], target)
    O, D = ring_rays(s, theta)
    P = B.raycast(O, D)                            # (ns, nt, 3), x >= 0
    return P


def full_grid(P):
    """mirror the half grid (theta -90..90) into closed rings (x>=0 then x<0)."""
    half = P
    mir = P[:, -2:0:-1].copy(); mir[..., 0] *= -1
    return np.concatenate([half, mir], axis=1)    # (ns, 2nt-2, 3)


def build_object(name, target=0.014, col=None):
    import bpy
    P = full_grid(sample(target))
    ns, nr, _ = P.shape
    P[:, :, 0] = np.where(np.abs(P[:, :, 0]) < 1e-7, 0.0, P[:, :, 0])
    verts = P.reshape(-1, 3)
    idx = np.arange(ns * nr).reshape(ns, nr)
    a = idx[:-1, :]; b = np.roll(idx[:-1, :], -1, 1); c = np.roll(idx[1:, :], -1, 1); d = idx[1:, :]
    faces = np.stack([a, d, c, b], -1).reshape(-1, 4)    # outward orientation checked below
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(faces.size); me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, faces.size, 4))
    me.polygons.foreach_set('loop_total', np.full(len(faces), 4))
    me.update(calc_edges=True)
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-6)
    bm.normal_update()
    # make normals point outward: test a face on the roof
    out = sum(1 for f in bm.faces if f.calc_center_median().z > 1.3 and f.normal.z > 0)
    inn = sum(1 for f in bm.faces if f.calc_center_median().z > 1.3 and f.normal.z < 0)
    if inn > out:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me); bm.free()
    return ob

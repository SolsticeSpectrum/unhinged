"""Tiny dependency-light mesh kit (numpy only) for building BLAME prefabs.

Conventions
-----------
* Authoring space: Z-up (same as Source/Hammer), units = metres.
* 1 metre = 50 Hammer units  ->  a 40 m cell = 2000 HU, 5x5 cells = 1 InfMap chunk (10000 HU).
* A Mesh is a list of (material_name, V[N,3], F[M,3]) parts.  Everything is flat shaded
  (hard-surface), so exporters un-weld per face.
"""
import math
import numpy as np

HU_PER_M = 50.0


class Mesh:
    def __init__(self):
        self.parts = []  # (mat, V, F)

    # ---- construction -------------------------------------------------
    def add(self, mat, V, F):
        V = np.asarray(V, dtype=np.float64).reshape(-1, 3)
        F = np.asarray(F, dtype=np.int64).reshape(-1, 3)
        if len(F):
            self.parts.append((mat, V, F))
        return self

    def merge(self, other):
        self.parts.extend(other.parts)
        return self

    def copy(self):
        m = Mesh()
        m.parts = [(a, v.copy(), f.copy()) for a, v, f in self.parts]
        return m

    # ---- transforms ---------------------------------------------------
    def xform(self, M):
        """Apply 4x4 matrix. Flips winding if determinant is negative."""
        M = np.asarray(M, dtype=np.float64)
        flip = np.linalg.det(M[:3, :3]) < 0
        out = Mesh()
        for mat, V, F in self.parts:
            V2 = V @ M[:3, :3].T + M[:3, 3]
            out.parts.append((mat, V2, F[:, ::-1].copy() if flip else F.copy()))
        return out

    def translate(self, x=0, y=0, z=0):
        return self.xform(translation(x, y, z))

    def rotate(self, axis, deg):
        return self.xform(rotation(axis, deg))

    def scale(self, sx, sy=None, sz=None):
        sy = sx if sy is None else sy
        sz = sx if sz is None else sz
        return self.xform(np.diag([sx, sy, sz, 1.0]))

    def mirror(self, axis):
        s = [1, 1, 1, 1]
        s["xyz".index(axis)] = -1
        return self.xform(np.diag(s))

    # ---- stats --------------------------------------------------------
    def tri_count(self):
        return int(sum(len(F) for _, _, F in self.parts))

    def bounds(self):
        allv = np.concatenate([V for _, V, _ in self.parts])
        return allv.min(0), allv.max(0)

    def materials(self):
        return sorted({m for m, _, _ in self.parts})


def translation(x, y, z):
    M = np.eye(4)
    M[:3, 3] = [x, y, z]
    return M


def rotation(axis, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    if axis == "z":
        M[:2, :2] = [[c, -s], [s, c]]
    elif axis == "x":
        M[1:3, 1:3] = [[c, -s], [s, c]]
    elif axis == "y":
        M[0, 0], M[0, 2], M[2, 0], M[2, 2] = c, s, -s, c
    return M


# ---------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------
_BOX_F = np.array([
    [0, 2, 1], [0, 3, 2],  # -z
    [4, 5, 6], [4, 6, 7],  # +z
    [0, 1, 5], [0, 5, 4],  # -y
    [2, 3, 7], [2, 7, 6],  # +y
    [1, 2, 6], [1, 6, 5],  # +x
    [3, 0, 4], [3, 4, 7],  # -x
])


def box(lo, hi, mat):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    V = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
         [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]
    return Mesh().add(mat, V, _BOX_F)


def cbox(c, size, mat):
    c = np.asarray(c, float)
    h = np.asarray(size, float) / 2
    return box(c - h, c + h, mat)


def _basis(axis):
    axis = np.asarray(axis, float)
    axis = axis / np.linalg.norm(axis)
    ref = np.array([0, 0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(axis, ref)
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    return u, v, axis


def ring_pts(c, axis, r, seg, phase=0.0):
    u, v, _ = _basis(axis)
    c = np.asarray(c, float)
    ang = np.linspace(0, 2 * math.pi, seg, endpoint=False) + phase
    return c + r * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v)


def loft(sections, mat, cap0=True, cap1=True, closed=True):
    """sections: list of (n,3) arrays with identical n. Connects consecutive rings."""
    S = [np.asarray(s, float) for s in sections]
    n = len(S[0])
    V = np.concatenate(S)
    F = []
    for i in range(len(S) - 1):
        a, b = i * n, (i + 1) * n
        rng = range(n) if closed else range(n - 1)
        for j in rng:
            j2 = (j + 1) % n
            F += [[a + j, a + j2, b + j2], [a + j, b + j2, b + j]]
    k = len(S)
    if closed:
        for idx, flag, rev in ((0, cap0, True), (k - 1, cap1, False)):
            if flag:
                base = idx * n
                cidx = len(V)
                V = np.vstack([V, S[idx].mean(0)])
                for j in range(n):
                    j2 = (j + 1) % n
                    F.append([cidx, base + j2, base + j] if rev else [cidx, base + j, base + j2])
    return Mesh().add(mat, V, F)


def cyl(p0, p1, r0, r1=None, seg=16, mat="metal", caps=True, phase=0.0):
    r1 = r0 if r1 is None else r1
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    ax = p1 - p0
    return loft([ring_pts(p0, ax, r0, seg, phase), ring_pts(p1, ax, r1, seg, phase)],
                mat, caps, caps)


def tube(p0, p1, r_out, r_in, seg=24, mat="metal"):
    """Hollow cylinder (open ends show the wall thickness)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    ax = p1 - p0
    o0, o1 = ring_pts(p0, ax, r_out, seg), ring_pts(p1, ax, r_out, seg)
    i0, i1 = ring_pts(p0, ax, r_in, seg), ring_pts(p1, ax, r_in, seg)
    V = np.concatenate([o0, o1, i0, i1])
    F = []
    for j in range(seg):
        j2 = (j + 1) % seg
        O0, O1, I0, I1 = j, seg + j, 2 * seg + j, 3 * seg + j
        O0b, O1b, I0b, I1b = j2, seg + j2, 2 * seg + j2, 3 * seg + j2
        F += [[O0, O0b, O1b], [O0, O1b, O1]]          # outside
        F += [[I0, I1b, I0b], [I0, I1, I1b]]          # inside (flipped)
        F += [[O0, I0b, I0], [O0, O0b, I0b]]          # cap 0
        F += [[O1, I1, I1b], [O1, I1b, O1b]]          # cap 1
    return Mesh().add(mat, V, F)


def lathe(profile, seg, mat, axis_z=True):
    """profile: [(r, z), ...] revolved about Z. Closed to the axis if r==0 at ends."""
    rings = []
    for r, z in profile:
        ang = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        rings.append(np.stack([r * np.cos(ang), r * np.sin(ang), np.full(seg, z)], 1))
    return loft(rings, mat, cap0=profile[0][0] > 1e-6, cap1=profile[-1][0] > 1e-6)


def prism(poly2d, z0, z1, mat):
    """Extrude a CONVEX 2D polygon (CCW) between z0 and z1."""
    P = np.asarray(poly2d, float)
    n = len(P)
    bot = np.c_[P, np.full(n, z0)]
    top = np.c_[P, np.full(n, z1)]
    V = np.vstack([bot, top])
    F = []
    for j in range(n):
        j2 = (j + 1) % n
        F += [[j, j2, n + j2], [j, n + j2, n + j]]
    for j in range(1, n - 1):
        F.append([0, j + 1, j])           # bottom
        F.append([n, n + j, n + j + 1])   # top
    return Mesh().add(mat, V, F)


def extrude_profile(poly2d, y0, y1, mat):
    """Extrude a SIMPLE (possibly concave) polygon in the XZ plane along Y. Ear-clip caps."""
    P = np.asarray(poly2d, float)
    n = len(P)
    tris = _ear_clip(P)
    V = np.vstack([np.c_[P[:, 0], np.full(n, y0), P[:, 1]],
                   np.c_[P[:, 0], np.full(n, y1), P[:, 1]]])
    F = []
    for j in range(n):
        j2 = (j + 1) % n
        F += [[j, n + j2, j2], [j, n + j, n + j2]]
    for a, b, c in tris:
        F.append([a, c, b])                      # y0 cap (faces -y)
        F.append([n + a, n + b, n + c])          # y1 cap (faces +y)
    return Mesh().add(mat, V, F)


def _ear_clip(P):
    n = len(P)
    area = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n))
    idx = list(range(n))
    if area < 0:
        idx.reverse()
    out = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= -1e-12 and cross(b, c, p) >= -1e-12 and cross(c, a, p) >= -1e-12

    guard = 0
    while len(idx) > 3 and guard < 100000:
        guard += 1
        ok = False
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cross(P[a], P[b], P[c]) <= 1e-12:
                continue
            if any(inside(P[p], P[a], P[b], P[c]) for p in idx if p not in (a, b, c)):
                continue
            out.append((a, b, c))
            idx.pop(k)
            ok = True
            break
        if not ok:
            break
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


# ---------------------------------------------------------------------
# sweeps (pipes)
# ---------------------------------------------------------------------
def fillet_path(pts, radius, steps=6):
    """Round the corners of a polyline with circular arcs. Returns dense point list."""
    pts = [np.asarray(p, float) for p in pts]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        d0, d1 = a - b, c - b
        l0, l1 = np.linalg.norm(d0), np.linalg.norm(d1)
        d0n, d1n = d0 / l0, d1 / l1
        ang = math.acos(np.clip(np.dot(d0n, d1n), -1, 1))
        if ang > math.pi - 1e-4:        # straight through
            out.append(b)
            continue
        t = min(radius / math.tan(ang / 2), l0 * 0.5, l1 * 0.5)
        p0, p1 = b + d0n * t, b + d1n * t
        for s in range(steps + 1):
            u = s / steps                # quadratic bezier approximates the arc
            out.append((1 - u) ** 2 * p0 + 2 * u * (1 - u) * b + u * u * p1)
    out.append(pts[-1])
    return out


def sweep_circle(path, r, seg=12, mat="pipe", caps=True):
    path = [np.asarray(p, float) for p in path]
    rings = []
    prev_u = None
    for i, p in enumerate(path):
        if i == 0:
            t = path[1] - path[0]
        elif i == len(path) - 1:
            t = path[-1] - path[-2]
        else:
            t = path[i + 1] - path[i - 1]
        t = t / np.linalg.norm(t)
        if prev_u is None:
            u, _, _ = _basis(t)
        else:
            u = prev_u - np.dot(prev_u, t) * t     # parallel transport
            u /= np.linalg.norm(u)
        v = np.cross(t, u)
        prev_u = u
        ang = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        rings.append(p + r * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v))
    return loft(rings, mat, caps, caps)

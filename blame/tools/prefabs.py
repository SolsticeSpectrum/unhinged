"""BLAME megastructure prefab kit.

Every *kit* prefab fills one 40 m cell (x,y in [-20,20], z in [0,40]).  Where a prefab touches
a cell face it must reproduce that face's SOCKET profile exactly - that is what makes any two
prefabs with equal sockets snap together seamlessly.  Variants of one family (different seeds)
share their sockets, so procedural variation is free to change everything *except* the seam.
"""
import math
import numpy as np
from meshlib import (Mesh, box, cbox, cyl, tube, lathe, loft, prism, extrude_profile,
                     sweep_circle, fillet_path, ring_pts)

CELL = 40.0
H = CELL / 2
FACES = ["+x", "-x", "+y", "-y", "+z", "-z"]

# ---------------------------------------------------------------------------------------
# SOCKET PROFILES.  profile(face) -> (a_lo, a_hi, b_lo, b_hi) in the face plane, or None=open.
#   side faces (+-x / +-y): a = lateral coordinate (y for +-x faces, x for +-y faces), b = z
#   vertical faces (+-z):   a = x, b = y
# ---------------------------------------------------------------------------------------
SOCKETS = {
    # 8x8 m square column through top/bottom
    "column":     lambda f: (-4, 4, -4, 4) if f[1] == "z" else None,
    # 6 m wide walkway + truss, deck top at z=10
    "bridge":     lambda f: (-3.1, 3.1, 6.0, 11.25) if f[1] in "xy" else None,
    # three parallel pipes (r 1.5 / 2.5 / 1.5 at lateral -6/0/+6), axis height z=30
    "pipe3":      lambda f: (-7.5, 7.5, 27.5, 32.5) if f[1] in "xy" else None,
    # four vertical pipes r=1.5 at (+-14,+-14)
    "vpipe":      lambda f: (-15.5, 15.5, -15.5, 15.5) if f[1] == "z" else None,
    # 2 m armoured wall plate, normal along Y (spans x and z)
    "wall_ny":    lambda f: ((-1, 1, 0, 40) if f[0] in "+-" and f[1] == "x" else
                             (-20, 20, -1, 1) if f[1] == "z" else None),
    # same plate rotated 90 degrees: normal along X
    "wall_nx":    lambda f: ((-1, 1, 0, 40) if f[1] == "y" else
                             (-1, 1, -20, 20) if f[1] == "z" else None),
    # spiral stair well, radius 8 m, step phase continuous across the seam
    "spiral":     lambda f: (-8, 8, -8, 8) if f[1] == "z" else None,
    # floor deck edge: full width, z 2.5..5.0
    "floor_edge": lambda f: (-20, 20, 2.5, 5.0) if f[1] in "xy" else None,
}
ROT_SWAP = {"wall_ny": "wall_nx", "wall_nx": "wall_ny"}
_ROT_FACE = {"+x": "+y", "+y": "-x", "-x": "-y", "-y": "+x", "+z": "+z", "-z": "-z"}


def rotate_sockets(sock, k):
    for _ in range(k % 4):
        new = {}
        for f, s in sock.items():
            new[_ROT_FACE[f]] = ROT_SWAP.get(s, s) if s else s
        sock = new
    return sock


def open_sockets(**kw):
    s = {f: None for f in FACES}
    s.update({k.replace("p", "+").replace("m", "-"): v for k, v in kw.items()})
    return s


def S(**faces):
    """S(px='bridge', mx='bridge') -> socket dict"""
    return open_sockets(**faces)


# ---------------------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------------------
def beam(p0, p1, s, mat="metal"):
    """Square-section beam of side s between two points."""
    return cyl(p0, p1, s / math.sqrt(2), seg=4, mat=mat, caps=True, phase=math.pi / 4)


def flange(c, axis, r, thick=0.5, mat="metal_dark", seg=16):
    c = np.asarray(c, float)
    ax = np.asarray(axis, float)
    ax = ax / np.linalg.norm(ax)
    return cyl(c - ax * thick / 2, c + ax * thick / 2, r, seg=seg, mat=mat)


def valve_wheel(c, axis, r=1.0, mat="hazard"):
    c = np.asarray(c, float)
    ax = np.asarray(axis, float)
    ax = ax / np.linalg.norm(ax)
    m = Mesh()
    m.merge(tube(c - ax * .1, c + ax * .1, r, r * .8, seg=14, mat=mat))
    m.merge(cyl(c - ax * .6, c + ax * .1, .18, seg=8, mat="metal_dark"))
    u = np.cross(ax, [0, 0, 1.0] if abs(ax[2]) < .9 else [1.0, 0, 0])
    u /= np.linalg.norm(u)
    m.merge(beam(c - u * r * .9, c + u * r * .9, .12, mat))
    v = np.cross(ax, u)
    m.merge(beam(c - v * r * .9, c + v * r * .9, .12, mat))
    return m


def grille(lo, hi, axis, n, mat_frame="metal_dark", mat_slat="metal"):
    """Vent grille: frame + n slats. axis in 'x','y','z' is the thin direction."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    m = Mesh()
    ia = "xyz".index(axis)
    other = [i for i in range(3) if i != ia]
    # frame (backplate)
    bp_lo, bp_hi = lo.copy(), hi.copy()
    bp_hi[ia] = lo[ia] + (hi[ia] - lo[ia]) * .35
    m.merge(box(bp_lo, bp_hi, mat_frame))
    j = other[1] if axis != "z" else other[1]
    span = hi[j] - lo[j]
    for k in range(n):
        s_lo, s_hi = lo.copy(), hi.copy()
        s_lo[j] = lo[j] + span * (k + .15) / n
        s_hi[j] = lo[j] + span * (k + .55) / n
        s_lo[ia] = lo[ia] + (hi[ia] - lo[ia]) * .3
        m.merge(box(s_lo, s_hi, mat_slat))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 1: column shaft  (sockets: column top & bottom)
# ---------------------------------------------------------------------------------------
def column_shaft(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    m.merge(box((-3.6, -3.6, 0), (3.6, 3.6, 40), "concrete"))
    for z in (0, 39):                              # end collars touch the seam planes
        m.merge(box((-4, -4, z), (4, 4, z + 1), "metal_dark"))
    for z in (8, 16, 24, 32):                      # structural bands
        m.merge(box((-4, -4, z), (4, 4, z + 0.9), "metal"))
        for sx in (-1, 1):                         # corner rivet blocks
            for sy in (-1, 1):
                m.merge(cbox((sx * 3.7, sy * 3.7, z + 1.3), (.6, .6, .5), "metal_dark"))
    # recessed panel lines + glow strips on the 4 faces
    for ang in (0, 90, 180, 270):
        face = Mesh()
        for z0 in range(2, 38, 8):
            face.merge(box((-2.6, 3.55, z0 + 1.0), (2.6, 3.8, z0 + 5.0), "concrete_light"))
            if rng.random() < .6:
                face.merge(box((-0.2, 3.8, z0 + 1.4), (0.2, 3.9, z0 + 4.6), "glow"))
        m.merge(face.rotate("z", ang))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 2: bridge span (family) (sockets: bridge on +x/-x)
# ---------------------------------------------------------------------------------------
def bridge_span(seed=0, variant=None):
    rng = np.random.default_rng(seed)
    variant = int(rng.integers(0, 4)) if variant is None else variant
    m = Mesh()
    # deck
    m.merge(box((-20, -3.0, 9.0), (20, 3.0, 10.0), "metal_dark"))
    m.merge(box((-20, -2.6, 10.0), (20, -2.3, 10.06), "hazard"))
    m.merge(box((-20, 2.3, 10.0), (20, 2.6, 10.06), "hazard"))
    for x in np.arange(-18, 18.1, 4):              # guide lights
        m.merge(box((x - .6, -.08, 10.0), (x + .6, .08, 10.06), "glow"))
    # cross joists under deck
    for x in np.arange(-18, 18.1, 4):
        m.merge(box((x - .2, -2.95, 8.4), (x + .2, 2.95, 9.0), "metal"))
    # side trusses
    zb, zt = 6.25, 11.0
    xs = np.linspace(-19.4, 19.4, 11)
    for sy in (-2.85, 2.85):
        m.merge(beam((-20, sy, zb), (20, sy, zb), .5, "metal"))
        m.merge(beam((-20, sy, zt), (20, sy, zt), .5, "metal"))
        if variant == 3:                           # plate girder with lit portholes
            m.merge(box((-20, sy - .1, zb), (20, sy + .1, zt), "metal"))
            for x in xs[1:-1]:
                if rng.random() < .55:
                    m.merge(box((x - .5, sy - .13 if sy < 0 else sy + .08, 8.0),
                                (x + .5, sy - .08 if sy < 0 else sy + .13, 9.0), "glow"))
            continue
        for i, x in enumerate(xs):
            m.merge(beam((x, sy, zb), (x, sy, zt), .3 if variant != 2 else .5, "metal"))
            if i < len(xs) - 1 and variant in (0, 1):
                a, b = ((x, sy, zb), (xs[i + 1], sy, zt)) if (i % 2 == 0 or variant == 1) else \
                       ((x, sy, zt), (xs[i + 1], sy, zb))
                m.merge(beam(a, b, .25, "metal"))
                if variant == 1:
                    m.merge(beam((x, sy, zt), (xs[i + 1], sy, zb), .25, "metal"))
    # top cross ties
    for x in xs[1:-1:2]:
        m.merge(beam((x, -2.85, zt), (x, 2.85, zt), .2, "metal_dark"))
    # under-deck conduits
    if rng.random() < .8:
        for sy in (-1.2, 1.2):
            m.merge(cyl((-17, sy, 7.6), (17, sy, 7.6), .35, seg=8, mat="pipe"))
    # lamp posts
    for x in rng.choice(xs[2:-2], 2, replace=False):
        m.merge(cbox((x, 0, 12.0), (.2, .2, 2.0), "metal_dark").translate(0, 2.85, -0.0))
        m.merge(box((x - .4, 2.45, 12.8), (x + .4, 3.25, 13.0), "glow"))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 3: pipe bundle running along X (sockets: pipe3 on +x/-x)
# ---------------------------------------------------------------------------------------
PIPE_LAT = (-6.0, 0.0, 6.0)
PIPE_R = (1.5, 2.5, 1.5)
PIPE_Z = 30.0


def pipe_run_x(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    for lat, r in zip(PIPE_LAT, PIPE_R):
        mat = "pipe" if rng.random() < .75 else "rust"
        m.merge(cyl((-20, lat, PIPE_Z), (20, lat, PIPE_Z), r, seg=18, mat=mat))
        for x in rng.choice(np.arange(-14, 15, 4), 3, replace=False):
            m.merge(flange((x, lat, PIPE_Z), (1, 0, 0), r + .45, .7))
        if rng.random() < .5:                      # hazard band
            x = float(rng.uniform(-12, 12))
            m.merge(cyl((x, lat, PIPE_Z), (x + 1.2, lat, PIPE_Z), r + .08, seg=18, mat="hazard"))
    # support gantry every 10 m: girder + saddles + hangers
    for x in (-10, 10):
        m.merge(box((x - .4, -9.5, 24.6), (x + .4, 9.5, 25.4), "metal"))
        for lat, r in zip(PIPE_LAT, PIPE_R):
            m.merge(cbox((x, lat, PIPE_Z - r - .3), (1.2, r * 1.2, .8), "metal_dark"))
            m.merge(beam((x, lat, 25.4), (x, lat, PIPE_Z - r - .7), .35, "metal"))
        for sy in (-8.5, 8.5):
            m.merge(beam((x, sy, 25.0), (x, sy * .75, 36.0), .3, "metal"))
        m.merge(box((x - .4, -7, 35.8), (x + .4, 7, 36.4), "metal_dark"))
    # valve + side conduits
    lat_v = PIPE_LAT[int(rng.integers(0, 3))]
    r_v = PIPE_R[PIPE_LAT.index(lat_v)]
    xv = float(rng.uniform(-6, 6))
    m.merge(cyl((xv, lat_v, PIPE_Z + r_v), (xv, lat_v, PIPE_Z + r_v + 2.0), .5, seg=10, mat="metal_dark"))
    m.merge(valve_wheel((xv, lat_v, PIPE_Z + r_v + 2.3), (0, 0, 1), 1.0))
    for sy in (-9.5, 9.5):
        if rng.random() < .8:
            m.merge(cyl((-15, sy, 29.0), (15, sy, 29.0), .4, seg=8, mat="pipe"))
    # status lights
    for x in np.arange(-16, 16.1, 8):
        m.merge(box((x - .25, -7.55, 29.8), (x + .25, -7.5, 30.2), "glow"))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 4: vertical pipe bank (sockets: vpipe on +z/-z)
# ---------------------------------------------------------------------------------------
def pipe_run_z(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    pts = [(-14, -14), (14, -14), (14, 14), (-14, 14)]
    for (x, y) in pts:
        m.merge(cyl((x, y, 0), (x, y, 40), 1.5, seg=16, mat="pipe" if rng.random() < .7 else "rust"))
        for z in (6, 14, 26, 34):
            m.merge(flange((x, y, z + rng.uniform(-1, 1)), (0, 0, 1), 2.0, .7))
    for z in (10, 30):                              # ring braces tie the four pipes
        for a, b in zip(pts, pts[1:] + pts[:1]):
            m.merge(beam((a[0], a[1], z), (b[0], b[1], z), .5, "metal"))
        m.merge(beam((-14, -14, z), (14, 14, z), .3, "metal_dark"))
        m.merge(beam((14, -14, z), (-14, 14, z), .3, "metal_dark"))
    zc = float(rng.uniform(16, 24))
    m.merge(cyl((-14, -14, zc + 1.5), (-14, -14, zc + 3.5), .6, seg=10, mat="metal_dark"))
    m.merge(valve_wheel((-14, -14, zc + 3.9), (0, 0, 1), 1.1))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 5: pipe corner (sockets: pipe3 on -x and +y)
# ---------------------------------------------------------------------------------------
def pipe_corner(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    for lat, r in zip(PIPE_LAT, PIPE_R):
        turn_x = -lat                                # outer pipe takes the outer arc
        path = [(-20, lat, PIPE_Z), (turn_x, lat, PIPE_Z), (turn_x, 20, PIPE_Z)]
        m.merge(sweep_circle(fillet_path(path, 5.0 + r, steps=8), r, seg=18, mat="pipe"))
    # corner junction housing: a heavy clamp plate across the three bends
    m.merge(box((-8, -8, 24.5), (8, 8, 25.3), "metal"))
    for sx, sy in ((-8, -8), (8, -8), (-8, 8), (8, 8)):
        m.merge(beam((sx, sy, 25.3), (sx * .7, sy * .7, 30), .3, "metal_dark"))
    m.merge(cyl((0, 0, 32.5), (0, 0, 35), .6, seg=10, mat="metal_dark"))
    m.merge(valve_wheel((0, 0, 35.4), (0, 0, 1), 1.3))
    for x in (-15, ):
        for lat, r in zip(PIPE_LAT, PIPE_R):
            m.merge(flange((x, lat, PIPE_Z), (1, 0, 0), r + .45, .7))
    for y in (15,):
        for lat, r in zip(PIPE_LAT, PIPE_R):
            m.merge(flange((lat, y, PIPE_Z), (0, 1, 0), r + .45, .7))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 6: wall panel family (sockets: wall_ny on +-x and +-z)
# ---------------------------------------------------------------------------------------
def _wall_frame(m):
    """Seam-defining frame shared by every wall-type prefab: a 40x40x2 plate, edges at y=+-1."""
    m.merge(box((-20, -.8, 0), (20, .8, 40), "concrete"))
    for (x0, x1, z0, z1) in ((-20, 20, 0, 1.2), (-20, 20, 38.8, 40), (-20, -18.8, 0, 40), (18.8, 20, 0, 40)):
        m.merge(box((x0, -1, z0), (x1, 1, z1), "metal_dark"))


def wall_panel(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    _wall_frame(m)
    for z in (10, 20, 30):                          # ribs both sides
        m.merge(box((-20, -1, z - .3), (20, 1, z + .3), "metal"))
    for x in (-10, 0, 10):
        m.merge(box((x - .3, -1, 0), (x + .3, 1, 40), "metal"))
    # greebles per bay (4x4 bays of 10 m)
    for bx in range(4):
        for bz in range(4):
            cx, cz = -15 + bx * 10, 5 + bz * 10
            side = 1 if rng.random() < .5 else -1
            kind = rng.choice(["vent", "slit", "hatch", "none", "none"])
            if kind == "vent":
                m.merge(grille((cx - 3, 0.8 if side > 0 else -1.5, cz - 2.5),
                               (cx + 3, 1.5 if side > 0 else -0.8, cz + 2.5), "y", 6))
            elif kind == "slit":
                for k in range(3):
                    y0 = .8 if side > 0 else -1.0
                    m.merge(box((cx - 3 + k * 2.2, y0, cz - 2.5), (cx - 2.4 + k * 2.2, y0 + .2, cz + 2.5), "glow"
                                if rng.random() < .4 else "metal_dark"))
            elif kind == "hatch":
                y0 = .8 if side > 0 else -1.4
                m.merge(box((cx - 2, y0, cz - 2.2), (cx + 2, y0 + .6, cz + 2.2), "metal"))
                m.merge(box((cx - 1.6, y0 + .6, cz - 1.8), (cx + 1.6, y0 + .7, cz + 1.8), "hazard"))
    # conduits running between ribs, kept >=2 m from the seams
    for _ in range(int(rng.integers(1, 4))):
        z = float(rng.choice([5, 15, 25, 35])) + float(rng.uniform(-2, 2))
        side = 1.4 if rng.random() < .5 else -1.4
        m.merge(cyl((-17, side, z), (17, side, z), .35, seg=8, mat="pipe"))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 7: turbine fan in a wall (sockets: wall_ny on +-x and +-z, open +-y so air passes)
# ---------------------------------------------------------------------------------------
def _plate_with_hole(r_hole, zc, y0, y1, seg=16, mat="concrete"):
    ang = np.arange(seg) * 2 * math.pi / seg
    inner = np.stack([r_hole * np.cos(ang), r_hole * np.sin(ang)], 1)
    outer = []
    for a in ang:
        t = H / max(abs(math.cos(a)), abs(math.sin(a)))
        outer.append((t * math.cos(a), t * math.sin(a)))
    outer = np.array(outer)

    def pt(p, y):                      # (u,v) -> (x, y, z) with u=x, v=z about centre zc
        return [p[0], y, p[1] + zc]
    V, F = [], []
    # layout: [inner y0 | inner y1 | outer y0 | outer y1]
    for arr, y in ((inner, y0), (inner, y1), (outer, y0), (outer, y1)):
        V += [pt(p, y) for p in arr]
    I0, I1, O0, O1 = 0, seg, 2 * seg, 3 * seg
    for j in range(seg):
        k = (j + 1) % seg
        F += [[I1 + j, O1 + j, O1 + k], [I1 + j, O1 + k, I1 + k]]     # front ring (+y)
        F += [[I0 + j, I0 + k, O0 + k], [I0 + j, O0 + k, O0 + j]]     # back ring (-y)
        F += [[O0 + j, O0 + k, O1 + k], [O0 + j, O1 + k, O1 + j]]     # outer skirt
        F += [[I0 + j, I1 + k, I0 + k], [I0 + j, I1 + j, I1 + k]]     # bore
    # the plate was built around centre zc; shift so it spans z in [0,40]: outer ring uses +-20 about zc
    return Mesh().add(mat, V, F)


def _fan_rotor(n_blades, r0, r1, pitch_root, pitch_tip, chord_root, chord_tip, thick=.28):
    m = Mesh()
    ks = np.linspace(0, 1, 13)
    sections = []
    for k in ks:
        r = r0 + (r1 - r0) * k
        phi = math.radians(pitch_root + (pitch_tip - pitch_root) * k)
        c = chord_root + (chord_tip - chord_root) * k
        ch = np.array([0, math.cos(phi), math.sin(phi)]) * c / 2
        th = np.array([0, -math.sin(phi), math.cos(phi)]) * thick / 2
        ctr = np.array([r, 0, 0])
        sections.append([ctr - ch - th, ctr + ch - th, ctr + ch + th, ctr - ch + th])
    blade = loft(sections, "metal", True, True)
    # root pad + tip pad
    for i in range(n_blades):
        m.merge(blade.rotate("z", 360.0 * i / n_blades))
    return m


def fan_wall(seed=0):
    rng = np.random.default_rng(seed)
    nb = int(rng.choice([12, 14, 16]))
    m = Mesh()
    zc = 20.0
    plate = _plate_with_hole(15.2, zc, -.8, .8)
    m.merge(plate)
    # plate frame highlight bands on the seam edges (matches wall_panel edges)
    for (x0, x1, z0, z1) in ((-20, 20, 0, 1.2), (-20, 20, 38.8, 40), (-20, -18.8, 0, 40), (18.8, 20, 0, 40)):
        m.merge(box((x0, -1, z0), (x1, 1, z1), "metal_dark"))
    # shroud + bell mouths (axis = Y)
    m.merge(tube((0, -6, zc), (0, 6, zc), 16.0, 15.0, seg=40, mat="metal_dark"))
    m.merge(tube((0, 6, zc), (0, 7.2, zc), 16.8, 15.0, seg=40, mat="metal"))
    m.merge(tube((0, -7.2, zc), (0, -6, zc), 16.8, 15.0, seg=40, mat="metal"))
    for y in (-3.5, 3.5):
        m.merge(tube((0, y - .3, zc), (0, y + .3, zc), 16.4, 15.0, seg=40, mat="hazard" if y > 0 else "metal"))
    # rotor + hub (built on Z axis then laid down onto Y)
    rotor = _fan_rotor(nb, 3.0, 14.8, 62, 24, 3.8, 2.4)
    hub = lathe([(0, -3.2), (3.0, -2.6), (3.4, -1.0), (3.4, 1.4), (2.8, 2.6), (0, 3.4)], 24, "metal_dark")
    spin = Mesh().merge(rotor).merge(hub)
    spin = spin.rotate("z", float(rng.uniform(0, 360)))
    m.merge(spin.rotate("x", 90).translate(0, 0, zc))
    # rear motor housing + stator vanes
    m.merge(cyl((0, -3.0, zc), (0, -9.0, zc), 3.0, 2.2, seg=20, mat="metal").translate(0, 0, 0))
    for i in range(8):                                # stator vanes lie in the XZ plane at y=-6
        vane = box((3.0, -.2, -.5), (15.1, .2, .5), "metal")
        m.merge(vane.rotate("y", 360.0 * i / 8).translate(0, -6.0, zc))
    # front guard: concentric rings + spokes at y=+8
    for r in (5.0, 9.5, 14.0):
        m.merge(tube((0, 7.4, zc), (0, 7.9, zc), r + .25, r - .25, seg=36, mat="metal_dark"))
    for i in range(12):
        a = 360.0 * i / 12
        sp = Mesh().merge(box((1.0, -.25, -.12), (16.4, .25, .12), "metal_dark"))
        m.merge(sp.rotate("y", a).translate(0, 7.65, zc))
    # indicator lamps on plate corners
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.merge(box((sx * 17.4 - .4, 1.0, zc + sz * 17.4 - .4), (sx * 17.4 + .4, 1.25, zc + sz * 17.4 + .4), "glow"))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 8: spiral stair (sockets: spiral on +-z)
# ---------------------------------------------------------------------------------------
def stairs_spiral(seed=0):
    n_steps, per_turn = 112, 28
    riser = 40.0 / n_steps
    dth = 2 * math.pi / per_turn
    m = Mesh()
    m.merge(cyl((0, 0, 0), (0, 0, 40), 2.4, seg=20, mat="concrete"))
    m.merge(cyl((0, 0, 0), (0, 0, 1.0), 2.9, seg=20, mat="metal_dark"))
    m.merge(cyl((0, 0, 39), (0, 0, 40), 2.9, seg=20, mat="metal_dark"))
    for i in range(n_steps):
        a0, a1 = i * dth, (i + 1) * dth
        z0, z1 = i * riser, (i + 1) * riser
        poly = [(2.4 * math.cos(a0), 2.4 * math.sin(a0)), (8.0 * math.cos(a0), 8.0 * math.sin(a0)),
                (8.0 * math.cos((a0 + a1) / 2), 8.0 * math.sin((a0 + a1) / 2)),
                (8.0 * math.cos(a1), 8.0 * math.sin(a1)), (2.4 * math.cos(a1), 2.4 * math.sin(a1))]
        m.merge(prism(poly, z0, z1, "concrete_light" if i % 14 else "hazard"))
    # helical handrail on outer edge, posts every 4 steps
    pts = []
    for i in range(0, n_steps - 6):
        for s in range(2):
            a = (i + s / 2) * dth
            pts.append((7.7 * math.cos(a), 7.7 * math.sin(a), (i + s / 2) * riser + 1.1))
    m.merge(sweep_circle(pts, .12, seg=5, mat="metal"))
    for i in range(0, n_steps - 6, 4):
        a = i * dth
        z = i * riser
        m.merge(beam((7.7 * math.cos(a), 7.7 * math.sin(a), z + riser), (7.7 * math.cos(a), 7.7 * math.sin(a), z + 1.1), .12, "metal"))
    # lit core strips
    for k in range(4):
        a = k * math.pi / 2
        m.merge(box((-.12, 2.35, 2), (.12, 2.5, 38), "glow").rotate("z", math.degrees(a)))
    return m


# ---------------------------------------------------------------------------------------
# PROP: stair flight (not socketed; attach between bridge deck and platforms)
# ---------------------------------------------------------------------------------------
def stairs_flight(rise=12.0, run=16.0, width=4.0, seed=0):
    n = int(round(rise / 0.357))
    dx, dz = run / n, rise / n
    prof = [(0, 0)]
    for i in range(n):
        prof += [(i * dx, (i + 1) * dz), ((i + 1) * dx, (i + 1) * dz)]
    prof += [(run, 0)]
    m = Mesh()
    m.merge(extrude_profile(prof, -width / 2 + .3, width / 2 - .3, "concrete_light"))
    for sy in (-width / 2, width / 2 - .3):         # stringers (slanted plates)
        m.merge(extrude_profile([(0, -.5), (run, -.5), (run, rise + .5), (0, 0.5)], sy, sy + .3, "metal"))
    for sy in (-width / 2 + .15, width / 2 - .15):  # handrails
        m.merge(beam((0, sy, 1.1), (run, sy, rise + 1.1), .14, "metal"))
        for k in range(0, n + 1, 4):
            x, z = k * dx, k * dz
            m.merge(beam((x, sy, z), (x, sy, z + 1.1), .1, "metal"))
    # landings
    m.merge(box((-3, -width / 2, -.4), (0, width / 2, 0.0), "metal_dark"))
    m.merge(box((run, -width / 2, rise - .4), (run + 3, width / 2, rise), "metal_dark"))
    for k in range(0, n, 3):
        m.merge(box((k * dx + .05, -.05, (k + 1) * dz), (k * dx + dx - .05, .05, (k + 1) * dz + .03), "glow"))
    return m


# ---------------------------------------------------------------------------------------
# KIT PREFAB 9: floor deck + props (sockets: floor_edge on +-x, +-y)
# ---------------------------------------------------------------------------------------
def _floor_deck(m):
    m.merge(box((-20, -20, 4.0), (20, 20, 5.0), "metal_dark"))
    for v in (-19.5, 0.0, 19.5):                    # girders under the deck; ends touch the seams
        m.merge(box((-20, v - .5, 2.5), (20, v + .5, 4.0), "metal"))
        m.merge(box((v - .5, -20, 2.5), (v + .5, 20, 4.0), "metal"))
    for e in (-1, 1):                               # hazard lip bands along the edges
        m.merge(box((-20, e * 19.7 - .3, 4.9), (20, e * 19.7 + .3, 5.0), "hazard"))


def floor_slab(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    _floor_deck(m)
    # deck lights + crates + a pump house, kept 2 m clear of the seams
    for _ in range(int(rng.integers(3, 8))):
        x, y = rng.uniform(-16, 16, 2)
        sx, sy, sz = rng.uniform(1.5, 4, 3)
        m.merge(box((x - sx / 2, y - sy / 2, 5), (x + sx / 2, y + sy / 2, 5 + sz), rng.choice(["metal", "rust", "metal_dark"])))
    for i in range(int(rng.integers(2, 5))):
        x, y = rng.uniform(-15, 15, 2)
        m.merge(cyl((x, y, 5), (x, y, 5 + rng.uniform(3, 7)), rng.uniform(1.2, 2.2), seg=14, mat="pipe"))
    for x in np.arange(-16, 16.1, 8):
        m.merge(box((x - .5, -.1, 5), (x + .5, .1, 5.06), "glow"))
    return m


# ---------------------------------------------------------------------------------------
# PROCEDURAL: tower (building on a floor deck; same floor_edge seam as floor_slab)
# ---------------------------------------------------------------------------------------
def proc_tower(seed=0, style=None):
    rng = np.random.default_rng(seed)
    style = style if style is not None else int(rng.integers(0, 3))
    m = Mesh()
    _floor_deck(m)
    z = 5.0
    tiers = int(rng.integers(3, 6))
    w, d = rng.uniform(22, 32, 2)
    cx, cy = rng.uniform(-2, 2, 2)
    max_top = 37.5
    for t in range(tiers):
        h = rng.uniform(6.5, 11)
        if z + h > max_top:
            h = max_top - z
        if h < 2.5:
            break
        m.merge(box((cx - w / 2, cy - d / 2, z), (cx + w / 2, cy + d / 2, z + h), "concrete"))
        # cornice
        m.merge(box((cx - w / 2 - .5, cy - d / 2 - .5, z + h - .6), (cx + w / 2 + .5, cy + d / 2 + .5, z + h), "metal_dark"))
        # pilasters
        np_w = max(2, int(w // 6))
        for k in range(np_w + 1):
            px = cx - w / 2 + k * w / np_w
            for sy in (-1, 1):
                y = cy + sy * d / 2
                y0, y1 = (y, y + .5) if sy > 0 else (y - .5, y)
                m.merge(box((px - .4, y0, z), (px + .4, y1, z + h - .6), "concrete_light"))
        # window bands (dark) with a few lit cells
        rows = max(1, int((h - 2.2) // 2.4))
        for r in range(rows):
            zz = z + 1.2 + r * 2.4
            for sy in (-1, 1):
                y = cy + sy * (d / 2)
                y0, y1 = (y, y + .12) if sy > 0 else (y - .12, y)
                m.merge(box((cx - w / 2 + 1.2, y0, zz), (cx + w / 2 - 1.2, y1, zz + .9), "metal_dark"))
                for _ in range(int(rng.integers(0, 4))):
                    wx = rng.uniform(cx - w / 2 + 2, cx + w / 2 - 3)
                    m.merge(box((wx, y0 - (.02 if sy < 0 else 0), zz + .05), (wx + 1.0, y1 + (.02 if sy > 0 else 0), zz + .85), "glow"))
            for sx in (-1, 1):
                x = cx + sx * (w / 2)
                x0, x1 = (x, x + .12) if sx > 0 else (x - .12, x)
                m.merge(box((x0, cy - d / 2 + 1.2, zz), (x1, cy + d / 2 - 1.2, zz + .9), "metal_dark"))
                for _ in range(int(rng.integers(0, 3))):
                    wy = rng.uniform(cy - d / 2 + 2, cy + d / 2 - 3)
                    m.merge(box((x0 - (.02 if sx < 0 else 0), wy, zz + .05), (x1 + (.02 if sx > 0 else 0), wy + 1.0, zz + .85), "glow"))
        z += h
        w *= rng.uniform(.62, .85)
        d *= rng.uniform(.62, .85)
        if style == 1:                                # offset stepped tiers
            cx += rng.uniform(-2, 2)
            cy += rng.uniform(-2, 2)
    # roof furniture
    for _ in range(int(rng.integers(2, 5))):
        rx, ry = cx + rng.uniform(-w / 2.5, w / 2.5), cy + rng.uniform(-d / 2.5, d / 2.5)
        k = rng.integers(0, 3)
        if k == 0:
            m.merge(box((rx - 1.2, ry - 1.2, z), (rx + 1.2, ry + 1.2, z + rng.uniform(1.2, 2.5)), "metal"))
        elif k == 1:
            m.merge(cyl((rx, ry, z), (rx, ry, z + rng.uniform(1.5, 3)), rng.uniform(.8, 1.4), seg=12, mat="pipe"))
        else:
            h2 = min(rng.uniform(3, 6), 39.5 - z)
            m.merge(cyl((rx, ry, z), (rx, ry, z + h2), .12, seg=6, mat="metal_dark"))
            m.merge(box((rx - .2, ry - .2, z + h2), (rx + .2, ry + .2, z + h2 + .3), "glow"))
    # pipes dropping down one face
    if rng.random() < .7:
        m.merge(cyl((cx + w * 0.0 + 3, cy - d / 2 - .6, 5), (cx + 3, cy - d / 2 - .6, max(z - 8, 12)), .5, seg=8, mat="pipe"))
    return m


# ---------------------------------------------------------------------------------------
# PROCEDURAL: pipe cluster freeform (non-kit, decoration for open cells)
# ---------------------------------------------------------------------------------------
def pipe_tangle(seed=0, n=7):
    rng = np.random.default_rng(seed)
    m = Mesh()
    for i in range(n):
        pts = [np.array([rng.uniform(-15, 15), rng.uniform(-15, 15), rng.uniform(5, 35)])]
        axis = int(rng.integers(0, 3))
        for _ in range(int(rng.integers(3, 6))):
            p = pts[-1].copy()
            axis = (axis + int(rng.integers(1, 3))) % 3
            p[axis] = np.clip(p[axis] + rng.uniform(-14, 14), -17, 17 if axis < 2 else 37)
            if np.linalg.norm(p - pts[-1]) < 3:
                continue
            pts.append(p)
        if len(pts) < 3:
            continue
        r = float(rng.choice([.4, .6, .9, 1.3]))
        m.merge(sweep_circle(fillet_path(pts, r * 3 + 1, 6), r, seg=10, mat="pipe" if rng.random() < .7 else "rust"))
        for p in pts[1:-1]:
            m.merge(cbox(p, (r * 2.6,) * 3, "metal_dark"))
    return m

"""Kit #2: canyons, halls, corridors, enterable buildings, flared pillars, shaft towers.

Reference-driven (monolithic concrete, curved quarter-pipe wall bases, panel seams, thin bridges
and cables across canyons, flared pillars under mega slabs, pale pillared halls with glow cubes,
cylindrical towers of jutting blocks with giant pipes, lit window grids).

All geometry that is walkable/enterable is *real*: windows and doors are true openings in walls
(wall_x builds a wall from boxes around the holes), so players can walk in and look out.
"""
import math
import numpy as np
import prefabs as P
from meshlib import Mesh, box, cbox, cyl, loft, ring_pts, extrude_profile, sweep_circle
from prefabs import beam, S

# --------------------------------------------------------------------------------------------
# sockets (profile -> list of rects (a0,a1,b0,b1) and/or polygons [(a,b),...]; see build.validate)
#   side faces: a = lateral (y for +-x, x for +-y), b = z      vertical faces: a = x, b = y
# --------------------------------------------------------------------------------------------
W0, W1 = 14.0, 19.8                      # canyon wall occupies |lateral| in [14, 19.8]
_ARC_C, _ARC_R = (-5.0, 9.2), 9.0        # quarter-pipe flare of canyon_base


def _flare_poly():
    pts = [(-W1, 0.2)]
    for k in range(0, 11):
        phi = math.pi / 2 * (1 - k / 10)
        pts.append((_ARC_C[0] - _ARC_R * math.cos(phi), _ARC_C[1] - _ARC_R * math.sin(phi)))
    pts += [(-W0, 40.0), (-W1, 40.0)]
    return pts


def _mir(poly):
    return [(-a, b) for a, b in poly][::-1]


def _canyon(axis):
    def prof(f):
        if f[1] == axis:
            return [(-W1, -W0, 0, 40), (W0, W1, 0, 40)]
        if f[1] == "z":
            return ([(-20, 20, -W1, -W0), (-20, 20, W0, W1)] if axis == "x"
                    else [(-W1, -W0, -20, 20), (W0, W1, -20, 20)])
        return None
    return prof


def _canyon_base(axis):
    def prof(f):
        if f[1] == axis:
            lp = _flare_poly()
            return [lp, _mir(lp)]
        if f[1] == "z":
            return _canyon(axis)(f)
        return None
    return prof


RING = [(-7, 7, 1, 2), (-7, 7, 13, 15), (-7, -5, 1, 15), (5, 7, 1, 15)]
P.SOCKETS.update({
    "canyon_x": _canyon("x"), "canyon_y": _canyon("y"),
    "canyon_base_x": _canyon_base("x"), "canyon_base_y": _canyon_base("y"),
    "hall_edge": lambda f: [(-20, 20, 0.2, 1.7), (-20, 20, 36.3, 39.8)] if f[1] in "xy" else None,
    "corridor": lambda f: RING if f[1] in "xy" else None,
    # tower core: 24 m square core + two 4 m pipes
    "tower": lambda f: [(-12, 12, -12, 12), (14, 18, -2, 2), (-18, -14, -2, 2)] if f[1] == "z" else None,
})
P.ROT_SWAP.update({"canyon_x": "canyon_y", "canyon_y": "canyon_x",
                   "canyon_base_x": "canyon_base_y", "canyon_base_y": "canyon_base_x"})

_SWAP = np.array([[0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
def wall_x(y0, y1, x0, x1, z0, z1, ops, mat="concrete"):
    """Wall slab along X built from boxes around rectangular openings ops=[(xa,xb,za,zb)]."""
    zs = sorted({z0, z1} | {min(max(v, z0), z1) for o in ops for v in (o[2], o[3])})
    m = Mesh()
    for za, zb in zip(zs, zs[1:]):
        if zb - za < 1e-6:
            continue
        mid = (za + zb) / 2
        holes = sorted((max(o[0], x0), min(o[1], x1)) for o in ops if o[2] <= mid <= o[3])
        xa = x0
        for h0, h1 in holes:
            if h0 > xa:
                m.merge(box((xa, y0, za), (h0, y1, zb), mat))
            xa = max(xa, h1)
        if x1 > xa:
            m.merge(box((xa, y0, za), (x1, y1, zb), mat))
    return m


def wall_y(x0, x1, y0, y1, z0, z1, ops, mat="concrete"):
    """Same, but the wall runs along Y (ops are (ya,yb,za,zb))."""
    return wall_x(x0, x1, y0, y1, z0, z1, ops, mat).xform(_SWAP)


def square_loft(cx, cy, zs, hs, mat):
    """Square-section loft with half-sides hs[i] at heights zs[i]."""
    secs = [ring_pts((cx, cy, z), (0, 0, 1), h * math.sqrt(2), 4, math.pi / 4) for z, h in zip(zs, hs)]
    return loft(secs, mat, True, True)


def flare_curve(h_shaft, h_wide, z0, z1, n=9, power=2.4):
    """Heights/half-sides for a concave flare from z0 (wide) to z1 (shaft)."""
    s = np.linspace(0, 1, n)
    return z0 + (z1 - z0) * s, h_shaft + (h_wide - h_shaft) * (1 - s) ** power


def human(x, y, z=0.0):
    """1.8 m scale figure."""
    m = Mesh()
    m.merge(box((x - .2, y - .12, z), (x - .02, y + .12, z + .85), "rust"))
    m.merge(box((x + .02, y - .12, z), (x + .2, y + .12, z + .85), "rust"))
    m.merge(box((x - .25, y - .14, z + .85), (x + .25, y + .14, z + 1.5), "hazard"))
    m.merge(box((x - .12, y - .12, z + 1.5), (x + .12, y + .12, z + 1.78), "concrete_light"))
    return m


# --------------------------------------------------------------------------------------------
# canyon
# --------------------------------------------------------------------------------------------
def _canyon_wall_left(seed, style, ztop=40.0, bridge_zs=()):
    rng = np.random.default_rng(seed)
    ops = []
    if style in (0, 2):                               # monolith: a few deep, big recesses
        for cx in (-15, -5, 5, 15):
            for cz in (7, 17, 27, 36):
                if rng.random() < (.3 if style == 0 else .12):
                    ops.append((cx - 2, cx + 2, cz - 2.5, cz + 2.5))
    else:                                             # lit window grid
        for i in range(8):
            for j in range(7):
                if rng.random() < .82:
                    cx, cz = -15.75 + 4.5 * i, 5 + 4.5 * j
                    ops.append((cx - 1, cx + 1, cz - 1.3, cz + 1.3))
    portals = [(-4, 4, zb, zb + 5.5) for zb in bridge_zs]
    ops = [o for o in ops if not any(o[0] < p[1] and o[1] > p[0] and o[2] < p[3] and o[3] > p[2] for p in portals)]
    allops = ops + portals
    ztop = min(ztop, 40.0)
    m = Mesh()
    m.merge(wall_x(-15, -W0, -20, 20, 0, ztop, allops, "concrete"))            # skin
    m.merge(box((-20, -W1, 0), (20, -17.5, ztop), "concrete"))                  # back mass
    for z in (10, 20, 30):                                                      # gallery floors
        if z < ztop - 1:
            m.merge(box((-20, -17.5, z), (20, -15, z + .5), "concrete_light"))
    for o in ops:                                                               # lit panes seen through windows
        if style == 1 and rng.random() < .28 or style == 0 and rng.random() < .5:
            cx, cz = (o[0] + o[1]) / 2, (o[2] + o[3]) / 2
            m.merge(box((cx - (o[1] - o[0]) / 2 + .1, -17.55, cz - (o[3] - o[2]) / 2 + .1),
                        (cx + (o[1] - o[0]) / 2 - .1, -17.45, cz + (o[3] - o[2]) / 2 - .1), "glow"))
    # panel seams (dark strips just proud of the skin)
    xs_seam = (-10, 0, 10) if style != 1 else (-9, 0, 9)
    zs_seam = (12, 22, 32) if style != 1 else (12, 21, 30)
    for x in xs_seam:
        m.merge(box((x - .06, -W0 - .04, 0), (x + .06, -W0, ztop), "metal_dark"))
    for z in zs_seam:
        if z < ztop:
            m.merge(box((-20, -W0 - .04, z - .06), (20, -W0, z + .06), "metal_dark"))
    if style == 2:
        m.merge(_slum_rooms(rng))
    return m


def _slum_rooms(rng):
    """Small boxy rooms bolted onto the wall: shutters, AC units, sloped roofs, rust trim."""
    m = Mesh()
    for _ in range(13):
        w, dp, h = rng.uniform(4, 7), rng.uniform(2.5, 4.5), rng.uniform(3, 4)
        cx = float(rng.uniform(-16.5 + w / 2, 16.5 - w / 2))
        z = float(rng.uniform(4, 34))
        y0, y1 = -W0, -W0 + dp
        m.merge(box((cx - w / 2, y0, z), (cx + w / 2, y1, z + h), "concrete_light"))
        m.merge(box((cx - w / 2 - .1, y0, z + h - .15), (cx + w / 2 + .1, y1 + .1, z + h), "rust"))
        roof = extrude_profile([(-w / 2 - .3, 0), (w / 2 + .3, 0), (0, .9)], y0, y1 + .3, "metal")
        m.merge(roof.translate(cx, 0, z + h))
        k = rng.random()
        if k < .4:                                       # lit window strip
            m.merge(box((cx - w / 2 + .6, y1, z + 1.0), (cx + w / 2 - .6, y1 + .06, z + 2.4),
                        "glow" if rng.random() < .35 else "metal_dark"))
        elif k < .75:                                    # roller shutter
            m.merge(P.grille((cx - w / 2 + .5, y1, z + .3), (cx + w / 2 - .5, y1 + .25, z + h - .6), "y", 7))
        if rng.random() < .5:                            # AC unit with fan
            ax = cx + w / 2 - 1.0
            m.merge(box((ax - .6, y1, z + .4), (ax + .6, y1 + .5, z + 1.4), "metal"))
            m.merge(cyl((ax, y1 + .5, z + .9), (ax, y1 + .6, z + .9), .42, seg=10, mat="metal_dark")
                    .rotate("x", 0))
        for px in (cx - w / 2 + .4, cx + w / 2 - .4):    # support posts to the floor of the next gallery
            m.merge(beam((px, y1 - .2, z), (px, y1 - .2, max(z - 2.5, 0.3)), .2, "metal"))
    return m


def canyon_mid(seed=0, style=0, bridge_zs=(), rim=False):
    ztop = 39.8 if rim else 40.0
    left = _canyon_wall_left(seed, style, ztop, bridge_zs)
    m = Mesh().merge(left).merge(left.mirror("y"))
    if rim:                                           # cornice with overhang, stops short of the seams
        for s in (-1, 1):
            y0, y1 = (-W0 - .9, -W0) if s < 0 else (W0, W0 + .9)
            m.merge(box((-19, y0, 38.3), (19, y1, 39.8), "metal_dark"))
    rng = np.random.default_rng(seed + 99)
    for zb in bridge_zs:
        top = zb
        m.merge(box((-3, -17.5, top - .8), (3, 17.5, top), "metal_dark"))        # deck runs into both galleries
        m.merge(box((-.1, -17, top), (.1, 17, top + .05), "glow"))
        ys = np.linspace(-W0, W0, 7)
        for sx in (-3, 3):
            m.merge(beam((sx, -W0, zb + 1.1), (sx, W0, zb + 1.1), .22, "metal"))
            m.merge(beam((sx, -W0, zb - 1.4), (sx, W0, zb - 1.4), .3, "metal"))
            for i, y in enumerate(ys):
                m.merge(beam((sx, y, zb - 1.4), (sx, y, zb + 1.1), .16, "metal"))
                if i < len(ys) - 1:
                    a, b = ((sx, y, zb - 1.4), (sx, ys[i + 1], zb + 1.1)) if i % 2 == 0 else \
                           ((sx, y, zb + 1.1), (sx, ys[i + 1], zb - 1.4))
                    m.merge(beam(a, b, .14, "metal"))
        for y in np.linspace(-W0 + 2, W0 - 2, 5):                                  # cross ties
            m.merge(beam((-3, y, zb - 1.4), (3, y, zb - 1.4), .2, "metal_dark"))
    if bridge_zs or style == 1:                                                    # slack cables across the void
        for _ in range(7):
            x = float(rng.uniform(-17, 17))
            zt = float(rng.uniform(34, 38.5))
            sag = float(rng.uniform(3, 7))
            pts = [(x, -W0 + t * 2 * W0, zt - sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 13)]
            m.merge(sweep_circle(pts, .12, seg=5, mat="metal_dark"))
    return m


def canyon_base(seed=0):
    lp = _flare_poly()
    left = extrude_profile(lp, -20, 20, "concrete").xform(_SWAP)
    left = Mesh().merge(left)
    m = Mesh().merge(left).merge(left.mirror("y"))
    for x in (-10, 0, 10):                                       # seam strips on the vertical part
        for s in (-1, 1):
            y0, y1 = (-W0 - .04, -W0) if s < 0 else (W0, W0 + .04)
            m.merge(box((x - .06, y0, 9.2), (x + .06, y1, 40), "metal_dark"))
    for z in (14, 22, 30):
        for s in (-1, 1):
            y0, y1 = (-W0 - .04, -W0) if s < 0 else (W0, W0 + .04)
            m.merge(box((-20, y0, z - .06), (20, y1, z + .06), "metal_dark"))
    return m


# --------------------------------------------------------------------------------------------
# hall + corridor
# --------------------------------------------------------------------------------------------
def _hall_core(seed, x_hi=20.0, y_lo=-20.0, y_hi=20.0):
    """Floor with tile inlay + glow cubes, coffered ceiling, four flared pillars."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    m.merge(box((-20, y_lo, 0.2), (x_hi, y_hi, 1.7), "concrete"))
    for i in range(8):
        for j in range(8):
            cx, cy = -17.5 + 5 * i, -17.5 + 5 * j
            if cx + 2.3 > x_hi or cy - 2.3 < y_lo or cy + 2.3 > y_hi:
                continue
            if (i + j) % 2 == 0 or rng.random() < .15:
                m.merge(box((cx - 2.3, cy - 2.3, 1.7), (cx + 2.3, cy + 2.3, 1.76), "concrete_light"))
    for _ in range(6):                                           # glow cubes on pedestals
        cx, cy = rng.uniform(-16, min(x_hi - 3, 16)), rng.uniform(max(y_lo + 3, -16), min(y_hi - 3, 16))
        m.merge(box((cx - 1.4, cy - 1.4, 1.7), (cx + 1.4, cy + 1.4, 2.0), "metal_dark"))
        m.merge(box((cx - 1.0, cy - 1.0, 2.0), (cx + 1.0, cy + 1.0, 3.0), "glow"))
    m.merge(box((-20, y_lo, 36.3), (x_hi, y_hi, 39.8), "concrete"))
    for v in (-10, 0, 10):                                       # coffer beams, stop 1 m short of the seams
        m.merge(box((-19, v - .7, 34.2), (min(x_hi, 19), v + .7, 36.3), "concrete_light"))
        if y_lo < -19 and y_hi > 19:
            m.merge(box((v - .7, -19, 34.2), (v + .7, 19, 36.3), "concrete_light"))
    for px in (-10, 10):
        for py in (-10, 10):
            if px + 5 > x_hi or py - 5 < y_lo or py + 5 > y_hi:
                continue
            zb, hb = flare_curve(1.5, 4.2, 1.7, 11.0)
            m.merge(square_loft(px, py, zb, hb, "concrete_light"))
            m.merge(box((px - 1.5, py - 1.5, 11.0), (px + 1.5, py + 1.5, 28.0), "concrete_light"))
            zc, hc = flare_curve(1.5, 5.0, 28.0, 36.3)
            m.merge(square_loft(px, py, zc, hc[::-1], "concrete_light"))
            m.merge(box((px - .15, py - 1.52, 6), (px + .15, py - 1.5, 30), "glow"))
    return m


def hall_pillared(seed=0):
    return _hall_core(seed)


def hall_portal(seed=0):
    """Hall end-cap: bulkhead wall at +x with a doorway whose ring stub matches the corridor socket."""
    m = _hall_core(seed, x_hi=17.0, y_lo=-19.8, y_hi=19.8)
    m.merge(wall_y(17, 19, -19.8, 19.8, 1.7, 36.3, [(-5, 5, 2, 13)], "concrete"))
    for a, b, z0, z1 in RING:                                    # ring stub reaching x=20
        m.merge(box((17, a, z0), (20, b, z1), "concrete_light"))
    m.merge(box((17, -5, 12.6), (19.2, 5, 13), "glow"))
    return m


def corridor_x(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    m.merge(box((-20, -7, 1), (20, 7, 2), "concrete"))
    m.merge(box((-20, -7, 13), (20, 7, 15), "concrete"))
    for side in (-1, 1):
        ops = [(c - 1.5, c + 1.5, 5, 11) for c in (-12, -4, 4, 12) if rng.random() < .75]
        w = wall_x(5, 7, -20, 20, 1, 15, ops, "concrete")
        m.merge(w if side > 0 else w.mirror("y"))
    for x in np.arange(-17.5, 17.6, 5):                         # inner ribs
        m.merge(box((x - .2, -5, 2), (x + .2, -4.6, 13), "metal_dark"))
        m.merge(box((x - .2, 4.6, 2), (x + .2, 5, 13), "metal_dark"))
        m.merge(box((x - .2, -5, 12.6), (x + .2, 5, 13), "metal_dark"))
    m.merge(box((-18, -.4, 12.55), (18, .4, 12.6), "glow"))
    m.merge(box((-18, -.15, 2), (18, .15, 2.04), "glow"))
    for sy in (-3.5, 3.5):
        m.merge(cyl((-19, sy, 12.2), (19, sy, 12.2), .25, seg=8, mat="pipe"))
    for x in (-10, 0, 10):                                       # exterior reinforcement rings
        m.merge(box((x - .3, -7.6, .4), (x + .3, 7.6, 1), "metal_dark"))
        m.merge(box((x - .3, -7.6, 15), (x + .3, 7.6, 15.6), "metal_dark"))
        m.merge(box((x - .3, -7.6, 1), (x + .3, -7, 15), "metal_dark"))
        m.merge(box((x - .3, 7, 1), (x + .3, 7.6, 15), "metal_dark"))
    return m


# --------------------------------------------------------------------------------------------
# enterable building on a deck (floor_edge sockets, same seam as the first kit's decks)
# --------------------------------------------------------------------------------------------
def building_enterable(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    P._floor_deck(m)
    w, d = float(rng.uniform(24, 30)), float(rng.uniform(22, 28))
    n, hs = int(rng.integers(3, 5)), 7.5
    z0 = 5.0
    zr = z0 + n * hs
    x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2

    def facade(length, door):
        ops = []
        for k in range(n):
            for c in np.arange(-length / 2 + 4, length / 2 - 3.9, 5.0):
                if rng.random() < .85:
                    ops.append((c - 1.1, c + 1.1, z0 + k * hs + 2.2, z0 + k * hs + 5.2))
        if door:
            ops = [o for o in ops if not (o[2] < z0 + 4.5 and abs((o[0] + o[1]) / 2) < 3.5)]
            ops.append((-1.6, 1.6, z0, z0 + 4.2))
        return ops
    ox = facade(w, True)
    m.merge(wall_x(y0, y0 + 1, x0, x1, z0, zr, ox))
    m.merge(wall_x(y1 - 1, y1, x0, x1, z0, zr, facade(w, False)))
    m.merge(wall_y(x0, x0 + 1, y0 + 1, y1 - 1, z0, zr, facade(d, False)))
    m.merge(wall_y(x1 - 1, x1, y0 + 1, y1 - 1, z0, zr, facade(d, False)))
    m.merge(box((-2.2, y0 - 1.6, z0), (2.2, y0, z0 + .3), "concrete_light"))      # door step
    m.merge(box((-1.6, y0 - .1, z0 + 4.2), (1.6, y0 + .1, z0 + 4.4), "glow"))
    # stair well geometry
    sx = x1 - 4.0
    hy0, hy1 = y0 + 7.0, y0 + 12.0
    for k in range(1, n):
        z = z0 + k * hs
        m.merge(box((x0 + 1, y0 + 1, z - .6), (x1 - 1, hy0, z), "concrete_light"))
        m.merge(box((x0 + 1, hy1, z - .6), (x1 - 1, y1 - 1, z), "concrete_light"))
        m.merge(box((x0 + 1, hy0, z - .6), (sx - 1.6, hy1, z), "concrete_light"))
        m.merge(box((sx + 1.6, hy0, z - .6), (x1 - 1, hy1, z), "concrete_light"))
        m.merge(box((x0 + 2, -.3, z - .65), (x1 - 2, .3, z - .6), "glow"))         # ceiling light strip
    for k in range(n):
        fl = P.stairs_flight(rise=hs, run=8, width=3.0).rotate("z", 90)
        m.merge(fl.translate(sx, y0 + 3.0, z0 + k * hs))
    # roof
    m.merge(box((x0, y0, zr), (x1, y1, zr + .6), "concrete"))
    for (a, b, c, e) in ((x0, y0, x1, y0 + .5), (x0, y1 - .5, x1, y1), (x0, y0, x0 + .5, y1), (x1 - .5, y0, x1, y1)):
        m.merge(box((a, b, zr + .6), (c, e, zr + 1.6), "concrete_light"))
    for _ in range(int(rng.integers(2, 4))):
        rx, ry = rng.uniform(x0 + 3, x1 - 3), rng.uniform(y0 + 3, y1 - 3)
        if rng.random() < .5:
            m.merge(box((rx - 1.5, ry - 1.5, zr + .6), (rx + 1.5, ry + 1.5, zr + 3), "metal"))
        else:
            m.merge(cyl((rx, ry, zr + .6), (rx, ry, zr + 3.5), 1.4, seg=12, mat="pipe"))
    # a few interior pillars
    for px in (-w / 4, w / 4 - 3):
        m.merge(box((px - .5, -.5, z0), (px + .5, .5, zr), "concrete_light"))
    return m


# --------------------------------------------------------------------------------------------
# pillars: base / cap (shaft = column_shaft from kit #1; all share the 8x8 'column' socket)
# --------------------------------------------------------------------------------------------
def pillar_base(seed=0):
    m = Mesh()
    zb, hb = flare_curve(3.6, 15.0, 0.2, 18.0, n=11, power=2.2)
    m.merge(square_loft(0, 0, zb, hb, "concrete"))
    m.merge(box((-3.6, -3.6, 18), (3.6, 3.6, 40), "concrete"))
    m.merge(box((-4, -4, 39), (4, 4, 40), "metal_dark"))
    for ang in (0, 90, 180, 270):
        f = Mesh().merge(box((-.2, 3.55, 22), (.2, 3.65, 38), "glow")).rotate("z", ang)
        m.merge(f)
    return m


def pillar_cap(seed=0):
    m = Mesh()
    m.merge(box((-4, -4, 0), (4, 4, 1), "metal_dark"))
    m.merge(box((-3.6, -3.6, 1), (3.6, 3.6, 22), "concrete"))
    zc, hc = flare_curve(3.6, 18.0, 22.0, 33.0, n=11, power=2.2)
    m.merge(square_loft(0, 0, 55.0 - zc, hc, "concrete"))
    m.merge(box((-18, -18, 33), (18, 18, 39.8), "concrete"))
    m.merge(box((-18.4, -18.4, 38.6), (18.4, 18.4, 39.8), "metal_dark"))
    for ang in (0, 90, 180, 270):
        m.merge(Mesh().merge(box((-6, 17.9, 33.4), (6, 18.0, 33.6), "glow")).rotate("z", ang))
    return m


# --------------------------------------------------------------------------------------------
# shaft tower: cylindrical tower of jutting blocks + giant pipes (sockets: 'tower' on +-z)
# --------------------------------------------------------------------------------------------
def shaft_tower(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    m.merge(box((-12, -12, 0), (12, 12, 40), "concrete"))
    for z in (0, 39):
        m.merge(box((-12, -12, z), (12, 12, z + 1), "metal_dark"))
    # rings of jutting blocks: centred on the 24 m core, pushed out radially
    for ring in range(10):
        zc = 2.0 + ring * 3.9
        nb = 18
        for k in range(nb):
            a = 2 * math.pi * (k + rng.uniform(-.2, .2)) / nb + ring * .21
            r = rng.uniform(11.0, 15.5)
            if abs(math.sin(a)) < .12 and math.cos(a) * r > 13:        # keep pipe lanes clear
                continue
            if abs(math.sin(a)) < .12 and math.cos(a) * r < -13:
                continue
            bw, bd, bh = rng.uniform(3, 7), rng.uniform(3, 7), rng.uniform(2.2, 4.2)
            cx, cy = r * math.cos(a), r * math.sin(a)
            z0 = float(np.clip(zc + rng.uniform(-1.2, 1.2), 1.3, 38.7 - bh))
            blk = box((-bw / 2, -bd / 2, 0), (bw / 2, bd / 2, bh), "concrete" if rng.random() < .7 else "concrete_light")
            m.merge(blk.rotate("z", math.degrees(a)).translate(cx, cy, z0))
            if rng.random() < .15:
                m.merge(box((-.5, -.5, 0), (.5, .5, .6), "glow").rotate("z", math.degrees(a))
                        .translate(cx * 1.0, cy * 1.0, z0 + bh))
    for sx in (-1, 1):                                              # two giant pipes down the flanks
        m.merge(cyl((sx * 16, 0, 0), (sx * 16, 0, 40), 2.0, seg=16, mat="pipe"))
        for z in (6, 14, 22, 30, 37):
            m.merge(cyl((sx * 16, 0, z - .4), (sx * 16, 0, z + .4), 2.5, seg=16, mat="metal_dark"))
            m.merge(box((sx * 12.0 - .3 if sx > 0 else sx * 16 + 2, -.4, z - .3),
                        (sx * 16 - 2 if sx > 0 else sx * 12 + .3, .4, z + .3), "metal"))
    return m

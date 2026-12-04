"""Intentional detail vocabulary for the accretion generator: every element is a recognisable construction part
(rib, fascia, parapet, flange, hanger, stringer, tread, rail, mullion, sill) placed by a structural rule,
not random greebles."""
import math
import numpy as np
from meshlib import Mesh, box, cyl


def _free(a0, a1, cuts, margin=0.8):
    """[a0,a1] minus the (lo,hi) cut intervals -> list of intervals"""
    out, x = [], a0
    for lo, hi in sorted(cuts):
        lo -= margin; hi += margin
        if hi <= x or lo >= a1:
            continue
        if lo > x:
            out.append((x, min(lo, a1)))
        x = max(x, hi)
    if x < a1:
        out.append((x, a1))
    return [(a, b) for a, b in out if b - a > 1.5]


def slab_details(s, r):
    """coffered underside ribs, perimeter fascia, hole guard parapets, hung pipe runs with flanges + hangers"""
    m = Mesh()
    x0, x1, y0, y1, z0, z1 = s["x0"], s["x1"], s["y0"], s["y1"], s["z0"], s["z1"]
    holes = s["holes"]
    big = (x1 - x0) > 60 and (y1 - y0) > 60
    if big:
        sp = r.uniform(9, 14)
        rd = min(3.2, (z1 - z0) * .5 + 1.2)
        xs = np.arange(x0 + sp / 2, x1, sp)
        for x in xs:                                            # ribs running along y
            cuts = [(h[2], h[3]) for h in holes if h[0] - .8 <= x <= h[1] + .8]
            for a, b in _free(y0, y1, cuts):
                m.merge(box((x - .55, a, z0 - rd), (x + .55, b, z0), "concrete_mid"))
        ys = np.arange(y0 + sp / 2, y1, sp)
        for y in ys:                                            # ribs running along x
            cuts = [(h[0], h[1]) for h in holes if h[2] - .8 <= y <= h[3] + .8]
            for a, b in _free(x0, x1, cuts):
                m.merge(box((a, y - .55, z0 - rd * .75), (b, y + .55, z0), "concrete_mid"))
    fd = min(4.0, (z1 - z0) * .6 + 1.5)                          # deep fascia lip on all four edges
    m.merge(box((x0, y0, z0 - fd), (x1, y0 + .9, z0), "concrete_white"))
    m.merge(box((x0, y1 - .9, z0 - fd), (x1, y1, z0), "concrete_white"))
    m.merge(box((x0, y0 + .9, z0 - fd), (x0 + .9, y1 - .9, z0), "concrete_white"))
    m.merge(box((x1 - .9, y0 + .9, z0 - fd), (x1, y1 - .9, z0), "concrete_white"))
    for (a, b, c, d) in holes:                                   # guard wall + posts around each hole
        for side in range(4):
            if r.random() < .3:
                continue
            if side == 0:
                m.merge(box((a - .5, c - .5, z1), (b + .5, c, z1 + 1.1), "concrete_white"))
            elif side == 1:
                m.merge(box((a - .5, d, z1), (b + .5, d + .5, z1 + 1.1), "concrete_white"))
            elif side == 2:
                m.merge(box((a - .5, c, z1), (a, d, z1 + 1.1), "concrete_white"))
            else:
                m.merge(box((b, c, z1), (b + .5, d, z1 + 1.1), "concrete_white"))
        m.merge(box((a - .6, c - .6, z0 - 1.6), (b + .6, c, z0), "concrete_dark"))   # lip under hole edge
    for _ in range(int(r.integers(1, 4)) if big else 0):          # pipe runs hung below
        along_x = r.random() < .5
        rad = float(r.choice([.7, 1.1, 1.8, 3.0]))
        zc = z0 - 3.4 - rad
        if along_x:
            yc = r.uniform(y0 + 6, y1 - 6)
            p0, p1, L = (x0 + 1, yc, zc), (x1 - 1, yc, zc), x1 - x0 - 2
        else:
            xc = r.uniform(x0 + 6, x1 - 6)
            p0, p1, L = (xc, y0 + 1, zc), (xc, y1 - 1, zc), y1 - y0 - 2
        m.merge(cyl(p0, p1, rad, mat="metal_dark", seg=10, caps=False))
        n = int(L // 12)
        for i in range(1, n + 1):
            t = i / (n + 1)
            px = p0[0] + (p1[0] - p0[0]) * t; py = p0[1] + (p1[1] - p0[1]) * t
            q0 = (px - (.5 if along_x else 0), py - (0 if along_x else .5), zc)
            q1 = (px + (.5 if along_x else 0), py + (0 if along_x else .5), zc)
            m.merge(cyl(q0, q1, rad * 1.22, seg=10, mat="concrete_mid"))                # flange ring
            if not any(h[0] - 1 <= px <= h[1] + 1 and h[2] - 1 <= py <= h[3] + 1 for h in holes):
                m.merge(box((px - .3, py - .3, zc + rad * .6), (px + .3, py + .3, z0 - 2.2), "metal_dark"))  # hanger
    return m


def pillar_details(p, r):
    """vertical fluting ribs, horizontal collar bands, base plinth"""
    m = Mesh()
    z0, z1 = p["z0"], p["z1"]
    x0, x1, y0, y1 = p["x0"], p["x1"], p["y0"], p["y1"]
    for (a0, a1, fix, axis_x) in ((x0, x1, y0, True), (x0, x1, y1, True), (y0, y1, x0, False), (y0, y1, x1, False)):
        n = max(2, int((a1 - a0) / 3.6))
        for i in range(n):
            c = a0 + (i + .5) * (a1 - a0) / n
            sg = -1 if fix in (y0, x0) else 1
            if axis_x:
                m.merge(box((c - .35, fix + (0 if sg > 0 else -.55), z0), (c + .35, fix + (.55 if sg > 0 else 0), z1), "concrete_mid"))
            else:
                m.merge(box((fix + (0 if sg > 0 else -.55), c - .35, z0), (fix + (.55 if sg > 0 else 0), c + .35, z1), "concrete_mid"))
    z = z0 + r.uniform(10, 40)
    while z < z1:
        h = r.uniform(1.6, 3.2)
        m.merge(box((x0 - .9, y0 - .9, z), (x1 + .9, y1 + .9, z + h), "concrete_dark"))
        m.merge(box((x0 - .5, y0 - .5, z + h), (x1 + .5, y1 + .5, z + h + .8), "concrete_white"))
        z += r.uniform(35, 70)
    return m


def wall_details(o, r):
    """in wall-local space (x thickness, y along L, z up) before rotation: buttresses, bands, pipe, frames"""
    m = Mesh()
    T, L, zb, H = o["T"], o["L"], o["zb"], o["H"]
    ht = T / 2
    k = int(L // 17)
    for i in range(k + 1):
        y = -L / 2 + 4 + i * (L - 8) / max(k, 1)
        for sg in (-1, 1):
            m.merge(box((sg * ht - (0 if sg < 0 else 0) - (1.6 if sg < 0 else 0), y - 1.2, zb), (sg * ht + (1.6 if sg > 0 else 0), y + 1.2, zb + H), "concrete_mid"))
    for f in (.33, .66):
        for sg in (-1, 1):
            zz = zb + H * f
            m.merge(box((sg * ht - (.9 if sg < 0 else 0), -L / 2, zz), (sg * ht + (.9 if sg > 0 else 0), L / 2, zz + 2.2), "concrete_dark"))
    rad = float(r.choice([1.2, 2.0, 3.2]))
    zc = zb + H * r.uniform(.2, .8)
    sg = float(r.choice([-1, 1]))
    xc = sg * (ht + 2.0 + rad)
    m.merge(cyl((xc, -L / 2, zc), (xc, L / 2, zc), rad, mat="metal_dark", seg=12, caps=False))
    for i in range(int(L // 9)):
        y = -L / 2 + 4.5 + i * 9
        m.merge(box((sg * ht, y - .5, zc - rad), (xc + sg * rad * .2, y + .5, zc + rad * .3), "concrete_mid"))
        m.merge(cyl((xc, y - .45, zc), (xc, y + .45, zc), rad * 1.2, seg=12, mat="concrete_dark"))
    for (a, b, za, zbb) in o["ops"]:                               # reveal frames: lintel + sill + jambs both faces
        for sx in (-1, 1):
            e = sx * ht
            dx0, dx1 = (e - 1.0, e) if sx < 0 else (e, e + 1.0)
            m.merge(box((dx0, a - 1.1, zbb), (dx1, b + 1.1, zbb + 1.4), "concrete_dark"))
            m.merge(box((dx0, a - 1.1, za - 1.0), (dx1, b + 1.1, za), "concrete_dark")) if za > zb + 1 else None
            m.merge(box((dx0, a - 1.1, za), (dx1, a, zbb), "concrete_dark"))
            m.merge(box((dx0, b, za), (dx1, b + 1.1, zbb), "concrete_dark"))
    return m


def stair_flight(x, y, z, axis, sg, width, length, rise_total, landing=True):
    """descending flight starting at (x,y,z): runs along +/-axis. treads, twin stringers, posts, handrails, landing."""
    m = Mesh()
    tr, run = .19, .30
    n = max(2, min(int(rise_total / tr), int(length / run)))
    tr = min(tr * 1.0, rise_total / n) if n * tr > rise_total else tr
    L = n * run
    loc = Mesh()
    for i in range(n):
        loc.merge(box((i * run, -width / 2, -(i + 1) * tr - .12), ((i + 1) * run, width / 2, -(i + 1) * tr), "concrete_white"))
    slope = math.degrees(math.atan2(tr, run))
    for sy in (-1, 1):                                             # stringer beams
        beam = box((0, -.3, -.75), (L / math.cos(math.radians(slope)), .3, 0), "concrete_dark")
        loc.merge(beam.rotate("y", slope).translate(0, sy * (width / 2 - .1), -tr))
    for sy in (-1, 1):                                             # railing: posts every 3 m + handrail + midrail
        yy = sy * (width / 2 - .08)
        for i in range(0, n, 10):
            zz = -(i + 1) * tr
            loc.merge(box((i * run - .05, yy - .05, zz), (i * run + .05, yy + .05, zz + 1.05), "metal_dark"))
        Lh = L / math.cos(math.radians(slope))
        for hz in (1.05, .55):
            loc.merge(box((0, -.04, 0), (Lh, .04, .06), "metal_dark").rotate("y", slope).translate(0, yy, -tr + hz))
    if landing:
        z_l = -n * tr
        loc.merge(box((L, -width / 2 - .2, z_l - .5), (L + 4, width / 2 + .2, z_l), "concrete_white"))
        for sy in (-1, 1):
            loc.merge(box((L, sy * (width / 2 + .1) - .04, z_l), (L + 4, sy * (width / 2 + .1) + .04, z_l + 1.05), "metal_dark"))
        loc.merge(box((L + 3.9, -width / 2, z_l), (L + 4, width / 2, z_l + 1.05), "metal_dark"))
    ang = {(0, 1): 0, (0, -1): 180, (1, 1): 90, (1, -1): -90}[(axis, sg)]
    return loc.rotate("z", ang).translate(x, y, z)


def windows_on_box(c, s, r, density=1.0, lit=.07):
    """regular window grid with frames on the 4 vertical faces of a box (c centre, s size)"""
    m = Mesh()
    cx, cy, cz = c
    sx, sy, sz = s
    if sz < 7 or max(sx, sy) < 8:
        return m
    rows = max(1, min(4, int((sz - 3) // 3.8)))
    for face in range(4):
        w = sx if face < 2 else sy
        cols = max(1, min(6, int((w - 2) // 3.4)))
        if r.random() > density:
            continue
        for ci in range(cols):
            u = -w / 2 + (ci + .5) * w / cols
            for ri in range(rows):
                zz = cz - sz / 2 + 2.0 + ri * ((sz - 4) / rows)
                mat = "glow" if r.random() < lit else "black"
                if face < 2:
                    yy = cy + (sy / 2 if face == 0 else -sy / 2)
                    d = .12 if face == 0 else -.12
                    a, b = sorted((yy - .05 * 0, yy + d))
                    m.merge(box((cx + u - .8, a, zz), (cx + u + .8, b, zz + 1.5), mat))
                else:
                    xx = cx + (sx / 2 if face == 2 else -sx / 2)
                    d = .12 if face == 2 else -.12
                    a, b = sorted((xx, xx + d))
                    m.merge(box((a, cy + u - .8, zz), (b, cy + u + .8, zz + 1.5), mat))
    return m

"""Kit #3 - BLAME / Naissance / Metal Garden language.

Principles (from the references):
  * mass first: surfaces are recursive slab-massing (BSP leaves whose depths accumulate per level, so
    big blocks step in/out and each big block carries smaller steps) - no functional greebles
  * dark back-slab shows through the gaps -> voids, slits and shadow lines for free
  * a few huge gestures per cell: cantilevered monoliths, a diagonal stair cut into the face
  * bridges are thin black beams; scale comes from how little they are
Seams: leaves that touch a cell plane run flush to it with a fixed depth, so equal-socket tiles meet cleanly.
"""
import math
import numpy as np
import prefabs as P
import prefabs2 as Q
from meshlib import Mesh, box, cyl, sweep_circle, extrude_profile
from prefabs import beam

YB = -17.5                  # back-slab surface (left wall); skin plane is y=-14
SEAM_D = 3.5                # depth of leaves on the seam planes  (YB + 3.5 = -14)

P.SOCKETS["mega_col"] = lambda f: [(-8, 8, -8, 8)] if f[1] == "z" else None


def _bsp(x0, x1, z0, z1, acc, level, rng, out, ztop):
    w, h = x1 - x0, z1 - z0
    if max(w, h) < 2.5 or level >= 7 or (level >= 3 and rng.random() < .16 * (level - 2)):
        out.append((x0, x1, z0, z1, acc))
        return
    vertical = (w > h) if abs(w - h) > 2 else rng.random() < .5
    r = float(rng.uniform(.28, .72))
    sig = 2.3 / (1 + .55 * level)
    if vertical:
        xm = round((x0 + (x1 - x0) * r) * 2) / 2
        if xm - x0 < 1 or x1 - xm < 1:
            out.append((x0, x1, z0, z1, acc)); return
        _bsp(x0, xm, z0, z1, acc + rng.normal(0, sig), level + 1, rng, out, ztop)
        _bsp(xm, x1, z0, z1, acc + rng.normal(0, sig), level + 1, rng, out, ztop)
    else:
        zm = round((z0 + (z1 - z0) * r) * 2) / 2
        if zm - z0 < 1 or z1 - zm < 1:
            out.append((x0, x1, z0, z1, acc)); return
        _bsp(x0, x1, z0, zm, acc + rng.normal(0, sig), level + 1, rng, out, ztop)
        _bsp(x0, x1, zm, z1, acc + rng.normal(0, sig), level + 1, rng, out, ztop)


def _hit(r, clear):
    return any(r[0] < c[1] and r[1] > c[0] and r[2] < c[3] and r[3] > c[2] for c in clear)


def mega_wall_left(seed, ztop=40.0, clear=(), voids=2, stair=True, cant=3):
    rng = np.random.default_rng(seed)
    m = Mesh()
    m.merge(box((-20, -19.8, 0), (20, YB, ztop), "concrete_dark"))
    leaves = []
    _bsp(-20, 20, 0, ztop, 0.0, 0, rng, leaves, ztop)
    vrects = []
    for _ in range(voids):                                   # big recesses: delete leaves -> reveal dark slab
        w, h = rng.uniform(5, 11), rng.uniform(6, 16)
        cx, cz = rng.uniform(-14, 14), rng.uniform(8, ztop - 8)
        vrects.append((cx - w / 2, cx + w / 2, cz - h / 2, cz + h / 2))
    for (x0, x1, z0, z1, acc) in leaves:
        on_x = x0 <= -20 or x1 >= 20
        on_z = z0 <= 0 or z1 >= ztop
        r = (x0, x1, z0, z1)
        if (_hit(r, vrects) or _hit(r, clear)) and not (on_x or on_z):
            continue
        d = SEAM_D if (on_x or on_z) else float(np.clip(SEAM_D + acc, .5, 11))
        e = .06
        a0 = x0 if x0 <= -20 else x0 + e
        a1 = x1 if x1 >= 20 else x1 - e
        b0 = z0 if z0 <= 0 else z0 + e
        b1 = z1 if z1 >= ztop else z1 - e
        mat = "concrete_mid" if rng.random() < .22 else "concrete_white"
        if (x1 - x0) >= 4 and rng.random() < .2 and not (on_x or on_z):     # slit window: two blocks, one gap
            g = rng.uniform(.5, .9)
            xm = (a0 + a1) / 2
            m.merge(box((a0, YB, b0), (xm - g / 2, YB + d, b1), mat))
            m.merge(box((xm + g / 2, YB, b0), (a1, YB + d, b1), mat))
        else:
            m.merge(box((a0, YB, b0), (a1, YB + d, b1), mat))
    for _ in range(cant):                                     # cantilevered monoliths
        w, h, dp = rng.uniform(8, 16), rng.uniform(3, 7), rng.uniform(6, 11)
        cx, cz = rng.uniform(-20 + w / 2 + 1, 20 - w / 2 - 1), rng.uniform(6, ztop - h - 2)
        r = (cx - w / 2, cx + w / 2, cz, cz + h)
        if _hit(r, clear):
            continue
        m.merge(box((r[0], YB, r[2]), (r[1], YB + 3.5 + dp, r[3]), "concrete_white"))
        m.merge(box((r[0] - .6, YB + 3.5 + dp - .5, r[3]), (r[1] + .6, YB + 3.5 + dp + .6, r[3] + .7), "concrete_mid"))
    if stair and rng.random() < .6:                           # diagonal stair cut into the face
        n, dx, dz = 36, .9, .42
        xs = rng.uniform(-17, -17 + 3)
        zs = rng.uniform(3, 14)
        for i in range(n):
            x, z = xs + i * dx, zs + i * dz
            if z + .5 > ztop - 1:
                break
            m.merge(box((x, -14.5, z - 1.2), (x + dx, -10.5, z), "concrete_white"))
    return m


def canyon_mega(seed=0, bridge_zs=(), ztop=40.0):
    rng = np.random.default_rng(seed + 7)
    clear = [(-3.6, 3.6, zb - 1, zb + 5) for zb in bridge_zs]
    m = Mesh().merge(mega_wall_left(seed, ztop, clear)).merge(mega_wall_left(seed + 1000, ztop, clear).mirror("y"))
    for zb in bridge_zs:                                      # thin black bridge, nothing else
        m.merge(box((-1.5, -17.6, zb - .6), (1.5, 17.6, zb), "black"))
        m.merge(box((-.25, -17.0, zb - 2.2), (.25, 17.0, zb - .6), "black"))
        m.merge(box((-1.5, -17.6, zb), (-1.38, 17.6, zb + .9), "black"))
        m.merge(box((1.38, -17.6, zb), (1.5, 17.6, zb + .9), "black"))
    for _ in range(int(rng.integers(0, 4))):                  # a few slack cables
        x = float(rng.uniform(-17, 17)); zt = float(rng.uniform(33, 38)); sag = float(rng.uniform(4, 9))
        pts = [(x, -14 + t * 28, zt - sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 13)]
        m.merge(sweep_circle(pts, .1, seg=4, mat="black"))
    return m


def canyon_mega_base(seed=0):
    lp = Q._flare_poly()
    left = Mesh().merge(extrude_profile(lp, -20, 20, "concrete_mid").xform(Q._SWAP))
    rng = np.random.default_rng(seed)
    for s in range(2):                                        # a couple of monoliths on the vertical part
        w, h, dp = rng.uniform(8, 16), rng.uniform(4, 8), rng.uniform(5, 9)
        cx, cz = rng.uniform(-12, 12), rng.uniform(14, 32)
        left.merge(box((cx - w / 2, -14.2, cz), (cx + w / 2, -14 + dp, cz + h), "concrete_white"))
    return Mesh().merge(left).merge(left.mirror("y"))


def megacolumn(seed=0):
    rng = np.random.default_rng(seed)
    m = Mesh()
    for z in (0, 39):
        m.merge(box((-8, -8, z), (8, 8, z + 1), "concrete_mid"))
    m.merge(box((-6.2, -6.2, 1), (6.2, 6.2, 39), "concrete_white"))
    for face in range(4):                                     # stepped fins, setbacks, vertical plates
        f = Mesh()
        z = 1.0
        while z < 37:
            h = float(rng.uniform(3, 11)); w = float(rng.uniform(3, 9))
            d = float(rng.choice([.6, 1.2, 1.8]))
            cx = float(rng.uniform(-6.2 + w / 2, 6.2 - w / 2))
            f.merge(box((cx - w / 2, 6.2, z), (cx + w / 2, 6.2 + d, min(z + h, 38.5)),
                        "concrete_mid" if rng.random() < .3 else "concrete_white"))
            z += h * float(rng.uniform(.4, .9))
        m.merge(f.rotate("z", 90 * face))
    return m

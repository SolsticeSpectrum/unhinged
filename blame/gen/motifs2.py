"""Families 19-40. Same contract as motifs.py: f(r, S, H) -> Mesh centred on origin, z=0 ground."""
import math
import numpy as np
from meshlib import Mesh, box, cyl, tube, loft, ring_pts, extrude_profile
from motifs import (WH, MD, DK, slabd, plate, rand_holes, capital, wallmesh, arc_band, truss)
import detail as D


def ground(S, mat=DK, t=4):
    return plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -t, 0), mat)


def gear_poly(R, teeth, depth, bore=0):
    pts = []
    for i in range(teeth):
        a = 2 * math.pi * i / teeth
        da = 2 * math.pi / teeth
        for f, rr in ((0.0, R - depth), (.25, R), (.5, R), (.75, R - depth)):
            pts.append(((rr) * math.cos(a + f * da), rr * math.sin(a + f * da)))
    return pts


# 19 ---------------------------------------------------------------- colonnade promenade
def colonnade(r, S, H):
    m = Mesh()
    ch = float(r.choice([30, 48, 70])); sp = float(r.choice([22, 30, 40])); cw = sp * .22
    W = float(r.choice([40, 70]))
    for sg in (-1, 1):
        for x in np.arange(-S / 2 + sp / 2, S / 2, sp):
            cx, cy = x, sg * W / 2
            m.merge(box((cx - cw / 2, cy - cw / 2, 0), (cx + cw / 2, cy + cw / 2, ch), WH))
            m.merge(capital(cx, cy, cw / 2, cw / 2, ch, cw * .6, 5))
            m.merge(box((cx - cw, cy - cw, 0), (cx + cw, cy + cw, 2.2), DK))
        m.merge(box((-S / 2, sg * W / 2 - cw * .9, ch), (S / 2, sg * W / 2 + cw * .9, ch + 5), MD))
        m.merge(box((-S / 2, sg * W / 2 - cw * 1.2, ch + 5), (S / 2, sg * W / 2 + cw * 1.2, ch + 7), WH))
    for x in np.arange(-S / 2 + sp, S / 2, sp * 2):
        m.merge(box((x - 2, -W / 2, ch + 1), (x + 2, W / 2, ch + 5), MD))
    m.merge(ground(S, MD))
    return m


# 20 ---------------------------------------------------------------- suspension/arch bridge
def arch_bridge(r, S, H):
    m = Mesh()
    span = S * .9; rise = float(r.choice([35, 55, 80]))
    deck_z = H * .35
    n = 18
    xs = np.linspace(-span / 2, span / 2, n + 1)
    zs = deck_z + rise * (1 - (2 * xs / span) ** 2)
    for sg in (-1, 1):
        for i in range(n):
            m.merge(cyl((xs[i], sg * 6, zs[i]), (xs[i + 1], sg * 6, zs[i + 1]), 2.2, mat=WH, seg=10))
        for i in range(1, n):
            m.merge(cyl((xs[i], sg * 6, deck_z), (xs[i], sg * 6, zs[i]), .35, mat="black", seg=6, caps=False))
    m.merge(box((-span / 2 - 10, -9, deck_z - 3), (span / 2 + 10, 9, deck_z), DK))
    for sg in (-1, 1):
        m.merge(box((-span / 2 - 10, sg * 8.6 - .2, deck_z), (span / 2 + 10, sg * 8.6 + .2, deck_z + 1.2), "black"))
    for sx in (-1, 1):
        m.merge(box((sx * span / 2 - 6, -10, 0), (sx * span / 2 + 6, 10, deck_z), WH))
    for k in range(2):
        m.merge(box((-6, -10 + k * 0, 0), (6, 10, 0), MD)) if False else None
    m.merge(ground(S, DK))
    return m


# 21 ---------------------------------------------------------------- funnel of stepped rings
def funnel(r, S, H):
    m = Mesh()
    R0 = float(r.choice([70, 90])); steps = int(r.integers(9, 15))
    for i in range(steps):
        R = R0 * (1 - i / (steps + 1.5))
        z = H * (1 - i / steps) * .9
        m.merge(tube((0, 0, z), (0, 0, z + 4), R, R - 7, seg=40, mat=str(r.choice([WH, MD]))))
        m.merge(tube((0, 0, z + 4), (0, 0, z + 5.4), R, R - .8, seg=40, mat=DK))
    for a in np.linspace(0, 360, 6, endpoint=False):
        m.merge(box((0, -1.2, 4), (R0, 1.2, 8), DK).rotate("z", a + r.uniform(-5, 5)).translate(0, 0, H * .92))
    m.merge(cyl((0, 0, 0), (0, 0, H * .5), 3, mat="metal_dark", seg=12, caps=True))
    return m


# 22 ---------------------------------------------------------------- portal gantry crane
def gantry(r, S, H):
    m = Mesh()
    span = float(r.choice([70, 100])); h = float(r.choice([60, 90]))
    for yy in (-S * .3, S * .3):
        for sg in (-1, 1):
            m.merge(box((sg * span / 2 - 3, yy - 3, 0), (sg * span / 2 + 3, yy + 3, h), "metal_dark"))
            m.merge(box((sg * span / 2 - 6, yy - 5, 0), (sg * span / 2 + 6, yy + 5, 3), DK))
        m.merge(truss((-span / 2, yy, h), (span / 2, yy, h), 8, 6))
    m.merge(box((-span / 2 - 4, -S * .3 - 3, h + 8), (span / 2 + 4, -S * .3 + 3, h + 9), "metal_dark")) if False else None
    ty = float(r.uniform(-S * .3, S * .3)); tx = float(r.uniform(-span / 3, span / 3))
    m.merge(box((tx - 4, -S * .3, h + 8.5), (tx + 4, S * .3, h + 12), "metal_dark"))
    m.merge(cyl((tx, ty, h + 8.5), (tx, ty, h * .35), .6, mat="black", seg=6, caps=False))
    m.merge(box((tx - 3, ty - 3, h * .35 - 6), (tx + 3, ty + 3, h * .35), "metal_dark"))
    for yy in (-S * .38, S * .38):
        m.merge(box((-S / 2, yy - .8, 0), (S / 2, yy + .8, 1.5), "metal_dark"))
    for k in range(int(r.integers(2, 5))):
        m.merge(box((r.uniform(-span / 2, span / 2) - 6, r.uniform(-S * .3, S * .3) - 6, 0), (0, 0, 0), WH)) if False else None
        x, y = r.uniform(-span / 2 + 8, span / 2 - 8), r.uniform(-S * .3, S * .3)
        m.merge(box((x - 7, y - 7, 0), (x + 7, y + 7, r.uniform(8, 20)), MD))
    m.merge(ground(S))
    return m


# 23 ---------------------------------------------------------------- lattice mast
def lattice_mast(r, S, H):
    m = Mesh()
    cnt = int(r.integers(1, 4))
    for k in range(cnt):
        cx, cy = r.uniform(-S / 3, S / 3, 2) if cnt > 1 else (0, 0)
        w0, w1 = float(r.choice([22, 34])), float(r.choice([4, 7])); hh = H * r.uniform(1.0, 1.35)
        n = int(r.integers(7, 12))
        zs = np.linspace(0, hh, n + 1); ws = np.linspace(w0, w1, n + 1)
        for i in range(n + 1):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    if i < n:
                        m.merge(cyl((cx + sx * ws[i] / 2, cy + sy * ws[i] / 2, zs[i]), (cx + sx * ws[i + 1] / 2, cy + sy * ws[i + 1] / 2, zs[i + 1]), .9, mat="metal_dark", seg=6))
            for (a, b, c, d) in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
                m.merge(cyl((cx + a * ws[i] / 2, cy + b * ws[i] / 2, zs[i]), (cx + c * ws[i] / 2, cy + d * ws[i] / 2, zs[i]), .5, mat="metal_dark", seg=6))
            if i < n:
                for (a, b, c, d) in ((-1, -1, 1, -1), (1, -1, 1, 1)):
                    m.merge(cyl((cx + a * ws[i] / 2, cy + b * ws[i] / 2, zs[i]), (cx + c * ws[i + 1] / 2, cy + d * ws[i + 1] / 2, zs[i + 1]), .4, mat="metal_dark", seg=6))
            if i % 3 == 2:
                m.merge(box((cx - ws[i] / 2 - 3, cy - ws[i] / 2 - 3, zs[i]), (cx + ws[i] / 2 + 3, cy + ws[i] / 2 + 3, zs[i] + .8), MD))
    m.merge(ground(S))
    return m


# 24 ---------------------------------------------------------------- gear works
def gear_works(r, S, H):
    m = Mesh()
    m.merge(wallmesh(14, S, 0, H, [], r))
    x, z = -S * .35, H * .35
    for i in range(int(r.integers(4, 8))):
        R = float(r.choice([14, 20, 28, 36])); teeth = int(R * 1.1)
        poly = gear_poly(R, teeth, 2.2)
        g = extrude_profile(poly, -4, 4, "metal_dark").translate(x, -11, z) if False else extrude_profile([(px + x, pz + z) for px, pz in poly], -17, -9, "metal_dark")
        m.merge(g)
        m.merge(cyl((x, -18, z), (x, -8, z), R * .18, mat=MD, seg=14))
        x += R + float(r.choice([14, 20, 28])) * .0 + r.uniform(0, 4) + (R * .9 if i else 0) * 0
        z += r.uniform(-16, 16)
        z = min(max(z, 24), H - 24)
        x += float(r.choice([14, 20, 28])) + R * .55
        if x > S * .45:
            break
    for _ in range(int(r.integers(2, 5))):
        m.merge(cyl((r.uniform(-S / 2, S / 2), -9, 0), (0, -9, 0), 1, mat="black", seg=6)) if False else None
    m.merge(ground(S))
    return m


# 25 ---------------------------------------------------------------- cantilevered concrete stack
def bunker_stack(r, S, H):
    m = Mesh()
    z = 0.0
    core = float(r.choice([26, 40]))
    m.merge(box((-core / 2, -core / 2, 0), (core / 2, core / 2, H), MD))
    for i in range(int(r.integers(5, 9))):
        h = r.uniform(10, 16)
        ox, oy = r.uniform(-.5, .5, 2) * core
        sx, sy = r.uniform(.9, 2.6) * core, r.uniform(.9, 2.2) * core
        c = np.array([ox, oy, z + h / 2]); s3 = np.array([sx, sy, h])
        m.merge(box(c - s3 / 2, c + s3 / 2, str(r.choice([WH, WH, DK]))))
        for k in range(int(sx // 5)):
            x = ox - sx / 2 + 2.5 + k * 5
            m.merge(box((x - .6, oy - sy / 2 - .15, z + h * .35), (x + .6, oy - sy / 2, z + h * .8), "black"))
            m.merge(box((x - .6, oy + sy / 2, z + h * .35), (x + .6, oy + sy / 2 + .15, z + h * .8), "black"))
        z += h + r.uniform(0, 5)
        if z > H:
            break
    m.merge(ground(S, MD))
    return m


# 26 ---------------------------------------------------------------- cooling towers
def cooling_towers(r, S, H):
    m = Mesh()
    for k in range(int(r.integers(2, 5))):
        cx, cy = r.uniform(-S / 3, S / 3, 2); Rb = r.uniform(26, 40); Rw = Rb * r.uniform(.55, .7); hh = H * r.uniform(.8, 1.2)
        zs = np.linspace(0, hh, 14)
        secs = []
        for z in zs:
            t = z / hh
            rad = Rw + (Rb - Rw) * ((2 * abs(t - .62)) ** 2)
            secs.append(ring_pts((cx, cy, z), (0, 0, 1), rad, 28))
        m.merge(loft(secs, WH, True, True))
        for z in zs[1::3]:
            t = z / hh; rad = Rw + (Rb - Rw) * ((2 * abs(t - .62)) ** 2)
            m.merge(tube((cx, cy, z), (cx, cy, z + .8), rad * 1.02, rad * .97, seg=28, mat=DK))
        for a in np.linspace(0, 2 * math.pi, 12, endpoint=False):
            m.merge(box((Rb - 2, -2.5, 0), (Rb + 1, 2.5, 7), "black").rotate("z", math.degrees(a)).translate(cx, cy, 0))
    m.merge(ground(S, MD))
    return m


# 27 ---------------------------------------------------------------- rail viaduct on trestles
def rail_viaduct(r, S, H):
    m = Mesh()
    h = float(r.choice([30, 50, 70])); bay = float(r.choice([18, 26]))
    for x in np.arange(-S / 2, S / 2 + .1, bay):
        for sy in (-1, 1):
            m.merge(box((x - 1.4, sy * 7 - 1.4, 0), (x + 1.4, sy * 7 + 1.4, h), WH))
        if x < S / 2 - 1:
            nz = 3
            for k in range(nz):
                z0, z1 = h * k / nz, h * (k + 1) / nz
                m.merge(cyl((x, -7, z0), (x + bay, 7, z1), .5, mat="metal_dark", seg=6))
                m.merge(cyl((x, 7, z0), (x + bay, -7, z1), .5, mat="metal_dark", seg=6))
            m.merge(cyl((x, -7, h * .5), (x, 7, h * .5), .5, mat="metal_dark", seg=6))
    m.merge(box((-S / 2, -9, h), (S / 2, 9, h + 2), DK))
    for yy in (-3.2, -1.7, 1.7, 3.2):
        m.merge(box((-S / 2, yy - .12, h + 2), (S / 2, yy + .12, h + 2.4), "metal_dark"))
    for x in np.arange(-S / 2, S / 2, 2.2):
        m.merge(box((x, -4.2, h + 2), (x + .6, 4.2, h + 2.2), "black"))
    for k, x in enumerate(np.arange(-S / 2 + bay / 2, S / 2, bay * 2)):
        m.merge(cyl((x, -9, h), (x, -9, h + 18), .25, mat="black", seg=6, caps=False))
    m.merge(ground(S))
    return m


# 28 ---------------------------------------------------------------- stacks (library of babel)
def stacks(r, S, H):
    m = Mesh()
    sp = float(r.choice([9, 12, 16])); levels = int(r.integers(3, 7)); lh = H / levels
    n = int(S // sp)
    for i in range(n):
        x = -S / 2 + (i + .5) * sp
        if r.random() < .08:
            continue
        gaps = [(r.uniform(-S / 2 + 10, S / 2 - 10), r.uniform(8, 20)) for _ in range(int(r.integers(1, 4)))]
        ops = [(g - w / 2, g + w / 2, 0, lh * .8) for g, w in gaps] + [(g - w / 2, g + w / 2, lh * 2, lh * 2.8) for g, w in gaps if r.random() < .5]
        m.merge(wallmesh(1.6, S, 0, H, ops, r).rotate("z", 90).translate(x, 0, 0))
    for l in range(1, levels):
        z = l * lh
        m.merge(box((-S / 2, -S / 2, z - .5), (S / 2, S / 2, z)) if False else Mesh())
        for i in range(0, n, 2):
            x = -S / 2 + (i + .5) * sp
            m.merge(box((x - sp / 2 + .6, -S / 2, z - .4), (x + sp / 2 - .6, S / 2, z)) if False else box((x - sp * .5, -S / 2, z - .4), (x + sp * .5, S / 2, z), "metal_dark"))
    m.merge(ground(S, MD))
    return m


# 29 ---------------------------------------------------------------- amphitheatre
def amphitheatre(r, S, H):
    m = Mesh()
    n = int(r.integers(10, 18)); R0 = S * .48; Rr = R0 * r.uniform(.15, .3)
    th = H * .6 / n
    arc0 = math.radians(float(r.choice([0, 20, 40])))
    for i in range(n):
        Ro = Rr + (R0 - Rr) * (i + 1) / n
        Ri = Rr + (R0 - Rr) * i / n
        poly = arc_band(Ri, Ro, arc0, 2 * math.pi - arc0, 40)
        z = th * i
        m.merge(extrude_profile([(px, pz) for px, pz in poly], 0, 1, MD)) if False else None
        m.merge(tube((0, 0, 0), (0, 0, z + th), Ro, Ri, seg=44, mat=str(r.choice([WH, WH, MD]))))
    for a in np.linspace(0, 360, 8, endpoint=False):
        m.merge(box((Rr, -1.6, 0), (R0, 1.6, H * .6 + .2), DK).rotate("z", a + 22)) if False else None
    m.merge(cyl((0, 0, 0), (0, 0, 2), Rr, mat=DK, seg=30))
    m.merge(box((-3, -3, 0), (3, 3, H * .8), WH))
    return m


# 30 ---------------------------------------------------------------- honeycomb slab
def honeycomb(r, S, H):
    m = Mesh()
    rad = float(r.choice([4, 6, 9])); L = float(r.choice([8, 14, 22]))
    z0 = H * .3
    dx, dy = rad * 1.8, rad * 1.56
    for j, y in enumerate(np.arange(-S / 2, S / 2, dy)):
        for x in np.arange(-S / 2 + (rad * .9 if j % 2 else 0), S / 2, dx):
            if r.random() < .05:
                continue
            m.merge(tube((x, y, z0), (x, y, z0 + L), rad, rad - .5, seg=6, mat=str(r.choice([WH, WH, MD]))).rotate("z", 30) if False else
                    tube((x, y, z0), (x, y, z0 + L), rad, rad - .5, seg=6, mat=str(r.choice([WH, WH, MD]))))
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.merge(box((sx * S / 2 - 3, sy * S / 2 - 3, 0), (sx * S / 2 + 3, sy * S / 2 + 3, z0 + L + 6), WH))
    m.merge(ground(S))
    return m


# 31 ---------------------------------------------------------------- chimney cluster
def chimneys(r, S, H):
    m = Mesh()
    for _ in range(int(r.integers(5, 10))):
        x, y = r.uniform(-S / 2 + 15, S / 2 - 15, 2); R = r.uniform(5, 12); hh = r.uniform(.7, 1.5) * H
        m.merge(cyl((x, y, 0), (x, y, hh), R, R * .55, seg=20, mat=str(r.choice([MD, WH]))))
        for z in np.arange(r.uniform(10, 20), hh, r.uniform(16, 28)):
            rr = R + (R * .55 - R) * z / hh
            m.merge(tube((x, y, z), (x, y, z + 2.2), rr * 1.12, rr * .95, seg=20, mat=DK))
        rr = R * .55
        m.merge(tube((x, y, hh - 3), (x, y, hh), rr * 1.3, rr * 1.0, seg=20, mat=DK))
        m.merge(cyl((x, y, 0), (x, y - 40, 4), R * .5, seg=12, mat="metal_dark", caps=False)) if False else None
        m.merge(cyl((x, y, 4), (x + r.uniform(-50, 50), y + r.uniform(-50, 50), 4), R * .25, mat="metal_dark", seg=10, caps=False))
    m.merge(ground(S, MD))
    return m


# 32 ---------------------------------------------------------------- terraced canal (stepped basins)
def terraced_canal(r, S, H):
    m = Mesh()
    n = int(r.integers(5, 9)); L = S / n; W = float(r.choice([40, 60]))
    for i in range(n):
        z = H * .6 * (1 - i / n)
        x0 = -S / 2 + i * L
        m.merge(box((x0, -W / 2, z - 3), (x0 + L, W / 2, z), MD))
        for sg in (-1, 1):
            m.merge(box((x0, sg * W / 2 - (0 if sg < 0 else 0) - (3 if sg > 0 else 0) * 0, z), (x0 + L, sg * W / 2 + sg * 5, z + 12), WH)) if False else m.merge(
                box((x0, min(sg * W / 2, sg * (W / 2 + 6)), z - 3), (x0 + L, max(sg * W / 2, sg * (W / 2 + 6)), z + 12), WH))
        m.merge(box((x0 + L - 2, -W / 2, z - 3), (x0 + L, W / 2, z + 2), DK))
        m.merge(box((x0 + L - 5, -W / 2 + 2, z + 8), (x0 + L, -W / 2 + 6, z + 14), "metal_dark")) if i % 2 == 0 else Mesh()
    m.merge(box((-S / 2, -W / 2 - 6, -4), (S / 2, W / 2 + 6, 0), DK))
    return m


# 33 ---------------------------------------------------------------- helical ramp
def helix_ramp(r, S, H):
    m = Mesh()
    Rc = float(r.choice([14, 22])); Rw = Rc + float(r.choice([16, 22])); turns = float(r.choice([3, 4.5])); n = int(turns * 40)
    for i in range(n):
        a0 = 2 * math.pi * turns * i / n; a1 = 2 * math.pi * turns * (i + 1) / n
        z0, z1 = H * i / n * .95, H * (i + 1) / n * .95
        pa, pb = (Rc * math.cos(a0), Rc * math.sin(a0)), (Rw * math.cos(a0), Rw * math.sin(a0))
        pc, pd = (Rw * math.cos(a1), Rw * math.sin(a1)), (Rc * math.cos(a1), Rc * math.sin(a1))
        V = [[*pa, z0 - 1.5], [*pb, z0 - 1.5], [*pc, z1 - 1.5], [*pd, z1 - 1.5], [*pa, z0], [*pb, z0], [*pc, z1], [*pd, z1]]
        F = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]
        m.add(MD, V, F)
        c = ((Rw + .3) * math.cos(a0), (Rw + .3) * math.sin(a0))
        if i % 3 == 0:
            m.merge(box((c[0] - .25, c[1] - .25, z0), (c[0] + .25, c[1] + .25, z0 + 1.2), "metal_dark"))
    m.merge(cyl((0, 0, 0), (0, 0, H), Rc - 1, mat=WH, seg=24))
    m.merge(ground(S, MD))
    return m


# 34 ---------------------------------------------------------------- suspended box room
def suspended_box(r, S, H):
    m = Mesh()
    zt = H * .95
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, zt, zt + 8), DK))
    w, d, h = r.uniform(40, 80), r.uniform(30, 60), r.uniform(20, 36); zb = r.uniform(.2, .5) * H
    c = np.array([0, 0, zb + h / 2]); sz = np.array([w, d, h])
    m.merge(box(c - sz / 2, c + sz / 2, WH)).merge(D.windows_on_box(c, sz, r, lit=.2))
    m.merge(box((-w / 2 - 2, -d / 2 - 2, zb + h), (w / 2 + 2, d / 2 + 2, zb + h + 2), DK))
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.merge(cyl((sx * w * .45, sy * d * .45, zb + h + 2), (sx * w * .45, sy * d * .45, zt), 1.4, mat="black", seg=8, caps=False))
            m.merge(cyl((sx * w * .45, sy * d * .45, zt - 3), (sx * w * .45, sy * d * .45, zt), 3, mat=DK, seg=10))
    m.merge(box((-1, -d / 2 - 1.2, zb + 4), (1, -d / 2, zb + 12), "glow"))
    return m


# 35 ---------------------------------------------------------------- scaffold cube around half-built block
def scaffold(r, S, H):
    m = Mesh()
    w = S * .5; d = S * .5; h = H * 1.0
    core = box((-w * .3, -d * .3, 0), (w * .3, d * .3, h * .55), WH)
    m.merge(core)
    bay, lift = 6.0, 4.0
    for x in np.arange(-w / 2, w / 2 + .1, bay):
        for y in (-d / 2, d / 2):
            m.merge(cyl((x, y, 0), (x, y, h), .25, mat="metal_dark", seg=6, caps=False))
    for y in np.arange(-d / 2, d / 2 + .1, bay):
        for x in (-w / 2, w / 2):
            m.merge(cyl((x, y, 0), (x, y, h), .25, mat="metal_dark", seg=6, caps=False))
    for z in np.arange(lift, h, lift):
        for y in (-d / 2, d / 2):
            m.merge(cyl((-w / 2, y, z), (w / 2, y, z), .18, mat="metal_dark", seg=6, caps=False))
        for x in (-w / 2, w / 2):
            m.merge(cyl((x, -d / 2, z), (x, d / 2, z), .18, mat="metal_dark", seg=6, caps=False))
        if r.random() < .6:
            m.merge(box((-w / 2, -d / 2, z), (w / 2, -d / 2 + 1.6, z + .12), MD))
    for x in np.arange(-w / 2, w / 2, bay * 2):
        m.merge(cyl((x, -d / 2, 0), (x + bay * 2, -d / 2, h * .6), .15, mat="metal_dark", seg=6))
    m.merge(ground(S, MD))
    return m


# 36 ---------------------------------------------------------------- blast door sequence
def blast_doors(r, S, H):
    m = Mesh()
    W, hh = float(r.choice([22, 34])), float(r.choice([26, 40]))
    n = int(r.integers(3, 6)); sp = S / (n + 1)
    for i in range(n):
        y = -S / 2 + (i + 1) * sp
        fr = wall_x_mesh(60, 14, hh * 1.4, W, hh)
        m.merge(fr.translate(0, y, 0))
        open_ = r.uniform(0, 1)
        m.merge(box((-W / 2, y - 4, hh * (1 - open_ * .0)), (W / 2, y + 4, hh * (1 + open_ * .0)), "metal_dark")) if False else None
        lo = hh * open_ * .85
        m.merge(box((-W / 2 + .3, y - 3, lo), (W / 2 - .3, y + 3, lo + hh * .98), "metal_dark")) if lo < hh * .9 else None
        for k in range(5):
            m.merge(box((-W / 2 - 1, y - 5, lo + hh * k / 5 + 1), (-W / 2, y + 5, lo + hh * k / 5 + 3), DK)) if False else None
        m.merge(box((-W / 2 - 2, y + 4, 0), (-W / 2, y + 7, hh + 6), DK))
        m.merge(box((W / 2, y + 4, 0), (W / 2 + 2, y + 7, hh + 6), DK))
    for sg in (-1, 1):
        m.merge(box((sg * (W / 2 + 7), -S / 2, 0), (sg * (W / 2 + 7) + sg * 14 if False else sg * (W / 2 + 21), S / 2, hh * 1.6), MD)) if False else None
    for sg in (-1, 1):
        m.merge(box((sg * (W / 2 + 14) - 7, -S / 2, 0), (sg * (W / 2 + 14) + 7, S / 2, hh * 1.4), MD))
    m.merge(ground(S, MD))
    return m


def wall_x_mesh(L, T, Hh, W, hh):
    from prefabs2 import wall_x
    return wall_x(-T / 2, T / 2, -L / 2, L / 2, 0, Hh, [(-W / 2, W / 2, 0, hh)], WH)


# 37 ---------------------------------------------------------------- radiator fins
def fins(r, S, H):
    m = Mesh()
    sp = float(r.choice([6, 9, 14])); th = sp * .35; depth = float(r.choice([40, 70]))
    for x in np.arange(-S / 2, S / 2, sp):
        hh = H * r.uniform(.6, 1.0)
        m.merge(box((x, -depth / 2, 0), (x + th, depth / 2, hh), str(r.choice([WH, MD]))))
        for z in np.arange(8, hh, 14):
            m.merge(box((x - .4, -depth / 2 - .3, z), (x + th + .4, -depth / 2 + 1.2, z + 1.4), DK))
    for y in (-depth / 2, depth / 2):
        m.merge(box((-S / 2 - 2, y - 2, 0), (S / 2 + 2, y + 2, 6), DK))
    m.merge(box((-S / 2, -depth / 2, H), (S / 2, depth / 2, H + 4), MD)) if False else None
    m.merge(ground(S, MD))
    return m


# 38 ---------------------------------------------------------------- flying buttresses
def flying_buttresses(r, S, H):
    m = Mesh()
    m.merge(wallmesh(16, S, 0, H, [], r))
    n = int(r.integers(4, 8)); out = float(r.choice([40, 60])); sp = S / (n + 1)
    for i in range(n):
        x = -S / 2 + (i + 1) * sp
        m.merge(box((x - 5, -8 - out - 6, 0), (x + 5, -8 - out + 6, H * .75), WH))
        poly = [(a, b) for a, b in arc_band(out * .5, out * .5 + 5, 0, math.pi / 2, 16)]
        m.merge(extrude_profile([(-8 - out * .5 - px + out * .0, H * .72 + pz - out * .0) for px, pz in poly][::-1], x - 2.5, x + 2.5, MD) if False else Mesh())
        a0 = (-8, H * .8); a1 = (-8 - out, H * .6)
        for k in range(10):
            t0, t1 = k / 10, (k + 1) / 10
            def pt(t):
                return (a0[0] + (a1[0] - a0[0]) * t, a0[1] + (a1[1] - a0[1]) * t + 14 * math.sin(math.pi * t))
            p, q = pt(t0), pt(t1)
            m.merge(cyl((x, p[0], p[1]), (x, q[0], q[1]), 2.6, mat=WH, seg=8))
    m.merge(ground(S, MD))
    return m


# 39 ---------------------------------------------------------------- obelisk court
def obelisk_court(r, S, H):
    m = Mesh()
    n = int(r.integers(5, 9)); w0 = S * .95
    for i in range(n):
        w = w0 * (1 - i / n)
        z = -i * 5
        m.merge(box((-w / 2, -w / 2, z - 5), (w / 2, w / 2, z), str(r.choice([WH, MD]))))
    zb = -n * 5 + 0
    for _ in range(int(r.integers(5, 13))):
        x, y = r.uniform(-S / 2 * .8, S / 2 * .8, 2); w = r.uniform(7, 15); h = r.uniform(.6, 1.6) * H
        secs = [np.array([[x - w, y - w, zb], [x + w, y - w, zb], [x + w, y + w, zb], [x - w, y + w, zb]]),
                np.array([[x - w * .5, y - w * .5, zb + h * .9], [x + w * .5, y - w * .5, zb + h * .9], [x + w * .5, y + w * .5, zb + h * .9], [x - w * .5, y + w * .5, zb + h * .9]]),
                np.array([[x, y, zb + h], [x, y, zb + h], [x, y, zb + h], [x, y, zb + h]])]
        m.merge(loft(secs[:2], WH, True, True))
        m.merge(box((x - w * .5, y - w * .5, zb + h * .9), (x + w * .5, y + w * .5, zb + h * .9 + 3), DK))
    return m.translate(0, 0, n * 5)


# 40 ---------------------------------------------------------------- tube bundles
def tube_bundle(r, S, H):
    m = Mesh()
    for k in range(int(r.integers(2, 5))):
        zc = r.uniform(15, H - 15); yc = r.uniform(-S / 3, S / 3)
        along_x = r.random() < .5
        cnt = int(r.integers(3, 9)); rad = float(r.choice([2, 3.2, 5]))
        for j in range(cnt):
            ang = 2 * math.pi * j / cnt
            off = (rad * 2.1 * math.cos(ang), rad * 2.1 * math.sin(ang)) if cnt > 3 else ((j - cnt / 2) * rad * 2.1, 0)
            p0 = (-S / 2, yc + off[0], zc + off[1]) if along_x else (yc + off[0], -S / 2, zc + off[1])
            p1 = (S / 2, p0[1], p0[2]) if along_x else (p0[0], S / 2, p0[2])
            m.merge(cyl(p0, p1, rad, mat=str(r.choice(["metal_dark", "metal_dark", MD])), seg=12, caps=False))
        for t in np.arange(-S / 2 + 15, S / 2, 40):
            cl = rad * 2.1 * 1.9
            m.merge(box((t - 1, yc - cl, zc - cl), (t + 1, yc + cl, zc + cl), DK) if along_x else box((yc - cl, t - 1, zc - cl), (yc + cl, t + 1, zc + cl), DK))
            m.merge(box((t - .8, yc - .8, 0), (t + .8, yc + .8, zc - cl), "metal_dark") if along_x else box((yc - .8, t - .8, 0), (yc + .8, t + .8, zc - cl), "metal_dark"))
    m.merge(ground(S))
    return m


MOTIFS2 = dict(colonnade=colonnade, arch_bridge=arch_bridge, funnel=funnel, gantry=gantry, lattice_mast=lattice_mast,
               gear_works=gear_works, bunker_stack=bunker_stack, cooling_towers=cooling_towers, rail_viaduct=rail_viaduct,
               stacks=stacks, amphitheatre=amphitheatre, honeycomb=honeycomb, chimneys=chimneys,
               terraced_canal=terraced_canal, helix_ramp=helix_ramp, suspended_box=suspended_box, scaffold=scaffold,
               blast_doors=blast_doors, fins=fins, flying_buttresses=flying_buttresses, obelisk_court=obelisk_court,
               tube_bundle=tube_bundle)

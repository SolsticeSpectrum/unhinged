"""A library of structurally different megastructure FAMILIES. Each motif(r, S, H) builds one self-contained
design centred on the origin at z=0 (footprint ~S x S, height band ~H) from a numpy Generator `r`.
Every family has internal dials (r-chosen), so one family yields many distinct variants.
Mixed at generation time by styled.py with overlapping footprints, so there is no tile border."""
import os, sys, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import numpy as np
from meshlib import Mesh, box, cyl, tube, loft, ring_pts, extrude_profile
from prefabs2 import wall_x, _SWAP
import detail as D

WH, MD, DK = "concrete_white", "concrete_mid", "concrete_dark"


def slabd(x0, x1, y0, y1, z0, z1, holes=()):
    return dict(x0=x0, x1=x1, y0=y0, y1=y1, z0=z0, z1=z1, holes=list(holes))


def plate(s, mat=WH):
    from megastructure import plate as P
    return P(s["x0"], s["x1"], s["y0"], s["y1"], s["z0"], s["z1"], s["holes"], mat)


def rand_holes(r, x0, x1, y0, y1, n, lo=12, hi=45):
    hs = []
    for _ in range(n):
        w, d = r.uniform(lo, hi, 2)
        cx, cy = r.uniform(x0 + w, x1 - w), r.uniform(y0 + d, y1 - d)
        hs.append((cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2))
    return hs


def capital(cx, cy, hx, hy, ztop, flare, h, mat=WH):
    zs = np.linspace(ztop - h, ztop, 7)
    secs = []
    for z in zs:
        u = ((z - (ztop - h)) / h) ** 2.2
        a, b = hx + flare * u, hy + flare * u
        secs.append(np.array([[cx - a, cy - b, z], [cx + a, cy - b, z], [cx + a, cy + b, z], [cx - a, cy + b, z]]))
    return loft(secs, mat, True, True)


def wallmesh(T, L, zb, H, ops, r, mat=WH):
    m = wall_x(-T / 2, T / 2, -L / 2, L / 2, zb, zb + H, ops, mat)
    o = dict(T=T, L=L, zb=zb, H=H, ops=ops)
    m.merge(D.wall_details(o, r).xform(_SWAP))
    return m


def arc_band(R0, R1, a0, a1, n=14):
    """annular sector polygon (x,z) for arch rings"""
    t = np.linspace(a0, a1, n)
    out = [(R1 * math.cos(a), R1 * math.sin(a)) for a in t] + [(R0 * math.cos(a), R0 * math.sin(a)) for a in t[::-1]]
    return out


# 1 ------------------------------------------------------------------ hall: giant ceiling on huge pillars
def hall_ceiling(r, S, H):
    m = Mesh()
    sp = float(r.choice([70, 95, 125]))
    ps = float(r.choice([14, 20, 28]))
    zc = r.uniform(.55, .9) * H
    t = r.uniform(7, 14)
    ceil = slabd(-S / 2, S / 2, -S / 2, S / 2, zc, zc + t, rand_holes(r, -S / 2, S / 2, -S / 2, S / 2, int(r.integers(0, 4))))
    m.merge(plate(ceil, MD)).merge(D.slab_details(ceil, r))
    fl = slabd(-S / 2, S / 2, -S / 2, S / 2, -6, 0)
    m.merge(plate(fl, MD))
    n = int(S // sp)
    for i in range(n + 1):
        for j in range(n + 1):
            if r.random() < .12:
                continue
            cx, cy = -S / 2 + i * S / n, -S / 2 + j * S / n
            p = dict(x0=cx - ps / 2, x1=cx + ps / 2, y0=cy - ps / 2, y1=cy + ps / 2, z0=0, z1=zc)
            m.merge(box((p["x0"], p["y0"], 0), (p["x1"], p["y1"], zc), WH)).merge(D.pillar_details(p, r))
            m.merge(capital(cx, cy, ps / 2, ps / 2, zc, ps * .45, zc * .18))
            m.merge(box((cx - ps * .8, cy - ps * .8, 0), (cx + ps * .8, cy + ps * .8, 3), DK))
    for _ in range(int(r.integers(2, 6))):
        m.merge(box((r.uniform(-S / 2, S / 2),) * 1 + (r.uniform(-S / 2, S / 2), zc - 6), (0, 0, 0), "glow")) if False else None
    return m


# 2 ------------------------------------------------------------------ canyon: two cliff walls + bridges
def canyon(r, S, H):
    m = Mesh()
    W = float(r.choice([34, 52, 80]))
    Hh = H * r.uniform(.8, 1.0)
    for sg in (-1, 1):
        ops = []
        for _ in range(int(r.integers(2, 7))):
            w, h = r.uniform(8, 28), r.uniform(10, 36)
            x = r.uniform(-S / 2 + w, S / 2 - w); z = r.uniform(4, Hh - h - 4)
            ops.append((x - w / 2, x + w / 2, z, z + h))
        T = r.uniform(14, 26)
        wm = wallmesh(T, S, 0, Hh, ops, r)
        m.merge(wm.translate(0, sg * (W / 2 + T / 2), 0))
        for _ in range(int(r.integers(3, 8))):                 # jutting windowed rooms on the inner face
            sx, sy, sz = r.uniform(8, 22), r.uniform(6, 16), r.uniform(7, 16)
            cx, cz = r.uniform(-S / 2 + 10, S / 2 - 10), r.uniform(8, Hh - 10)
            c = np.array([cx, sg * (W / 2 - sy / 2 + .5), cz]); sz3 = np.array([sx, sy, sz])
            m.merge(box(c - sz3 / 2, c + sz3 / 2, str(r.choice([WH, MD, DK]))))
            m.merge(D.windows_on_box(c, sz3, r))
    for _ in range(int(r.integers(2, 6))):
        z = r.uniform(12, Hh - 6); x = r.uniform(-S / 2 + 10, S / 2 - 10)
        bw = r.uniform(3, 9)
        m.merge(box((x - bw / 2, -W / 2 - 2, z - 1.4), (x + bw / 2, W / 2 + 2, z), "black"))
        m.merge(box((x - .3, -W / 2, z - 7), (x + .3, W / 2, z - 1.4), "black"))
        for k in (-1, 1):
            m.merge(box((x + k * bw / 2 - .05, -W / 2, z), (x + k * bw / 2 + .05, W / 2, z + 1.1), "black"))
    m.merge(plate(slabd(-S / 2, S / 2, -W / 2, W / 2, -8, 0), DK))
    return m


# 3 ------------------------------------------------------------------ shaft: cylindrical well, jutting blocks
def shaft(r, S, H):
    m = Mesh()
    R = float(r.choice([26, 38, 52]))
    seg = 28
    zl = 0.0
    while zl < H:
        h = r.uniform(12, 22)
        for i in range(seg):
            if r.random() < .22:
                continue
            a = 2 * math.pi * i / seg
            arc = 2 * math.pi * R / seg + .1
            out = r.uniform(0, 8) if r.random() < .5 else r.uniform(0, 3)
            c = (0, 0, 0)
            blk = box((R - 2, -arc / 2, zl), (R + 12 + out, arc / 2, zl + h), str(r.choice([WH, WH, MD, DK])))
            if r.random() < .35:
                blk.merge(D.windows_on_box(((R + 12 + out + R - 2) / 2, 0, zl + h / 2), (14 + out, arc, h), r, lit=.18))
            m.merge(blk.rotate("z", math.degrees(a)))
        zl += h
    for k in range(int(H // 28)):
        z = k * 28 + r.uniform(0, 6)
        m.merge(tube((0, 0, z), (0, 0, z + 2.2), R, R - 6, seg=seg, mat=MD))
        for j in range(6):
            a = j * math.pi / 3 + r.uniform(-.1, .1)
            m.merge(box((-R + 4, -.6, z + 2.2), (R - 4, .6, z + 3.4), "black").rotate("z", math.degrees(a)) if r.random() < .5 else Mesh())
    for _ in range(int(r.integers(2, 5))):
        a = r.uniform(0, 2 * math.pi); rad = float(r.choice([2, 3.5, 6]))
        px, py = (R + 16 + rad) * math.cos(a), (R + 16 + rad) * math.sin(a)
        m.merge(cyl((px, py, 0), (px, py, H), rad, mat="metal_dark", seg=12, caps=False))
        for z in range(10, int(H), 24):
            m.merge(cyl((px, py, z), (px, py, z + .9), rad * 1.2, seg=12, mat=MD))
    return m


# 4 ------------------------------------------------------------------ cistern: forest of columns under a low ceiling
def cistern(r, S, H):
    m = Mesh()
    sp = float(r.choice([20, 26, 34]))
    hc = float(r.choice([22, 30, 44]))
    cw = sp * float(r.choice([.22, .3, .4]))
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -5, 0), MD))
    ceil = slabd(-S / 2, S / 2, -S / 2, S / 2, hc, hc + 8, rand_holes(r, -S / 2, S / 2, -S / 2, S / 2, int(r.integers(0, 3)), 8, 25))
    m.merge(plate(ceil, WH)).merge(D.slab_details(ceil, r))
    n = int(S // sp)
    for i in range(n):
        for j in range(n):
            if r.random() < .08:
                continue
            cx = -S / 2 + (i + .5) * S / n + r.uniform(-2, 2); cy = -S / 2 + (j + .5) * S / n + r.uniform(-2, 2)
            round_ = r.random() < .5
            if round_:
                m.merge(cyl((cx, cy, 0), (cx, cy, hc), cw / 2, mat=WH, seg=14, caps=False))
                m.merge(cyl((cx, cy, hc - 4), (cx, cy, hc), cw / 2 * 1.9, cw / 2, seg=14, mat=WH))
            else:
                m.merge(box((cx - cw / 2, cy - cw / 2, 0), (cx + cw / 2, cy + cw / 2, hc), WH))
                m.merge(capital(cx, cy, cw / 2, cw / 2, hc, cw * .5, 4.5))
            if r.random() < .15:
                m.merge(box((cx - .7, cy - .7, hc - 12), (cx + .7, cy + .7, hc - 10.6), "glow"))
    return m


# 5 ------------------------------------------------------------------ pipe forest
def pipe_forest(r, S, H):
    m = Mesh()
    zt = H * .9
    ceil = slabd(-S / 2, S / 2, -S / 2, S / 2, zt, zt + 6)
    m.merge(plate(ceil, DK))
    pts = []
    for _ in range(int(r.integers(14, 30))):
        x, y = r.uniform(-S / 2 + 8, S / 2 - 8, 2); rad = float(r.choice([1.5, 2.5, 4, 7, 11]))
        pts.append((x, y, rad))
        m.merge(cyl((x, y, 0), (x, y, zt), rad, mat="metal_dark", seg=12, caps=False))
        for z in np.arange(r.uniform(8, 20), zt, r.uniform(16, 30)):
            m.merge(cyl((x, y, z), (x, y, z + .9 + rad * .08), rad * 1.2, seg=12, mat=MD))
    for _ in range(int(r.integers(5, 12))):
        a, b = pts[int(r.integers(0, len(pts)))], pts[int(r.integers(0, len(pts)))]
        if a is b:
            continue
        z = r.uniform(10, zt - 8)
        m.merge(cyl((a[0], a[1], z), (b[0], b[1], z), min(a[2], b[2]) * .6, mat="metal_dark", seg=10, caps=False))
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -4, 0), MD))
    return m


# 6 ------------------------------------------------------------------ giant switchback stairwell
def stair_field(r, S, H):
    m = Mesh()
    W = float(r.choice([8, 14, 22]))
    z = H * .95; x = -S * .38; y = -S * .3; dirn = 1
    rise = r.uniform(9, 16)
    run = rise * (.30 / .19)
    L = min(run + 1, S * .7)
    while z > rise + 2:
        m.merge(D.stair_flight(x, y, z, 0, dirn, W, L, rise))
        n_steps = max(2, min(int(rise / .19), int(L / .30)))
        z -= n_steps * .19
        x += dirn * (n_steps * .30 + 4) if True else 0
        dirn = -dirn
        y += W + 3.5
        if y > S * .35:
            y = -S * .3
    Hh = H
    for sg in (-1, 1):
        m.merge(wallmesh(10, S, 0, Hh, [], r).rotate("z", 0).translate(0, sg * (S * .5), 0))
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -4, 0), DK))
    return m


# 7 ------------------------------------------------------------------ aqueduct / viaduct arcades
def aqueduct(r, S, H):
    m = Mesh()
    span = float(r.choice([30, 44, 60]))
    tiers = int(r.choice([1, 2, 2, 3]))
    th = float(r.choice([12, 16]))
    depth = float(r.choice([10, 16]))
    n = int(S // span)
    z = 0.0
    for t in range(tiers):
        h = span * .55 + 6
        for i in range(n):
            x0 = -S / 2 + i * span
            cx = x0 + span / 2
            ring = arc_band(span / 2 - 0.0 - th * .0, span / 2 + 5, 0, math.pi)       # arch band
            poly = [(cx + px, z + pz) for (px, pz) in arc_band(span / 2 - 6, span / 2, 0, math.pi)]
            m.merge(extrude_profile(poly, -depth / 2, depth / 2, WH))
            m.merge(box((x0 - 3, -depth / 2, z), (x0 + 3, depth / 2, z + span / 2), WH)) if False else None
            m.merge(box((x0 - 2.5, -depth / 2, z), (x0 + 2.5, depth / 2, z + h * .5), MD))
            m.merge(box((x0 + 2.5, -depth / 2, z + span / 2 - 1), (x0 + span - 2.5, depth / 2, z + h), WH)) if False else None
        m.merge(box((-S / 2, -depth / 2 - 2, z + span / 2 - 3), (S / 2, depth / 2 + 2, z + span / 2 + 3), WH))
        m.merge(box((S / 2 - 2.5, -depth / 2, z), (S / 2 + 2.5, depth / 2, z + span / 2), MD))
        z += span / 2 + 3
    m.merge(box((-S / 2, -depth / 2 - 2, z), (S / 2, depth / 2 + 2, z + 1.2), DK))
    for side in (-1, 1):
        m.merge(box((-S / 2, side * (depth / 2 + 2) - .3, z + 1.2), (S / 2, side * (depth / 2 + 2) + .3, z + 3), WH))
    return m


# 8 ------------------------------------------------------------------ turbine fan walls
def turbine(r, S, H):
    m = Mesh()
    R = float(r.choice([22, 34, 48]))
    nb = int(r.choice([8, 12, 16, 24]))
    for k in range(int(r.integers(1, 4))):
        yk = (k - 1) * (R * 2.6) + r.uniform(-5, 5)
        fr = wall_x(-4, 4, -R * 1.5, R * 1.5, 0, R * 3, [(-R, R, R * .5, R * 2.5)], DK)
        m.merge(fr.translate(0, yk, 0))
        zc = R * 1.5
        hub = cyl((0, yk - 4, zc), (0, yk + 4, zc), R * .16, mat="metal_dark", seg=16)
        m.merge(hub)
        for i in range(nb):
            a = 360 * i / nb
            bl = box((-R * .07, -1.1, R * .17), (R * .07, 1.1, R * .98), "metal_dark").rotate("z", 0)
            bl = bl.rotate("z", 0).xform(np.array([[1, 0, 0, 0], [0, math.cos(.5), -math.sin(.5), 0], [0, math.sin(.5), math.cos(.5), 0], [0, 0, 0, 1]]))
            bl = bl.rotate("y", a).translate(0, yk, zc)
            m.merge(bl)
        m.merge(tube((0, yk - 5, zc), (0, yk + 5, zc), R * 1.03, R * .97, seg=40, mat=MD))
        for sx in (-1, 1):
            m.merge(box((sx * R * 1.5 - 1, yk - 8, 0), (sx * R * 1.5 + 1, yk + 8, R * 3), WH))
    m.merge(plate(slabd(-R * 2, R * 2, -S / 2, S / 2, -4, 0), MD))
    return m


# 9 ------------------------------------------------------------------ slum wall: stacked rooms on a cliff
def slum_wall(r, S, H):
    from megastructure import rooms_mesh
    m = Mesh()
    m.merge(wallmesh(16, S, 0, H, [], r))
    for i in range(int(r.integers(10, 20))):
        o = dict(id=("sl", i), x=r.uniform(-S / 2 + 12, S / 2 - 12), y=-8 - r.uniform(3, 11), z=r.uniform(2, H - 14),
                 hung=False, n=int(r.integers(2, 7)))
        rm = rooms_mesh(int(r.integers(1 << 20)), o)
        m.merge(rm)
    return m


# 10 ----------------------------------------------------------------- truss field
def truss(p0, p1, h, w, mat="metal_dark", panels=None):
    m = Mesh()
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    ang = math.degrees(math.atan2(dy, dx))
    loc = Mesh()
    t = .9
    loc.merge(box((0, -w / 2, 0), (L, w / 2, t), mat)).merge(box((0, -w / 2, h), (L, w / 2, h + t), mat))
    n = panels or max(2, int(L / (h * 1.2)))
    st = L / n
    for i in range(n + 1):
        loc.merge(box((i * st - .35, -w / 2, 0), (i * st + .35, w / 2, h), mat))
    for i in range(n):
        dl = math.hypot(st, h)
        a = math.degrees(math.atan2(h, st)) * (1 if i % 2 == 0 else -1)
        d = box((0, -.3, -.35), (dl, .3, .35), mat).rotate("y", -a)
        d = d.translate(i * st, 0, 0 if i % 2 == 0 else h)
        loc.merge(d)
    return loc.rotate("z", ang).translate(p0[0], p0[1], p0[2])


def truss_field(r, S, H):
    m = Mesh()
    for lvl in range(int(r.integers(2, 5))):
        z = r.uniform(10, H - 15)
        horiz = r.random() < .5
        for _ in range(int(r.integers(2, 5))):
            off = r.uniform(-S / 2 + 10, S / 2 - 10)
            h, w = float(r.choice([4, 7, 12])), float(r.choice([3, 5, 8]))
            if horiz:
                m.merge(truss((-S / 2, off, z), (S / 2, off, z), h, w))
            else:
                m.merge(truss((off, -S / 2, z), (off, S / 2, z), h, w))
    for _ in range(int(r.integers(4, 9))):
        x, y = r.uniform(-S / 2, S / 2, 2); w = float(r.choice([6, 10, 16]))
        m.merge(box((x - w / 2, y - w / 2, 0), (x + w / 2, y + w / 2, H), WH)).merge(D.pillar_details(dict(x0=x - w / 2, x1=x + w / 2, y0=y - w / 2, y1=y + w / 2, z0=0, z1=H), r))
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -4, 0), DK))
    return m


# 11 ----------------------------------------------------------------- vaulted rib tunnel
def vault(r, S, H):
    m = Mesh()
    span = float(r.choice([44, 64, 90]))
    Rr = span / 2
    sp = float(r.choice([10, 16, 24]))
    for i, y in enumerate(np.arange(-S / 2, S / 2, sp)):
        poly = [(px, pz) for (px, pz) in arc_band(Rr - 3.5, Rr, 0, math.pi)]
        m.merge(extrude_profile(poly, y, y + 3.0, WH))
        m.merge(box((-Rr - 1.5, y, 0), (-Rr + 2, y + 3, 8), MD))
        m.merge(box((Rr - 2, y, 0), (Rr + 1.5, y + 3, 8), MD))
    for k in (0, 1, 2):
        a = math.radians(30 + k * 60)
        m.merge(box((-1, -S / 2, 0), (1, S / 2, 1.6), DK).translate(Rr * math.cos(a), 0, Rr * math.sin(a)) if False else
                cyl((Rr * math.cos(a), -S / 2, Rr * math.sin(a)), (Rr * math.cos(a), S / 2, Rr * math.sin(a)), .9, mat="metal_dark", seg=8))
    m.merge(plate(slabd(-Rr - 4, Rr + 4, -S / 2, S / 2, -3, 0), MD))
    for y in np.arange(-S / 2 + sp / 2, S / 2, sp * 2):                  # infill panels between some ribs
        if r.random() < .5:
            poly = [(px, pz) for (px, pz) in arc_band(Rr - 3.5, Rr - 1.0, 0.05, math.pi - .05)]
            m.merge(extrude_profile(poly, y + 3, y + sp, MD))
    return m


# 12 ----------------------------------------------------------------- ziggurat
def ziggurat(r, S, H):
    m = Mesh()
    tiers = int(r.integers(4, 8))
    w = S * .8
    z = 0.0
    rot = r.uniform(-4, 4)
    for t in range(tiers):
        h = r.uniform(14, 26)
        tier = box((-w / 2, -w / 2, z), (w / 2, w / 2, z + h), str(r.choice([WH, MD])))
        m.merge(tier)
        c = np.array([0, 0, z + h / 2]); sz = np.array([w, w, h])
        m.merge(D.windows_on_box(c, sz, r, lit=.15))
        m.merge(box((-w / 2 - 1, -w / 2 - 1, z + h), (w / 2 + 1, w / 2 + 1, z + h + 1.2), DK))
        z += h + 1.2
        w *= r.uniform(.62, .85)
    m.merge(D.stair_flight(-S * .4, -S * .45, z, 1, 1, 8, S * .9, z))
    return m


# 13 ----------------------------------------------------------------- hanging cables
def cables(r, S, H):
    m = Mesh()
    zt = H * .92
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, zt, zt + 8), DK))
    for _ in range(int(r.integers(14, 40))):
        x, y = r.uniform(-S / 2 + 6, S / 2 - 6, 2); rad = float(r.choice([.5, .9, 1.6, 3.0]))
        zb = r.uniform(5, zt - 25)
        m.merge(cyl((x, y, zb), (x, y, zt), rad, mat="black", seg=8, caps=False))
        if r.random() < .6:
            m.merge(cyl((x, y, zb - 6), (x, y, zb), rad * 3, rad * 1.2, seg=10, mat="metal_dark"))
            m.merge(box((x - rad * 3, y - rad * 3, zb - 12), (x + rad * 3, y + rad * 3, zb - 6), DK))
    for _ in range(int(r.integers(2, 6))):
        a = np.array([r.uniform(-S / 2, S / 2), r.uniform(-S / 2, S / 2)]); b = np.array([r.uniform(-S / 2, S / 2), r.uniform(-S / 2, S / 2)])
        z = zt - r.uniform(5, 40); sag = r.uniform(8, 30); rad = float(r.choice([.7, 1.2, 2.0]))
        pts = [(*(a + (b - a) * t), z - sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 9)]
        for p, q in zip(pts, pts[1:]):
            m.merge(cyl(p, q, rad, mat="black", seg=8))
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -4, 0), DK))
    return m


# 14 ----------------------------------------------------------------- open-grate catwalk deck over a void
def grate_deck(r, S, H):
    m = Mesh()
    z = H * r.uniform(.3, .6)
    sp = 3.0
    for x in np.arange(-S / 2, S / 2 + .1, sp):
        m.merge(box((x - .25, -S / 2, z - .5), (x + .25, S / 2, z), "metal_dark"))
    for y in np.arange(-S / 2, S / 2 + .1, sp):
        m.merge(box((-S / 2, y - .25, z), (S / 2, y + .25, z + .3), "metal_dark"))
    for g in np.arange(-S / 2 + 20, S / 2, 40):
        m.merge(box((g - .8, -S / 2, z - 7), (g + .8, S / 2, z - .5), MD))
        m.merge(box((-S / 2, g - .8, z - 5), (S / 2, g + .8, z - .5), MD))
    for side in range(4):
        for t in np.arange(-S / 2, S / 2 + .1, 4):
            if side < 2:
                m.merge(box((t - .06, (-S / 2 if side == 0 else S / 2) - .06, z), (t + .06, (-S / 2 if side == 0 else S / 2) + .06, z + 1.1), "metal_dark"))
            else:
                m.merge(box(((-S / 2 if side == 2 else S / 2) - .06, t - .06, z), ((-S / 2 if side == 2 else S / 2) + .06, t + .06, z + 1.1), "metal_dark"))
    for k in range(int(r.integers(3, 8))):
        x, y = r.uniform(-S / 2, S / 2, 2)
        m.merge(box((x - .8, y - .8, z - 60), (x + .8, y + .8, z), "metal_dark"))
    for _ in range(int(r.integers(2, 6))):
        x, y = r.uniform(-S / 2 + 10, S / 2 - 10, 2); w = r.uniform(10, 22)
        m.merge(box((x - w / 2, y - w / 2, z), (x + w / 2, y + w / 2, z + r.uniform(6, 18)), str(r.choice([WH, MD]))))
    return m


# 15 ----------------------------------------------------------------- leaning monoliths
def monoliths(r, S, H):
    m = Mesh()
    for _ in range(int(r.integers(6, 14))):
        w, d, h = r.uniform(10, 30), r.uniform(60, 160), r.uniform(70, H * 1.1)
        slab = box((-w / 2, -d / 2, 0), (w / 2, d / 2, h), str(r.choice([WH, MD, DK])))
        for _s in range(int(r.integers(2, 5))):
            slab.merge(box((-w / 2 - .01, r.uniform(-d / 2 + 6, d / 2 - 6) - 1.5, r.uniform(8, h - 20)), (w / 2 + .01, 0, 0), DK)) if False else None
        ax, tilt = ("x" if r.random() < .5 else "y"), r.uniform(-24, 24)
        slab = slab.rotate(ax, tilt).rotate("z", float(r.choice([0, 90]) + r.normal(0, 8)))
        m.merge(slab.translate(r.uniform(-S / 2, S / 2), r.uniform(-S / 2, S / 2), -4))
    return m


# 16 ----------------------------------------------------------------- spine: central column with helical stair + spoked decks
def spine(r, S, H):
    m = Mesh()
    R = float(r.choice([10, 16, 24]))
    m.merge(cyl((0, 0, 0), (0, 0, H), R, mat=WH, seg=24, caps=True))
    for z in np.arange(14, H, r.uniform(26, 40)):
        m.merge(cyl((0, 0, z), (0, 0, z + 2.5), R * 1.35, mat=DK, seg=24))
        for k in range(int(r.integers(3, 8))):
            a = r.uniform(0, 360); L = r.uniform(30, S * .45)
            m.merge(box((R, -2.2, z), (R + L, 2.2, z + 2.2), MD).rotate("z", a))
    n = 140
    for i in range(n):
        a = i * 2 * math.pi / 56
        z = i * H * .95 / n
        step = box((R, -2.4, z), (R + 14, 2.4, z + .6), "concrete_white").rotate("z", math.degrees(a))
        m.merge(step)
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -4, 0), DK))
    return m


# 17 ----------------------------------------------------------------- window wall (lit-window facade)
def window_wall(r, S, H):
    m = Mesh()
    cols, rows = int(r.integers(8, 16)), int(r.integers(4, 9))
    ww, wh = S / cols * r.uniform(.4, .6), H / rows * r.uniform(.45, .65)
    ops = []
    for i in range(cols):
        for j in range(rows):
            if r.random() < .12:
                continue
            cx = -S / 2 + (i + .5) * S / cols; cz = (j + .5) * H / rows
            ops.append((cx - ww / 2, cx + ww / 2, cz - wh / 2, cz + wh / 2))
    m.merge(wallmesh(24, S, 0, H, ops, r))
    for j in range(rows + 1):
        m.merge(box((-S / 2, -16, j * H / rows - 1), (S / 2, 12, j * H / rows + 1.2), MD)) if j % 2 == 0 else Mesh()
    for (a, b, za, zbb) in ops:
        if r.random() < .25:
            cx, cz = (a + b) / 2, (za + zbb) / 2
            m.merge(box((cx - 1, -2, cz - 1), (cx + 1, 2, cz + 1), "glow"))
    return m


# 18 ----------------------------------------------------------------- tank farm
def tank_farm(r, S, H):
    m = Mesh()
    for _ in range(int(r.integers(4, 9))):
        x, y = r.uniform(-S / 2 + 25, S / 2 - 25, 2); rad = r.uniform(10, 26); h = r.uniform(30, H * .9)
        m.merge(cyl((x, y, 0), (x, y, h), rad, mat=MD, seg=24, caps=False))
        m.merge(cyl((x, y, h), (x, y, h + rad * .5), rad, rad * .25, seg=24, mat=WH))
        for z in np.arange(8, h, 12):
            m.merge(tube((x, y, z), (x, y, z + .8), rad * 1.04, rad * .98, seg=24, mat=DK))
        a = r.uniform(0, 2 * math.pi)
        for k in range(int(h // 3)):
            m.merge(box((x + (rad + .1) * math.cos(a) - .4, y + (rad + .1) * math.sin(a) - .4, k * 3), (x + (rad + .6) * math.cos(a) + .4, y + (rad + .6) * math.sin(a) + .4, k * 3 + .15), "metal_dark"))
        m.merge(cyl((x, y, 3), (x + r.uniform(-60, 60), y + r.uniform(-60, 60), 3), 1.8, mat="metal_dark", seg=10, caps=False))
    m.merge(plate(slabd(-S / 2, S / 2, -S / 2, S / 2, -4, 0), DK))
    return m


MOTIFS = dict(hall_ceiling=hall_ceiling, canyon=canyon, shaft=shaft, cistern=cistern, pipe_forest=pipe_forest,
              stair_field=stair_field, aqueduct=aqueduct, turbine=turbine, slum_wall=slum_wall, truss_field=truss_field,
              vault=vault, ziggurat=ziggurat, cables=cables, grate_deck=grate_deck, monoliths=monoliths, spine=spine,
              window_wall=window_wall, tank_farm=tank_farm)

"""BLAME as SOLID MASS with carved voids (not a plain with objects on it).

Space is solid by default. Voids are carved at several scales that ignore each other:
  - big caverns from warped strata noise (thin horizontal plates, thick walls, no clean zones)
  - long axis-aligned trenches/tunnels/shafts of random width (random walks, some dead-end)
  - pillars left standing in tall voids (floor-to-ceiling supports)
  - stair flights carved through solid, leading nowhere in particular
Everything is a pure function of (seed, voxel coordinate) via lattice noise + per-cell hashes, so any chunk
can be evaluated independently (no global state).
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import numpy as np
from meshlib import Mesh


def hash3(seed, ix, iy, iz):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF) / float(0x1000000)


def vnoise(seed, x, y, z):
    """trilinear value noise, x,y,z float arrays in lattice units"""
    x0, y0, z0 = np.floor(x), np.floor(y), np.floor(z)
    fx, fy, fz = x - x0, y - y0, z - z0
    fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (fx if dx else 1 - fx) * (fy if dy else 1 - fy) * (fz if dz else 1 - fz)
                out = out + w * hash3(seed, x0 + dx, y0 + dy, z0 + dz)
    return out


def fbm(seed, x, y, z, oct=4):
    a, s, t = 1.0, 1.0, 0
    n = 0
    for o in range(oct):
        n += a * vnoise(seed + o * 101, x * s, y * s, z * s)
        t += a
        a *= .5
        s *= 2.03
    return n / t


def density(seed, X, Y, Z):
    """>0 = solid. X,Y,Z in metres. Strata: z compressed so features are plate-like, but warped & anisotropy varies in space."""
    wx = (fbm(seed + 1, X / 180, Y / 180, Z / 180, 3) - .5) * 160
    wy = (fbm(seed + 2, X / 180, Y / 180, Z / 180, 3) - .5) * 160
    wz = (fbm(seed + 3, X / 220, Y / 220, Z / 220, 3) - .5) * 90
    x, y, z = X + wx, Y + wy, Z + wz
    # per-place anisotropy: sometimes plates (flat), sometimes towers (tall)
    k = fbm(seed + 4, X / 400, Y / 400, Z / 400, 2)
    zs = 1 / (14 + 70 * k)
    plates = fbm(seed + 5, x / 90, y / 90, z * zs * 90 / 90 * 1.0, 4)
    # bias toward solid with big cavities
    big = fbm(seed + 6, X / 160, Y / 160, Z / 120, 3)
    return (plates - .47) + .55 * (.55 - big) * 0 + .03


def carve_paths(seed, solid, vs, org, nwalks):
    nx, ny, nz = solid.shape
    r = np.random.default_rng(seed + 77)
    for w in range(nwalks):
        p = np.array([r.uniform(0, nx), r.uniform(0, ny), r.uniform(0, nz)])
        ax = int(r.integers(0, 3))
        for seg in range(int(r.integers(3, 9))):
            wd = r.choice([2, 3, 4, 6, 10, 18]) / vs
            ht = r.choice([2.5, 3, 4, 8, 14, 30]) / vs
            L = r.uniform(30, 160) / vs * (1 if r.random() < .7 else .35)
            sg = r.choice([-1, 1])
            q = p.copy()
            q[ax] += sg * L
            lo = np.minimum(p, q).copy()
            hi = np.maximum(p, q).copy()
            for a in range(3):
                if a == ax:
                    continue
                ext = (ht if a == 2 else wd) / 2
                lo[a] -= ext
                hi[a] += ext
            if ax == 2:                                     # vertical shaft: both horizontal extents are width
                for a in (0, 1):
                    lo[a] = p[a] - wd / 2
                    hi[a] = p[a] + wd / 2
            sl = tuple(slice(max(0, int(lo[a])), max(0, min(solid.shape[a], int(hi[a]) + 1))) for a in range(3))
            solid[sl] = False
            p = q
            ax = int(r.choice([a for a in range(3) if a != ax]))
    return solid


def add_pillars(seed, solid, vs, org):
    nx, ny, nz = solid.shape
    r = np.random.default_rng(seed + 88)
    step = int(26 / vs)
    for i in range(0, nx, step):
        for j in range(0, ny, step):
            if r.random() < .25:
                continue
            ci, cj = i + int(r.uniform(-.4, .4) * step), j + int(r.uniform(-.4, .4) * step)
            if not (0 <= ci < nx and 0 <= cj < ny):
                continue
            w = int(max(1, r.choice([5, 8, 12, 20]) / vs))
            col = solid[max(0, ci - w // 2):ci + w // 2 + 1, max(0, cj - w // 2):cj + w // 2 + 1, :].any(axis=(0, 1))
            # fill any void run taller than 14 m (the pillar bridges floor to ceiling)
            z = 0
            while z < nz:
                if not col[z]:
                    z0 = z
                    while z < nz and not col[z]:
                        z += 1
                    if (z - z0) * vs > 14 and z0 > 0 and z < nz:
                        solid[max(0, ci - w // 2):ci + w // 2 + 1, max(0, cj - w // 2):cj + w // 2 + 1, z0:z] = True
                else:
                    z += 1
    return solid


def carve_stairs(seed, solid, vs, nstairs):
    """straight stair flights carved through solid: stepped void wedge, 45 degrees, 3-6 m wide"""
    nx, ny, nz = solid.shape
    r = np.random.default_rng(seed + 99)
    for _ in range(nstairs):
        i, j, k = int(r.uniform(0, nx)), int(r.uniform(0, ny)), int(r.uniform(0, nz))
        ax = int(r.integers(0, 2))
        sg = int(r.choice([-1, 1]))
        wd = int(max(1, r.choice([3, 4, 6]) / vs))
        n = int(r.uniform(30, 120) / vs)
        up = int(r.choice([-1, 1]))
        headroom = int(max(2, 4 / vs))
        for s in range(n):
            ci, cj, ck = (i + sg * s, j, k + up * s) if ax == 0 else (i, j + sg * s, k + up * s)
            if not (0 <= ci < nx and 0 <= cj < ny and 0 <= ck < nz):
                break
            a0, a1 = (ci, ci + 1), (cj - wd // 2, cj + wd // 2 + 1)
            b0, b1 = (cj, cj + 1), (ci - wd // 2, ci + wd // 2 + 1)
            sl = (slice(ci, ci + 1), slice(max(0, cj - wd // 2), cj + wd // 2 + 1)) if ax == 0 else \
                 (slice(max(0, ci - wd // 2), ci + wd // 2 + 1), slice(cj, cj + 1))
            solid[sl + (slice(ck, min(nz, ck + headroom)),)] = False
    return solid


def build_solid(seed, size=(320, 320, 220), vs=4.0, org=(0, 0, 0), walks=26, stairs=10):
    nx, ny, nz = (int(s / vs) for s in size)
    I, J, K = np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing="ij")
    X, Y, Z = (I + .5) * vs + org[0], (J + .5) * vs + org[1], (K + .5) * vs + org[2]
    solid = density(seed, X, Y, Z) > 0
    solid = carve_paths(seed, solid, vs, org, walks)
    solid = add_pillars(seed, solid, vs, org)
    solid = carve_stairs(seed, solid, vs, stairs)
    return solid


def mesh_solid(solid, vs, org=(0, 0, 0)):
    """closed surface of the solid (outside = solid pad, so the box boundary needs no faces). Greedy run-merge along u."""
    pad = np.pad(solid, 1, constant_values=True)
    V, F = [], []
    n = 0
    shape = solid.shape
    for a in range(3):
        u, v = (a + 1) % 3, (a + 2) % 3
        for s in (1, -1):
            nb = np.roll(pad, -s, axis=a)
            face = (pad & ~nb)[1:-1, 1:-1, 1:-1]
            if not face.any():
                continue
            fm = np.moveaxis(face, (a, u, v), (0, 1, 2))   # [layer, u, v]
            for L, uu, vv in zip(*np.nonzero(fm)) if False else [(None, None, None)]:
                pass
            for L in range(fm.shape[0]):
                lay = fm[L]
                if not lay.any():
                    continue
                for vv in np.nonzero(lay.any(axis=0))[0]:
                    row = lay[:, vv]
                    d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
                    st, en = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
                    for u0, u1 in zip(st, en):
                        c = np.zeros((4, 3))
                        plane = (L + (1 if s > 0 else 0)) * vs
                        for q, (uc, vc) in enumerate(((u0, vv), (u1, vv), (u1, vv + 1), (u0, vv + 1))):
                            c[q, a], c[q, u], c[q, v] = plane, uc * vs, vc * vs
                        c += org
                        order = (0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)
                        V.extend(c[list(order)])
                        F.append((n, n + 1, n + 2)); F.append((n, n + 2, n + 3))
                        n += 4
    V = np.array(V); F = np.array(F)
    return V, F


def to_mesh(solid, vs, org, seed):
    V, F = mesh_solid(solid, vs, org)
    # split into 3 tone groups by position hash so slabs vary in value
    cen = V[F].mean(axis=1)
    h = hash3(seed + 9, np.floor(cen[:, 0] / 60), np.floor(cen[:, 1] / 60), np.floor(cen[:, 2] / 30))
    m = Mesh()
    for name, sel in (("concrete_white", h < .45), ("concrete_mid", (h >= .45) & (h < .85)), ("concrete_dark", h >= .85)):
        m.add(name, V, F[sel])
    return m


if __name__ == "__main__":
    import time
    from export import write_glb
    t = time.time()
    seed, vs = 5, 4.0
    sol = build_solid(seed, vs=vs)
    print("solid frac", sol.mean(), "grid", sol.shape, round(time.time() - t, 1), "s")
    m = to_mesh(sol, vs, (0, 0, 0), seed)
    print("tris", m.tri_count(), round(time.time() - t, 1), "s")
    os.makedirs("out", exist_ok=True)
    write_glb(m, "out/vol_a.glb", "vol_a")
    np.save("out/vol_a.npy", sol)

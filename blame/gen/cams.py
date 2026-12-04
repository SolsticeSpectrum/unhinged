import sys, json, numpy as np
sol = np.load(sys.argv[1]); vs = float(sys.argv[2]); n = int(sys.argv[3]); seed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
r = np.random.default_rng(seed)
free = ~sol
idx = np.argwhere(free[2:-2, 2:-2, 2:-2] & free[3:-1, 2:-2, 2:-2] & free[1:-3, 2:-2, 2:-2] & free[2:-2, 3:-1, 2:-2] & free[2:-2, 1:-3, 2:-2] & free[2:-2, 2:-2, 3:-1]) + 2
out = []
def ray(p, d):
    t = 0
    while t < 400:
        q = (p + d * t / vs).astype(int)
        if (q < 0).any() or (q >= sol.shape).any() or sol[tuple(q)]:
            return t
        t += vs * .5
    return t
for _ in range(n):
    c = idx[r.integers(len(idx))]
    # stand on floor if any floor within 3 voxels below
    p = c.astype(float) + .5
    best, bd = None, 0
    for a in np.linspace(0, 2 * np.pi, 24, endpoint=False):
        for e in (-.25, 0, .25):
            d = np.array([np.cos(a), np.sin(a), e]); d /= np.linalg.norm(d)
            L = ray(p, d)
            if L > bd: bd, best = L, d
    pos = p * vs; tgt = pos + best * min(bd, 80)
    # glb space (x, z, -y)
    out.append(dict(px=round(pos[0], 1), py=round(pos[2], 1), pz=round(-pos[1], 1), tx=round(tgt[0], 1), ty=round(tgt[2], 1), tz=round(-tgt[1], 1), fov=75, L=round(bd)))
print(json.dumps(out))

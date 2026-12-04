"""Mixes motif families through space and height. Cell (rx,ry,l) -> one motif, scale, jitter, rotation, all pure
functions of (seed,rx,ry,l). Footprints are scaled up to ~1.5x the cell so neighbours overlap (no tile border);
a cell sometimes carries a smaller second motif at another height, so design families also interpenetrate."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import motifs as MO
import motifs2 as MO2
MO.MOTIFS.update(MO2.MOTIFS2)
from megastructure import rng

CELL, BAND = 210.0, 125.0
NAMES = None
NAMES = list(MO.MOTIFS)

# some families are rarer (set pieces) so they feel like events
WEIGHT = dict(hall_ceiling=1.6, canyon=1.4, cistern=1.3, pipe_forest=1.0, aqueduct=.7, turbine=.6, ziggurat=.5,
              monoliths=.8, spine=.6, shaft=1.0, stair_field=.8, slum_wall=1.0, truss_field=1.0, vault=.8, cables=1.0,
              grate_deck=1.0, window_wall=1.0, tank_farm=.8)


def pick(seed, rx, ry, l, salt=0):
    r = rng(seed, 50 + salt, rx, ry, l)
    w = np.array([WEIGHT.get(n, 1.0) for n in NAMES]); w = w / w.sum()
    return NAMES[int(r.choice(len(NAMES), p=w))], r


def cell_mesh(seed, rx, ry, l):
    """list of (name, mesh) for the cell; mesh already placed in world coordinates"""
    out = []
    for salt, prob in ((0, 1.0), (1, .35)):
        name, r = pick(seed, rx, ry, l, salt)
        if r.random() > prob:
            continue
        s = float(r.uniform(.8, 1.8)) * (1 if salt == 0 else .6)
        m = MO.MOTIFS[name](rng(seed, 60 + salt, rx, ry, l), CELL * 1.15, BAND)
        m = m.scale(s)
        if r.random() < .5:
            m = m.rotate("z", float(r.choice([0, 90, 180, 270])))
        cx = (rx + .5) * CELL + r.uniform(-.3, .3) * CELL
        cy = (ry + .5) * CELL + r.uniform(-.3, .3) * CELL
        cz = l * BAND + r.uniform(-.2, .2) * BAND
        out.append((name, m.translate(cx, cy, cz)))
    return out


def build(seed, rx0, rx1, ry0, ry1, l0, l1):
    from meshlib import Mesh
    M, names = Mesh(), []
    for rx in range(rx0, rx1 + 1):
        for ry in range(ry0, ry1 + 1):
            for l in range(l0, l1 + 1):
                for n, m in cell_mesh(seed, rx, ry, l):
                    M.merge(m); names.append((rx, ry, l, n))
    return M, names


if __name__ == "__main__":
    from export import write_glb
    import time
    t = time.time()
    M, names = build(11, -1, 1, -1, 1, -2, 2)
    print("tris", M.tri_count(), "cells", len(names), round(time.time() - t, 1), "s")
    from collections import Counter
    print(Counter(n[3] for n in names))
    write_glb(M, "out/styled_a.glb", "styled_a")

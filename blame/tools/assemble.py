"""Prototype of the runtime generator: socket-constrained WFC over the prefab kit.

Proves the seam system (any two prefabs whose facing sockets are equal join with no gap) and
is the reference for the Lua generator.  Output: prefabs/_assembly_demo.glb and _variants.glb
    python3 -I tools/assemble.py [seed_count]
"""
import os
import sys
import random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prefabs as P                         # noqa: E402
from build import KIT, OUT                  # noqa: E402
from export import write_glb                # noqa: E402
from meshlib import Mesh                    # noqa: E402

NX, NY, NZ = 7, 7, 3
WEIGHT = {"empty": 14, "column_shaft": 3.0, "floor_deck": 0.25, "tower_a": 0.08, "tower_b": 0.08,
          "wall_panel": 2.0, "fan_wall": 1.6, "bridge_warren": 1.3, "bridge_xbrace": 1.3,
          "bridge_girder": 1.0, "pipe_run_x": 2.0, "pipe_run_z": 2.0, "pipe_corner": 1.5,
          "stairs_spiral": 1.6,
          "canyon_monolith": 0.5, "canyon_lit": 0.5, "canyon_slum": 0.5, "canyon_bridge": 0.5,
          "canyon_bridge_lo": 0.5, "canyon_rim": 0.5, "canyon_base": 0.5,
          "hall_pillared": 1.4, "hall_portal": 0.9, "corridor_x": 1.4,
          "building_a": 0.15, "building_b": 0.15, "pillar_base": 1.2, "pillar_cap": 1.2,
          "shaft_tower_a": 2.4, "shaft_tower_b": 2.4}
OPP = {"+x": "-x", "-x": "+x", "+y": "-y", "-y": "+y", "+z": "-z", "-z": "+z"}
DIRS = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


def build_tiles():
    tiles = [{"name": "empty", "rot": 0, "sock": {f: None for f in P.FACES}, "w": WEIGHT["empty"]}]
    for name, (_, sock, _) in KIT.items():
        seen = set()
        for r in range(4):
            s = P.rotate_sockets(sock, r)
            key = tuple(s[f] for f in P.FACES)
            if key in seen:
                continue
            seen.add(key)
            tiles.append({"name": name, "rot": r, "sock": s, "w": WEIGHT.get(name, 1.0)})
    return tiles


def solve(tiles, seed):
    rng = random.Random(seed)
    n = len(tiles)
    compat = {f: [set(j for j, b in enumerate(tiles) if tiles[i]["sock"][f] == b["sock"][OPP[f]])
                  for i in range(n)] for f in P.FACES}
    dom = {(x, y, z): set(range(n)) for x in range(NX) for y in range(NY) for z in range(NZ)}

    def propagate(stack):
        while stack:
            c = stack.pop()
            for f, d in DIRS.items():
                nb = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
                if nb not in dom:
                    continue
                allowed = set().union(*(compat[f][i] for i in dom[c]))
                new = dom[nb] & allowed
                if not new:
                    return False
                if len(new) != len(dom[nb]):
                    dom[nb] = new
                    stack.append(nb)
        return True

    while True:
        open_cells = [c for c in dom if len(dom[c]) > 1]
        if not open_cells:
            return {c: tiles[next(iter(v))] for c, v in dom.items()}
        c = min(open_cells, key=lambda k: len(dom[k]) + rng.random())
        pick = rng.choices(sorted(dom[c]), weights=[tiles[i]["w"] for i in sorted(dom[c])])[0]
        dom[c] = {pick}
        if not propagate([c]):
            return None


def main():
    tiles = build_tiles()
    tries = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    best, best_seed = None, None
    for s in range(tries):
        sol = solve(tiles, s)
        if sol and (best is None or sum(t["name"] != "empty" for t in sol.values()) >
                    sum(t["name"] != "empty" for t in best.values())):
            best, best_seed = sol, s
    print(f"tiles={len(tiles)}  solved best seed={best_seed}  "
          f"non-empty cells={sum(t['name'] != 'empty' for t in best.values())}/{len(best)}")
    cache = {n: KIT[n][0]() for n in KIT}
    scene = Mesh()
    for (x, y, z), t in best.items():
        if t["name"] == "empty":
            continue
        m = cache[t["name"]].rotate("z", 90 * t["rot"]) if t["rot"] else cache[t["name"]]
        scene.merge(m.translate((x - NX / 2) * 40, (y - NY / 2) * 40, z * 40))
    write_glb(scene, os.path.join(OUT, "_assembly_demo.glb"), "assembly")
    print("assembly tris:", scene.tri_count())

    # procedural families: 6 seeds each, same sockets -> interchangeable
    fam = [
        lambda s: P.bridge_span(s),
        lambda s: P.pipe_run_x(s),
        lambda s: P.wall_panel(s),
        lambda s: P.proc_tower(s),
    ]
    sheet = Mesh()
    for r, f in enumerate(fam):
        for c in range(6):
            sheet.merge(f(100 + r * 10 + c).translate(c * 46.0, -r * 46.0, 0))
    write_glb(sheet, os.path.join(OUT, "_variants.glb"), "variants")
    print("variants tris:", sheet.tri_count())


if __name__ == "__main__":
    main()

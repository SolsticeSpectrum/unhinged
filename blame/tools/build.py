"""Build every prefab -> prefabs/*.glb (review) + *.obj/.mtl (game) + manifest.json, validate seams.

    python3 -I tools/build.py
"""
import json
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prefabs as P                      # noqa: E402
import prefabs2 as Q                     # noqa: E402
import prefabs3 as R                     # noqa: E402
from export import write_glb, write_obj  # noqa: E402
from meshlib import Mesh                 # noqa: E402

OUT = os.path.join(HERE, "..", "prefabs")
EPS = 0.02
SPARSE = {"spiral"}   # seam is a single stair wedge, only containment is checked

# name -> (builder, sockets, description)
KIT = {
    "column_shaft":   (lambda: P.column_shaft(0), P.S(pz="column", mz="column"),
                       "8x8 m structural megacolumn, stacks vertically"),
    "bridge_warren":  (lambda: P.bridge_span(1, 0), P.S(px="bridge", mx="bridge"),
                       "walkway bridge, Warren truss"),
    "bridge_xbrace":  (lambda: P.bridge_span(2, 1), P.S(px="bridge", mx="bridge"),
                       "walkway bridge, X-braced"),
    "bridge_girder":  (lambda: P.bridge_span(4, 3), P.S(px="bridge", mx="bridge"),
                       "walkway bridge, plate girder with lit portholes"),
    "pipe_run_x":     (lambda: P.pipe_run_x(3), P.S(px="pipe3", mx="pipe3"),
                       "triple pipe bundle with flanges, gantries, valve"),
    "pipe_run_z":     (lambda: P.pipe_run_z(5), P.S(pz="vpipe", mz="vpipe"),
                       "four vertical pipes, ring braces, valve"),
    "pipe_corner":    (lambda: P.pipe_corner(0), P.S(mx="pipe3", py="pipe3"),
                       "90 degree sweep of the triple bundle"),
    "wall_panel":     (lambda: P.wall_panel(7), P.S(px="wall_ny", mx="wall_ny", pz="wall_ny", mz="wall_ny"),
                       "armoured wall plate with vents, hatches, light slits"),
    "fan_wall":       (lambda: P.fan_wall(2), P.S(px="wall_ny", mx="wall_ny", pz="wall_ny", mz="wall_ny"),
                       "giant turbine fan in wall plate, 14 twisted blades, guard, stators"),
    "stairs_spiral":  (lambda: P.stairs_spiral(), P.S(pz="spiral", mz="spiral"),
                       "112-step spiral stair around a core, 17.9 HU risers"),
    "floor_deck":     (lambda: P.floor_slab(4), P.S(px="floor_edge", mx="floor_edge", py="floor_edge", my="floor_edge"),
                       "gantry floor deck with crates and tanks"),
    "tower_a":        (lambda: P.proc_tower(3), P.S(px="floor_edge", mx="floor_edge", py="floor_edge", my="floor_edge"),
                       "stacked-tier tower on a deck (procedural, seed 3)"),
    "tower_b":        (lambda: P.proc_tower(11, 1), P.S(px="floor_edge", mx="floor_edge", py="floor_edge", my="floor_edge"),
                       "offset stepped tower on a deck (procedural, seed 11)"),
}
_E = P.S(px="floor_edge", mx="floor_edge", py="floor_edge", my="floor_edge")
_CX = P.S(px="canyon_x", mx="canyon_x", pz="canyon_x", mz="canyon_x")
KIT2 = {
    "canyon_monolith": (lambda: Q.canyon_mid(1, 0), _CX, "smooth concrete canyon walls, panel seams, deep window recesses"),
    "canyon_lit":      (lambda: Q.canyon_mid(2, 1), _CX, "canyon walls with dense lit-window grid, hanging cables"),
    "canyon_slum":     (lambda: Q.canyon_mid(3, 2), _CX, "canyon walls with jutting rooms, shutters, AC units"),
    "canyon_bridge":   (lambda: Q.canyon_mid(4, 0, bridge_zs=(10.5, 30.5)), _CX, "canyon crossed by two truss bridges + cables, portals into wall galleries"),
    "canyon_bridge_lo": (lambda: Q.canyon_mid(5, 2, bridge_zs=(10.5,)), _CX, "slum canyon with one low truss bridge"),
    "canyon_rim":      (lambda: Q.canyon_mid(6, 0, rim=True), P.S(px="canyon_x", mx="canyon_x", mz="canyon_x"), "canyon top: cornice overhang, open above"),
    "canyon_base":     (lambda: Q.canyon_base(), P.S(px="canyon_base_x", mx="canyon_base_x", pz="canyon_x"), "quarter-pipe flared canyon floor"),
    "hall_pillared":   (lambda: Q.hall_pillared(2), P.S(px="hall_edge", mx="hall_edge", py="hall_edge", my="hall_edge"), "34 m high hall, flared pillars, tile floor, glow cubes"),
    "hall_portal":     (lambda: Q.hall_portal(5), P.S(mx="hall_edge", px="corridor"), "hall end bulkhead with doorway into a corridor"),
    "corridor_x":      (lambda: Q.corridor_x(3), P.S(px="corridor", mx="corridor"), "enterable armoured corridor with real windows"),
    "building_a":      (lambda: Q.building_enterable(2), _E, "enterable building: windows, door, 3-4 floors, interior stairs"),
    "building_b":      (lambda: Q.building_enterable(7), _E, "enterable building (seed 7)"),
    "pillar_base":     (lambda: Q.pillar_base(), P.S(pz="column"), "30 m flared pillar foot"),
    "pillar_cap":      (lambda: Q.pillar_cap(), P.S(mz="column"), "pillar capital flaring into a 36 m mega-slab"),
    "shaft_tower_a":   (lambda: Q.shaft_tower(1), P.S(pz="tower", mz="tower"), "cylindrical tower of jutting blocks + giant pipes"),
    "shaft_tower_b":   (lambda: Q.shaft_tower(8), P.S(pz="tower", mz="tower"), "shaft tower variant (seed 8)"),
}
KIT3 = {
    "mega_canyon_a":    (lambda: R.canyon_mega(11), _CX, "BLAME-language canyon wall tile (massing, voids, diagonal stair, cantilevers)"),
    "mega_canyon_b":    (lambda: R.canyon_mega(23), _CX, "BLAME-language canyon wall tile, seed 23"),
    "mega_canyon_bridge": (lambda: R.canyon_mega(37, bridge_zs=(14.0,)), _CX, "mega canyon + one thin black bridge"),
    "mega_canyon_base": (lambda: R.canyon_mega_base(5), P.S(px="canyon_base_x", mx="canyon_base_x", pz="canyon_x"), "quarter-pipe base with monoliths"),
    "megacolumn":       (lambda: R.megacolumn(4), P.S(pz="mega_col", mz="mega_col"), "16 m stepped megacolumn"),
}
KIT.update(KIT2)
KIT.update(KIT3)
PROPS = {   # no sockets: dropped freely by the generator
    "stairs_flight": (lambda: P.stairs_flight(), "straight stair flight, 33 steps, rails, landings"),
    "pipe_tangle":   (lambda: P.pipe_tangle(5), "free-form filleted pipe cluster for open cells"),
}


def _norm(prof):
    """-> list of polygons (N,2). Accepts (a0,a1,b0,b1), a list of rects and/or point lists."""
    if prof is None:
        return []
    if isinstance(prof, tuple) and len(prof) == 4 and not isinstance(prof[0], (tuple, list)):
        prof = [prof]
    out = []
    for p in prof:
        if len(p) == 4 and not isinstance(p[0], (tuple, list)):
            a0, a1, b0, b1 = p
            out.append(np.array([[a0, b0], [a1, b0], [a1, b1], [a0, b1]], float))
        else:
            out.append(np.array(p, float))
    return out


def _dist(pts, poly):
    """0 for points inside the polygon, else distance to its boundary."""
    n = len(poly)
    a, b = poly, np.roll(poly, -1, axis=0)
    px, py = pts[:, 0][:, None], pts[:, 1][:, None]
    ab = b - a
    t = np.clip(((px - a[:, 0]) * ab[:, 0] + (py - a[:, 1]) * ab[:, 1]) / np.maximum((ab ** 2).sum(1), 1e-12), 0, 1)
    d = np.hypot(px - (a[:, 0] + t * ab[:, 0]), py - (a[:, 1] + t * ab[:, 1])).min(1)
    cond = ((a[:, 1] > py) != (b[:, 1] > py)) & \
           (px < (b[:, 0] - a[:, 0]) * (py - a[:, 1]) / np.where(b[:, 1] == a[:, 1], 1e-12, b[:, 1] - a[:, 1]) + a[:, 0])
    inside = (cond.sum(1) % 2) == 1
    return np.where(inside, 0.0, d)


def validate(name, mesh, sockets):
    """Seam test: geometry lying ON a face plane must stay inside the socket profile (rects or
    polygons) and reach its extents; open faces must be empty; nothing may leave the 40 m cell."""
    errs = []
    lo, hi = mesh.bounds()
    if lo[0] < -20 - EPS or hi[0] > 20 + EPS or lo[1] < -20 - EPS or hi[1] > 20 + EPS \
            or lo[2] < -EPS or hi[2] > 40 + EPS:
        errs.append(f"leaves cell: {lo.round(2)} .. {hi.round(2)}")
    allv = np.concatenate([V for _, V, _ in mesh.parts])
    for f in P.FACES:
        ax = "xyz".index(f[1])
        plane = (20.0 if f[0] == "+" else -20.0) if f[1] != "z" else (40.0 if f[0] == "+" else 0.0)
        on = allv[np.abs(allv[:, ax] - plane) < EPS]
        sock = sockets[f]
        if sock is None:
            if len(on):
                errs.append(f"{f}: should be open but {len(on)} verts on plane")
            continue
        polys = _norm(P.SOCKETS[sock](f))
        if not polys:
            errs.append(f"{f}: socket '{sock}' defines no profile for this face")
            continue
        if len(on) == 0:
            errs.append(f"{f}: socket '{sock}' but no geometry on plane")
            continue
        ab = {"x": on[:, [1, 2]], "y": on[:, [0, 2]], "z": on[:, [0, 1]]}[f[1]]
        dmin = np.min([_dist(ab, p) for p in polys], axis=0)
        if dmin.max() > EPS:
            bad = ab[dmin.argmax()]
            errs.append(f"{f}: '{sock}' sticks out of profile by {dmin.max():.2f} at {bad.round(2).tolist()}")
        if sock not in SPARSE:
            for k, p in enumerate(polys):
                near = ab[_dist(ab, p) <= EPS]
                if len(near) == 0:
                    errs.append(f"{f}: '{sock}' part {k} has no geometry")
                    continue
                ea = (near[:, 0].max() - near[:, 0].min()) / (p[:, 0].max() - p[:, 0].min())
                eb = (near[:, 1].max() - near[:, 1].min()) / (p[:, 1].max() - p[:, 1].min())
                if ea < .85 or eb < .85:
                    errs.append(f"{f}: '{sock}' part {k} reaches only ({ea:.0%},{eb:.0%}) of its extents")
    for mat, V, F in mesh.parts[:0]:
        pass
    per_mat = {}
    for mat, V, F in mesh.parts:
        per_mat[mat] = per_mat.get(mat, 0) + len(F)
    for mat, n in per_mat.items():
        if n > 21845:
            errs.append(f"material '{mat}' has {n} tris (> 21,845 Source mesh limit)")
    return errs


def emit(name, mesh, extra=None):
    os.makedirs(OUT, exist_ok=True)
    write_glb(mesh, os.path.join(OUT, name + ".glb"), name)
    write_obj(mesh, os.path.join(OUT, name + ".obj"), name)
    lo, hi = mesh.bounds()
    rec = {"tris": mesh.tri_count(), "materials": mesh.materials(),
           "bounds_m": [lo.round(3).tolist(), hi.round(3).tolist()]}
    rec.update(extra or {})
    return rec


def kit_sheet(names, cols=5, with_humans=False):
    """Kit prefabs on a 50 m pitch, for visual review (optionally with 1.8 m scale figures)."""
    sheet = Mesh()
    for i, n in enumerate(names):
        ox, oy = (i % cols) * 50.0, -(i // cols) * 50.0
        sheet.merge(KIT[n][0]().translate(ox, oy, 0))
        if with_humans:
            sheet.merge(Q.human(ox - 22.5, oy - 22.5, 0.0))
    return sheet


def canyon_scene():
    """3 tiles long x 5 high canyon (120 x 200 m) built only from kit tiles + sockets."""
    s = Mesh()
    for ix in range(3):
        s.merge(KIT["mega_canyon_base"][0]().translate((ix - 1) * 40.0, 0, 0))
        for iz, (n, f) in enumerate([("mega_canyon_a", lambda i: R.canyon_mega(100 + i)),
                                     ("mega_canyon_bridge", lambda i: R.canyon_mega(200 + i, bridge_zs=(14.0,))),
                                     ("mega_canyon_b", lambda i: R.canyon_mega(300 + i)),
                                     ("mega_canyon_a", lambda i: R.canyon_mega(400 + i))], start=1):
            s.merge(f(ix * 7 + iz).translate((ix - 1) * 40.0, 0, iz * 40.0))
    return s


def main():
    manifest = {"cell_m": 40, "m_to_hu": 50, "chunk_cells": 5, "kit": {}, "props": {}}
    bad = 0
    print(f"{'prefab':16} {'tris':>7}  seams")
    for name, (fn, sock, desc) in KIT.items():
        mesh = fn()
        errs = validate(name, mesh, sock)
        bad += len(errs)
        manifest["kit"][name] = emit(name, mesh, {"sockets": sock, "desc": desc})
        print(f"{name:16} {mesh.tri_count():7d}  {'OK' if not errs else 'FAIL'}")
        for e in errs:
            print("      !", e)
    for name, (fn, desc) in PROPS.items():
        mesh = fn()
        manifest["props"][name] = emit(name, mesh, {"desc": desc})
        print(f"{name:16} {mesh.tri_count():7d}  (prop)")
    emit("_kit_sheet", kit_sheet(list(KIT)[:13]))
    emit("_kit_sheet_B", kit_sheet(list(KIT2), cols=4, with_humans=True))
    emit("_kit_sheet_C", kit_sheet(list(KIT3), cols=3, with_humans=True))
    emit("_canyon_scene", canyon_scene())
    manifest["socket_profiles"] = {k: {f: P.SOCKETS[k](f) for f in P.FACES} for k in P.SOCKETS}
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    tot = sum(v["tris"] for v in list(manifest["kit"].values()) + list(manifest["props"].values()))
    print(f"\n{len(KIT)} kit prefabs + {len(PROPS)} props, {tot} tris total; seam errors: {bad}")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)

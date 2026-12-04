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
PROPS = {   # no sockets: dropped freely by the generator
    "stairs_flight": (lambda: P.stairs_flight(), "straight stair flight, 33 steps, rails, landings"),
    "pipe_tangle":   (lambda: P.pipe_tangle(5), "free-form filleted pipe cluster for open cells"),
}


def validate(name, mesh, sockets):
    """Seam test: geometry lying ON a face plane must fill (>=85%) and stay inside the socket
    profile; open faces must be empty; nothing may leave the 40 m cell."""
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
        prof = P.SOCKETS[sock](f)
        if len(on) == 0:
            errs.append(f"{f}: socket '{sock}' but no geometry on plane")
            continue
        if f[1] == "x":
            a, b = on[:, 1], on[:, 2]
        elif f[1] == "y":
            a, b = on[:, 0], on[:, 2]
        else:
            a, b = on[:, 0], on[:, 1]
        alo, ahi, blo, bhi = prof
        if a.min() < alo - EPS or a.max() > ahi + EPS or b.min() < blo - EPS or b.max() > bhi + EPS:
            errs.append(f"{f}: '{sock}' sticks out of profile: a[{a.min():.2f},{a.max():.2f}] b[{b.min():.2f},{b.max():.2f}]")
        cover = ((a.max() - a.min()) * (b.max() - b.min())) / ((ahi - alo) * (bhi - blo))
        # pipes/bridges are sparse inside their bbox, so require the *extent* to be reached
        ext_a = (a.max() - a.min()) / (ahi - alo)
        ext_b = (b.max() - b.min()) / (bhi - blo)
        if sock not in SPARSE and (ext_a < .85 or ext_b < .85):
            errs.append(f"{f}: '{sock}' does not reach profile extents ({ext_a:.0%},{ext_b:.0%})")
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


def kit_sheet():
    """All kit prefabs on a 50 m pitch, for visual review."""
    sheet = Mesh()
    names = list(KIT)
    cols = 5
    for i, n in enumerate(names):
        m = KIT[n][0]()
        sheet.merge(m.translate((i % cols) * 50.0, -(i // cols) * 50.0, 0))
    return sheet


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
    emit("_kit_sheet", kit_sheet())
    manifest["socket_profiles"] = {k: {f: P.SOCKETS[k](f) for f in P.FACES} for k in P.SOCKETS}
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    tot = sum(v["tris"] for v in list(manifest["kit"].values()) + list(manifest["props"].values()))
    print(f"\n{len(KIT)} kit prefabs + {len(PROPS)} props, {tot} tris total; seam errors: {bad}")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)

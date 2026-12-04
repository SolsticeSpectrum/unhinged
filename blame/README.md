# BLAME for Garry's Mod (InfMap) — prefab kit + generator plan

Status: **phase 1 (prefab kits 1+2) done**, phase 2 (Lua generator) not started.

## What the research says

### InfMap (meetric1/gmod-infinite-map, successor: googer/infmap2)
- The map is *not* infinite. All chunks physically occupy the same Source space; a hook decides which
  entities collide, and every entity gets a visual offset by chunk. Default chunk = 10,000 HU (`InfMap.chunk_size`, per-map override).
- A map = an empty BSP whose name has `infmap` as the 2nd word (`gm_infmap_blame`) + Lua in
  `lua/infmap/<mapname>/`. World brushes would loop, so use an empty skybox BSP and generate geometry in Lua.
- InfMap ships `InfMap.parse_obj` (OBJ -> client mesh + physics). The author states it is a *map loader, not an
  on-the-fly object loader*: in-game cost ≈ the same as the model in Blender's material view, collision is built from raw triangles,
  and it burns RAM (Lua vector leak). Visual meshes must stay < 21,845 tris per material.
- infmap2 already generates terrain at runtime from generator functions (`legacy_terrain`, heightmap sampler, simplex).
  Same idea we want for structures.

### Why GTA/San Andreas InfMap ports load for minutes and eat GBs
Workshop pages list 6m45s without collision and **1h14m with collision**, ≥16 GB RAM. Cause: the whole city is *unique* triangle soup,
parsed in Lua at load, with a physics mesh cooked for every triangle, all resident at once.
BLAME is the opposite problem: huge but extremely repetitive. So we never ship or parse a "map".

### Procedural-structure literature used
- Marian Kleineberg, *Infinite WFC city* (2019 + 2023): module blocks on a 3D grid, 6 face "connectors" decide neighbours.
  2019 version needed backtracking and was non-deterministic; **2023 chunk-based version** is deterministic, parallel, reliable:
  pre-generated tiling patches, then each chunk is re-generated at a half-chunk offset against a boundary constraint taken from
  the patches; on failure fall back to the pre-generated patch. That is our runtime algorithm.
- project-blame (xcupsilon, Houdini/Blender/UE): BLAME look = scattered slabs + bridges between faces + pipe bundles + wire,
  mechanical bevel/greeble pass. Confirms the kit composition below.
- Danihelka et al. *infinite street layout* and Wang-tile papers: aligned, non-periodic tiling from small tile sets.

## Design (decisions made)

| Item | Decision |
|---|---|
| Cell | 40 m cube = 2000 HU (1 m = 50 HU). 5×5 cells horizontally = 1 InfMap chunk (10,000 HU). |
| Seams | Every kit prefab touching a cell face reproduces that face's **socket profile** exactly (`prefabs.py: SOCKETS`). Equal sockets ⇒ gap-free join. Variants/seeds of a family share sockets, so procedural variation can never break a seam. |
| Rotation | 90° steps about Z; sockets rotate with the prefab (`rotate_sockets`). |
| Validation | `build.py` checks mesh vertices lying on each face plane against the declared profile (open faces must be empty, nothing may leave the cell). 13/13 pass. |
| Stairs | 112 risers × 17.9 HU (< Source's 18 HU step height), spiral phase continues across the seam. |

Sockets: `column` (8×8 m, ±z) · `bridge` (6 m deck, truss, ±x/±y) · `pipe3` (3 pipes r1.5/2.5/1.5, ±x/±y) · `vpipe` (4 vertical pipes, ±z) ·
`wall_ny`/`wall_nx` (2 m plate, rotation pair) · `spiral` (r8 stairwell, ±z) · `floor_edge` (deck, ±x/±y).

## Files
```
tools/meshlib.py    primitives, lofts, sweeps (numpy only)
tools/prefabs.py    all prefab builders + SOCKETS
tools/build.py      build + seam validation + export     python3 -I tools/build.py
tools/assemble.py   socket-WFC prototype, demo scenes     python3 -I tools/assemble.py
prefabs/*.glb       REVIEW files (Y-up, metres) — open in the Claude app viewer
prefabs/*.obj/.mtl  GAME files (Z-up, Hammer units), one material per group
prefabs/manifest.json  tri counts, bounds, sockets, socket profiles (the Lua generator reads this)
prefabs/_kit_sheet.glb | _assembly_demo.glb | _variants.glb   review scenes
```
Note: the viewer format is **GLB** (binary glTF), not "gbc".

## DIRECTION CHANGE (kit #3) - read this first
Kits #1 and #2 are clean, small-scale and functional (fans, valves, glow strips): that is Portal/industrial, not BLAME/Naissance/Metal Garden.
Kit #3 (`tools/prefabs3.py`) uses the right language: recursive slab massing with accumulated depth, dark back-slab voids, cantilevered
monoliths, a diagonal stair cut into the face, bridges as thin black beams, pale weathered concrete (procedural texture embedded in the GLBs,
UVs in the OBJs), and previews rendered with fog + raking sun (`previews/`). Kits #1/#2 stay only as a source of structure (sockets, hollow
buildings/halls) to be re-skinned; do not judge the project by them.

## Kit #2 (reference-driven: canyons, halls, corridors, enterable buildings, pillars, shaft towers)

| Prefab | Sockets | Notes |
|---|---|---|
| `canyon_monolith/lit/slum` | `canyon_x` ±x,±z | 28 m wide canyon, two 6 m walls. Windows are real openings into a hollow gallery behind the skin (4 storeys per cell, continues across seams). `slum` adds jutting rooms, shutters, AC units, sloped roofs |
| `canyon_bridge`, `canyon_bridge_lo` | `canyon_x` | truss bridges whose decks run through portals into the wall galleries; slack cables across the void |
| `canyon_rim` | `canyon_x` ±x,-z; open above | cornice overhang |
| `canyon_base` | `canyon_base_x` ±x, `canyon_x` +z | quarter-pipe flare (R 9 m) from the references |
| `hall_pillared` | `hall_edge` ±x,±y | 34 m clear height, flared pillars, tile floor, glow cubes, coffered ceiling |
| `hall_portal` | `hall_edge` -x, `corridor` +x | bulkhead + doorway; ring stub matches the corridor |
| `corridor_x` | `corridor` ±x | enterable armoured tube, real windows, inner ribs, light strip |
| `building_a/b` | `floor_edge` ×4 | enterable: door, true window openings, 3–4 floors, stairwell holes + stairs, roof |
| `pillar_base` / `column_shaft` / `pillar_cap` | `column` | stack = flared foot, shaft, capital into a 36 m slab |
| `shaft_tower_a/b` | `tower` ±z | cylinder of jutting blocks + 2 giant pipes (from the tower references) |

Validator now supports polygon profiles (curved canyon base) and fails any mesh over Source's 21,845 tris per material.
Negative-tested: wrong socket claims on 4 prefabs are all rejected.
Exports now carry box-projected UVs (1 texture repeat per 4 m) so Source materials can be applied.

## Fast-load architecture (phase 2)
1. **No map asset.** Shipping content = ~15 prefabs (≈26k tris total) + `manifest.json`. Nothing scales with world size.
2. **Deterministic per-chunk generation** from `hash(seed, chunk)`; generate on approach, free on leave (ring of N chunks) ⇒ bounded RAM.
3. **Build each prefab's IMesh once**, then draw instances (matrix push). Prefer compiling to MDL (studiomdl) so the engine instances them; OBJ->parse_obj is only the fallback.
4. **Collision from primitives, not triangles**: each prefab gets a short list of boxes/cylinders/hulls (deck, column, pipe capsules, step ramp). Collision is created only for the 3×3 chunks around players.
5. **LOD**: distant cells draw as one low-poly proxy per prefab (box/cylinder silhouette) + fog; this is also what gives BLAME its scale.
6. Keep ≤ 21,845 tris per mesh per material (fan_wall at 4.1k, spiral at 4.6k are the largest).

## Known gaps / next
- **Pure local WFC does not control density.** With first-pass weights it stacked canyons back to back into walls of slabs
  (145/147 cells filled). Sparser weights fix the demo, but the real generator needs a coarse layer first
  (canyon network / hall districts / tower fields as a 2D+height layout), then socket-WFC only to fill and dress it.
- Missing: canyon corner/tee/cross tiles, hall-to-canyon transition, ceilings over canyons, megawall tier (5× cells) for far LOD,
  lit-window far facades, textures (UVs exist, materials don't).
- Canyon bottoms are open void by design (BLAME abyss); there is no walkable floor except bridges, galleries and `canyon_base`.
- Look is a first pass: flat materials, no textures yet. BLAME needs much more brutal scale (kilometre walls, huge voids) — add
  large-scale "megawall" and "abyss shaft" prefabs and a coarse LOD tier of 5×-size cells.
- Collision hulls per prefab not authored yet; Source `.smd/.qc` export not written (OBJ is the interchange for now).
- Solver here is plain WFC with restarts; the Lua version should use Kleineberg's offset-patch scheme for determinism.

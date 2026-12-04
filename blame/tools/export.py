"""GLB (review, Y-up metres) and OBJ+MTL (game, Z-up Hammer units) writers. numpy only."""
import json
import struct
import numpy as np
from meshlib import Mesh, HU_PER_M

# name: (rgb, metallic, roughness, emissive_rgb)
MATERIALS = {
    "concrete":       ((0.23, 0.24, 0.26), 0.0, 0.95, None),
    "concrete_light": ((0.42, 0.43, 0.45), 0.0, 0.90, None),
    "metal":          ((0.30, 0.33, 0.37), 0.85, 0.45, None),
    "metal_dark":     ((0.11, 0.12, 0.14), 0.90, 0.50, None),
    "pipe":           ((0.46, 0.48, 0.50), 0.85, 0.38, None),
    "rust":           ((0.36, 0.20, 0.12), 0.40, 0.85, None),
    "hazard":         ((0.80, 0.62, 0.08), 0.30, 0.60, None),
    "concrete_white": ((0.80, 0.81, 0.80), 0.0, 1.0, None),
    "concrete_mid":   ((0.52, 0.53, 0.54), 0.0, 1.0, None),
    "concrete_dark":  ((0.20, 0.21, 0.22), 0.0, 1.0, None),
    "black":          ((0.035, 0.036, 0.04), 0.3, 0.7, None),
    "glow":           ((0.60, 0.85, 1.00), 0.0, 0.50, (0.55, 0.85, 1.0)),
}


def flat_arrays(mesh: Mesh):
    """-> {mat: (V[n,3], N[n,3], I[k])} flat shaded, welded where pos+normal match."""
    by_mat = {}
    for mat, V, F in mesh.parts:
        # every part is a closed solid: if its signed volume is negative the winding is inside-out
        vol = np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum()
        if vol < 0:
            F = F[:, ::-1]
        by_mat.setdefault(mat, []).append((V, F))
    out = {}
    for mat, lst in by_mat.items():
        P, Ns = [], []
        for V, F in lst:
            a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
            n = np.cross(b - a, c - a)
            ln = np.linalg.norm(n, axis=1)
            good = ln > 1e-12                      # drop degenerate tris
            n = n[good] / ln[good][:, None]
            a, b, c = a[good], b[good], c[good]
            P.append(np.stack([a, b, c], 1).reshape(-1, 3))
            Ns.append(np.repeat(n, 3, axis=0))
        P = np.concatenate(P)
        Nn = np.concatenate(Ns)
        key = np.round(np.concatenate([P, Nn], 1), 5)
        uniq, inv = np.unique(key, axis=0, return_inverse=True)
        out[mat] = (uniq[:, :3], uniq[:, 3:], inv.reshape(-1).astype(np.uint32))
    return out


TEXTURED = {"concrete", "concrete_light", "concrete_white", "concrete_mid", "concrete_dark"}


def box_uv(V, N, tile_m=8.0):
    """Box-projected UVs (dominant normal axis), one texture repeat per tile_m metres."""
    ax = np.argmax(np.abs(N), axis=1)
    u = np.where(ax == 0, V[:, 1], V[:, 0])
    v = np.where(ax == 2, V[:, 1], V[:, 2])
    return np.stack([u, v], 1) / tile_m


def write_glb(mesh: Mesh, path, name="prefab"):
    """Z-up metres -> glTF Y-up metres:  (x, y, z) -> (x, z, -y)."""
    arrs = flat_arrays(mesh)
    bin_chunks, views, accessors, prims, mats = [], [], [], [], []
    offset = 0
    images, textures, samplers = [], [], []

    def push(data: bytes, target):
        nonlocal offset
        pad = (-len(data)) % 4
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        bin_chunks.append(data + b"\0" * pad)
        offset += len(data) + pad
        return len(views) - 1

    if any(m in TEXTURED for m in arrs):
        import texgen
        views.append({"buffer": 0, "byteOffset": 0, "byteLength": 0})   # patched below
        png = texgen.png_bytes()
        pad = (-len(png)) % 4
        views[-1].update(byteOffset=offset, byteLength=len(png))
        bin_chunks.append(png + b"\0" * pad)
        offset += len(png) + pad
        images.append({"bufferView": len(views) - 1, "mimeType": "image/png"})
        samplers.append({"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497})
        textures.append({"sampler": 0, "source": 0})
    for mat, (V, N, I) in arrs.items():
        Vy = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1).astype(np.float32)
        Ny = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1).astype(np.float32)
        vp = push(Vy.tobytes(), 34962)
        vn = push(Ny.tobytes(), 34962)
        vt = push(box_uv(V, N).astype(np.float32).tobytes(), 34962)
        vi = push(I.astype(np.uint32).tobytes(), 34963)
        a = len(accessors)
        accessors += [
            {"bufferView": vp, "componentType": 5126, "count": len(Vy), "type": "VEC3",
             "min": Vy.min(0).tolist(), "max": Vy.max(0).tolist()},
            {"bufferView": vn, "componentType": 5126, "count": len(Ny), "type": "VEC3"},
            {"bufferView": vt, "componentType": 5126, "count": len(V), "type": "VEC2"},
            {"bufferView": vi, "componentType": 5125, "count": len(I), "type": "SCALAR"},
        ]
        rgb, metal, rough, emi = MATERIALS[mat]
        m = {"name": mat, "pbrMetallicRoughness": {"baseColorFactor": [*rgb, 1.0],
                                                   "metallicFactor": metal, "roughnessFactor": rough}}
        if emi:
            m["emissiveFactor"] = list(emi)
        if mat in TEXTURED:
            m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}
        mats.append(m)
        prims.append({"attributes": {"POSITION": a, "NORMAL": a + 1, "TEXCOORD_0": a + 2}, "indices": a + 3,
                      "material": len(mats) - 1})

    gltf = {
        "asset": {"version": "2.0", "generator": "blame-gmod prefab tools"},
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": prims}],
        "materials": mats, "accessors": accessors, "bufferViews": views,
        "buffers": [{"byteLength": offset}],
    }
    if images:
        gltf.update(images=images, textures=textures, samplers=samplers)
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    binb = b"".join(bin_chunks)
    total = 12 + 8 + len(js) + 8 + len(binb)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(binb), b"BIN\0") + binb)


def write_obj(mesh: Mesh, path, name="prefab", mtl_name=None):
    """Z-up, Hammer units (1 m = 50 HU). One object group per material (Source needs
    one material per submesh anyway)."""
    arrs = flat_arrays(mesh)
    base = path[:-4] if path.endswith(".obj") else path
    mtl_file = (mtl_name or base.split("/")[-1]) + ".mtl"
    lines = [f"# BLAME-gmod prefab: {name}", "# Z-up, units = Hammer units (1 m = 50 HU)",
             f"mtllib {mtl_file}", f"o {name}"]
    vbase = nbase = 1
    for mat, (V, N, I) in arrs.items():
        lines.append(f"g {name}_{mat}")
        lines.append(f"usemtl {mat}")
        lines += [f"v {x*HU_PER_M:.3f} {y*HU_PER_M:.3f} {z*HU_PER_M:.3f}" for x, y, z in V]
        lines += [f"vn {x:.4f} {y:.4f} {z:.4f}" for x, y, z in N]
        lines += [f"vt {u:.4f} {v:.4f}" for u, v in box_uv(V, N)]
        for t in range(0, len(I), 3):
            a, b, c = (int(i) + vbase for i in I[t:t + 3])
            lines.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")
        vbase += len(V)
        nbase += len(N)
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    used = sorted(arrs)
    with open(base + ".mtl", "w") as f:
        for m in used:
            rgb, metal, rough, emi = MATERIALS[m]
            f.write(f"newmtl {m}\nKd {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f}\n")
            if emi:
                f.write(f"Ke {emi[0]:.3f} {emi[1]:.3f} {emi[2]:.3f}\n")
            if m in TEXTURED:
                f.write("map_Kd textures/concrete.png\n")
            f.write("\n")

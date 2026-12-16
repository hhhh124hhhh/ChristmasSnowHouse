"""Build upgraded, ACES-balanced 3D assets and soft particle textures for 《鲸夜平安》."""
import io
import json
import struct
from pathlib import Path

import numpy as np
import trimesh as tr
from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parents[1] / "app/src/main/assets"


def aces_filmic(x: np.ndarray) -> np.ndarray:
    """Narkowicz ACES Filmic tone mapping on [0, 1+] linear/sRGB arrays."""
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)


def tone_map_image(img: Image.Image, exposure: float = 1.45, max_out: float = 0.95) -> Image.Image:
    """Lift midtones & darks for vivid 3D readability while softly rolling off highlights."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    lin = np.power(arr, 2.2) * exposure
    # Soft Reinhard-ACES blend that preserves shadow/midtone brightness without crushing darks
    mapped = np.clip(lin / (1.0 + 0.35 * lin), 0.0, max_out)
    srgb = np.power(mapped, 1.0 / 2.2)
    return Image.fromarray((srgb * 255.0).astype(np.uint8), mode="RGB")


def pad4(b: bytes) -> bytes:
    rem = len(b) % 4
    return b if rem == 0 else b + b"\x00" * (4 - rem)


# ---------------------------------------------------------------------------
# 1. peaceWhale.glb: Preserve skinning/Swim animation, fix metallic/roughness (0.55),
#    ACES-compress white belly, and isolate gold runes for restrained bloom.
# ---------------------------------------------------------------------------
def build_peace_whale():
    raw = (ASSETS / "leviathan.glb").read_bytes()
    magic, version, _ = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67 and version == 2
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    assert jtype == 0x4E4F534A
    gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    blen, btype = struct.unpack_from("<II", raw, 20 + jlen)
    assert btype == 0x004E4942
    bin_data = bytearray(raw[28 + jlen : 28 + jlen + blen])

    def read_accessor(acc_idx: int) -> np.ndarray:
        acc = gltf["accessors"][acc_idx]
        bv = gltf["bufferViews"][acc["bufferView"]]
        ct_map = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
        n_comp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]]
        dt = np.dtype(ct_map[acc["componentType"]])
        stride = bv.get("byteStride", 0)
        base_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        if stride and stride != dt.itemsize * n_comp:
            out = np.empty((acc["count"], n_comp), dtype=dt)
            for k in range(acc["count"]):
                out[k] = np.frombuffer(bin_data, dtype=dt, count=n_comp, offset=base_off + k * stride)
            return out
        arr = np.frombuffer(bin_data, dtype=dt, count=acc["count"] * n_comp, offset=base_off)
        return arr.reshape((acc["count"], n_comp)).copy() if n_comp > 1 else arr.copy()

    prim0 = gltf["meshes"][0]["primitives"][0]
    attrs = prim0["attributes"]
    pos = read_accessor(attrs["POSITION"]).astype(np.float32)
    uv = read_accessor(attrs["TEXCOORD_0"]).astype(np.float32)
    joints = read_accessor(attrs["JOINTS_0"])
    weights = read_accessor(attrs["WEIGHTS_0"]).astype(np.float32)
    indices = read_accessor(prim0["indices"]).astype(np.uint32).reshape(-1, 3)

    # Read base texture
    bv0 = gltf["bufferViews"][0]
    img0_bytes = bytes(bin_data[bv0["byteOffset"] : bv0["byteOffset"] + bv0["byteLength"]])
    base_img = Image.open(io.BytesIO(img0_bytes)).convert("RGB")
    toned_img = tone_map_image(base_img, exposure=1.18, max_out=0.88)
    tex_arr = np.asarray(toned_img, dtype=np.float32) / 255.0
    th, tw, _ = tex_arr.shape

    # 1. Symmetrical brow ridge + recessed eye sockets on head (-0.67, 0.73, ±surface_z)
    ex, ey = -0.67, 0.73
    near_eye = pos[(np.abs(pos[:, 0] - ex) < 0.04) & (np.abs(pos[:, 1] - ey) < 0.04) & (pos[:, 2] > 0)]
    ez = float(near_eye[:, 2].mean()) if len(near_eye) > 0 else 0.13
    head_mask = (np.abs(pos[:, 0] - ex) < 0.09) & (np.abs(pos[:, 1] - ey) < 0.09) & (np.abs(pos[:, 2]) > 0.04)
    d_socket = np.hypot(pos[:, 0] - ex, pos[:, 1] - ey)
    socket_push = np.exp(-((d_socket / 0.024) ** 2)) * 0.022 * head_mask
    brow_push = np.exp(-((pos[:, 0] - ex) / 0.045) ** 2 - ((pos[:, 1] - (ey + 0.032)) / 0.017) ** 2) * 0.014 * head_mask
    sign_z = np.sign(pos[:, 2])
    pos[:, 2] -= sign_z * socket_push
    pos[:, 2] += sign_z * brow_push
    pos[:, 1] += brow_push * 0.55

    # 2. Compute smooth normals (Auto Smooth ~35 deg) and Vertex AO
    mesh_tmp = tr.Trimesh(pos, indices, process=False)
    normals = np.asarray(mesh_tmp.vertex_normals, dtype=np.float32)

    # Vertex AO: eye socket interior + ventral longitudinal pleats + pectoral fin roots
    uv_px = np.clip((uv[:, 0] % 1.0) * (tw - 1), 0, tw - 1).astype(int)
    uv_py = np.clip((uv[:, 1] % 1.0) * (th - 1), 0, th - 1).astype(int)
    v_rgb = tex_arr[uv_py, uv_px]
    v_lum = 0.299 * v_rgb[:, 0] + 0.587 * v_rgb[:, 1] + 0.114 * v_rgb[:, 2]

    ao = np.ones(len(pos), dtype=np.float32)
    # Eye socket shadow
    ao -= 0.52 * np.exp(-((d_socket / 0.030) ** 2)) * head_mask
    # Ventral longitudinal pleat grooves (darker streaks on lower belly)
    belly_mask = pos[:, 1] < 0.62
    pleat_shadow = np.clip((0.72 - v_lum) * 1.1, 0.0, 0.42) * belly_mask
    ao -= pleat_shadow
    # Pectoral fin root shadow
    fin_root = (pos[:, 0] > -0.50) & (pos[:, 0] < -0.16) & (pos[:, 1] < 0.46)
    fin_band = np.exp(-((np.abs(pos[:, 2]) - 0.21) / 0.06) ** 2) * fin_root
    ao -= 0.38 * fin_band
    ao = np.clip(ao, 0.34, 1.0)
    color0 = np.stack([ao, ao, ao, np.ones_like(ao)], axis=1)
    color0_u8 = (color0 * 255.0).astype(np.uint8)

    # 3. Classify whale triangles into 3 skin/filigree material slots
    tri_uv = uv[indices].mean(axis=1)
    tpx = np.clip((tri_uv[:, 0] % 1.0) * (tw - 1), 0, tw - 1).astype(int)
    tpy = np.clip((tri_uv[:, 1] % 1.0) * (th - 1), 0, th - 1).astype(int)
    trgb = tex_arr[tpy, tpx]
    tlum = 0.299 * trgb[:, 0] + 0.587 * trgb[:, 1] + 0.114 * trgb[:, 2]
    tri_y = pos[indices][:, :, 1].mean(axis=1)

    is_gold = ((trgb[:, 0] - trgb[:, 2]) > 0.12) & ((trgb[:, 1] - trgb[:, 2]) > 0.06)
    is_belly = (~is_gold) & (tri_y < 0.65) & (tlum > 0.40)
    is_back = (~is_gold) & (~is_belly)

    # 4. Two independent glossy eyeballs bound to nearest head vertex joint/weight
    nearest_head_idx = int(np.argmin(np.sum((pos - np.array([ex, ey, ez])) ** 2, axis=1)))
    head_joint = joints[nearest_head_idx]
    head_weight = weights[nearest_head_idx]
    eye_positions, eye_normals, eye_uvs, eye_joints, eye_weights, eye_colors, eye_indices = [], [], [], [], [], [], []
    base_v_count = len(pos)
    v_offset = base_v_count
    for sz in [1.0, -1.0]:
        eb = tr.creation.icosphere(subdivisions=3, radius=0.022)
        eb.apply_translation([ex, ey, sz * (ez - 0.009)])
        ev = np.asarray(eb.vertices, dtype=np.float32)
        en = np.asarray(eb.vertex_normals, dtype=np.float32)
        ef = np.asarray(eb.faces, dtype=np.uint32) + v_offset
        eye_positions.append(ev)
        eye_normals.append(en)
        eye_uvs.append(np.zeros((len(ev), 2), dtype=np.float32))
        eye_joints.append(np.tile(head_joint, (len(ev), 1)))
        eye_weights.append(np.tile(head_weight, (len(ev), 1)))
        eye_colors.append(np.full((len(ev), 4), 255, dtype=np.uint8))
        eye_indices.append(ef)
        v_offset += len(ev)

    all_pos = np.ascontiguousarray(np.vstack([pos] + eye_positions), dtype=np.float32)
    all_norm = np.ascontiguousarray(np.vstack([normals] + eye_normals), dtype=np.float32)
    all_uv = np.ascontiguousarray(np.vstack([uv] + eye_uvs), dtype=np.float32)
    all_joints = np.ascontiguousarray(np.vstack([joints] + eye_joints), dtype=joints.dtype)
    all_weights = np.ascontiguousarray(np.vstack([weights] + eye_weights), dtype=np.float32)
    eye_col_f = [np.ones((len(ev), 4), dtype=np.float32) for ev in eye_positions]
    all_colors = np.ascontiguousarray(np.vstack([color0] + eye_col_f), dtype=np.float32)
    all_eye_faces = np.vstack(eye_indices).astype(np.uint16)

    # Textures: base + normal + gold emissive
    buf_base = io.BytesIO()
    toned_img.save(buf_base, format="JPEG", quality=92)
    new_base_bytes = buf_base.getvalue()

    gray = np.asarray(base_img.convert("L"), dtype=np.float32) / 255.0
    gy, gx = np.gradient(gray)
    # Soft micro-relief (avoid harsh plaster/bark grooves)
    nx, ny, nz = -gx * 1.15, -gy * 1.15, np.ones_like(gray)
    norm_len = np.sqrt(nx * nx + ny * ny + nz * nz)
    n_rgb = np.stack([(nx / norm_len * 0.5 + 0.5) * 255, (ny / norm_len * 0.5 + 0.5) * 255, (nz / norm_len * 0.5 + 0.5) * 255], axis=2)
    buf_norm = io.BytesIO()
    Image.fromarray(np.clip(n_rgb, 0, 255).astype(np.uint8), mode="RGB").save(buf_norm, format="JPEG", quality=90)
    new_norm_bytes = buf_norm.getvalue()

    arr_em = np.asarray(base_img, dtype=np.float32) / 255.0
    warm_gold = np.clip((arr_em[:, :, 0] - arr_em[:, :, 2]) * 2.4, 0.0, 1.0) * np.clip((arr_em[:, :, 1] - arr_em[:, :, 2] * 0.85) * 1.8, 0.0, 1.0)
    rune_rgb = np.stack([warm_gold, warm_gold * 0.78, warm_gold * 0.34], axis=2)
    buf_em = io.BytesIO()
    Image.fromarray((np.clip(rune_rgb, 0, 1) * 255.0).astype(np.uint8), mode="RGB").save(buf_em, format="JPEG", quality=88)
    new_em_bytes = buf_em.getvalue()

    def append_view(payload: bytes) -> int:
        nonlocal bin_data
        while len(bin_data) % 4 != 0:
            bin_data.append(0)
        offset = len(bin_data)
        bin_data.extend(payload)
        idx = len(gltf["bufferViews"])
        gltf["bufferViews"].append({"buffer": 0, "byteOffset": offset, "byteLength": len(payload)})
        return idx

    def append_accessor(arr: np.ndarray, comp_type: int, acc_type: str, normalized: bool = False, bounds: bool = False) -> int:
        bv_idx = append_view(arr.tobytes())
        acc = {"bufferView": bv_idx, "componentType": comp_type, "count": len(arr), "type": acc_type}
        if normalized:
            acc["normalized"] = True
        if bounds:
            acc["min"] = arr.min(axis=0).tolist()
            acc["max"] = arr.max(axis=0).tolist()
        idx = len(gltf["accessors"])
        gltf["accessors"].append(acc)
        return idx

    pos_acc = append_accessor(all_pos, 5126, "VEC3", bounds=True)
    norm_acc = append_accessor(all_norm, 5126, "VEC3")
    uv_acc = append_accessor(all_uv, 5126, "VEC2")
    j_comp = 5121 if all_joints.dtype == np.uint8 else 5123
    j_acc = append_accessor(all_joints, j_comp, "VEC4")
    w_acc = append_accessor(all_weights, 5126, "VEC4")
    col_acc = append_accessor(all_colors, 5126, "VEC4")

    shared_attrs = {"POSITION": pos_acc, "NORMAL": norm_acc, "TEXCOORD_0": uv_acc, "JOINTS_0": j_acc, "WEIGHTS_0": w_acc, "COLOR_0": col_acc}
    prims = []
    for mat_idx, face_set in [(0, indices[is_back]), (1, indices[is_belly]), (2, indices[is_gold]), (3, all_eye_faces)]:
        if len(face_set) == 0:
            continue
        idx_acc = append_accessor(np.ascontiguousarray(face_set.reshape(-1), dtype=np.uint16), 5123, "SCALAR")
        prims.append({"attributes": shared_attrs, "indices": idx_acc, "mode": 4, "material": mat_idx})
    gltf["meshes"][0]["primitives"] = prims

    base_tex_idx = len(gltf["textures"])
    gltf["images"].append({"mimeType": "image/jpeg", "bufferView": append_view(new_base_bytes)})
    gltf["textures"].append({"source": len(gltf["images"]) - 1})
    norm_tex_idx = len(gltf["textures"])
    gltf["images"].append({"mimeType": "image/jpeg", "bufferView": append_view(new_norm_bytes)})
    gltf["textures"].append({"source": len(gltf["images"]) - 1})
    em_tex_idx = len(gltf["textures"])
    gltf["images"].append({"mimeType": "image/jpeg", "bufferView": append_view(new_em_bytes)})
    gltf["textures"].append({"source": len(gltf["images"]) - 1})

    gltf["materials"] = [
        {
            "name": "Mat_WhaleBack",
            "pbrMetallicRoughness": {"baseColorTexture": {"index": base_tex_idx}, "roughnessFactor": 0.66, "metallicFactor": 0.0},
            "normalTexture": {"index": norm_tex_idx, "scale": 0.28},
            "emissiveFactor": [0.014, 0.022, 0.038],
        },
        {
            "name": "Mat_WhaleBelly",
            "pbrMetallicRoughness": {"baseColorTexture": {"index": base_tex_idx}, "roughnessFactor": 0.76, "metallicFactor": 0.0},
            "normalTexture": {"index": norm_tex_idx, "scale": 0.24},
            "emissiveFactor": [0.008, 0.009, 0.012],
        },
        {
            "name": "Mat_GoldFiligree",
            "pbrMetallicRoughness": {"baseColorTexture": {"index": base_tex_idx}, "roughnessFactor": 0.25, "metallicFactor": 0.88},
            "emissiveFactor": [0.42, 0.30, 0.11],
            "emissiveTexture": {"index": em_tex_idx},
        },
        {
            "name": "Mat_WhaleEye",
            "pbrMetallicRoughness": {"baseColorFactor": [0.04, 0.045, 0.075, 1.0], "roughnessFactor": 0.05, "metallicFactor": 0.0},
        },
    ]

    gltf["buffers"][0]["byteLength"] = len(bin_data)
    jraw = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    jbytes = jraw + b" " * ((4 - len(jraw) % 4) % 4)
    bbytes = pad4(bytes(bin_data))
    total = 12 + 8 + len(jbytes) + 8 + len(bbytes)
    out = (
        struct.pack("<III", 0x46546C67, 2, total)
        + struct.pack("<II", len(jbytes), 0x4E4F534A)
        + jbytes
        + struct.pack("<II", len(bbytes), 0x004E4942)
        + bbytes
    )
    (ASSETS / "peaceWhale.glb").write_bytes(out)


# ---------------------------------------------------------------------------
# 2. Translucent flowing-light wing-fins (peaceWingL.glb, peaceWingR.glb)
# ---------------------------------------------------------------------------
def build_wings():
    w, h = 256, 128
    yy, xx = np.mgrid[0:1:h*1j, 0:1:w*1j]
    # Feather/stream shape along u (span) and v (chord)
    span_fade = np.sin(np.pi * np.clip(xx, 0, 1)) ** 0.45 * np.clip((1.0 - xx) * 2.4, 0.0, 1.0)
    chord_fade = np.exp(-((yy - 0.5) / 0.34) ** 2)
    ribs = 0.78 + 0.22 * np.sin(xx * 22.0 + yy * 4.0)
    alpha = np.clip(span_fade * chord_fade * ribs * 0.92, 0.0, 1.0)
    rgb = np.stack([
        115 + 135 * (1.0 - xx) * 0.7 + 35 * np.sin(xx * 10.0),
        210 + 40 * np.sin(yy * np.pi),
        245 - 55 * (1.0 - xx) * 0.5,
    ], axis=2)
    wing_img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha * 238]).astype(np.uint8))
    wing_img.save(ASSETS / "peaceWing.png")

    for side, z_sign in [("L", -1.0), ("R", 1.0)]:
        nu, nv = 20, 8
        verts, uvs, faces = [], [], []
        for i in range(nu + 1):
            u = i / nu
            for j in range(nv + 1):
                v = j / nv
                # Swept curved wing from shoulder [0,0,0] outward along z_sign*Z, tilted +18 deg upward
                z = z_sign * (0.04 + 0.98 * u)
                x = 0.28 * (u ** 1.35) + (v - 0.5) * (0.38 * (1.0 - 0.42 * u))
                y = 0.28 * u + 0.08 * np.sin(u * np.pi) - 0.04 * (u ** 1.6)
                verts.append([x, y, z])
                uvs.append([u, v])
                q = len(verts) - 1
                if i > 0 and j > 0:
                    stride = nv + 1
                    faces.extend([(q - stride - 1, q - 1, q), (q - stride - 1, q, q - stride)])
        mesh = tr.Trimesh(verts, faces, process=False)
        mesh.visual = tr.visual.TextureVisuals(
            uv=uvs,
            material=tr.visual.material.PBRMaterial(
                baseColorTexture=wing_img,
                emissiveTexture=wing_img,
                emissiveFactor=[0.65, 0.82, 0.95],
                alphaMode="BLEND",
                doubleSided=True,
                metallicFactor=0.0,
                roughnessFactor=0.35,
            ),
        )
        tr.Scene([mesh]).export(ASSETS / f"peaceWing{side}.glb")


# ---------------------------------------------------------------------------
# 3. Saddle-shaped terrain (peaceSnow.glb) with SSS + ice-crystal sparkle normal
# ---------------------------------------------------------------------------
def terrain_y(x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Exact dorsal saddle height function matching whale back."""
    ridge = 0.032 - 0.285 * x - 0.12 * (x ** 2)
    saddle = -0.68 * (z ** 2)
    drift = 0.003 * np.sin(x * 16.0) * np.cos(z * 18.0)
    return ridge + saddle + drift


def build_saddle_snow():
    nu, nv = 48, 32
    rx, rz = 0.32, 0.105
    cx, cz = -0.055, 0.0

    # Build top sheet smoothly tapering and alpha-feathering to 0 at r=1 (zero visible rim!)
    verts, uvs, colors, faces = [], [], [], []
    for i in range(nu + 1):
        for j in range(nv + 1):
            sx = (i / nu) * 2.0 - 1.0
            sz = (j / nv) * 2.0 - 1.0
            dx = sx * np.sqrt(max(0.0, 1.0 - 0.5 * sz * sz))
            dz = sz * np.sqrt(max(0.0, 1.0 - 0.5 * sx * sx))
            r = min(1.0, np.hypot(dx, dz))
            x = cx + dx * rx
            z = cz + dz * rz
            taper = max(0.0, (1.0 - r * r)) ** 1.35
            y = terrain_y(np.array([x]), np.array([z]))[0] + 0.018 * taper - 0.022 * (1.0 - taper)

            verts.append([x, y, z])
            uvs.append([i / nu, j / nv])

            # Subsurface scattering: warm white on lit crest + cabin/tree bounce, pale ice blue on shadow/rim
            d_house = np.hypot(x - (-0.214), z - 0.015)
            d_tree = np.hypot(x - (-0.055), z - 0.0)
            warm_bounce = np.exp(-(d_house / 0.14) ** 2) * 0.72 + np.exp(-(d_tree / 0.11) ** 2) * 0.32
            sun_bias = np.clip(0.55 + 0.35 * (x - cx) / rx - 0.25 * dz, 0.0, 1.0)
            warm_mix = np.clip(0.35 * sun_bias + 0.65 * warm_bounce, 0.0, 1.0) * taper
            ice_blue = np.array([0.74, 0.86, 0.98])
            warm_snow = np.array([0.98, 0.95, 0.90])
            lin_col = ice_blue * (1.0 - warm_mix) + warm_snow * warm_mix
            col = np.power(np.clip(lin_col / (1.0 + 0.20 * lin_col), 0.0, 0.96), 1.0 / 2.2)
            edge_alpha = int(np.clip((1.0 - max(0.0, (r - 0.62) / 0.38)) ** 1.4, 0.0, 1.0) * 255)
            colors.append([int(col[0] * 255), int(col[1] * 255), int(col[2] * 255), edge_alpha])

            q = len(verts) - 1
            if i > 0 and j > 0:
                stride = nv + 1
                faces.extend([(q - stride - 1, q - 1, q), (q - stride - 1, q, q - stride)])

    # Ice-crystal micro-sparkle normal map
    rng = np.random.default_rng(42)
    nx = rng.normal(0.0, 0.18, (256, 256))
    ny = rng.normal(0.0, 0.18, (256, 256))
    # Add occasional crisp ice crystal facets
    sparkle_mask = rng.random((256, 256)) > 0.96
    nx[sparkle_mask] *= 2.4
    ny[sparkle_mask] *= 2.4
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.1, 1.0))
    n_rgb = np.stack([(nx * 0.5 + 0.5) * 255, (ny * 0.5 + 0.5) * 255, (nz * 0.5 + 0.5) * 255], axis=2)
    normal_img = Image.fromarray(np.clip(n_rgb, 0, 255).astype(np.uint8), mode="RGB")

    snow_mesh = tr.Trimesh(verts, faces, process=False)
    mat = tr.visual.material.PBRMaterial(
        name="SaddleSnowSSS",
        baseColorFactor=[220, 224, 234, 255],
        emissiveFactor=[0.04, 0.045, 0.055],
        roughnessFactor=0.84,
        metallicFactor=0.0,
        normalTexture=normal_img,
        alphaMode="BLEND",
        doubleSided=True,
    )
    snow_mesh.visual = tr.visual.ColorVisuals(mesh=snow_mesh, vertex_colors=np.array(colors, dtype=np.uint8))
    snow_mesh.visual.material = mat

    # Add rustic wooden fence posts & glowing miniature path lanterns on the snow island
    post_mat = tr.visual.material.PBRMaterial(
        name="IslandFence", baseColorFactor=[116, 74, 44, 255], roughnessFactor=0.82, metallicFactor=0.0
    )
    lamp_mat = tr.visual.material.PBRMaterial(
        name="PathLantern", baseColorFactor=[255, 218, 128, 255],
        emissiveFactor=[1.0, 0.72, 0.28], roughnessFactor=0.20, metallicFactor=0.0
    )
    island_parts = [snow_mesh]
    for lx, lz in [(-0.145, 0.068), (0.045, 0.055)]:
        ly = float(terrain_y(np.array([lx]), np.array([lz]))[0]) + 0.014
        pole = tr.creation.cylinder(radius=0.0035, height=0.038, sections=8)
        pole.apply_translation([lx, ly + 0.016, lz])
        pole.visual.material = post_mat
        bulb = tr.creation.icosphere(subdivisions=2, radius=0.0075)
        bulb.apply_translation([lx, ly + 0.036, lz])
        bulb.visual.material = lamp_mat
        cap = tr.creation.cone(radius=0.011, height=0.009, sections=8)
        cap.apply_translation([lx, ly + 0.044, lz])
        cap.visual.material = post_mat
        island_parts.extend([pole, bulb, cap])
    for fx, fz in [(-0.29, 0.04), (-0.26, 0.065), (0.19, 0.035), (0.22, 0.015)]:
        fy = float(terrain_y(np.array([fx]), np.array([fz]))[0]) + 0.010
        fpost = tr.creation.cylinder(radius=0.003, height=0.024, sections=6)
        fpost.apply_translation([fx, fy + 0.010, fz])
        fpost.visual.material = post_mat
        island_parts.append(fpost)

    tr.Scene(island_parts).export(ASSETS / "peaceSnow.glb")


# ---------------------------------------------------------------------------
# 4. Reindeer (peaceDeerBody.glb & peaceDeerHead.glb) with Sheen 0.7 / Roughness 0.78
#    and warm-brown to white fur gradient.
# ---------------------------------------------------------------------------
def build_peace_deer():
    deer_scene = tr.load(ASSETS / "deer.glb", process=False)
    node_name = next(iter(deer_scene.graph.nodes_geometry))
    xform, geom_name = deer_scene.graph.get(node_name)
    raw_mesh = deer_scene.geometry[geom_name].copy()
    raw_mesh.apply_transform(xform)

    # Reshape silhouette: slender, taller spirit-deer proportions (remove chunky cartoon toy feel)
    verts = raw_mesh.vertices.copy()
    verts[:, 0] *= 0.84
    verts[:, 1] *= 1.12
    verts[:, 2] *= 0.90
    raw_mesh.vertices = verts

    # Rich natural Nordic chestnut fur (keeps fur shading, removes cartoon red nose & bright doll eyes)
    mat = raw_mesh.visual.material
    if hasattr(mat, "baseColorTexture") and mat.baseColorTexture is not None:
        tex_arr = np.asarray(mat.baseColorTexture.convert("RGB"), dtype=np.float32) / 255.0
        r, g, b = tex_arr[:, :, 0], tex_arr[:, :, 1], tex_arr[:, :, 2]
        # Suppress bright cartoon red nose into dark espresso-brown
        red_mask = np.clip((r - np.maximum(g, b) - 0.10) * 4.5, 0.0, 1.0)
        r = r * (1.0 - 0.55 * red_mask)
        g = g * (1.0 - 0.15 * red_mask) + 0.12 * red_mask
        b = b * (1.0 - 0.10 * red_mask) + 0.08 * red_mask
        tex_clean = np.stack([r, g, b], axis=2)
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        # Desaturate cartoon vibrancy & tame harsh white eye-highlights into warm taupe
        muted = np.clip(lum[:, :, None] + (tex_clean - lum[:, :, None]) * 0.52, 0.0, 1.0)
        hi_tame = np.clip((lum - 0.72) / 0.28, 0.0, 1.0)[:, :, None]
        muted = muted * (1.0 - 0.28 * hi_tame) + np.array([0.62, 0.55, 0.46])[None, None, :] * (0.28 * hi_tame)
        # Rich Nordic walnut/chestnut undertone
        fur = np.stack([
            muted[:, :, 0] * 0.92 + 0.05,
            muted[:, :, 1] * 0.78 + 0.035,
            muted[:, :, 2] * 0.64 + 0.02,
        ], axis=2)
        mat.baseColorTexture = Image.fromarray(np.clip(fur * 255.0, 0, 255).astype(np.uint8))

    # Procedural fine fur normal map
    rng = np.random.default_rng(7)
    fnx = rng.normal(0.0, 0.20, (256, 256))
    fny = np.roll(fnx, 1, axis=0) * 0.6 + rng.normal(0.0, 0.12, (256, 256))
    fnz = np.sqrt(np.clip(1.0 - fnx * fnx - fny * fny, 0.2, 1.0))
    statue_norm = Image.fromarray(np.clip(np.stack([(fnx * 0.5 + 0.5) * 255, (fny * 0.5 + 0.5) * 255, (fnz * 0.5 + 0.5) * 255], axis=2), 0, 255).astype(np.uint8))

    mat.roughnessFactor = 0.72
    mat.metallicFactor = 0.0
    mat.normalTexture = statue_norm
    mat.emissiveFactor = [0.045, 0.032, 0.018]

    v = raw_mesh.vertices
    f = raw_mesh.faces
    # Split neck/head (y > 0.60 and z > 0.02 after 1.12x y-stretch) vs body
    pivot = np.array([0.0, 0.60, 0.055])
    face_centers = v[f].mean(axis=1)
    is_head = (face_centers[:, 1] > 0.60) & (face_centers[:, 2] > 0.015)

    head_mesh = raw_mesh.submesh([np.where(is_head)[0]], append=True)
    # Slightly shrink head (0.82x around neck pivot) so silhouette looks graceful, not chibi
    head_mesh.vertices = (head_mesh.vertices - pivot) * 0.82
    head_mesh.visual.material = mat
    tr.Scene([head_mesh]).export(ASSETS / "peaceDeerHead.glb")

    body_mesh = raw_mesh.submesh([np.where(~is_head)[0]], append=True)
    body_mesh.visual.material = mat

    # Muted velvet-bronze collar & antique gold bell matching the whale's gold filigree
    collar_mat = tr.visual.material.PBRMaterial(
        name="DeerCollar", baseColorFactor=[118, 86, 52, 255],
        roughnessFactor=0.68, metallicFactor=0.15,
        emissiveFactor=[0.03, 0.02, 0.01],
    )
    bell_mat = tr.visual.material.PBRMaterial(
        name="DeerBell", baseColorFactor=[228, 188, 96, 255],
        emissiveFactor=[0.16, 0.11, 0.03], roughnessFactor=0.28, metallicFactor=0.88,
    )
    collar = tr.creation.torus(major_radius=0.072, minor_radius=0.018, major_sections=20, minor_sections=10)
    collar.apply_transform(tr.transformations.rotation_matrix(np.pi / 2 + 0.35, [1, 0, 0]))
    collar.apply_translation([0.0, 0.58, 0.072])
    collar.visual.material = collar_mat
    bell = tr.creation.icosphere(subdivisions=2, radius=0.020)
    bell.apply_translation([0.0, 0.52, 0.135])
    bell.visual.material = bell_mat

    tr.Scene([body_mesh, collar, bell]).export(ASSETS / "peaceDeerBody.glb")

    # Keep peaceDeer.glb updated too for non-shortTake compatibility
    tr.Scene([raw_mesh]).export(ASSETS / "peaceDeer.glb")


# ---------------------------------------------------------------------------
# 4b. Upgraded Christmas Tree (peaceTree.glb): normal map + 3D baubles & garland
# ---------------------------------------------------------------------------
def build_peace_tree():
    tree_scene = tr.load(ASSETS / "tree.glb", process=False)
    node_name = next(iter(tree_scene.graph.nodes_geometry))
    xform, geom_name = tree_scene.graph.get(node_name)
    tmesh = tree_scene.geometry[geom_name].copy()
    tmesh.apply_transform(xform)

    tmat = tmesh.visual.material
    if hasattr(tmat, "baseColorTexture") and tmat.baseColorTexture is not None:
        tmat.baseColorTexture = tone_map_image(tmat.baseColorTexture, exposure=1.22, max_out=0.90)
        gray = np.asarray(tmat.baseColorTexture.resize((512, 512)).convert("L"), dtype=np.float32) / 255.0
        gy, gx = np.gradient(gray)
        nx, ny, nz = -gx * 3.8, -gy * 3.8, np.ones_like(gray)
        nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
        tnorm = Image.fromarray(np.clip(np.stack([(nx / nlen * 0.5 + 0.5) * 255, (ny / nlen * 0.5 + 0.5) * 255, (nz / nlen * 0.5 + 0.5) * 255], axis=2), 0, 255).astype(np.uint8))
        tmat.normalTexture = tnorm
    tmat.roughnessFactor = 0.86
    tmat.metallicFactor = 0.0

    parts = [tmesh]
    gold_bauble = tr.visual.material.PBRMaterial(
        name="GoldBauble", baseColorFactor=[245, 202, 92, 255],
        emissiveFactor=[0.22, 0.14, 0.03], roughnessFactor=0.18, metallicFactor=0.92,
    )
    red_bauble = tr.visual.material.PBRMaterial(
        name="RedBauble", baseColorFactor=[212, 42, 48, 255],
        emissiveFactor=[0.18, 0.03, 0.03], roughnessFactor=0.20, metallicFactor=0.75,
    )
    # 24 3D baubles spiraling up the pine branches
    for i in range(24):
        u = (i + 0.5) / 24.0
        ang = u * 16.0
        rad = 0.27 * (1.0 - u * 0.85) + 0.02
        y_b = 0.14 + 0.74 * u
        b = tr.creation.icosphere(subdivisions=2, radius=0.022 * (1.0 - 0.3 * u))
        b.apply_translation([rad * np.cos(ang), y_b, rad * np.sin(ang)])
        b.visual.material = gold_bauble if i % 2 == 0 else red_bauble
        parts.append(b)
    # Spiraling golden garland beads
    for i in range(44):
        u = i / 44.0
        ang = u * 22.0 + 1.2
        rad = 0.26 * (1.0 - u * 0.85) + 0.015
        y_g = 0.13 + 0.76 * u
        bead = tr.creation.icosphere(subdivisions=1, radius=0.009)
        bead.apply_translation([rad * np.cos(ang), y_g, rad * np.sin(ang)])
        bead.visual.material = gold_bauble
        parts.append(bead)

    tr.Scene(parts).export(ASSETS / "peaceTree.glb")


# ---------------------------------------------------------------------------
# 5. High-Detail Enterable 3D Nordic Log Cabin (peaceHouse.glb, peaceDoor.glb, peaceInterior.glb)
# ---------------------------------------------------------------------------
def build_enterable_cabin():
    # Procedural wood-grain & stone normal maps for tactile 3D relief
    rng = np.random.default_rng(19)
    yy, xx = np.mgrid[0:256, 0:256]
    grain = np.sin(yy * 0.35 + 3.0 * np.sin(xx * 0.05)) * 0.5 + rng.normal(0, 0.15, (256, 256))
    gy, gx = np.gradient(grain)
    nx, ny, nz = -gx * 1.4, -gy * 1.4, np.ones_like(grain)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    wood_norm = Image.fromarray(np.clip(np.stack([(nx / nl * 0.5 + 0.5) * 255, (ny / nl * 0.5 + 0.5) * 255, (nz / nl * 0.5 + 0.5) * 255], axis=2), 0, 255).astype(np.uint8))

    stone_h = np.sin(xx * 0.18) * np.cos(yy * 0.25) + rng.normal(0, 0.22, (256, 256))
    sgy, sgx = np.gradient(stone_h)
    snx, sny, snz = -sgx * 2.2, -sgy * 2.2, np.ones_like(stone_h)
    snl = np.sqrt(snx * snx + sny * sny + snz * snz)
    stone_norm = Image.fromarray(np.clip(np.stack([(snx / snl * 0.5 + 0.5) * 255, (sny / snl * 0.5 + 0.5) * 255, (snz / snl * 0.5 + 0.5) * 255], axis=2), 0, 255).astype(np.uint8))

    # Woven Nordic rug texture
    rug_arr = np.zeros((128, 128, 3), dtype=np.uint8)
    rug_arr[:, :] = [148, 38, 36]
    rug_arr[10:18, :] = [226, 178, 86]
    rug_arr[-18:-10, :] = [226, 178, 86]
    rug_arr[:, 10:18] = [226, 178, 86]
    rug_arr[:, -18:-10] = [226, 178, 86]
    for k in range(24, 104, 16):
        rug_arr[k:k+6, 24:104] = [196, 86, 62]
    rug_tex = Image.fromarray(rug_arr)

    wood_mat = tr.visual.material.PBRMaterial(
        name="CabinTimber", baseColorFactor=[124, 76, 46, 255],
        emissiveFactor=[0.025, 0.014, 0.006], roughnessFactor=0.76, metallicFactor=0.0,
        normalTexture=wood_norm,
    )
    dark_wood_mat = tr.visual.material.PBRMaterial(
        name="CabinBeam", baseColorFactor=[76, 44, 24, 255],
        emissiveFactor=[0.018, 0.010, 0.004], roughnessFactor=0.78, metallicFactor=0.0,
        normalTexture=wood_norm,
    )
    roof_snow_mat = tr.visual.material.PBRMaterial(
        name="RoofSnowACES", baseColorFactor=[230, 236, 246, 255],
        emissiveFactor=[0.06, 0.07, 0.09], roughnessFactor=0.72, metallicFactor=0.0,
    )
    glass_mat = tr.visual.material.PBRMaterial(
        name="CabinGlass", baseColorFactor=[255, 224, 168, 72],
        emissiveFactor=[0.42, 0.26, 0.10],
        alphaMode="BLEND", roughnessFactor=0.08, metallicFactor=0.0, doubleSided=True,
    )
    stone_mat = tr.visual.material.PBRMaterial(
        name="HearthStone", baseColorFactor=[118, 112, 108, 255],
        roughnessFactor=0.88, metallicFactor=0.0, normalTexture=stone_norm,
    )
    lantern_mat = tr.visual.material.PBRMaterial(
        name="PorchLantern", baseColorFactor=[255, 214, 118, 255],
        emissiveFactor=[1.0, 0.72, 0.28], roughnessFactor=0.20, metallicFactor=0.0,
    )
    icicle_mat = tr.visual.material.PBRMaterial(
        name="EaveIcicle", baseColorFactor=[206, 234, 252, 185],
        alphaMode="BLEND", roughnessFactor=0.14, metallicFactor=0.0,
    )

    def box_mesh(ext, pos, mat, rot_z=0.0, rot_x=0.0):
        m = tr.creation.box(extents=ext)
        if rot_z != 0.0:
            m.apply_transform(tr.transformations.rotation_matrix(rot_z, [0, 0, 1]))
        if rot_x != 0.0:
            m.apply_transform(tr.transformations.rotation_matrix(rot_x, [1, 0, 0]))
        m.apply_translation(pos)
        m.visual.material = mat
        return m

    def log_cyl(length, rad, pos, axis, mat):
        c = tr.creation.cylinder(radius=rad, height=length, sections=10)
        if axis == "x":
            c.apply_transform(tr.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
        elif axis == "z":
            c.apply_transform(tr.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        c.apply_translation(pos)
        c.visual.material = mat
        return c

    house_parts = [
        # Timber floor + front porch deck & step
        box_mesh([0.70, 0.04, 0.62], [0.0, 0.02, 0.0], dark_wood_mat),
        box_mesh([0.46, 0.035, 0.14], [0.0, 0.018, 0.36], dark_wood_mat),
        box_mesh([0.34, 0.025, 0.07], [0.0, 0.012, 0.44], wood_mat),
        # Porch support pillars
        log_cyl(0.46, 0.022, [-0.19, 0.25, 0.39], "y", dark_wood_mat),
        log_cyl(0.46, 0.022, [0.19, 0.25, 0.39], "y", dark_wood_mat),
        # Porch lantern beside doorway
        box_mesh([0.042, 0.062, 0.042], [0.15, 0.36, 0.34], lantern_mat),
        box_mesh([0.056, 0.015, 0.056], [0.15, 0.395, 0.34], dark_wood_mat),
        # Back wall base + stacked exterior round logs
        box_mesh([0.68, 0.56, 0.035], [0.0, 0.30, -0.29], wood_mat),
    ]
    # Stacked log courses on back, left, right, and front corners (protruding notched log ends!)
    for k in range(8):
        ly = 0.065 + k * 0.066
        house_parts.append(log_cyl(0.76, 0.033, [0.0, ly, -0.30], "x", wood_mat))
        if k < 2 or k > 5:
            house_parts.append(log_cyl(0.68, 0.033, [-0.33, ly, 0.0], "z", wood_mat))
            house_parts.append(log_cyl(0.68, 0.033, [0.33, ly, 0.0], "z", wood_mat))
        else:
            house_parts.append(log_cyl(0.24, 0.033, [-0.33, ly, -0.22], "z", wood_mat))
            house_parts.append(log_cyl(0.24, 0.033, [-0.33, ly, 0.22], "z", wood_mat))
            house_parts.append(log_cyl(0.24, 0.033, [0.33, ly, -0.22], "z", wood_mat))
            house_parts.append(log_cyl(0.24, 0.033, [0.33, ly, 0.22], "z", wood_mat))
        # Front wall logs left/right of doorway
        house_parts.append(log_cyl(0.25, 0.033, [-0.25, ly, 0.29], "x", wood_mat))
        house_parts.append(log_cyl(0.25, 0.033, [0.25, ly, 0.29], "x", wood_mat))

    house_parts.extend([
        # Left & right wall backing around windows
        box_mesh([0.035, 0.56, 0.22], [-0.33, 0.30, -0.18], wood_mat),
        box_mesh([0.035, 0.56, 0.22], [-0.33, 0.30, 0.18], wood_mat),
        box_mesh([0.035, 0.20, 0.14], [-0.33, 0.12, 0.0], wood_mat),
        box_mesh([0.035, 0.16, 0.14], [-0.33, 0.50, 0.0], wood_mat),
        box_mesh([0.01, 0.20, 0.14], [-0.33, 0.32, 0.0], glass_mat),
        # Left window frame, cross mullions & snow sill
        box_mesh([0.025, 0.22, 0.018], [-0.345, 0.32, 0.0], dark_wood_mat),
        box_mesh([0.025, 0.018, 0.16], [-0.345, 0.32, 0.0], dark_wood_mat),
        box_mesh([0.045, 0.024, 0.18], [-0.355, 0.21, 0.0], roof_snow_mat),

        box_mesh([0.035, 0.56, 0.22], [0.33, 0.30, -0.18], wood_mat),
        box_mesh([0.035, 0.56, 0.22], [0.33, 0.30, 0.18], wood_mat),
        box_mesh([0.035, 0.20, 0.14], [0.33, 0.12, 0.0], wood_mat),
        box_mesh([0.035, 0.16, 0.14], [0.33, 0.50, 0.0], wood_mat),
        box_mesh([0.01, 0.20, 0.14], [0.33, 0.32, 0.0], glass_mat),
        # Right window frame, cross mullions & snow sill
        box_mesh([0.025, 0.22, 0.018], [0.345, 0.32, 0.0], dark_wood_mat),
        box_mesh([0.025, 0.018, 0.16], [0.345, 0.32, 0.0], dark_wood_mat),
        box_mesh([0.045, 0.024, 0.18], [0.355, 0.21, 0.0], roof_snow_mat),

        # Front wall + doorway header + front windows with mullions
        box_mesh([0.24, 0.56, 0.035], [-0.23, 0.30, 0.29], wood_mat),
        box_mesh([0.24, 0.56, 0.035], [0.23, 0.30, 0.29], wood_mat),
        box_mesh([0.22, 0.12, 0.04], [0.0, 0.52, 0.29], dark_wood_mat),
        box_mesh([0.12, 0.16, 0.01], [-0.23, 0.32, 0.29], glass_mat),
        box_mesh([0.12, 0.16, 0.01], [0.23, 0.32, 0.29], glass_mat),
        box_mesh([0.016, 0.17, 0.025], [-0.23, 0.32, 0.305], dark_wood_mat),
        box_mesh([0.13, 0.016, 0.025], [-0.23, 0.32, 0.305], dark_wood_mat),
        box_mesh([0.016, 0.17, 0.025], [0.23, 0.32, 0.305], dark_wood_mat),
        box_mesh([0.13, 0.016, 0.025], [0.23, 0.32, 0.305], dark_wood_mat),

        # Pitched roof timber + thick rounded snow blanket + ridge beam
        box_mesh([0.50, 0.04, 0.78], [-0.195, 0.70, 0.0], dark_wood_mat, rot_z=0.58),
        box_mesh([0.50, 0.04, 0.78], [0.195, 0.70, 0.0], dark_wood_mat, rot_z=-0.58),
        box_mesh([0.52, 0.06, 0.80], [-0.195, 0.745, 0.0], roof_snow_mat, rot_z=0.58),
        box_mesh([0.52, 0.06, 0.80], [0.195, 0.745, 0.0], roof_snow_mat, rot_z=-0.58),
        log_cyl(0.82, 0.042, [0.0, 0.87, 0.0], "z", roof_snow_mat),

        # Stone chimney with 3D cap & snow rim
        box_mesh([0.12, 0.36, 0.12], [0.161, 0.82, -0.20], stone_mat),
        box_mesh([0.15, 0.035, 0.15], [0.161, 0.99, -0.20], stone_mat),
        box_mesh([0.155, 0.022, 0.155], [0.161, 1.015, -0.20], roof_snow_mat),
    ])
    # Hanging crystal icicles along left & right roof eaves
    for side_x in [-0.40, 0.40]:
        for k in range(7):
            iz = -0.32 + k * 0.105
            ih = 0.045 + 0.025 * ((k * 3) % 3)
            ic = tr.creation.cone(radius=0.012, height=ih, sections=6)
            ic.apply_transform(tr.transformations.rotation_matrix(np.pi, [1, 0, 0]))
            ic.apply_translation([side_x, 0.56 - ih * 0.4, iz])
            ic.visual.material = icicle_mat
            house_parts.append(ic)

    tr.Scene(house_parts).export(ASSETS / "peaceHouse.glb")

    # Detailed plank door + Z-brace + brass knob + miniature Christmas wreath
    door_panel = box_mesh([0.22, 0.42, 0.026], [0.11, 0.21, 0.0], dark_wood_mat)
    brace = box_mesh([0.18, 0.024, 0.034], [0.11, 0.11, 0.0], wood_mat)
    knob = tr.creation.icosphere(subdivisions=2, radius=0.016)
    knob.apply_translation([0.18, 0.20, 0.020])
    knob.visual.material = tr.visual.material.PBRMaterial(
        baseColorFactor=[232, 188, 92, 255], metallicFactor=0.85, roughnessFactor=0.25
    )
    wreath = tr.creation.torus(major_radius=0.042, minor_radius=0.013, major_sections=16, minor_sections=8)
    wreath.apply_translation([0.11, 0.29, 0.020])
    wreath.visual.material = tr.visual.material.PBRMaterial(
        baseColorFactor=[42, 108, 54, 255], roughnessFactor=0.80, metallicFactor=0.0
    )
    tr.Scene([door_panel, brace, knob, wreath]).export(ASSETS / "peaceDoor.glb")

    # Rich 3D Interior: Stone fireplace + mantel + logs + multi-tongue flame, woven rug, decorated tree, gift
    fire_mat = tr.visual.material.PBRMaterial(
        name="HearthFire", baseColorFactor=[255, 198, 92, 255],
        emissiveFactor=[1.0, 0.64, 0.18], roughnessFactor=0.2, metallicFactor=0.0,
    )
    rug_mat = tr.visual.material.PBRMaterial(
        name="WarmRug", baseColorTexture=rug_tex,
        emissiveFactor=[0.18, 0.07, 0.04], roughnessFactor=0.90, metallicFactor=0.0,
    )
    mini_tree_mat = tr.visual.material.PBRMaterial(
        name="MiniTree", baseColorFactor=[44, 92, 54, 255],
        roughnessFactor=0.80, metallicFactor=0.0,
    )
    interior_parts = [
        # Woven Nordic rug
        box_mesh([0.36, 0.012, 0.30], [0.0, 0.045, 0.02], rug_mat),
        # Stone fireplace + mantel shelf + side pillars
        box_mesh([0.24, 0.27, 0.12], [0.04, 0.16, -0.22], stone_mat),
        box_mesh([0.28, 0.032, 0.15], [0.04, 0.30, -0.21], dark_wood_mat),
        # Firewood logs & glowing flames
        log_cyl(0.11, 0.018, [0.04, 0.065, -0.17], "x", dark_wood_mat),
        box_mesh([0.12, 0.09, 0.05], [0.04, 0.10, -0.175], fire_mat),
        # Tiny wrapped gift box inside cabin
        box_mesh([0.065, 0.055, 0.065], [0.19, 0.068, -0.10], tr.visual.material.PBRMaterial(
            baseColorFactor=[208, 46, 52, 255], roughnessFactor=0.55, metallicFactor=0.1
        )),
    ]
    for rad, h_c, y_c in [(0.088, 0.14, 0.12), (0.068, 0.12, 0.20), (0.048, 0.10, 0.27)]:
        cone = tr.creation.cone(radius=rad, height=h_c, sections=14)
        cone.apply_translation([-0.18, y_c, -0.14])
        cone.visual.material = mini_tree_mat
        interior_parts.append(cone)
    tr.Scene(interior_parts).export(ASSETS / "peaceInterior.glb")


# ---------------------------------------------------------------------------
# 6. Gift Lid Halves (peaceGiftLidL.glb, peaceGiftLidR.glb) for side-popping opening
# ---------------------------------------------------------------------------
def build_gift_lids():
    lid_mat = tr.visual.material.PBRMaterial(
        name="GiftLidVelvet", baseColorFactor=[168, 36, 42, 255],
        roughnessFactor=0.72, metallicFactor=0.05,
    )
    gold_mat = tr.visual.material.PBRMaterial(
        name="GiftRibbonGold", baseColorFactor=[238, 194, 104, 255],
        emissiveFactor=[0.22, 0.14, 0.04], roughnessFactor=0.28, metallicFactor=0.75,
    )
    for side, sx in [("L", -1.0), ("R", 1.0)]:
        cap = tr.creation.box(extents=[0.11, 0.022, 0.21])
        cap.apply_translation([sx * 0.055, 0.0, 0.0])
        cap.visual.material = lid_mat
        rib = tr.creation.box(extents=[0.112, 0.025, 0.036])
        rib.apply_translation([sx * 0.055, 0.002, 0.0])
        rib.visual.material = gold_mat
        tr.Scene([cap, rib]).export(ASSETS / f"peaceGiftLid{side}.glb")


# ---------------------------------------------------------------------------
# 7. Depth-of-field blurred round soft-glow snow dots & star mist textures
# ---------------------------------------------------------------------------
def build_soft_textures():
    y, x = np.mgrid[-1:1:128j, -1:1:128j]
    r = np.hypot(x, y)

    # Depth-of-field blurred circular soft-glow snow dot (eliminates white polygons!)
    snow_alpha = np.exp(-(r / 0.44) ** 2.4) * np.clip((1.0 - r) / 0.28, 0.0, 1.0)
    snow_rgba = np.empty((128, 128, 4), dtype=np.uint8)
    snow_rgba[:, :, :3] = [232, 240, 248]  # ACES-balanced soft snow white
    snow_rgba[:, :, 3] = (np.clip(snow_alpha, 0.0, 1.0) * 235).astype(np.uint8)
    Image.fromarray(snow_rgba).save(ASSETS / "peaceSoftSnow.png")

    # Deep-sea star mist & low-density volumetric fog sprite
    mist_alpha = np.exp(-(r / 0.46) ** 2.0) * np.clip((1.0 - r) / 0.25, 0.0, 1.0) * 0.48
    mist_rgba = np.empty((128, 128, 4), dtype=np.uint8)
    mist_rgba[:, :, :3] = [148, 206, 232]
    mist_rgba[:, :, 3] = (np.clip(mist_alpha, 0.0, 1.0) * 255).astype(np.uint8)
    Image.fromarray(mist_rgba).save(ASSETS / "peaceStarMist.png")

    # Large cinematic foreground bokeh light orb
    bokeh_alpha = np.exp(-(r / 0.55) ** 2.2) * np.clip((1.0 - r) / 0.20, 0.0, 1.0) * 0.42
    bokeh_rgba = np.empty((128, 128, 4), dtype=np.uint8)
    bokeh_rgba[:, :, :3] = [255, 224, 152]
    bokeh_rgba[:, :, 3] = (np.clip(bokeh_alpha, 0.0, 1.0) * 255).astype(np.uint8)
    Image.fromarray(bokeh_rgba).save(ASSETS / "peaceBokeh.png")

    # Starlight / ocean caustic pool projected onto real room floor/bed/sofa below Kunpeng
    cy, cx = np.mgrid[-1:1:256j, -1:1:256j]
    cr = np.hypot(cx, cy)
    ang = np.arctan2(cy, cx)
    caustic_wave = 0.55 + 0.45 * np.sin(cr * 18.0 + 3.0 * np.sin(ang * 4.0)) * np.cos(cr * 11.0 - 2.0 * ang)
    c_alpha = np.exp(-(cr / 0.56) ** 2.0) * np.clip((1.0 - cr) / 0.18, 0.0, 1.0) * caustic_wave * 0.48
    c_rgba = np.empty((256, 256, 4), dtype=np.uint8)
    c_rgba[:, :, 0] = 112
    c_rgba[:, :, 1] = 216
    c_rgba[:, :, 2] = 238
    c_rgba[:, :, 3] = (np.clip(c_alpha, 0.0, 1.0) * 255).astype(np.uint8)
    Image.fromarray(c_rgba).save(ASSETS / "peaceCaustics.png")

    # Restrained warm-gold soft glow sprite (Bloom > 1.1 feel without blowout)
    glow_alpha = np.exp(-(r / 0.40) ** 2) * np.clip((1.0 - r) / 0.24, 0.0, 1.0)
    glow_rgba = np.empty((128, 128, 4), dtype=np.uint8)
    glow_rgba[:, :, :3] = [245, 208, 134]
    glow_rgba[:, :, 3] = (np.clip(glow_alpha, 0.0, 1.0) * 230).astype(np.uint8)
    Image.fromarray(glow_rgba).save(ASSETS / "peaceSoftGlow.png")

    # Translucent golden stardust bubble (replaces dark-halo 2D button look)
    inner = tr.creation.icosphere(subdivisions=3, radius=0.016)
    inner.visual = tr.visual.TextureVisuals(material=tr.visual.material.PBRMaterial(
        name="StardustBubbleCore", baseColorFactor=[255, 236, 178, 210],
        emissiveFactor=[0.92, 0.72, 0.30], alphaMode="BLEND", doubleSided=False,
        metallicFactor=0.0, roughnessFactor=0.18,
    ))
    outer = tr.creation.icosphere(subdivisions=3, radius=0.044)
    outer.visual = tr.visual.TextureVisuals(material=tr.visual.material.PBRMaterial(
        name="StardustBubbleShell", baseColorFactor=[255, 224, 140, 74],
        emissiveFactor=[0.72, 0.52, 0.18], alphaMode="BLEND", doubleSided=False,
        metallicFactor=0.0, roughnessFactor=0.06,
    ))
    tr.Scene([inner, outer]).export(ASSETS / "peaceCore.glb")

    # Aurora dome (ACES-balanced emissive, ZWrite Off in Kotlin)
    def feather(d):
        v = np.clip(d, 0, 1)
        return v * v * (3 - 2 * v)

    verts, uvs, faces = [], [], []
    n_seg, n_ring = 160, 15
    for i, a in enumerate(np.linspace(0, 2 * np.pi, n_seg + 1)):
        base_y = 0.65 + 0.22 * np.sin(5 * a) + 0.10 * np.sin(9 * a)
        base_r = 3.85 + 0.35 * np.cos(4 * a)
        for j in range(n_ring + 1):
            u = j / n_ring
            theta = u * (np.pi * 0.48)
            rad = base_r * np.cos(theta)
            y_pos = base_y + 2.55 * np.sin(theta)
            verts.append([rad * np.sin(a), y_pos, rad * np.cos(a)])
            uvs.append([i / n_seg, u])
            q = len(verts) - 1
            if i > 0 and j > 0:
                stride = n_ring + 1
                faces.extend([(q - stride - 1, q, q - 1), (q - stride - 1, q - stride, q)])

    dome = tr.Trimesh(verts, faces, process=False)
    yy, xx = np.mgrid[0:1:256j, 0:1:1536j]
    tt = xx * 2 * np.pi
    rays = 0.60 + 0.18 * np.cos(tt * 127) + 0.12 * np.cos(tt * 254) + 0.10 * np.sin(tt * 68)
    w = yy + 0.05 * np.sin(15 * tt) + 0.035 * np.sin(31 * tt)
    alpha = np.exp(-((w - 0.64) / 0.28) ** 2) * rays * (np.sin(np.pi * yy) ** 0.72)
    alpha *= feather(np.minimum(xx, 1 - xx) / 0.06) * feather(yy / 0.26) * feather((1 - yy) / 0.30)
    rgb = np.stack([
        76 + 68 * np.sin(tt * 6 + 5 * yy),
        172 + 58 * np.sin(5 * tt + 2 * yy),
        210 + 28 * np.cos(tt * 8),
    ], axis=2)
    aurora_tex = Image.fromarray(np.dstack([rgb, alpha * 215]).astype(np.uint8))
    aurora_tex.resize((1024, 192)).save(ASSETS / "peaceAurora.png")
    dome.visual = tr.visual.TextureVisuals(uv=uvs, material=tr.visual.material.PBRMaterial(
        baseColorTexture=aurora_tex, emissiveTexture=aurora_tex,
        emissiveFactor=[0.80, 0.90, 0.92], alphaMode="BLEND", doubleSided=False, metallicFactor=0.0,
    ))
    tr.Scene([dome]).export(ASSETS / "curtain.glb")
    for level in range(9):
        scene = tr.load(ASSETS / "curtain.glb", process=False)
        mat = next(iter(scene.geometry.values())).visual.material
        tex = np.asarray(mat.baseColorTexture.resize((1024, 192))).copy()
        tex[:, :, 3] = np.clip(tex[:, :, 3] * (0.68 + 0.074 * level), 0, 255)
        mat.baseColorTexture = mat.emissiveTexture = Image.fromarray(tex)
        mat.emissiveFactor = [0.65 + 0.03 * level, 0.72 + 0.025 * level, 0.78 + 0.02 * level]
        scene.export(ASSETS / f"sky{level}.glb")

    # Fingertip ripple
    r_alpha = np.exp(-((r - 0.79) / 0.025) ** 2) + 0.36 * np.exp(-((r - 0.67) / 0.04) ** 2)
    rgba = np.empty((128, 128, 4), dtype=np.uint8)
    rgba[:, :, :3] = [245, 182, 78]
    rgba[:, :, 3] = (r_alpha.clip(0, 1) * 255).astype(np.uint8)
    Image.fromarray(rgba).save(ASSETS / "peaceRipple.png")


if __name__ == "__main__":
    build_peace_whale()
    build_wings()
    build_saddle_snow()
    build_peace_deer()
    build_peace_tree()
    build_enterable_cabin()
    build_gift_lids()
    build_soft_textures()
    print("All peace-polish assets built successfully.")

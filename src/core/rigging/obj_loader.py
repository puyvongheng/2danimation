from __future__ import annotations

from pathlib import Path

from src.core.model.layers import Mesh3DLayer


def load_obj_to_mesh3d_layer(
    obj_path: str | Path,
    target_size: float = 220.0,
    max_faces: int = 4500,
) -> Mesh3DLayer:
    """Parse a Wavefront .obj file into a centered, normalized (and auto-decimated) Mesh3DLayer."""
    import numpy as np

    p = Path(obj_path)
    raw_verts: list[tuple[float, float, float]] = []
    raw_uvs: list[tuple[float, float]] = []
    faces: list[list[int]] = []
    face_uv_idxs: list[list[int]] = []

    with p.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            if parts[0] == "v" and len(parts) >= 4:
                raw_verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif parts[0] == "vt" and len(parts) >= 3:
                raw_uvs.append((float(parts[1]), float(parts[2])))
            elif parts[0] == "f" and len(parts) >= 4:
                idxs: list[int] = []
                uv_idxs: list[int] = []
                valid_face = True
                for tok in parts[1:]:
                    segs = tok.split("/")
                    vi = int(segs[0])
                    vi = vi - 1 if vi > 0 else len(raw_verts) + vi
                    if not (0 <= vi < len(raw_verts)):
                        valid_face = False
                        break
                    idxs.append(vi)
                    if len(segs) >= 2 and segs[1]:
                        ti = int(segs[1])
                        ti = ti - 1 if ti > 0 else len(raw_uvs) + ti
                        uv_idxs.append(ti if 0 <= ti < len(raw_uvs) else -1)
                    else:
                        uv_idxs.append(-1)
                if not valid_face:
                    continue
                if len(idxs) == 3:
                    faces.append(idxs)
                    face_uv_idxs.append(uv_idxs)
                else:
                    for k in range(1, len(idxs) - 1):
                        faces.append([idxs[0], idxs[k], idxs[k + 1]])
                        face_uv_idxs.append([uv_idxs[0], uv_idxs[k], uv_idxs[k + 1]])

    if not raw_verts:
        raise ValueError(f"No vertices found in OBJ file: {p}")

    face_colors: list[str] | None = None
    if raw_uvs and faces and any(u[0] >= 0 and u[1] >= 0 and u[2] >= 0 for u in face_uv_idxs):
        tex_arr = _find_companion_color_texture(p)
        if tex_arr is not None:
            uv_arr = np.asarray(raw_uvs, dtype=np.float64)
            th, tw = tex_arr.shape[0], tex_arr.shape[1]
            face_colors = []
            for f_uv in face_uv_idxs:
                if f_uv[0] >= 0 and f_uv[1] >= 0 and f_uv[2] >= 0:
                    u_m = float((uv_arr[f_uv[0], 0] + uv_arr[f_uv[1], 0] + uv_arr[f_uv[2], 0]) / 3.0)
                    v_m = float((uv_arr[f_uv[0], 1] + uv_arr[f_uv[1], 1] + uv_arr[f_uv[2], 1]) / 3.0)
                    if u_m < 0.0 or u_m > 1.0:
                        u_m = u_m % 1.0
                    if v_m < 0.0 or v_m > 1.0:
                        v_m = v_m % 1.0
                    iu = int(min(tw - 1, max(0, round(u_m * (tw - 1)))))
                    iv = int(min(th - 1, max(0, round((1.0 - v_m) * (th - 1)))))
                    r, g, b = tex_arr[iv, iu]
                    face_colors.append(f"#{int(r):02x}{int(g):02x}{int(b):02x}")
                else:
                    face_colors.append("#90CAF9")

    v_arr = np.asarray(raw_verts, dtype=np.float64)
    return _normalize_and_decimate_mesh(
        v_arr, faces, p, target_size=target_size, max_faces=max_faces, face_colors=face_colors
    )


def _normalize_and_decimate_mesh(
    v_arr,
    faces: list[list[int]],
    p: Path,
    *,
    target_size: float = 220.0,
    max_faces: int = 4500,
    face_colors: list[str] | None = None,
) -> Mesh3DLayer:
    import numpy as np

    v_min = v_arr.min(axis=0)
    v_max = v_arr.max(axis=0)
    center = 0.5 * (v_min + v_max)
    span = max(1e-4, float((v_max - v_min).max()))
    scale = target_size / span
    v_arr = (v_arr - center) * scale
    v_arr[:, 1] = -v_arr[:, 1]

    out_colors = list(face_colors) if face_colors is not None and len(face_colors) == len(faces) else None
    if len(faces) > max_faces:
        # Watertight vertex-cluster decimation: step grid resolution down until face count fits cleanly (never drop random faces)
        f_arr = np.asarray(faces, dtype=np.int64)
        n_min = v_arr.min(axis=0)
        n_span = np.maximum(1e-4, v_arr.max(axis=0) - n_min)
        best_v = v_arr
        best_df = f_arr
        best_kept: np.ndarray | None = None
        for grid in (46, 38, 32, 26, 22, 18, 14):
            q = np.floor(((v_arr - n_min) / n_span) * (grid - 1)).astype(np.int64)
            keys = q[:, 0] * (grid * grid) + q[:, 1] * grid + q[:, 2]
            uniq_keys, inv = np.unique(keys, return_inverse=True)
            n_clust = len(uniq_keys)
            counts = np.bincount(inv, minlength=n_clust).astype(np.float64)
            cx = np.bincount(inv, weights=v_arr[:, 0], minlength=n_clust) / counts
            cy = np.bincount(inv, weights=v_arr[:, 1], minlength=n_clust) / counts
            cz = np.bincount(inv, weights=v_arr[:, 2], minlength=n_clust) / counts
            cand_v = np.column_stack((cx, cy, cz))

            df = inv[f_arr]
            valid_mask = (df[:, 0] != df[:, 1]) & (df[:, 1] != df[:, 2]) & (df[:, 0] != df[:, 2])
            valid_orig_idx = np.nonzero(valid_mask)[0]
            df = df[valid_mask]
            if len(df) > 0:
                sorted_df = np.sort(df, axis=1)
                _, uniq_idx = np.unique(sorted_df, axis=0, return_index=True)
                order = np.sort(uniq_idx)
                df = df[order]
                kept_orig = valid_orig_idx[order]
            else:
                kept_orig = np.empty((0,), dtype=np.int64)
            best_v, best_df, best_kept = cand_v, df, kept_orig
            if len(df) <= max_faces:
                break
        v_arr = best_v
        faces = best_df.tolist()
        if out_colors is not None and best_kept is not None:
            out_colors = [out_colors[int(i)] for i in best_kept]

    norm_verts = [(float(x), float(y), float(z)) for x, y, z in v_arr]
    base_col = out_colors[0] if out_colors else "#90CAF9"

    lyr = Mesh3DLayer(
        name=f"3D: {p.stem}",
        obj_path=str(p),
        vertices=norm_verts,
        faces=faces,
        face_color=base_col,
        face_colors=out_colors or [],
    )
    lyr.tracks["x"].default_value = 640.0
    lyr.tracks["y"].default_value = 360.0
    return lyr


def _decode_texture_rgb(raw_bytes: bytes | None, path_hint: Path | None = None):
    """Load an image file or encoded PNG/JPEG bytes into an (H, W, 3) uint8 NumPy array."""
    import io
    import numpy as np
    from PIL import Image

    try:
        if raw_bytes:
            im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        elif path_hint is not None and path_hint.is_file():
            im = Image.open(path_hint).convert("RGB")
        else:
            return None
        if im.width > 1024 or im.height > 1024:
            im.thumbnail((1024, 1024))
        return np.asarray(im, dtype=np.uint8)
    except Exception:
        return None


def _find_companion_color_texture(model_path: Path):
    """Find companion base-color/albedo texture in sibling or ../textures folder."""
    candidates: list[Path] = []
    for search_dir in (model_path.parent, model_path.parent.parent / "textures", model_path.parent / "textures"):
        if not search_dir.is_dir():
            continue
        for f in sorted(search_dir.iterdir()):
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                candidates.append(f)
    for pref in ("color", "albedo", "basecolor", "base_color", "diffuse"):
        for f in candidates:
            if pref in f.stem.lower():
                arr = _decode_texture_rgb(None, f)
                if arr is not None:
                    return arr
    for f in candidates:
        low = f.stem.lower()
        if "normal" in low or "orm" in low or "rough" in low or "metal" in low:
            continue
        arr = _decode_texture_rgb(None, f)
        if arr is not None:
            return arr
    return None


def load_glb_to_mesh3d_layer(
    glb_path: str | Path,
    target_size: float = 220.0,
    max_faces: int = 4500,
) -> Mesh3DLayer:
    """Parse a glTF 2.0 binary (.glb) or JSON (.gltf) file into a centered, normalized Mesh3DLayer."""
    import base64
    import json
    import struct
    import numpy as np

    p = Path(glb_path)
    raw = p.read_bytes()
    buffers: list[bytes] = []

    if p.suffix.lower() == ".glb" or raw[:4] == b"glTF":
        if len(raw) < 12 or raw[:4] != b"glTF":
            raise ValueError(f"Invalid GLB header: {p}")
        _magic, _ver, total_len = struct.unpack_from("<III", raw, 0)
        off = 12
        gltf_json = None
        bin_chunk = b""
        while off + 8 <= min(len(raw), total_len):
            chunk_len, chunk_type = struct.unpack_from("<II", raw, off)
            off += 8
            chunk_data = raw[off : off + chunk_len]
            off += chunk_len
            if chunk_type == 0x4E4F534A:  # JSON
                gltf_json = json.loads(chunk_data.decode("utf-8"))
            elif chunk_type == 0x004E4942:  # BIN\0
                bin_chunk = chunk_data
        if gltf_json is None:
            raise ValueError(f"Missing JSON chunk in GLB: {p}")
        for idx_b, binfo in enumerate(gltf_json.get("buffers", [])):
            uri = binfo.get("uri")
            if uri is None and idx_b == 0:
                buffers.append(bin_chunk)
            elif isinstance(uri, str) and uri.startswith("data:"):
                buffers.append(base64.b64decode(uri.split(",", 1)[1]))
            elif isinstance(uri, str):
                buffers.append((p.parent / uri).read_bytes())
            else:
                buffers.append(bin_chunk)
    else:
        gltf_json = json.loads(raw.decode("utf-8"))
        for binfo in gltf_json.get("buffers", []):
            uri = binfo.get("uri", "")
            if uri.startswith("data:"):
                buffers.append(base64.b64decode(uri.split(",", 1)[1]))
            else:
                buffers.append((p.parent / uri).read_bytes())

    accessors = gltf_json.get("accessors", [])
    buffer_views = gltf_json.get("bufferViews", [])
    meshes = gltf_json.get("meshes", [])
    nodes = gltf_json.get("nodes", [])

    _COMP_DTYPE = {
        5120: np.int8,
        5121: np.uint8,
        5122: np.int16,
        5123: np.uint16,
        5125: np.uint32,
        5126: np.float32,
    }
    _TYPE_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

    def _read_accessor(acc_idx: int) -> np.ndarray:
        acc = accessors[acc_idx]
        bv = buffer_views[acc["bufferView"]]
        buf = buffers[bv.get("buffer", 0)]
        comp_dt = np.dtype(_COMP_DTYPE[acc["componentType"]]).newbyteorder("<")
        n_comp = _TYPE_COUNT[acc["type"]]
        count = int(acc["count"])
        base_off = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
        stride = int(bv.get("byteStride", 0))
        elem_bytes = comp_dt.itemsize * n_comp
        if stride == 0 or stride == elem_bytes:
            arr = np.frombuffer(buf, dtype=comp_dt, count=count * n_comp, offset=base_off).reshape((count, n_comp))
            return np.array(arr, copy=True)
        out = np.empty((count, n_comp), dtype=comp_dt)
        for i_r in range(count):
            out[i_r] = np.frombuffer(buf, dtype=comp_dt, count=n_comp, offset=base_off + i_r * stride)
        return out

    def _node_matrix(node: dict) -> np.ndarray:
        if "matrix" in node:
            return np.asarray(node["matrix"], dtype=np.float64).reshape((4, 4)).T
        mat = np.eye(4, dtype=np.float64)
        if "scale" in node:
            sx, sy, sz = node["scale"]
            mat[0, 0], mat[1, 1], mat[2, 2] = float(sx), float(sy), float(sz)
        if "rotation" in node:
            qx, qy, qz, qw = [float(v) for v in node["rotation"]]
            rot = np.array([
                [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw), 0.0],
                [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw), 0.0],
                [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy), 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ], dtype=np.float64)
            mat = rot @ mat
        if "translation" in node:
            tx, ty, tz = node["translation"]
            mat[0, 3], mat[1, 3], mat[2, 3] = float(tx), float(ty), float(tz)
        return mat

    all_verts: list[np.ndarray] = []
    all_faces: list[list[int]] = []
    all_face_colors: list[str] = []
    vert_offset = 0

    materials = gltf_json.get("materials", [])
    textures = gltf_json.get("textures", [])
    gltf_images = gltf_json.get("images", [])
    tex_cache: dict[int, np.ndarray | None] = {}
    companion_tex = None

    def _get_tex_array(tex_idx: int):
        if tex_idx in tex_cache:
            return tex_cache[tex_idx]
        arr = None
        if 0 <= tex_idx < len(textures):
            src_idx = textures[tex_idx].get("source")
            if src_idx is not None and 0 <= src_idx < len(gltf_images):
                img_def = gltf_images[src_idx]
                if "bufferView" in img_def:
                    bv_i = buffer_views[img_def["bufferView"]]
                    b_raw = buffers[bv_i.get("buffer", 0)]
                    boff = int(bv_i.get("byteOffset", 0))
                    blen = int(bv_i.get("byteLength", 0))
                    arr = _decode_texture_rgb(b_raw[boff : boff + blen])
                elif "uri" in img_def:
                    u = str(img_def["uri"])
                    if u.startswith("data:"):
                        arr = _decode_texture_rgb(base64.b64decode(u.split(",", 1)[1]))
                    else:
                        cand = p.parent / u
                        if not cand.is_file():
                            cand = p.parent.parent / "textures" / Path(u).name
                        arr = _decode_texture_rgb(None, cand)
        tex_cache[tex_idx] = arr
        return arr

    def _visit_node(n_idx: int, parent_mat: np.ndarray) -> None:
        nonlocal vert_offset, companion_tex
        node = nodes[n_idx]
        world_mat = parent_mat @ _node_matrix(node)
        if "mesh" in node:
            mesh = meshes[node["mesh"]]
            for prim in mesh.get("primitives", []):
                attrs = prim.get("attributes", {})
                if "POSITION" not in attrs:
                    continue
                pos = _read_accessor(attrs["POSITION"]).astype(np.float64)
                ones = np.ones((len(pos), 1), dtype=np.float64)
                pos_w = (np.hstack((pos, ones)) @ world_mat.T)[:, :3]
                if "indices" in prim:
                    idx_arr = _read_accessor(prim["indices"]).reshape(-1).astype(np.int64)
                else:
                    idx_arr = np.arange(len(pos_w), dtype=np.int64)
                mode = int(prim.get("mode", 4))
                prim_tris_local: list[list[int]] = []
                if mode == 4:  # TRIANGLES
                    n_tri = len(idx_arr) // 3
                    prim_tris_local = idx_arr[: n_tri * 3].reshape((n_tri, 3)).tolist()
                elif mode == 5 and len(idx_arr) >= 3:  # TRIANGLE_STRIP
                    for k in range(len(idx_arr) - 2):
                        a, b, c = int(idx_arr[k]), int(idx_arr[k + 1]), int(idx_arr[k + 2])
                        if k % 2 == 1:
                            b, c = c, b
                        prim_tris_local.append([a, b, c])
                elif mode == 6 and len(idx_arr) >= 3:  # TRIANGLE_FAN
                    a = int(idx_arr[0])
                    for k in range(1, len(idx_arr) - 1):
                        prim_tris_local.append([a, int(idx_arr[k]), int(idx_arr[k + 1])])

                # Sample PBR baseColorTexture / COLOR_0 / baseColorFactor for crisp vertex/face colors
                mat_idx = prim.get("material")
                base_factor = (1.0, 1.0, 1.0)
                tex_arr = None
                if mat_idx is not None and 0 <= mat_idx < len(materials):
                    pbr = materials[mat_idx].get("pbrMetallicRoughness", {})
                    bf = pbr.get("baseColorFactor")
                    if bf and len(bf) >= 3:
                        base_factor = (float(bf[0]), float(bf[1]), float(bf[2]))
                    btex = pbr.get("baseColorTexture")
                    if btex and "index" in btex:
                        tex_arr = _get_tex_array(int(btex["index"]))
                if tex_arr is None and "TEXCOORD_0" in attrs:
                    if companion_tex is None:
                        companion_tex = _find_companion_color_texture(p)
                    tex_arr = companion_tex

                n_ptris = len(prim_tris_local)
                if n_ptris > 0:
                    tris_np = np.asarray(prim_tris_local, dtype=np.int64)
                    if tex_arr is not None and "TEXCOORD_0" in attrs:
                        uv = _read_accessor(attrs["TEXCOORD_0"]).astype(np.float64)
                        uv_tri = uv[tris_np].mean(axis=1)
                        th, tw = tex_arr.shape[0], tex_arr.shape[1]
                        u_vals = np.where((uv_tri[:, 0] < 0.0) | (uv_tri[:, 0] > 1.0), np.mod(uv_tri[:, 0], 1.0), uv_tri[:, 0])
                        v_vals = np.where((uv_tri[:, 1] < 0.0) | (uv_tri[:, 1] > 1.0), np.mod(uv_tri[:, 1], 1.0), uv_tri[:, 1])
                        iu = np.clip((u_vals * (tw - 1)).astype(np.int64), 0, tw - 1)
                        iv = np.clip((v_vals * (th - 1)).astype(np.int64), 0, th - 1)
                        rgb = tex_arr[iv, iu].astype(np.float64)
                        rgb[:, 0] = np.clip(rgb[:, 0] * base_factor[0], 0, 255)
                        rgb[:, 1] = np.clip(rgb[:, 1] * base_factor[1], 0, 255)
                        rgb[:, 2] = np.clip(rgb[:, 2] * base_factor[2], 0, 255)
                        rgb_u8 = rgb.astype(np.uint8)
                        all_face_colors.extend(f"#{r:02x}{g:02x}{b:02x}" for r, g, b in rgb_u8.tolist())
                    elif "COLOR_0" in attrs:
                        vc = _read_accessor(attrs["COLOR_0"]).astype(np.float64)
                        if vc.size > 0 and vc.max() <= 1.01:
                            vc = vc * 255.0
                        vc_tri = np.clip(vc[tris_np].mean(axis=1)[:, :3], 0, 255).astype(np.uint8)
                        all_face_colors.extend(f"#{r:02x}{g:02x}{b:02x}" for r, g, b in vc_tri.tolist())
                    else:
                        fh_hex = f"#{int(min(255, base_factor[0]*210)):02x}{int(min(255, base_factor[1]*220)):02x}{int(min(255, base_factor[2]*235)):02x}"
                        all_face_colors.extend([fh_hex] * n_ptris)

                    all_faces.extend((tris_np + vert_offset).tolist())
                all_verts.append(pos_w)
                vert_offset += len(pos_w)
        for ch_idx in node.get("children", []):
            _visit_node(ch_idx, world_mat)

    scenes = gltf_json.get("scenes", [])
    if scenes:
        sc_idx = int(gltf_json.get("scene", 0))
        for rn in scenes[sc_idx].get("nodes", []):
            _visit_node(rn, np.eye(4, dtype=np.float64))
    else:
        child_ids = {ch for nd in nodes for ch in nd.get("children", [])}
        for rn in range(len(nodes)):
            if rn not in child_ids:
                _visit_node(rn, np.eye(4, dtype=np.float64))

    if not all_verts:
        raise ValueError(f"No 3D mesh geometry found in GLB/glTF: {p}")

    v_arr = np.vstack(all_verts)
    return _normalize_and_decimate_mesh(
        v_arr,
        all_faces,
        p,
        target_size=target_size,
        max_faces=max_faces,
        face_colors=all_face_colors,
    )


def load_mesh3d_file(
    mesh_path: str | Path,
    target_size: float = 220.0,
    max_faces: int = 4500,
) -> Mesh3DLayer:
    """Load an .obj, .glb, or .gltf 3D model into a centered, normalized Mesh3DLayer."""
    p = Path(mesh_path)
    if p.suffix.lower() in (".glb", ".gltf"):
        return load_glb_to_mesh3d_layer(p, target_size=target_size, max_faces=max_faces)
    return load_obj_to_mesh3d_layer(p, target_size=target_size, max_faces=max_faces)

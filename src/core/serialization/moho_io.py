from __future__ import annotations

import json
import math
import uuid
import zipfile
from pathlib import Path
from typing import Any

from src.core.math.vec2 import Vec2
from src.core.math.vector_ops import set_point_curvature
from src.core.model.bones import Bone
from src.core.model.document import Document
from src.core.model.keyframes import KeyframeTrack
from src.core.model.layers import (
    BoneLayer,
    GroupLayer,
    ImageLayer,
    Layer,
    SwitchLayer,
    VectorLayer,
)
from src.core.model.shapes import VectorPath, VectorPoint
from src.core.model.types import InterpolationType, ShapeStyle


def _rgba_float_to_hex(col: dict[str, Any] | None, default: str = "#4FC3F7") -> tuple[str, float]:
    if not isinstance(col, dict):
        return default, 1.0
    r = max(0, min(255, int(round(float(col.get("r", 0.3)) * 255.0))))
    g = max(0, min(255, int(round(float(col.get("g", 0.7)) * 255.0))))
    b = max(0, min(255, int(round(float(col.get("b", 0.9)) * 255.0))))
    a = max(0.0, min(1.0, float(col.get("a", 1.0))))
    return f"#{r:02X}{g:02X}{b:02X}", a


def _anim_val(anim: Any, default: Any = None) -> Any:
    if isinstance(anim, dict):
        vals = anim.get("val")
        if isinstance(vals, list) and vals:
            return vals[0]
    return default


def _convert_mesh_layer(raw: dict[str, Any], scale: float) -> VectorLayer:
    vl = VectorLayer(
        name=str(raw.get("name", "Vector Layer")),
        visible=bool(raw.get("visible", True)),
    )
    mesh = raw.get("mesh", {})
    raw_pts = mesh.get("points", [])
    raw_curves = mesh.get("curves", [])
    raw_shapes = mesh.get("shapes", [])

    pts_xy: list[Vec2] = []
    for rp in raw_pts:
        pos = _anim_val(rp.get("position"), {})
        if isinstance(pos, dict):
            pts_xy.append(Vec2(float(pos.get("x", 0.0)) * scale, -float(pos.get("y", 0.0)) * scale))
        else:
            pts_xy.append(Vec2())

    # Map curve index -> ShapeStyle from shapes referencing that curve
    curve_styles: dict[int, ShapeStyle] = {}
    curve_names: dict[int, str] = {}
    for sh in raw_shapes:
        edges = sh.get("edges", {})
        c_list = edges.get("curve", []) if isinstance(edges, dict) else []
        if not c_list:
            continue
        c_idx = int(c_list[0])
        st_raw = sh.get("style", {})
        fill_hex, fill_a = _rgba_float_to_hex(_anim_val(st_raw.get("fill_color")), "#4FC3F7")
        line_hex, _ = _rgba_float_to_hex(_anim_val(st_raw.get("line_color")), "#1A1A2E")
        lw_raw = _anim_val(st_raw.get("line_width"), 0.004)
        lw = max(0.5, float(lw_raw) * scale) if isinstance(lw_raw, (int, float)) else 2.0
        curve_styles[c_idx] = ShapeStyle(
            fill_color=fill_hex,
            fill_enabled=bool(sh.get("has_fill", True)),
            stroke_color=line_hex,
            stroke_enabled=bool(sh.get("has_outline", True)),
            stroke_width=lw,
            opacity=fill_a,
        )
        curve_names[c_idx] = str(sh.get("name") or f"Shape {c_idx + 1}")

    for c_idx, rc in enumerate(raw_curves):
        if c_idx not in curve_styles:
            continue
        c_pts_meta = rc.get("points", [])
        vpts: list[VectorPoint] = []
        curvs: list[float] = []
        for pm in c_pts_meta:
            pidx = int(pm.get("point", -1))
            if 0 <= pidx < len(pts_xy):
                sm = _anim_val(pm.get("smoothness"), 0.0)
                curv = float(sm) if isinstance(sm, (int, float)) else 0.0
                vpts.append(VectorPoint(pos=Vec2(pts_xy[pidx].x, pts_xy[pidx].y)))
                curvs.append(curv)
        if len(vpts) >= 2:
            st = curve_styles.get(c_idx, ShapeStyle())
            vp = VectorPath(
                name=curve_names.get(c_idx, f"Path {c_idx + 1}"),
                points=vpts,
                closed=bool(rc.get("closed", True)),
                style=st,
            )
            for pi, curv in enumerate(curvs):
                if curv > 0.01:
                    set_point_curvature(vp, pi, min(1.0, curv))
            vl.paths.append(vp)
    return vl


def _convert_bone_layer(raw: dict[str, Any], scale: float, zf: zipfile.ZipFile | None, extract_dir: Path | None) -> BoneLayer:
    bl = BoneLayer(
        name=str(raw.get("name", "Bone Layer")),
        visible=bool(raw.get("visible", True)),
    )
    raw_bones = raw.get("skeleton", {}).get("bones", [])
    bones: list[Bone] = []
    for idx, rb in enumerate(raw_bones):
        bid = f"mb_{uuid.uuid4().hex[:6]}_{idx}"
        pos = _anim_val(rb.get("anim_pos"), {"x": 0.0, "y": 0.0})
        ang_rad = float(_anim_val(rb.get("anim_angle"), 0.0) or 0.0)
        length = max(8.0, float(rb.get("length", 0.15)) * scale)
        strength = max(0.0, float(rb.get("strength", 0.2)) * scale)
        has_con = bool(rb.get("constraints", False))
        ang_deg = -math.degrees(ang_rad)
        min_c = math.degrees(float(rb.get("min_constraint", -1.22))) if has_con else None
        max_c = math.degrees(float(rb.get("max_constraint", 1.22))) if has_con else None
        if min_c is not None and max_c is not None:
            lo_c, hi_c = min(-max_c, -min_c), max(-max_c, -min_c)
            if lo_c <= ang_deg <= hi_c:
                min_c, max_c = lo_c, hi_c
            else:
                min_c, max_c = None, None
        ang_dyn = bool(rb.get("angle_dynamics", False))
        pos_dyn = bool(rb.get("pos_dynamics", False))
        pcs_raw = rb.get("pos_control_scale")
        if isinstance(pcs_raw, dict):
            pcs_x = float(pcs_raw.get("x", 1.0))
            pcs_y = float(pcs_raw.get("y", 1.0))
        elif isinstance(pcs_raw, (int, float)):
            pcs_x = pcs_y = float(pcs_raw)
        else:
            pcs_x = pcs_y = 1.0
        b = Bone(
            id=bid,
            name=str(rb.get("name", f"B{idx + 1}")),
            parent_id=None,
            position=Vec2(float(pos.get("x", 0.0)) * scale, -float(pos.get("y", 0.0)) * scale),
            angle=ang_deg,
            length=length,
            strength=strength,
            shy=bool(rb.get("shy", False)),
            independent_angle=bool(rb.get("fixed_angle", False)),
            min_angle=min_c,
            max_angle=max_c,
            dynamics_enabled=(ang_dyn or pos_dyn),
            dyn_angle_enabled=ang_dyn,
            dyn_pos_enabled=pos_dyn,
            angle_control_scale=float(rb.get("angle_control_scale", 1.0)),
            angle_control_delay=float(rb.get("angle_control_delay", 0.0)),
            pos_control_scale_x=pcs_x,
            pos_control_scale_y=pcs_y,
            pos_control_delay=float(rb.get("pos_control_delay", 0.0)),
            scale_control_scale=float(rb.get("scale_control_scale", 1.0)),
            scale_control_delay=float(rb.get("scale_control_delay", 0.0)),
        )
        bones.append(b)

    # Resolve parent indices, adjust Moho parent-origin offset to Studio parent-tip offset, and resolve control/target bones
    for idx, rb in enumerate(raw_bones):
        b = bones[idx]
        p_idx = int(rb.get("parent", -1))
        p_len = 0.0
        if 0 <= p_idx < len(bones) and p_idx != idx:
            b.parent_id = bones[p_idx].id
            p_len = bones[p_idx].length
            b.position = Vec2(b.position.x - p_len, b.position.y)
        ac_idx = int(rb.get("angle_control_parent", -1))
        if 0 <= ac_idx < len(bones) and ac_idx != idx:
            b.angle_control_bone_id = bones[ac_idx].id
        pc_idx = int(rb.get("pos_control_parent", -1))
        if 0 <= pc_idx < len(bones) and pc_idx != idx:
            b.pos_control_bone_id = bones[pc_idx].id
        sc_idx = int(rb.get("scale_control_parent", -1))
        if 0 <= sc_idx < len(bones) and sc_idx != idx:
            b.scale_control_bone_id = bones[sc_idx].id

        # Target Bone (Moho IK Target, e.g. Foot Target Bones)
        tb_raw = _anim_val(rb.get("target_bone"), -1)
        try:
            tb_idx = int(round(float(tb_raw))) if tb_raw is not None else -1
        except (TypeError, ValueError):
            tb_idx = -1
        if 0 <= tb_idx < len(bones) and tb_idx != idx:
            b.target_bone_id = bones[tb_idx].id
            bones[tb_idx].color = "#22D3EE"

        ang_anim = rb.get("anim_angle", {})
        whens = ang_anim.get("when", [])
        vals = ang_anim.get("val", [])
        if isinstance(whens, list) and len(whens) > 1 and len(whens) == len(vals):
            tr = KeyframeTrack(f"{b.id}:angle", b.angle)
            for f, v in zip(whens, vals):
                tr.set_keyframe(max(0, int(f)), -math.degrees(float(v)), InterpolationType.SMOOTH)
            bl.bone_tracks[tr.property_name] = tr

        pos_anim = rb.get("anim_pos", {})
        p_whens = pos_anim.get("when", [])
        p_vals = pos_anim.get("val", [])
        if isinstance(p_whens, list) and len(p_whens) > 1 and len(p_whens) == len(p_vals):
            trx = KeyframeTrack(f"{b.id}:x", b.position.x)
            try_ = KeyframeTrack(f"{b.id}:y", b.position.y)
            any_pos_diff = False
            for f, pv in zip(p_whens, p_vals):
                if isinstance(pv, dict):
                    px = float(pv.get("x", 0.0)) * scale - p_len
                    py = -float(pv.get("y", 0.0)) * scale
                    if abs(px - b.position.x) > 1e-4 or abs(py - b.position.y) > 1e-4:
                        any_pos_diff = True
                    trx.set_keyframe(max(0, int(f)), px, InterpolationType.SMOOTH)
                    try_.set_keyframe(max(0, int(f)), py, InterpolationType.SMOOTH)
            if any_pos_diff:
                bl.bone_tracks[trx.property_name] = trx
                bl.bone_tracks[try_.property_name] = try_

    # Moho stores fixed_angle (independent_angle) rest angle relative to its parent; convert to world angle for Studio
    id_to_bone = {b.id: b for b in bones}
    _chain_ang_cache: dict[str, float] = {}

    def _moho_rest_world_angle(bid: str, seen: set[str] | None = None) -> float:
        if bid in _chain_ang_cache:
            return _chain_ang_cache[bid]
        seen = seen or set()
        if bid in seen or bid not in id_to_bone:
            return 0.0
        seen.add(bid)
        bn = id_to_bone[bid]
        p_ang = _moho_rest_world_angle(bn.parent_id, seen) if bn.parent_id else 0.0
        w_ang = p_ang + bn.angle
        _chain_ang_cache[bid] = w_ang
        return w_ang

    # Precompute all Moho rest world angles BEFORE mutating b.angle (handles nested fixed_angle chains)
    rest_world_map = {b.id: _moho_rest_world_angle(b.id) for b in bones}
    for b in bones:
        if b.independent_angle and b.parent_id:
            p_ang = rest_world_map.get(b.parent_id, 0.0)
            b.angle = p_ang + b.angle
            tr = bl.bone_tracks.get(f"{b.id}:angle")
            if tr is not None:
                tr.default_value = b.angle
                for kf in tr.keyframes:
                    kf.value = float(kf.value) + p_ang

    bl.bones = bones
    from src.core.rigging.solver import solve_bone_layer_poses
    rest_poses = solve_bone_layer_poses(bl, 0.0, use_rest_pose=True, _apply_dynamics=False)

    def _to_bone_local(lyr: Layer, bone_id: str, ox: float = 0.0, oy: float = 0.0) -> None:
        bp = rest_poses.get(bone_id)
        if bp is None:
            return
        lx = lyr.tracks["x"].default_value
        ly = lyr.tracks["y"].default_value
        lrot = lyr.tracks["rotation"].default_value
        sx = lyr.tracks["scale_x"].default_value
        sy = lyr.tracks["scale_y"].default_value
        orig_v = Vec2(ox, oy)
        if isinstance(lyr, VectorLayer):
            for vp in lyr.paths:
                for pt in vp.points:
                    sp = Vec2((pt.pos.x - ox) * sx, (pt.pos.y - oy) * sy).rotated_deg(lrot) + orig_v
                    wp = Vec2(sp.x + lx, sp.y + ly)
                    pt.pos = (wp - bp.origin).rotated_deg(-bp.world_angle)
                    if pt.handle_in is not None:
                        shi = Vec2((pt.handle_in.x - ox) * sx, (pt.handle_in.y - oy) * sy).rotated_deg(lrot) + orig_v
                        hi = Vec2(shi.x + lx, shi.y + ly)
                        pt.handle_in = (hi - bp.origin).rotated_deg(-bp.world_angle)
                    if pt.handle_out is not None:
                        sho = Vec2((pt.handle_out.x - ox) * sx, (pt.handle_out.y - oy) * sy).rotated_deg(lrot) + orig_v
                        ho = Vec2(sho.x + lx, sho.y + ly)
                        pt.handle_out = (ho - bp.origin).rotated_deg(-bp.world_angle)
            lyr.tracks["x"].default_value = 0.0
            lyr.tracks["y"].default_value = 0.0
            lyr.tracks["rotation"].default_value = 0.0
            lyr.tracks["scale_x"].default_value = 1.0
            lyr.tracks["scale_y"].default_value = 1.0
        else:
            rel = (Vec2(lx, ly) - bp.origin).rotated_deg(-bp.world_angle)
            lyr.tracks["x"].default_value = rel.x
            lyr.tracks["y"].default_value = rel.y
            lyr.tracks["rotation"].default_value = lrot - bp.world_angle

    for child_raw in raw.get("layers", []):
        child = _convert_layer(child_raw, scale, zf, extract_dir)
        if child is not None:
            pb = int(child_raw.get("parent_bone", -1))
            if 0 <= pb < len(bones):
                child.bound_bone_id = bones[pb].id
                orig_d = child_raw.get("origin") or {}
                ox = float(orig_d.get("x", 0.0)) * scale if isinstance(orig_d, dict) else 0.0
                oy = -float(orig_d.get("y", 0.0)) * scale if isinstance(orig_d, dict) else 0.0
                _to_bone_local(child, bones[pb].id, ox, oy)
            bl.children.append(child)
    return bl


def _apply_layer_transform(layer: Layer, raw: dict[str, Any], scale: float) -> None:
    tfs = raw.get("transforms", {})
    tr = _anim_val(tfs.get("translation"), {})
    if isinstance(tr, dict):
        layer.tracks["x"].default_value = float(tr.get("x", 0.0)) * scale
        layer.tracks["y"].default_value = -float(tr.get("y", 0.0)) * scale
    sc = _anim_val(tfs.get("scale"), {})
    if isinstance(sc, dict):
        layer.tracks["scale_x"].default_value = float(sc.get("x", 1.0))
        layer.tracks["scale_y"].default_value = float(sc.get("y", 1.0))
    rz = _anim_val(tfs.get("rotation_z"), 0.0)
    if isinstance(rz, (int, float)):
        layer.tracks["rotation"].default_value = -math.degrees(float(rz))
    alpha_val = _anim_val(tfs.get("alpha"), None)
    if isinstance(alpha_val, (int, float)) and "opacity" in layer.tracks:
        layer.tracks["opacity"].default_value = max(0.0, min(1.0, float(alpha_val)))


def _convert_layer(
    raw: dict[str, Any],
    scale: float,
    zf: zipfile.ZipFile | None = None,
    extract_dir: Path | None = None,
) -> Layer | None:
    ltype = str(raw.get("type", ""))
    name = str(raw.get("name", "Layer"))
    visible = bool(raw.get("visible", True))

    layer: Layer | None = None
    if ltype == "MeshLayer":
        layer = _convert_mesh_layer(raw, scale)
    elif ltype == "BoneLayer":
        layer = _convert_bone_layer(raw, scale, zf, extract_dir)
    elif ltype == "SwitchLayer":
        sw = SwitchLayer(name=name, visible=visible)
        for ch_raw in raw.get("layers", []):
            ch = _convert_layer(ch_raw, scale, zf, extract_dir)
            if ch is not None:
                sw.children.append(ch)
        sw_keys = raw.get("switch_keys")
        name_to_id = {ch.name: ch.id for ch in sw.children}
        if isinstance(sw_keys, dict) and sw_keys.get("val"):
            vals = sw_keys.get("val", [])
            whens = sw_keys.get("when", [])
            first_id = name_to_id.get(str(vals[0]), sw.children[0].id if sw.children else "")
            sw.active_child_track.default_value = first_id
            for fr_k, val_k in zip(whens, vals):
                cid = name_to_id.get(str(val_k))
                if cid and int(fr_k) > 0:
                    sw.active_child_track.set_keyframe(int(fr_k), cid, InterpolationType.STEP)
        elif sw.children:
            sw.active_child_track.default_value = sw.children[0].id
        layer = sw
    elif ltype in ("GroupLayer", "PatchLayer"):
        grp = GroupLayer(name=name, visible=visible)
        for ch_raw in raw.get("layers", []):
            ch = _convert_layer(ch_raw, scale, zf, extract_dir)
            if ch is not None:
                grp.children.append(ch)
        layer = grp
    elif ltype == "ImageLayer":
        img_p = str(raw.get("image_path", ""))
        if zf is not None and extract_dir is not None and img_p:
            base = Path(img_p).name
            match = next((n for n in zf.namelist() if Path(n).name == base), None)
            if match:
                extract_dir.mkdir(parents=True, exist_ok=True)
                out = extract_dir / base
                out.write_bytes(zf.read(match))
                img_p = str(out)
        layer = ImageLayer(name=name, visible=visible, image_path=img_p)

    if layer is not None:
        _apply_layer_transform(layer, raw, scale)
    return layer


def load_moho_project(path: str | Path) -> Document:
    """Load a Moho Pro (.moho ZIP archive or .mohoproj JSON) into a Studio Document."""
    p = Path(path)
    zf: zipfile.ZipFile | None = None
    extract_dir: Path | None = None

    if zipfile.is_zipfile(p):
        zf = zipfile.ZipFile(p, "r")
        proj_name = next((n for n in zf.namelist() if n.endswith(".mohoproj")), None)
        if proj_name is None:
            zf.close()
            raise ValueError(f"No .mohoproj found inside {p.name}")
        data = json.loads(zf.read(proj_name).decode("utf-8"))
        extract_dir = p.parent / f".{p.stem}_assets"
    else:
        data = json.loads(p.read_text(encoding="utf-8"))

    try:
        pd = data.get("project_data", {})
        w = int(pd.get("width", 1920))
        h = int(pd.get("height", 1080))
        fps = max(1, int(round(float(pd.get("fps", 24.0)))))
        end_f = max(24, int(pd.get("end_frame", 240)))
        bc = pd.get("back_color", {})
        bg_hex = f"#{int(bc.get('r', 255)):02X}{int(bc.get('g', 255)):02X}{int(bc.get('b', 255)):02X}"

        doc = Document(
            name=p.stem,
            width=w,
            height=h,
            fps=fps,
            total_frames=end_f,
            background_color=bg_hex,
        )
        scale = h / 2.0
        cx, cy = w / 2.0, h / 2.0
        for raw_lyr in data.get("layers", []):
            lyr = _convert_layer(raw_lyr, scale, zf, extract_dir)
            if lyr is not None:
                lyr.tracks["x"].default_value += cx
                lyr.tracks["y"].default_value += cy
                doc.layers.append(lyr)
        return doc
    finally:
        if zf is not None:
            zf.close()

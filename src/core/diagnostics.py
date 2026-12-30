"""Pure-Python project & scene health diagnostics (zero PySide6 imports).

Checks for missing media files, orphan bones, duplicate layer IDs, empty rig
containers, and heavy vector/layer counts that impact realtime playback.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from src.core.model.document import Document
from src.core.model.layers import BoneLayer, ImageLayer, Mesh3DLayer, PatchLayer, SwitchLayer, VectorLayer, VideoLayer


@dataclass
class HealthIssue:
    severity: str  # "ERR" | "WARN" | "INFO"
    category: str
    message: str
    layer_name: str = ""


@dataclass
class HealthReport:
    project_name: str
    layer_count: int = 0
    bone_layer_count: int = 0
    image_layer_count: int = 0
    vector_shape_count: int = 0
    vector_point_count: int = 0
    audio_track_count: int = 0
    issues: list[HealthIssue] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "ERR")

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "WARN")

    def summary_line(self) -> str:
        status = "OK" if not self.issues else f"{self.error_count} err / {self.warning_count} warn"
        return (
            f"Health [{self.project_name}]: {status} | "
            f"{self.layer_count} layers, {self.bone_layer_count} rigs, "
            f"{self.vector_shape_count} shapes, {self.vector_point_count} pts, "
            f"{self.audio_track_count} audio"
        )


def _iter_layers(layers, out: list) -> None:
    for lyr in layers:
        out.append(lyr)
        ch = getattr(lyr, "children", None)
        if ch:
            _iter_layers(ch, out)


def audit_document_health(doc: Document, *, base_dir: str | Path | None = None) -> HealthReport:
    """Inspect *doc* for broken references, structural bugs, and perf bottlenecks."""
    report = HealthReport(project_name=str(getattr(doc, "name", "Untitled")))
    all_layers: list = []
    _iter_layers(getattr(doc, "layers", ()) or (), all_layers)
    report.layer_count = len(all_layers)

    seen_ids: dict[str, str] = {}
    root_dir = Path(base_dir) if base_dir else None

    def _exists_media(raw_path: str) -> bool:
        p = Path(raw_path)
        if p.exists():
            return True
        if root_dir is not None and not p.is_absolute() and (root_dir / p).exists():
            return True
        return False

    for lyr in all_layers:
        lid = str(getattr(lyr, "id", ""))
        lname = str(getattr(lyr, "name", "Layer"))
        if lid in seen_ids:
            report.issues.append(
                HealthIssue("ERR", "DuplicateID", f"Duplicate layer id '{lid}' shared by '{seen_ids[lid]}' and '{lname}'.", lname)
            )
        else:
            seen_ids[lid] = lname

        if isinstance(lyr, VectorLayer):
            n_shapes = len(lyr.paths)
            n_pts = sum(len(vp.points) for vp in lyr.paths)
            report.vector_shape_count += n_shapes
            report.vector_point_count += n_pts
            if n_pts >= 2500:
                report.issues.append(
                    HealthIssue("WARN", "DenseVector", f"'{lname}' has {n_pts} points ({n_shapes} shapes) — may slow playback.", lname)
                )
        elif isinstance(lyr, ImageLayer):
            report.image_layer_count += 1
            raw_p = str(getattr(lyr, "image_path", "") or "").strip()
            has_inline = bool(getattr(lyr, "image_data", None))
            if raw_p and not has_inline and not _exists_media(raw_p):
                report.issues.append(
                    HealthIssue("ERR", "MissingImage", f"Missing image file on '{lname}': {raw_p}", lname)
                )
        elif isinstance(lyr, VideoLayer):
            raw_v = str(getattr(lyr, "video_path", "") or "").strip()
            if raw_v and not _exists_media(raw_v):
                report.issues.append(
                    HealthIssue("ERR", "MissingVideo", f"Missing video file on '{lname}': {raw_v}", lname)
                )
        elif isinstance(lyr, BoneLayer):
            report.bone_layer_count += 1
            seen_bids: dict[str, str] = {}
            bone_ids = {b.id for b in lyr.bones}
            for b in lyr.bones:
                if b.id in seen_bids:
                    report.issues.append(
                        HealthIssue("ERR", "DuplicateBoneID", f"Duplicate bone id '{b.id}' shared by '{seen_bids[b.id]}' and '{b.name}' in '{lname}'.", lname)
                    )
                else:
                    seen_bids[b.id] = b.name
                if b.parent_id is not None and b.parent_id not in bone_ids:
                    report.issues.append(
                        HealthIssue("ERR", "OrphanBone", f"Bone '{b.name}' in '{lname}' references missing parent '{b.parent_id}'.", lname)
                    )
                t_id = getattr(b, "target_bone_id", None)
                if t_id is not None and t_id not in bone_ids:
                    report.issues.append(
                        HealthIssue("WARN", "BrokenIKTarget", f"Bone '{b.name}' in '{lname}' targets missing bone '{t_id}'.", lname)
                    )
            if not lyr.children:
                report.issues.append(
                    HealthIssue("INFO", "EmptyRig", f"Bone rig '{lname}' has no child layers bound yet.", lname)
                )
        elif isinstance(lyr, SwitchLayer):
            if not lyr.children:
                report.issues.append(
                    HealthIssue("INFO", "EmptySwitch", f"Switch layer '{lname}' has no child layers.", lname)
                )

    audio_tracks = list(getattr(doc, "audio_tracks", ()) or ())
    report.audio_track_count = len(audio_tracks)
    for tr in audio_tracks:
        ap = str(getattr(tr, "file_path", "") or getattr(tr, "path", "") or "").strip()
        if ap and not _exists_media(ap):
            tname = str(getattr(tr, "name", Path(ap).name))
            report.issues.append(
                HealthIssue("ERR", "MissingAudio", f"Missing audio file '{tname}': {ap}", tname)
            )

    if report.layer_count >= 120:
        report.issues.append(
            HealthIssue("WARN", "HeavyScene", f"Scene has {report.layer_count} layers — consider grouping or Draft quality for smooth preview.")
        )
    if report.vector_point_count >= 8000:
        report.issues.append(
            HealthIssue("WARN", "HeavyVectors", f"Total vector complexity is {report.vector_point_count} points — simplify dense traced paths.")
        )

    # Dangling cross-layer and bone-binding reference checks
    all_bone_ids: set[str] = set()
    for lyr in all_layers:
        if isinstance(lyr, BoneLayer):
            all_bone_ids.update(b.id for b in lyr.bones)
            local_bids = {b.id for b in lyr.bones}
            for b in lyr.bones:
                for ctrl_attr in ("pos_control_bone_id", "angle_control_bone_id", "scale_control_bone_id"):
                    cid = getattr(b, ctrl_attr, None)
                    if cid and cid not in local_bids:
                        report.issues.append(
                            HealthIssue("WARN", "BrokenBoneControl", f"Bone '{b.name}' in '{lyr.name}' has dangling {ctrl_attr}='{cid}'.", lyr.name)
                        )
            ctb = getattr(lyr, "camera_turn_bone_id", None)
            if ctb and ctb not in local_bids:
                report.issues.append(
                    HealthIssue("WARN", "BrokenCameraTurnBone", f"Rig '{lyr.name}' has dangling camera_turn_bone_id='{ctb}'.", lyr.name)
                )
    for lyr in all_layers:
        lname = str(getattr(lyr, "name", "Layer"))
        for attr, cat in (
            ("follow_path_layer_id", "BrokenFollowPath"),
            ("curver_layer_id", "BrokenCurverRef"),
            ("mesh_layer_id", "BrokenMeshRef"),
            ("text_path_layer_id", "BrokenTextPath"),
            ("matte_layer_id", "BrokenMatteRef"),
            ("target_layer_id", "BrokenPatchTarget"),
        ):
            ref_id = getattr(lyr, attr, None)
            if ref_id and ref_id not in seen_ids:
                report.issues.append(
                    HealthIssue("WARN", cat, f"'{lname}' has dangling {attr}='{ref_id}' (target layer deleted).", lname)
                )
        bbid = getattr(lyr, "bound_bone_id", None)
        if bbid and bbid not in all_bone_ids:
            report.issues.append(
                HealthIssue("WARN", "BrokenBoneBinding", f"'{lname}' is bound to missing bone id '{bbid}'.", lname)
            )

    return report


def repair_dangling_references(doc: Document) -> list[str]:
    """Clear dangling layer/bone cross-references and return descriptions of repairs made."""
    all_layers: list = []
    _iter_layers(getattr(doc, "layers", ()) or (), all_layers)
    valid_layer_ids = {str(getattr(lyr, "id", "")) for lyr in all_layers}
    all_bone_ids: set[str] = set()
    repairs: list[str] = []

    for lyr in all_layers:
        if isinstance(lyr, BoneLayer):
            local_bids = {b.id for b in lyr.bones}
            all_bone_ids.update(local_bids)
            for b in lyr.bones:
                if b.parent_id is not None and b.parent_id not in local_bids:
                    repairs.append(f"{lyr.name}.{b.name}.parent_id ({b.parent_id})")
                    b.parent_id = None
                for attr in ("target_bone_id", "pos_control_bone_id", "angle_control_bone_id", "scale_control_bone_id"):
                    val = getattr(b, attr, None)
                    if val and val not in local_bids:
                        repairs.append(f"{lyr.name}.{b.name}.{attr} ({val})")
                        setattr(b, attr, None)
            ctb = getattr(lyr, "camera_turn_bone_id", None)
            if ctb and ctb not in local_bids:
                repairs.append(f"{lyr.name}.camera_turn_bone_id ({ctb})")
                lyr.camera_turn_bone_id = None

    for lyr in all_layers:
        for attr in ("follow_path_layer_id", "curver_layer_id", "mesh_layer_id", "text_path_layer_id", "matte_layer_id", "target_layer_id"):
            val = getattr(lyr, attr, None)
            if val and val not in valid_layer_ids:
                repairs.append(f"{lyr.name}.{attr} ({val})")
                setattr(lyr, attr, None)
        bbid = getattr(lyr, "bound_bone_id", None)
        if bbid and bbid not in all_bone_ids:
            repairs.append(f"{lyr.name}.bound_bone_id ({bbid})")
            lyr.bound_bone_id = None

    return repairs


def relink_missing_media(doc: Document, search_dir: str | Path) -> list[tuple[str, str, str]]:
    """Scan *search_dir* recursively and relink missing ImageLayer / AudioTrack files by filename.

    Returns list of ``(item_name, old_path, new_path)`` pairs successfully relinked.
    """
    root = Path(search_dir)
    if not root.exists() or not root.is_dir():
        return []

    by_name: dict[str, Path] = {}
    for p in root.rglob("*"):
        if p.is_file():
            key = p.name.lower()
            by_name.setdefault(key, p)

    relinked: list[tuple[str, str, str]] = []
    all_layers: list = []
    _iter_layers(getattr(doc, "layers", ()) or (), all_layers)
    for lyr in all_layers:
        if isinstance(lyr, ImageLayer):
            raw = str(getattr(lyr, "image_path", "") or "").strip()
            if raw and not Path(raw).exists():
                hit = by_name.get(Path(raw).name.lower())
                if hit is not None:
                    lyr.image_path = str(hit)
                    relinked.append((lyr.name, raw, str(hit)))
        elif isinstance(lyr, VideoLayer):
            raw = str(getattr(lyr, "video_path", "") or "").strip()
            if raw and not Path(raw).exists():
                hit = by_name.get(Path(raw).name.lower())
                if hit is not None:
                    lyr.video_path = str(hit)
                    relinked.append((lyr.name, raw, str(hit)))
        elif isinstance(lyr, Mesh3DLayer):
            raw = str(getattr(lyr, "obj_path", "") or "").strip()
            if raw and not Path(raw).exists():
                hit = by_name.get(Path(raw).name.lower())
                if hit is not None:
                    lyr.obj_path = str(hit)
                    relinked.append((lyr.name, raw, str(hit)))

    for tr in getattr(doc, "audio_tracks", ()) or ():
        raw = str(getattr(tr, "file_path", "") or "").strip()
        if raw and not Path(raw).exists():
            hit = by_name.get(Path(raw).name.lower())
            if hit is not None:
                tr.file_path = str(hit)
                relinked.append((tr.name, raw, str(hit)))

    return relinked

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QEvent, QObject, Qt, Signal

_MOUSE_PRESS_EVENT = QEvent.Type.MouseButtonPress
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class _LogBus(QObject):
    log_emitted = Signal(str, str)  # level, message
    process_updated = Signal(str, int)  # label, percent (-1 = idle, 0..100 = active)


_BUS = _LogBus()
_PANEL_VISIBLE: bool = False
_TRACK_ENABLED: bool = True


def is_tracking_active() -> bool:
    """Return True when Track toggle is enabled."""
    return _TRACK_ENABLED


def log_event(level: str, message: str) -> None:
    """Emit a timestamped log entry to ConsolePanel."""
    lvl = level.upper()
    if lvl not in ("ERR", "WARN", "AI", "PERF") and not is_tracking_active():
        return
    _BUS.log_emitted.emit(lvl, message)


def log_action(action: str, ok: bool, detail: str = "") -> None:
    """Track whether a user/app function succeeded ([OK]) or failed ([ERR]).
    Success logs only run when ConsolePanel is visible & Track is ON; failures always log."""
    if ok and not is_tracking_active():
        return
    prefix = "✓ OK" if ok else "✕ FAIL"
    msg = f"{prefix} | {action}" + (f" — {detail}" if detail else "")
    _BUS.log_emitted.emit("OK" if ok else "ERR", msg)


def set_process(label: str, percent: int = -1) -> None:
    """Update the live process indicator in ConsolePanel (-1 = idle)."""
    _BUS.process_updated.emit(label, percent)


class ConsolePanel(QWidget):
    """Flutter/Antigravity-style Console with level filter tags, logs, and live process bar."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._entries: list[tuple[str, str, str]] = []  # (time, level, msg)
        self._filter = "ALL"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(4)

        self._filter_btns: dict[str, QPushButton] = {}
        for lvl in ("ALL", "OK", "INFO", "AI", "PERF", "WARN", "ERR"):
            b = QPushButton(lvl)
            b.setObjectName("TagPill")
            b.setCheckable(True)
            b.setChecked(lvl == "ALL")
            b.setFixedHeight(22)
            b.clicked.connect(lambda _c, l=lvl: self._set_filter(l))
            top.addWidget(b)
            self._filter_btns[lvl] = b

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon

        self._track_btn = QPushButton("Track: ON")
        self._track_btn.setIcon(make_studio_icon("activity", color="#FFFFFF", size=13))
        self._track_btn.setIconSize(QSize(13, 13))
        self._track_btn.setCheckable(True)
        self._track_btn.setChecked(True)
        self._track_btn.setFixedHeight(22)
        self._track_btn.setToolTip("បើក/បិទការតាមដាន Function (ដំណើរការតែពេលបើក Panel នេះដើម្បីកុំឱ្យ Slow)")
        self._track_btn.toggled.connect(self._on_toggle_track)
        top.addWidget(self._track_btn)

        top.addStretch()

        self._proc_tag = QLabel("Idle")
        self._proc_tag.setObjectName("StatusTag")
        top.addWidget(self._proc_tag)

        self._progress = QProgressBar()
        self._progress.setFixedSize(120, 14)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setTextVisible(False)
        self._progress.setVisible(False)
        top.addWidget(self._progress)

        audit_btn = QPushButton("Audit")
        self._audit_btn = audit_btn
        audit_btn.setIcon(make_studio_icon("check", size=13))
        audit_btn.setIconSize(QSize(13, 13))
        audit_btn.setFixedHeight(22)
        audit_btn.setToolTip("Run Project Health Audit (missing media, orphan bones, heavy vectors)")
        audit_btn.clicked.connect(self.run_health_audit)
        top.addWidget(audit_btn)

        relink_btn = QPushButton("Relink")
        self._relink_btn = relink_btn
        relink_btn.setIcon(make_studio_icon("folder_plus", size=13))
        relink_btn.setIconSize(QSize(13, 13))
        relink_btn.setFixedHeight(22)
        relink_btn.setToolTip("Pick a folder to auto-relink missing image and audio files by filename")
        relink_btn.clicked.connect(self.prompt_relink_media)
        top.addWidget(relink_btn)

        repair_btn = QPushButton("Repair")
        self._repair_btn = repair_btn
        repair_btn.setIcon(make_studio_icon("bandage", size=13))
        repair_btn.setIconSize(QSize(13, 13))
        repair_btn.setFixedHeight(22)
        repair_btn.setToolTip("Clear dangling layer/bone references (deleted follow paths, meshes, bindings)")
        repair_btn.clicked.connect(self.run_repair_refs)
        top.addWidget(repair_btn)

        copy_ai_btn = QPushButton("Copy for AI")
        self._copy_ai_btn = copy_ai_btn
        copy_ai_btn.setIcon(make_studio_icon("copy", size=13))
        copy_ai_btn.setIconSize(QSize(13, 13))
        copy_ai_btn.setFixedHeight(22)
        copy_ai_btn.setToolTip("Copy performance diagnostics & logs to clipboard for AI")
        copy_ai_btn.clicked.connect(self.copy_for_ai)
        top.addWidget(copy_ai_btn)

        clr_btn = QPushButton("Clear")
        self._clr_btn = clr_btn
        clr_btn.setIcon(make_studio_icon("trash", size=13))
        clr_btn.setIconSize(QSize(13, 13))
        clr_btn.setFixedHeight(22)
        clr_btn.clicked.connect(self.clear)
        top.addWidget(clr_btn)
        layout.addLayout(top)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(600)
        self.output.setPlaceholderText("Console logs & live AI/app processes appear here...")
        layout.addWidget(self.output)

        _BUS.log_emitted.connect(self._on_log)
        _BUS.process_updated.connect(self._on_process)
        self._on_log("INFO", "Console initialized — ready.")

    def refresh_icons(self) -> None:
        from src.ui.modern_icons import make_studio_icon
        track_col = "#FFFFFF" if self._track_btn.isChecked() else None
        self._track_btn.setIcon(make_studio_icon("activity", color=track_col, size=13))
        for attr, nm in (("_audit_btn", "check"), ("_relink_btn", "folder_plus"), ("_repair_btn", "bandage"), ("_copy_ai_btn", "copy"), ("_clr_btn", "trash")):
            b = getattr(self, attr, None)
            if b is not None:
                b.setIcon(make_studio_icon(nm, size=13))

    def attach_state(self, state) -> None:
        """Connect StudioState signals and global click tracking to Console & Process."""
        from PySide6.QtWidgets import QApplication

        self._attached_state = state
        state.tool_changed.connect(lambda t: log_event("INFO", f"Tool: {getattr(t, 'name', t)}") if _TRACK_ENABLED else None)

        def _on_sel():
            if not _TRACK_ENABLED:
                return
            lyr = state.get_selected_layer()
            if lyr is not None:
                log_event("INFO", f"Layer: {lyr.name} ({lyr.layer_type.value})")

        state.selection_changed.connect(_on_sel)
        state.document_changed.connect(
            lambda: log_event("OK", f"Project: {state.doc.name} ({len(state.doc.layers)} layers, {state.doc.total_frames}f)") if _TRACK_ENABLED else None
        )
        state.process_status_changed.connect(
            lambda msg, pct, running: (
                set_process(msg, pct if running else -1),
                log_event("OK" if (not running and pct >= 100) else "INFO", msg) if _TRACK_ENABLED else None,
            )
        )
        app = QApplication.instance()
        if app is not None and not getattr(self, "_ev_filter_installed", False):
            import weakref
            self._ev_filter_installed = True
            app.installEventFilter(self)
            _self_ref = weakref.ref(self)
            self.destroyed.connect(
                lambda _o=None, a=app, r=_self_ref: (o := r()) is not None and a.removeEventFilter(o)
            )

    def eventFilter(self, obj, event) -> bool:
        if _TRACK_ENABLED and event.type() == _MOUSE_PRESS_EVENT and obj is not None:
            cls = obj.__class__.__name__
            txt = ""
            if hasattr(obj, "text"):
                try:
                    txt = str(obj.text() or "").strip()
                except Exception:
                    pass
            if not txt and hasattr(obj, "toolTip"):
                try:
                    txt = str(obj.toolTip() or "").strip().splitlines()[0][:40]
                except Exception:
                    pass
            if cls == "ViewportWidget":
                pos = event.position()
                log_event("INFO", f"Click: Stage ({int(pos.x())}, {int(pos.y())})")
            elif txt:
                log_event("INFO", f"Click: [{cls}] {txt[:48]}")
        return super().eventFilter(obj, event)

    def showEvent(self, event) -> None:
        global _PANEL_VISIBLE
        _PANEL_VISIBLE = True
        self._rebuild_text()
        super().showEvent(event)

    def hideEvent(self, event) -> None:
        global _PANEL_VISIBLE
        _PANEL_VISIBLE = False
        super().hideEvent(event)

    def _on_toggle_track(self, checked: bool) -> None:
        global _TRACK_ENABLED
        _TRACK_ENABLED = bool(checked)
        self._track_btn.setText("Track: ON" if checked else "Track: OFF")
        self.refresh_icons()

    def _set_filter(self, level: str) -> None:
        self._filter = level
        for k, btn in self._filter_btns.items():
            btn.setChecked(k == level)
        self._rebuild_text()

    def _on_log(self, level: str, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self._entries.append((ts, level, message))
        if len(self._entries) > 600:
            self._entries.pop(0)
        if self.isVisible() and self._filter in ("ALL", level):
            self.output.appendPlainText(f"[{ts}] [{level}] {message}")

    def _on_process(self, label: str, percent: int) -> None:
        if percent < 0:
            self._proc_tag.setText(label or "Idle")
            self._progress.setVisible(False)
        else:
            self._proc_tag.setText(f"{label} ({percent}%)")
            self._progress.setValue(max(0, min(100, percent)))
            self._progress.setVisible(True)

    def _rebuild_text(self) -> None:
        lines = [
            f"[{ts}] [{lvl}] {msg}"
            for ts, lvl, msg in self._entries
            if self._filter in ("ALL", lvl)
        ]
        self.output.setPlainText("\n".join(lines))

    def clear(self) -> None:
        self._entries.clear()
        self.output.clear()

    def run_health_audit(self) -> int:
        """Audit the active Document and log structured ERR/WARN/OK entries into Console."""
        state = getattr(self, "_attached_state", None)
        if state is None or getattr(state, "doc", None) is None:
            self._on_log("WARN", "Health Audit: No active document.")
            return 0
        from src.core.diagnostics import audit_document_health

        report = audit_document_health(state.doc)
        lvl = "ERR" if report.error_count else ("WARN" if report.warning_count else "OK")
        self._proc_tag.setText(
            f"Audit: {report.error_count} err / {report.warning_count} warn"
            if report.issues
            else "Audit: OK"
        )
        self._on_log(lvl, report.summary_line())
        for issue in report.issues:
            self._on_log(issue.severity, f"[{issue.category}] {issue.message}")
        return len(report.issues)

    def prompt_relink_media(self) -> int:
        """Let the user choose a folder and automatically relink missing image/audio files."""
        from PySide6.QtWidgets import QFileDialog

        state = getattr(self, "_attached_state", None)
        if state is None or getattr(state, "doc", None) is None:
            self._on_log("WARN", "Relink Media: No active document.")
            return 0
        folder = QFileDialog.getExistingDirectory(self, "Select Folder to Relink Missing Media")
        if not folder:
            return 0
        from src.core.diagnostics import relink_missing_media

        own_tx = state.begin_undo_transaction("Relink Missing Media")
        relinked = relink_missing_media(state.doc, folder)
        if relinked:
            if own_tx:
                state.commit_undo_transaction()
            self._proc_tag.setText(f"Relinked: {len(relinked)}")
            for nm, old_p, new_p in relinked:
                self._on_log("OK", f"Relinked '{nm}': {old_p} -> {new_p}")
            state.document_changed.emit()
            state.scene_dirty.emit()
        else:
            if own_tx:
                state._undo_tx = None
            self._on_log("INFO", f"No missing media matched filenames under: {folder}")
        return len(relinked)

    def run_repair_refs(self) -> int:
        """Clear dangling layer/bone references in the active document."""
        state = getattr(self, "_attached_state", None)
        if state is None or getattr(state, "doc", None) is None:
            self._on_log("WARN", "Repair skipped: no active document.")
            return 0
        from src.core.diagnostics import repair_dangling_references

        own_tx = state.begin_undo_transaction("Repair Dangling References")
        fixed = repair_dangling_references(state.doc)
        if fixed:
            if own_tx:
                state.commit_undo_transaction()
            self._proc_tag.setText(f"Repaired: {len(fixed)}")
            self._on_log("OK", f"Repaired {len(fixed)} dangling reference(s): {', '.join(fixed[:6])}")
            state.document_changed.emit()
            state.scene_dirty.emit()
        else:
            if own_tx:
                state._undo_tx = None
            self._proc_tag.setText("Refs: OK")
            self._on_log("OK", "No dangling layer/bone references found.")
        return len(fixed)

    def copy_for_ai(self) -> None:
        """Copy current project performance summary + visible logs to clipboard for AI debugging."""
        from PySide6.QtWidgets import QApplication

        lines: list[str] = []
        state = getattr(self, "_attached_state", None)
        if state is not None and getattr(state, "doc", None) is not None:
            from src.core.diagnostics import audit_document_health

            doc = state.doc
            report = audit_document_health(doc)
            lines.append(
                f"=== App Perf Snapshot ===\n"
                f"Project: {doc.name} ({doc.width}x{doc.height} @ {doc.fps}fps, {doc.total_frames}f)\n"
                f"Layers: {report.layer_count} | Rigs: {report.bone_layer_count} | Vector Shapes: {report.vector_shape_count} | Points: {report.vector_point_count}\n"
                f"Issues: {report.error_count} err, {report.warning_count} warn\n"
                f"Tool: {getattr(state.active_tool, 'name', state.active_tool)} | Quality: {state.display_quality}"
            )
        log_lines = [
            f"[{ts}] [{lvl}] {msg}"
            for ts, lvl, msg in self._entries
            if self._filter in ("ALL", lvl)
        ]
        if log_lines:
            lines.append("=== Logs ===\n" + "\n".join(log_lines[-80:]))
        app = QApplication.instance()
        if app is not None and app.clipboard() is not None:
            app.clipboard().setText("\n".join(lines))
            self._on_log("OK", "Copied performance snapshot & logs to clipboard for AI.")

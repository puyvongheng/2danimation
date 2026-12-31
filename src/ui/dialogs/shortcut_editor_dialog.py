from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from src.ui.modern_icons import make_studio_icon


def get_shortcuts_config_path() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "shortcuts.json"


def collect_editable_targets(main_window) -> list[tuple[str, object, str]]:
    """Return list of (action_id, QAction_or_QPushButton, default_shortcut_str)."""
    targets: list[tuple[str, object, str]] = []
    seen: set[str] = set()
    from PySide6.QtGui import QAction
    for act in main_window.findChildren(QAction):
        txt = (act.text() or "").replace("&", "").strip()
        if not txt or act.isSeparator() or txt in seen:
            continue
        seen.add(txt)
        targets.append((f"menu:{txt}", act, act.shortcut().toString()))
    if hasattr(main_window, "toolbar_panel"):
        for tool, btn in main_window.toolbar_panel._buttons.items():
            targets.append((f"tool:{tool.value}", btn, btn.shortcut().toString()))
    return targets


def apply_saved_shortcuts(main_window) -> None:
    """Load shortcuts.json if present and apply saved key sequences to menu actions & tools."""
    cfg_path = get_shortcuts_config_path()
    if not cfg_path.exists():
        return
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return
    if not isinstance(data, dict):
        return
    from PySide6.QtGui import QAction
    for act in main_window.findChildren(QAction):
        txt = (act.text() or "").replace("&", "").strip()
        key = f"menu:{txt}"
        if key in data:
            act.setShortcut(QKeySequence(str(data[key])))
    if hasattr(main_window, "toolbar_panel"):
        for tool, btn in main_window.toolbar_panel._buttons.items():
            key = f"tool:{tool.value}"
            if key in data:
                btn.setShortcut(QKeySequence(str(data[key])))


class ShortcutEditorDialog(QDialog):
    """Create, edit, and save custom keyboard shortcut configurations (shortcuts.json)."""

    def __init__(self, main_window, parent: QWidget | None = None) -> None:
        super().__init__(parent or main_window)
        self._win = main_window
        self.setWindowTitle("Keyboard Shortcut Editor")
        self.resize(520, 460)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Click any shortcut cell and press your new key combination:"))

        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter commands or tools...")
        self._search.textChanged.connect(self._filter_rows)
        layout.addWidget(self._search)

        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels(["Command / Tool", "Shortcut"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(1, 180)
        layout.addWidget(self._table, 1)

        self._entries: list[tuple[str, object, QKeySequenceEdit, str]] = []
        self._populate()

        btn_row = QHBoxLayout()
        reset_btn = QPushButton("Clear All / Reset")
        reset_btn.setIcon(make_studio_icon("reset", size=14))
        reset_btn.setIconSize(QSize(14, 14))
        reset_btn.clicked.connect(self._reset_saved)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setIcon(make_studio_icon("close", size=14))
        cancel_btn.setIconSize(QSize(14, 14))
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("Save & Apply")
        save_btn.setIcon(make_studio_icon("save", size=14))
        save_btn.setIconSize(QSize(14, 14))
        save_btn.clicked.connect(self._save_and_apply)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _populate(self) -> None:
        targets = collect_editable_targets(self._win)
        self._table.setRowCount(len(targets))
        for r_idx, (key, target, cur_sc) in enumerate(targets):
            if key.startswith("tool:"):
                label = f"Tool: {key[5:].replace('_', ' ').title()}"
            else:
                label = key[5:] if key.startswith("menu:") else key
            it = QTableWidgetItem(label)
            it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(r_idx, 0, it)
            ed = QKeySequenceEdit(QKeySequence(cur_sc))
            self._table.setCellWidget(r_idx, 1, ed)
            self._entries.append((key, target, ed, cur_sc))

    def _filter_rows(self, text: str) -> None:
        q = text.strip().lower()
        for r_idx in range(self._table.rowCount()):
            it = self._table.item(r_idx, 0)
            match = (not q) or (it is not None and q in it.text().lower())
            self._table.setRowHidden(r_idx, not match)

    def _save_and_apply(self) -> None:
        import os
        import tempfile

        payload: dict[str, str] = {}
        for key, target, ed, orig_sc in self._entries:
            seq = ed.keySequence()
            seq_str = seq.toString()
            target.setShortcut(seq)
            if seq_str or orig_sc:
                payload[key] = seq_str
        cfg_path = get_shortcuts_config_path()
        fd, tmp_name = tempfile.mkstemp(dir=str(cfg_path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            os.replace(tmp_name, cfg_path)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise
        self.accept()

    def _reset_saved(self) -> None:
        cfg_path = get_shortcuts_config_path()
        if cfg_path.exists():
            cfg_path.unlink()
        QMessageBox.information(self, "Shortcuts", "Saved custom shortcuts cleared. Restart to restore defaults.")

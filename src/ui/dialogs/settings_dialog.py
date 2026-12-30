from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from src.ui.components.spinner import MathSpinBox as QSpinBox

from src.ui.i18n import LANG_EN, LANG_EN_KM, LANG_KM, apply_language, get_saved_language, tr
from src.ui.theme import apply_theme, get_saved_theme


class AppSettingsDialog(QDialog):
    """Application Preferences & Stage Settings (Language, Theme, Rulers, Guides, Auto-Save)."""

    def __init__(self, main_window, parent: QWidget | None = None) -> None:
        super().__init__(parent or main_window)
        self._win = main_window
        self.setWindowTitle(tr("settings_title"))
        self.setMinimumWidth(380)

        s = QSettings("2DCartoonStudio", "App")
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self._lang_combo = QComboBox()
        self._lang_combo.addItem("English + ខ្មែរ (ទាំងពីរ)", LANG_EN_KM)
        self._lang_combo.addItem("ខ្មែរ (Khmer)", LANG_KM)
        self._lang_combo.addItem("English", LANG_EN)
        li = self._lang_combo.findData(get_saved_language())
        if li >= 0:
            self._lang_combo.setCurrentIndex(li)
        form.addRow(tr("language_lbl"), self._lang_combo)

        self._theme_combo = QComboBox()
        self._theme_combo.addItem("Dark Mode (ផ្ទាំងងងឹត)", "dark")
        self._theme_combo.addItem("Light Mode (ផ្ទាំងភ្លឺ)", "light")
        ti = self._theme_combo.findData(get_saved_theme())
        if ti >= 0:
            self._theme_combo.setCurrentIndex(ti)
        form.addRow(tr("theme_lbl"), self._theme_combo)

        self._rulers_chk = QCheckBox(tr("rulers_chk"))
        self._rulers_chk.setChecked(self._win.viewport._show_rulers)
        form.addRow(self._rulers_chk)

        self._guides_chk = QCheckBox(tr("guides_chk"))
        self._guides_chk.setChecked(self._win.viewport._show_guides)
        form.addRow(self._guides_chk)

        self._gpu_chk = QCheckBox(tr("gpu_chk"))
        self._gpu_chk.setChecked(bool(s.value("gpu_acceleration", False, type=bool)))
        form.addRow(self._gpu_chk)

        self._autosave_spin = QSpinBox()
        self._autosave_spin.setRange(15, 600)
        self._autosave_spin.setSuffix(" sec")
        self._autosave_spin.setValue(int(s.value("autosave_sec", 60, type=int)))
        form.addRow(tr("autosave_lbl"), self._autosave_spin)

        self._low_ram_chk = QCheckBox("Low-RAM Mode (សន្សំ RAM & រលូន)")
        self._low_ram_chk.setToolTip("Reduces image/FX/frame cache budgets and undo history for smoother low-memory use.")
        self._low_ram_chk.setChecked(bool(s.value("low_ram_mode", False, type=bool)))
        form.addRow(self._low_ram_chk)

        self._undo_limit_spin = QSpinBox()
        self._undo_limit_spin.setRange(10, 200)
        self._undo_limit_spin.setSuffix(" steps")
        def_undo = 20 if self._low_ram_chk.isChecked() else 40
        self._undo_limit_spin.setValue(int(s.value("undo_limit", def_undo, type=int)))
        form.addRow("Undo Limit:", self._undo_limit_spin)

        from src.ui.theme import is_light_mode
        _ram_acc = "#0369A1" if is_light_mode() else "#38BDF8"
        ram_row = QHBoxLayout()
        self._ram_lbl = QLabel(self._format_ram_usage())
        self._ram_lbl.setStyleSheet(f"color: {_ram_acc}; font-weight: bold;")
        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        free_btn = QPushButton("Free RAM / Clear Cache")
        free_btn.setIcon(make_studio_icon("ram", color=_ram_acc, size=13))
        free_btn.setIconSize(QSize(13, 13))
        free_btn.clicked.connect(self._free_ram_now)
        ram_row.addWidget(self._ram_lbl)
        ram_row.addStretch()
        ram_row.addWidget(free_btn)
        form.addRow("Memory:", ram_row)

        layout.addLayout(form)

        btns = QHBoxLayout()
        clear_g_btn = QPushButton(tr("clear_guides"))
        clear_g_btn.clicked.connect(self._win.viewport.clear_guidelines)
        ok_btn = QPushButton(tr("save_apply"))
        ok_btn.clicked.connect(self._apply)
        cancel_btn = QPushButton(tr("cancel"))
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(clear_g_btn)
        btns.addStretch()
        btns.addWidget(ok_btn)
        btns.addWidget(cancel_btn)
        layout.addLayout(btns)

    def _apply(self) -> None:
        from PySide6.QtWidgets import QApplication

        s = QSettings("2DCartoonStudio", "App")
        lang = str(self._lang_combo.currentData() or LANG_EN_KM)
        apply_language(self._win, lang)

        theme = str(self._theme_combo.currentData() or "dark")
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, theme)
        act = getattr(self._win, "_theme_act", None)
        if act is not None:
            act.blockSignals(True)
            act.setChecked(theme == "light")
            act.blockSignals(False)

        vp = self._win.viewport
        vp._show_rulers = self._rulers_chk.isChecked()
        vp._show_guides = self._guides_chk.isChecked()
        vp.update()

        s.setValue("gpu_acceleration", self._gpu_chk.isChecked())
        self._win.state.gpu_acceleration = self._gpu_chk.isChecked()
        low_ram = self._low_ram_chk.isChecked()
        undo_lim = int(self._undo_limit_spin.value())
        if hasattr(self._win.state, "apply_memory_settings"):
            self._win.state.apply_memory_settings(low_ram, undo_lim)
        if hasattr(vp, "apply_memory_settings"):
            vp.apply_memory_settings(low_ram)
        if hasattr(self._win, "_refresh_ram_status"):
            self._win._refresh_ram_status()
        sec = self._autosave_spin.value()
        s.setValue("autosave_sec", sec)
        if hasattr(self._win, "_autosave_timer"):
            self._win._autosave_timer.setInterval(sec * 1000)

        self.accept()

    @staticmethod
    def _format_ram_usage() -> str:
        try:
            import psutil
            mb = psutil.Process().memory_info().rss / (1024 * 1024)
            return f"{mb:.0f} MB"
        except Exception:
            return "—"

    def _free_ram_now(self) -> None:
        if hasattr(self._win.state, "free_memory"):
            self._win.state.free_memory()
        if hasattr(self._win.viewport, "_clear_frame_lru_cache"):
            self._win.viewport._clear_frame_lru_cache()
        self._ram_lbl.setText(self._format_ram_usage())
        if hasattr(self._win, "_refresh_ram_status"):
            self._win._refresh_ram_status()

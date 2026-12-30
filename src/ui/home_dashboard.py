from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.serialization.project_io import (
    get_default_project_file,
    list_project_folders,
    load_project,
)
from src.engine.renderer import render_to_qimage
from src.state.studio_state import StudioState
from src.ui.theme import apply_theme, is_light_mode


def _make_dashboard_icon(kind: str) -> QIcon:
    """Draw clean #7aa2f7 outline/filled dashboard icons matching the Home UI style."""
    pm = QPixmap(44, 44)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    accent = QColor("#3b82f6" if is_light_mode() else "#7aa2f7")
    p.setPen(QPen(accent, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

    if kind == "browse":
        p.drawRoundedRect(6, 12, 32, 22, 3, 3)
        p.drawLine(6, 15, 10, 9)
        p.drawLine(10, 9, 20, 9)
        p.drawLine(20, 9, 23, 12)
    elif kind == "new":
        p.drawRoundedRect(9, 7, 26, 30, 3, 3)
        p.drawLine(22, 16, 22, 28)
        p.drawLine(16, 22, 28, 22)
    elif kind == "demo":
        p.drawRoundedRect(6, 10, 32, 24, 4, 4)
        p.drawLine(13, 18, 21, 18)
        p.drawLine(21, 26, 31, 26)
    elif kind == "stage":
        p.drawRoundedRect(7, 9, 30, 26, 3, 3)
        p.setBrush(accent)
        p.drawPolygon([QPoint(18, 16), QPoint(18, 28), QPoint(29, 22)])
    elif kind == "project":
        p.drawRoundedRect(7, 10, 30, 24, 3, 3)
        p.drawLine(13, 10, 13, 34)
        p.drawLine(31, 10, 31, 34)
        p.drawLine(7, 17, 13, 17)
        p.drawLine(7, 26, 13, 26)
        p.drawLine(31, 17, 37, 17)
        p.drawLine(31, 26, 37, 26)

    p.end()
    return QIcon(pm)


def _load_or_render_cover(folder: Path, proj_file: Path) -> tuple[QPixmap | None, str]:
    """Load cached 16:9 cover.png or render frame 0 of the project as a YouTube-style thumbnail."""
    cover_file = folder / "cover.png"
    meta_text = "Click to open project"
    if cover_file.exists():
        pm = QPixmap(str(cover_file))
        if not pm.isNull():
            return pm, meta_text
    if proj_file.exists():
        import zipfile
        if zipfile.is_zipfile(proj_file):
            try:
                with zipfile.ZipFile(proj_file, "r") as zf:
                    for cname in ("preview.jpg", "preview.png", "cover.png"):
                        if cname in zf.namelist():
                            pm = QPixmap()
                            if pm.loadFromData(zf.read(cname)) and not pm.isNull():
                                return pm, meta_text
            except Exception:
                pass
        try:
            doc = load_project(proj_file)
            meta_text = f"{doc.width}×{doc.height} • {int(doc.fps)} fps"
            img = render_to_qimage(doc, 0.0, show_bones=False, out_width=320, out_height=180)
            pm = QPixmap.fromImage(img)
            if not pm.isNull():
                pm.save(str(cover_file), "PNG")
                return pm, meta_text
        except Exception:
            pass
    return None, meta_text


class _DashboardCard(QFrame):
    """Clickable card for Home Dashboard quick actions and YouTube-style project covers."""

    clicked = Signal()

    def __init__(
        self,
        icon_kind: str,
        title: str,
        subtitle: str,
        cover_pixmap: QPixmap | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._icon_kind = icon_kind
        self._has_cover = cover_pixmap is not None and not cover_pixmap.isNull()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(210)
        self.setMaximumWidth(280)

        v = QVBoxLayout(self)
        v.setContentsMargins(0 if self._has_cover else 16, 0 if self._has_cover else 16, 0 if self._has_cover else 16, 14)
        v.setSpacing(8)

        self._ico_lbl: QLabel | None = None
        self._cover_lbl: QLabel | None = None
        if self._has_cover and cover_pixmap is not None:
            cover_lbl = QLabel()
            cover_lbl.setFixedHeight(135)
            cover_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cover_lbl.setStyleSheet("border-radius: 0px; background: #0F1218; border-bottom: 1px solid #282E3A;")
            scaled = cover_pixmap.scaled(280, 135, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            if scaled.width() > 280 or scaled.height() > 135:
                cx = max(0, (scaled.width() - 280) // 2)
                cy = max(0, (scaled.height() - 135) // 2)
                scaled = scaled.copy(cx, cy, min(280, scaled.width()), min(135, scaled.height()))
            cover_lbl.setPixmap(scaled)
            self._cover_lbl = cover_lbl
            v.addWidget(cover_lbl)
            self.setMinimumHeight(212)
        else:
            self._ico_lbl = QLabel()
            self._ico_lbl.setStyleSheet("background: transparent;")
            self._ico_lbl.setPixmap(_make_dashboard_icon(icon_kind).pixmap(QSize(40, 40)))
            v.addWidget(self._ico_lbl)
            self.setMinimumHeight(132)

        text_wrap = QVBoxLayout()
        text_wrap.setContentsMargins(14 if self._has_cover else 0, 2 if self._has_cover else 0, 14 if self._has_cover else 0, 0)
        text_wrap.setSpacing(4)

        self._title_lbl = QLabel(title)
        self._sub_lbl = QLabel(subtitle)
        self._sub_lbl.setWordWrap(True)
        text_wrap.addWidget(self._title_lbl)
        text_wrap.addWidget(self._sub_lbl)
        v.addLayout(text_wrap)
        v.addStretch()
        self.apply_theme_styles()

    def apply_theme_styles(self) -> None:
        light = is_light_mode()
        card_bg = "#ffffff" if light else "#191D26"
        card_hover = "#f1f5f9" if light else "#202634"
        border = "#cbd5e1" if light else "#282E3A"
        accent = "#2563EB" if light else "#3B82F6"
        title_col = "#0f172a" if light else "#F8FAFC"
        sub_col = "#475569" if light else "#94A3B8"
        self.setStyleSheet(
            f"""
            _DashboardCard {{
                background-color: {card_bg};
                border: 1px solid {border};
                border-radius: 0px;
            }}
            _DashboardCard:hover {{
                background-color: {card_hover};
                border: 1px solid {accent};
            }}
            """
        )
        self._title_lbl.setStyleSheet(f"color: {title_col}; font-size: 14px; font-weight: 600; background: transparent;")
        self._sub_lbl.setStyleSheet(f"color: {sub_col}; font-size: 12px; background: transparent;")
        if self._cover_lbl is not None:
            cv_bg = "#E2E8F0" if light else "#0F1218"
            self._cover_lbl.setStyleSheet(f"border-radius: 0px; background: {cv_bg}; border-bottom: 1px solid {border};")
        if self._ico_lbl is not None:
            self._ico_lbl.setPixmap(_make_dashboard_icon(self._icon_kind).pixmap(QSize(40, 40)))
        self.updateGeometry()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class HomeDashboardWidget(QWidget):
    """Home Dashboard showing Import / Quick Start cards and YouTube-style Saved Project Covers."""

    open_stage_requested = Signal()
    new_project_requested = Signal()
    browse_files_requested = Signal()
    demo_project_requested = Signal()
    open_saved_project_requested = Signal(str)

    def __init__(self, state: StudioState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = state
        self._action_cards: list[_DashboardCard] = []
        self._project_cards: list[_DashboardCard] = []
        self.setAcceptDrops(True)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        self._container = QWidget()
        root = QVBoxLayout(self._container)
        root.setContentsMargins(40, 32, 40, 32)
        root.setSpacing(24)

        # Top header bar
        hdr_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self._brand_lbl = QLabel("HOME DASHBOARD")
        self._heading = QLabel("Import & Quick Start")
        self._sub = QLabel("Add media to your project. Drop files anywhere in the window, or choose a source below.")
        self._sub.setWordWrap(True)
        title_col.addWidget(self._brand_lbl)
        title_col.addWidget(self._heading)
        title_col.addWidget(self._sub)
        hdr_row.addLayout(title_col, 1)

        self._theme_btn = QPushButton("Theme")
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.clicked.connect(self._toggle_theme)
        hdr_row.addWidget(self._theme_btn, 0, Qt.AlignmentFlag.AlignTop)

        stage_btn = QPushButton("Open Stage Editor")
        from src.ui.modern_icons import make_studio_icon
        stage_btn.setIcon(make_studio_icon("stage_arrow", color="#FFFFFF", size=14))
        stage_btn.setIconSize(QSize(14, 14))
        stage_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        stage_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        stage_btn.setStyleSheet(
            "QPushButton { background-color: #2563EB; color: white; font-weight: 700; "
            "padding: 8px 18px; border-radius: 0px; border: 1px solid #3B82F6; }"
            "QPushButton:hover { background-color: #1D4ED8; border-color: #60A5FA; }"
        )
        stage_btn.clicked.connect(self.open_stage_requested.emit)
        hdr_row.addWidget(stage_btn, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(hdr_row)

        # Quick action cards row
        cards_row = QHBoxLayout()
        cards_row.setSpacing(18)
        for kind, title, sub_txt, sig in [
            ("browse", "Browse files...", "Images, audio, SVG, EPS, PSD and SRT from disk", self.browse_files_requested),
            ("new", "New project", "Start a blank 1920×1080 2D animation stage", self.new_project_requested),
            ("demo", "Demo project", "Hero Rig with bones, walk cycle & mouth switch", self.demo_project_requested),
            ("stage", "Continue Stage", "Jump straight into the canvas, layers & timeline", self.open_stage_requested),
        ]:
            card = _DashboardCard(kind, title, sub_txt)
            card.clicked.connect(sig.emit)
            self._action_cards.append(card)
            cards_row.addWidget(card)
        cards_row.addStretch()
        root.addLayout(cards_row)

        # Saved Projects section
        proj_hdr_row = QHBoxLayout()
        self._proj_hdr = QLabel("Recent & Saved Projects")
        proj_hdr_row.addWidget(self._proj_hdr)
        proj_hdr_row.addStretch()
        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.clicked.connect(self.refresh_projects)
        proj_hdr_row.addWidget(self._refresh_btn)
        root.addLayout(proj_hdr_row)

        self._projects_grid = QGridLayout()
        self._projects_grid.setSpacing(16)
        for _c in range(4):
            self._projects_grid.setColumnStretch(_c, 1)
        root.addLayout(self._projects_grid)
        root.addStretch()

        self._scroll.setWidget(self._container)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._scroll)

        self.refresh_icons()
        self.refresh_projects()

    def _toggle_theme(self) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, "dark" if is_light_mode() else "light")

    def refresh_icons(self) -> None:
        """Update Home Dashboard colors & icons when Light/Dark Mode changes."""
        light = is_light_mode()
        bg = "#f8fafc" if light else "#14171D"
        fg = "#0f172a" if light else "#F8FAFC"
        sub_fg = "#475569" if light else "#94A3B8"
        accent = "#2563EB" if light else "#38BDF8"
        btn_bg = "#e2e8f0" if light else "#1C2029"
        btn_fg = "#0f172a" if light else "#CBD5E1"
        btn_border = "#cbd5e1" if light else "#2A313F"

        self.setStyleSheet(f"HomeDashboardWidget {{ background-color: {bg}; }}")
        self._scroll.setStyleSheet(f"QScrollArea {{ background-color: {bg}; border: none; }}")
        self._container.setStyleSheet(f"background-color: {bg};")
        self._brand_lbl.setStyleSheet(f"color: {accent}; font-size: 11px; font-weight: 700; letter-spacing: 1.5px; background: transparent;")
        self._heading.setStyleSheet(f"color: {fg}; font-size: 24px; font-weight: 700; background: transparent;")
        self._sub.setStyleSheet(f"color: {sub_fg}; font-size: 13px; background: transparent;")
        self._proj_hdr.setStyleSheet(f"color: {fg}; font-size: 16px; font-weight: 600; background: transparent;")
        from src.ui.modern_icons import make_studio_icon
        self._theme_btn.setText("Dark Mode" if light else "Light Mode")
        self._theme_btn.setIcon(make_studio_icon("theme_moon" if light else "theme_sun", size=14))
        self._theme_btn.setIconSize(QSize(14, 14))
        self._refresh_btn.setIcon(make_studio_icon("refresh", size=14))
        self._refresh_btn.setIconSize(QSize(14, 14))
        for b in (self._theme_btn, self._refresh_btn):
            b.setStyleSheet(
                f"QPushButton {{ background: {btn_bg}; color: {btn_fg}; border: 1px solid {btn_border}; "
                f"border-radius: 0px; padding: 7px 14px; font-weight: 600; }}"
                f"QPushButton:hover {{ border-color: {accent}; color: {fg}; }}"
            )
        for c in self._action_cards + self._project_cards:
            c.apply_theme_styles()
        self._projects_grid.invalidate()
        self._container.updateGeometry()

    def refresh_projects(self) -> None:
        self._project_cards.clear()
        while self._projects_grid.count():
            item = self._projects_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        folders = [f for f in list_project_folders() if not f.name.startswith(".")]
        if not folders:
            empty = QLabel("No saved projects found yet. Use File → Save Project to Title Folder to save projects here.")
            empty.setStyleSheet("color: #64748b; font-size: 12px; padding: 8px 0;")
            self._projects_grid.addWidget(empty, 0, 0)
            return
        for idx, folder in enumerate(folders[:12]):
            title = folder.name
            proj_file = get_default_project_file(title)
            cover_pm, meta_text = _load_or_render_cover(folder, proj_file)
            card = _DashboardCard("project", title, meta_text, cover_pixmap=cover_pm)
            card.clicked.connect(lambda p=str(proj_file): self.open_saved_project_requested.emit(p))
            self._project_cards.append(card)
            self._projects_grid.addWidget(card, idx // 4, idx % 4)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.isLocalFile():
                    self._state.import_media_file(u.toLocalFile())
            event.acceptProposedAction()
            self.open_stage_requested.emit()

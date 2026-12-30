from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_MEDIA_BACKEND", "windows")
os.environ.setdefault("OPENCV_FFMPEG_THREADS", "1")

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor, QFontDatabase, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPixmapCache
from PySide6.QtWidgets import QApplication, QLabel, QProgressBar, QVBoxLayout, QWidget


class _ModernSplashScreen(QWidget):
    """Sleek dark-glass splash screen with app icon, status label, and gradient progress bar."""

    def __init__(self, logo_path: Path | None) -> None:
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(420, 270)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 22)
        root.setSpacing(10)

        icon_lbl = QLabel()
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if logo_path is not None and logo_path.exists():
            raw = QPixmap(str(logo_path))
            if not raw.isNull():
                pm = raw.scaled(96, 96, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                icon_lbl.setPixmap(pm)
        root.addWidget(icon_lbl)

        title_lbl = QLabel("2D Cartoon Animation Studio")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setStyleSheet("color: #F8FAFC; font-size: 17px; font-weight: bold; background: transparent;")
        root.addWidget(title_lbl)

        sub_lbl = QLabel("Rigging  •  Smart Warp  •  2.5D Parallax  •  Brushes")
        sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub_lbl.setStyleSheet("color: #94A3B8; font-size: 11px; background: transparent;")
        root.addWidget(sub_lbl)

        root.addStretch(1)

        self._status_lbl = QLabel("Starting...")
        self._status_lbl.setStyleSheet("color: #CBD5E1; font-size: 11px; background: transparent;")
        root.addWidget(self._status_lbl)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(5)
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(7)
        self._progress.setStyleSheet(
            "QProgressBar { background-color: #1E2433; border: none; border-radius: 0px; }"
            "QProgressBar::chunk { border-radius: 0px; "
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38BDF8, stop:0.55 #3B82F6, stop:1 #8B5CF6); }"
        )
        root.addWidget(self._progress)

    def set_progress(self, pct: int, message: str, app: QApplication) -> None:
        self._progress.setValue(max(0, min(100, int(pct))))
        self._status_lbl.setText(f"{message}  ({self._progress.value()}%)")
        app.processEvents()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(6, 6, -6, -6)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, QColor("#171C28"))
        grad.setColorAt(1.0, QColor("#0F131C"))
        path = QPainterPath()
        path.addRoundedRect(rect.x(), rect.y(), rect.width(), rect.height(), 16.0, 16.0)
        p.fillPath(path, grad)
        p.setPen(QPen(QColor(56, 189, 248, 95), 1.4))
        p.drawPath(path)
        p.end()


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("2DCartoonStudio.AnimationApp.1")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName("2D Cartoon Animation Studio")
    _s = QSettings("2DCartoonStudio", "App")
    _low_ram = bool(_s.value("low_ram_mode", False, type=bool))
    QPixmapCache.setCacheLimit((10 if _low_ram else 24) * 1024)
    from src.engine.rendering.media_cache import configure_cache_limits
    configure_cache_limits(_low_ram)

    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    logo_png = assets_dir / "logo.png"
    icon_path = assets_dir / "logo.ico" if (assets_dir / "logo.ico").exists() else logo_png
    if not icon_path.exists():
        icon_path = assets_dir / "Resources" / "Icons" / "Moho.png"
    icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    splash = _ModernSplashScreen(logo_png if logo_png.exists() else icon_path)
    splash.show()
    splash.set_progress(12, "Applying Studio Theme...", app)

    # Defer heavy module imports until splash logo is already visible on screen
    from src.ui.theme import apply_theme
    apply_theme(app)
    splash.set_progress(35, "Loading Fonts & Brush Packs...", app)

    fonts_dir = assets_dir / "Resources" / "Fonts"
    if fonts_dir.is_dir():
        for fp in fonts_dir.iterdir():
            if fp.suffix.lower() in (".ttf", ".otf"):
                QFontDatabase.addApplicationFont(str(fp))

    splash.set_progress(65, "Initializing Rigging & Render Engine...", app)
    from src.ui.main_window import MainWindow
    splash.set_progress(88, "Opening Stage Editor...", app)
    window = MainWindow()
    if not icon.isNull():
        window.setWindowIcon(icon)
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.is_file() and p.suffix.lower() in (".anim", ".animproj", ".moho", ".mohoproj", ".json"):
            splash.set_progress(94, f"Opening {p.name}...", app)
            try:
                window.open_file_path(p)
            except Exception as exc:
                print(f"Failed to open {p}: {exc}", file=sys.stderr)
            break
    splash.set_progress(100, "Ready!", app)
    window.show()
    splash.close()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

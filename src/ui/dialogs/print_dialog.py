from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrintPreviewWidget
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.model.document import Document
from src.engine.renderer import render_document_frame


class PrintPreviewDialog(QDialog):
    """Print Preview dialog with Print to Printer, Save as PDF, and Save as PNG."""

    def __init__(self, doc: Document, frame: int = 0, show_subtitles: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._doc = doc
        self._frame = int(frame)
        self.setWindowTitle(f"🖨 Print Preview — {doc.name} (Frame {self._frame})")
        self.resize(860, 660)

        self._printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        self._printer.setPageOrientation(
            QPageLayout.Orientation.Landscape if doc.width >= doc.height else QPageLayout.Orientation.Portrait
        )

        root = QVBoxLayout(self)
        root.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        bar.addWidget(QLabel("Paper:"))
        self._paper_cb = QComboBox()
        self._paper_cb.addItem("A4", QPageSize.PageSizeId.A4)
        self._paper_cb.addItem("Letter", QPageSize.PageSizeId.Letter)
        self._paper_cb.addItem("A3", QPageSize.PageSizeId.A3)
        self._paper_cb.currentIndexChanged.connect(self._update_page_setup)
        bar.addWidget(self._paper_cb)

        bar.addWidget(QLabel("Orientation:"))
        self._orient_cb = QComboBox()
        self._orient_cb.addItem("Landscape", QPageLayout.Orientation.Landscape)
        self._orient_cb.addItem("Portrait", QPageLayout.Orientation.Portrait)
        self._orient_cb.setCurrentIndex(0 if doc.width >= doc.height else 1)
        self._orient_cb.currentIndexChanged.connect(self._update_page_setup)
        bar.addWidget(self._orient_cb)

        self._cc_chk = QCheckBox("Show Subtitles (CC)")
        self._cc_chk.setChecked(bool(show_subtitles))
        self._cc_chk.toggled.connect(lambda _c: self._preview.updatePreview())
        bar.addWidget(self._cc_chk)

        bar.addStretch()
        zin = QPushButton("Zoom +")
        zout = QPushButton("Zoom -")
        zfit = QPushButton("Fit Page")
        bar.addWidget(zout)
        bar.addWidget(zin)
        bar.addWidget(zfit)
        root.addLayout(bar)

        self._preview = QPrintPreviewWidget(self._printer, self)
        self._preview.paintRequested.connect(self._paint_printer)
        zin.clicked.connect(lambda: self._preview.zoomIn(1.2))
        zout.clicked.connect(lambda: self._preview.zoomOut(1.2))
        zfit.clicked.connect(self._preview.fitInView)
        root.addWidget(self._preview, 1)

        from PySide6.QtCore import QSize
        from src.ui.modern_icons import make_studio_icon
        bot = QHBoxLayout()
        print_btn = QPushButton("Print...")
        print_btn.setIcon(make_studio_icon("printer", size=14))
        print_btn.setIconSize(QSize(14, 14))
        print_btn.clicked.connect(self._do_print)
        pdf_btn = QPushButton("Save as PDF...")
        pdf_btn.setIcon(make_studio_icon("file_pdf", size=14))
        pdf_btn.setIconSize(QSize(14, 14))
        pdf_btn.clicked.connect(self._save_pdf)
        png_btn = QPushButton("Save as PNG...")
        png_btn.setIcon(make_studio_icon("image_file", size=14))
        png_btn.setIconSize(QSize(14, 14))
        png_btn.clicked.connect(self._save_png)
        self._png_scale_cb = QComboBox()
        self._png_scale_cb.setToolTip("ជ្រើសរើសទំហំគុណភាព PNG (1x, 2x, 3x, 4x, 5x, 8x) ដើម្បីឱ្យរូបច្បាស់ខ្លាំង")
        dw, dh = int(self._doc.width), int(self._doc.height)
        for mult in (1, 2, 3, 4, 5, 8):
            self._png_scale_cb.addItem(f"{mult}x ({dw * mult}×{dh * mult})", mult)
        self._png_scale_cb.setCurrentIndex(1)  # Default 2x HD
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        bot.addWidget(print_btn)
        bot.addWidget(pdf_btn)
        bot.addWidget(png_btn)
        bot.addWidget(self._png_scale_cb)
        bot.addStretch()
        bot.addWidget(close_btn)
        root.addLayout(bot)

    def _update_page_setup(self) -> None:
        ps = self._paper_cb.currentData() or QPageSize.PageSizeId.A4
        ori = self._orient_cb.currentData() or QPageLayout.Orientation.Landscape
        self._printer.setPageSize(QPageSize(ps))
        self._printer.setPageOrientation(ori)
        self._preview.updatePreview()

    def _render_frame_image(self, scale: float = 1.0) -> QImage:
        sc = max(1.0, float(scale))
        w = max(16, int(round(self._doc.width * sc)))
        h = max(16, int(round(self._doc.height * sc)))
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if sc > 1.01:
            p.scale(sc, sc)
        render_document_frame(
            p,
            self._doc,
            float(self._frame),
            show_bones=False,
            show_subtitles=self._cc_chk.isChecked(),
            is_export=True,
        )
        p.end()
        return img

    def _paint_printer(self, printer: QPrinter) -> None:
        doc_w = max(1.0, float(self._doc.width))
        doc_h = max(1.0, float(self._doc.height))
        painter = QPainter(printer)
        if not painter.isActive():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        page_rect = printer.pageRect(QPrinter.Unit.DevicePixel)
        scale = min(page_rect.width() / doc_w, page_rect.height() / doc_h)
        dw = doc_w * scale
        dh = doc_h * scale
        dx = page_rect.x() + (page_rect.width() - dw) * 0.5
        dy = page_rect.y() + (page_rect.height() - dh) * 0.5
        painter.save()
        painter.translate(dx, dy)
        painter.scale(scale, scale)
        painter.setClipRect(QRectF(0.0, 0.0, doc_w, doc_h), Qt.ClipOperation.IntersectClip)
        render_document_frame(
            painter,
            self._doc,
            float(self._frame),
            show_bones=False,
            show_subtitles=self._cc_chk.isChecked(),
            is_export=True,
        )
        painter.restore()
        painter.end()

    def _do_print(self) -> None:
        dlg = QPrintDialog(self._printer, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._paint_printer(self._printer)

    def _save_pdf(self) -> None:
        out, _ = QFileDialog.getSaveFileName(self, "Save as PDF", f"{self._doc.name}.pdf", "PDF (*.pdf)")
        if not out:
            return
        pdf_printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        pdf_printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        pdf_printer.setOutputFileName(out)
        pdf_printer.setPageSize(self._printer.pageLayout().pageSize())
        pdf_printer.setPageOrientation(self._printer.pageLayout().orientation())
        self._paint_printer(pdf_printer)
        QMessageBox.information(self, "Saved PDF", f"Saved PDF to:\n{out}")

    def _save_png(self) -> None:
        scale = float(self._png_scale_cb.currentData() or 1)
        out, _ = QFileDialog.getSaveFileName(self, "Save as PNG", f"{self._doc.name}_f{self._frame}_{int(scale)}x.png", "PNG (*.png)")
        if not out:
            return
        img = self._render_frame_image(scale=scale)
        if img.save(out, "PNG"):
            QMessageBox.information(self, "Saved PNG", f"Saved {img.width()}×{img.height()} ({int(scale)}x) PNG to:\n{out}")
        else:
            QMessageBox.warning(self, "Save PNG Failed", f"Could not save PNG to:\n{out}")

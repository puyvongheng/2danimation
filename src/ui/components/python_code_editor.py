from __future__ import annotations

import keyword
import re
from typing import Any

from PySide6.QtCore import QRect, QSize, QStringListModel, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeyEvent,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import QCompleter, QPlainTextEdit, QTextEdit, QWidget

_PYTHON_KEYWORDS = sorted(set(keyword.kwlist) | {"True", "False", "None"})

_PYTHON_BUILTINS = sorted({
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "getattr", "hasattr", "int", "isinstance", "len", "list", "map", "max",
    "min", "pow", "print", "range", "round", "set", "setattr", "sorted",
    "str", "sum", "tuple", "type", "zip",
})

_STUDIO_GLOBALS = [
    "state", "doc", "frame", "selected_layer", "selected_bone",
    "Vec2", "Bone", "BoneLayer", "VectorLayer", "GroupLayer",
    "SwitchLayer", "ParticleLayer", "TextLayer", "VectorPath",
    "VectorPoint", "KeyframeTrack", "ShapeStyle", "InterpolationType",
    "make_ellipse_path", "make_rectangle_path",
]


class _PythonHighlighter(QSyntaxHighlighter):
    """Adaptive One Dark Pro (Dark) / VS Code Light+ (Light) Python syntax highlighter."""

    def __init__(self, parent=None, light: bool = False) -> None:
        super().__init__(parent)
        self._rules: list[tuple[re.Pattern[str], QTextCharFormat]] = []
        self._light = light
        self._build_rules(light)

    def set_light_mode(self, light: bool) -> None:
        if light == self._light:
            return
        self._light = light
        self._build_rules(light)
        self.rehighlight()

    def _build_rules(self, light: bool) -> None:
        self._rules = []

        def _fmt(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.Weight.Bold)
            if italic:
                f.setFontItalic(True)
            return f

        if light:
            kw_fmt = _fmt("#AF00DB", bold=True)
            builtin_fmt = _fmt("#0070C1")
            global_fmt = _fmt("#267F99")
            func_fmt = _fmt("#795E26")
            def_fmt = _fmt("#795E26", bold=True)
            cls_fmt = _fmt("#267F99", bold=True)
            num_fmt = _fmt("#098658")
            str_fmt = _fmt("#A31515")
            comment_fmt = _fmt("#008000", italic=True)
            op_fmt = _fmt("#334155")
        else:
            kw_fmt = _fmt("#C678DD", bold=True)
            builtin_fmt = _fmt("#56B6C2")
            global_fmt = _fmt("#E5C07B")
            func_fmt = _fmt("#61AFEF")
            def_fmt = _fmt("#61AFEF", bold=True)
            cls_fmt = _fmt("#E5C07B", bold=True)
            num_fmt = _fmt("#D19A66")
            str_fmt = _fmt("#98C379")
            comment_fmt = _fmt("#6A737D", italic=True)
            op_fmt = _fmt("#ABB2BF")

        # Operators & numbers
        self._rules.append((re.compile(r"[=+\-*/%<>!&|^~]+"), op_fmt))
        self._rules.append((re.compile(r"\b\d+(?:\.\d+)?\b"), num_fmt))

        # Function calls & definitions
        self._rules.append((re.compile(r"\b([A-Za-z_]\w*)(?=\s*\()"), func_fmt))
        self._rules.append((re.compile(r"\bdef\s+([A-Za-z_]\w*)"), def_fmt))
        self._rules.append((re.compile(r"\bclass\s+([A-Za-z_]\w*)"), cls_fmt))

        # Keywords, builtins, studio globals
        self._rules.append((re.compile(r"\b(?:" + "|".join(_PYTHON_KEYWORDS) + r")\b"), kw_fmt))
        self._rules.append((re.compile(r"\b(?:" + "|".join(_PYTHON_BUILTINS) + r")\b"), builtin_fmt))
        self._rules.append((re.compile(r"\b(?:" + "|".join(_STUDIO_GLOBALS) + r")\b"), global_fmt))

        # Strings (single/double, optional f/r prefix) and comments last so they win
        self._rules.append((re.compile(r"(?:[frFR]{1,2})?'[^'\\]*(?:\\.[^'\\]*)*'"), str_fmt))
        self._rules.append((re.compile(r'(?:[frFR]{1,2})?"[^"\\]*(?:\\.[^"\\]*)*"'), str_fmt))
        self._rules.append((re.compile(r"#[^\n]*"), comment_fmt))

    def highlightBlock(self, text: str) -> None:
        for pattern, fmt in self._rules:
            for m in pattern.finditer(text):
                start = m.start(1) if m.lastindex else m.start()
                length = (m.end(1) - start) if m.lastindex else (m.end() - start)
                self.setFormat(start, length, fmt)


class _LineNumberArea(QWidget):
    def __init__(self, editor: "_IdeCodeEditor") -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event) -> None:
        self._editor.paint_line_numbers(event)


class _IdeCodeEditor(QPlainTextEdit):
    """Modern IDE Python code editor with line numbers, auto-indent, and dot-autocomplete."""

    def __init__(self, env_objects: dict[str, Any] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._env_objects: dict[str, Any] = dict(env_objects or {})
        self.setFont(QFont("Consolas", 10))
        self.setTabStopDistance(4 * self.fontMetrics().horizontalAdvance(" "))
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        from src.ui.theme import is_light_mode

        self._light_applied: bool | None = None
        self._highlighter = _PythonHighlighter(self.document(), light=is_light_mode())
        self._line_area = _LineNumberArea(self)

        self._completer = QCompleter(self)
        self._completer.setWidget(self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.activated.connect(self._insert_completion)
        popup = self._completer.popup()
        popup.setFont(QFont("Consolas", 10))
        self.apply_theme_styles()

        self.blockCountChanged.connect(self._update_line_number_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)

        self._update_line_number_width(0)
        self._highlight_current_line()

    def apply_theme_styles(self) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        if self._light_applied is light:
            return
        self._light_applied = light
        self._highlighter.set_light_mode(light)
        if light:
            self.setStyleSheet(
                "QPlainTextEdit {"
                "  background-color: #FFFFFF;"
                "  color: #1E293B;"
                "  border: 1px solid #CBD5E1;"
                "  selection-background-color: #BFDBFE;"
                "}"
            )
            self._completer.popup().setStyleSheet(
                "QListView {"
                "  background-color: #FFFFFF;"
                "  color: #0F172A;"
                "  border: 1px solid #CBD5E1;"
                "  padding: 2px;"
                "}"
                "QListView::item:selected {"
                "  background-color: #2563EB;"
                "  color: #FFFFFF;"
                "}"
            )
        else:
            self.setStyleSheet(
                "QPlainTextEdit {"
                "  background-color: #1A1E26;"
                "  color: #ABB2BF;"
                "  border: 1px solid #2E3440;"
                "  selection-background-color: #264F78;"
                "}"
            )
            self._completer.popup().setStyleSheet(
                "QListView {"
                "  background-color: #21252B;"
                "  color: #E6EDF3;"
                "  border: 1px solid #3B4048;"
                "  padding: 2px;"
                "}"
                "QListView::item:selected {"
                "  background-color: #2563EB;"
                "  color: #FFFFFF;"
                "}"
            )
        self._highlight_current_line()
        self._line_area.update()

    def set_env_objects(self, env_objects: dict[str, Any]) -> None:
        self._env_objects = dict(env_objects)

    def line_number_area_width(self) -> int:
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 14 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_line_number_width(self, _new_count: int) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self._line_area.scroll(0, dy)
        else:
            self._line_area.update(0, rect.y(), self._line_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_width(0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_area.setGeometry(QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height()))

    def paint_line_numbers(self, event) -> None:
        from src.ui.theme import is_light_mode

        light = is_light_mode()
        if self._light_applied is not light:
            self.apply_theme_styles()
        painter = QPainter(self._line_area)
        painter.fillRect(event.rect(), QColor("#F1F5F9") if light else QColor("#151820"))
        painter.setPen(QColor("#CBD5E1") if light else QColor("#282C34"))
        painter.drawLine(self._line_area.width() - 1, event.rect().top(), self._line_area.width() - 1, event.rect().bottom())

        block = self.firstVisibleBlock()
        block_num = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        cur_block = self.textCursor().blockNumber()
        cur_fg = QColor("#0F172A") if light else QColor("#E6EDF3")
        num_fg = QColor("#64748B") if light else QColor("#5C6370")

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.setPen(cur_fg if block_num == cur_block else num_fg)
                painter.drawText(
                    0,
                    top,
                    self._line_area.width() - 6,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight,
                    str(block_num + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_num += 1
        painter.end()

    def _highlight_current_line(self) -> None:
        if self.isReadOnly():
            return
        from src.ui.theme import is_light_mode

        sel = QTextEdit.ExtraSelection()
        sel.format.setBackground(QColor("#EFF6FF") if is_light_mode() else QColor("#232834"))
        sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        sel.cursor = self.textCursor()
        sel.cursor.clearSelection()
        self.setExtraSelections([sel])

    def _insert_completion(self, completion: str) -> None:
        tc = self.textCursor()
        prefix = self._word_under_cursor()
        if prefix:
            tc.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveAnchor, len(prefix))
            tc.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.KeepAnchor, len(prefix))
        tc.insertText(completion)
        self.setTextCursor(tc)

    def _word_under_cursor(self) -> str:
        tc = self.textCursor()
        line_text = tc.block().text()[: tc.positionInBlock()]
        m = re.search(r"([A-Za-z_]\w*)$", line_text)
        return m.group(1) if m else ""

    def _dot_target_before_cursor(self) -> tuple[str, str] | None:
        tc = self.textCursor()
        line_text = tc.block().text()[: tc.positionInBlock()]
        m = re.search(r"([A-Za-z_]\w*)\.([A-Za-z_]\w*)?$", line_text)
        if not m:
            return None
        return m.group(1), (m.group(2) or "")

    def _collect_completions(self, force: bool = False) -> tuple[list[str], str]:
        dot = self._dot_target_before_cursor()
        if dot is not None:
            obj_name, member_prefix = dot
            obj = self._env_objects.get(obj_name)
            if obj is not None:
                members = sorted(
                    m for m in dir(obj)
                    if not m.startswith("_")
                )
                return members, member_prefix

        prefix = self._word_under_cursor()
        if not force and len(prefix) < 2:
            return [], prefix

        words = set(_PYTHON_KEYWORDS) | set(_PYTHON_BUILTINS) | set(_STUDIO_GLOBALS)
        # Include identifiers already typed in the current script
        words.update(re.findall(r"\b[A-Za-z_]\w{2,}\b", self.toPlainText()))
        return sorted(words), prefix

    def _show_completions(self, force: bool = False) -> None:
        items, prefix = self._collect_completions(force=force)
        if not items:
            self._completer.popup().hide()
            return
        self._completer.setModel(QStringListModel(items, self._completer))
        self._completer.setCompletionPrefix(prefix)
        if self._completer.completionCount() == 0:
            self._completer.popup().hide()
            return
        cr = self.cursorRect()
        cr.setWidth(
            self._completer.popup().sizeHintForColumn(0)
            + self._completer.popup().verticalScrollBar().sizeHint().width()
            + 24
        )
        self._completer.complete(cr)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self._completer.popup().isVisible():
            if event.key() in (
                Qt.Key.Key_Enter,
                Qt.Key.Key_Return,
                Qt.Key.Key_Escape,
                Qt.Key.Key_Tab,
                Qt.Key.Key_Backtab,
            ):
                event.ignore()
                return

        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_Space:
            self._show_completions(force=True)
            return

        if event.key() == Qt.Key.Key_Tab:
            self.insertPlainText("    ")
            return

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            tc = self.textCursor()
            cur_line = tc.block().text()[: tc.positionInBlock()]
            indent = re.match(r"^\s*", cur_line).group(0)
            if cur_line.rstrip().endswith(":"):
                indent += "    "
            super().keyPressEvent(event)
            self.insertPlainText(indent)
            return

        pairs = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
        ch = event.text()
        if ch in pairs and not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            tc = self.textCursor()
            if not tc.hasSelection():
                super().keyPressEvent(event)
                tc = self.textCursor()
                tc.insertText(pairs[ch])
                tc.movePosition(QTextCursor.MoveOperation.Left)
                self.setTextCursor(tc)
                return

        super().keyPressEvent(event)

        if ch == "." or ch.isalnum() or ch == "_":
            self._show_completions(force=(ch == "."))
        elif self._completer.popup().isVisible():
            self._show_completions(force=False)

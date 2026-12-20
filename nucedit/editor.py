"""The code editor widget: gutter, current line, bracket matching, rulers,
inlay hints, hover lookup, completion and Sublime-style line operations."""

from __future__ import annotations

import os
import re
from typing import Optional

from PyQt6.QtCore import QEvent, QRect, QSize, QStringListModel, Qt, QTimer, pyqtSignal
import difflib
import math
import sys
import time

from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QKeySequence, QPainter, QPen,
                         QTextBlockFormat, QTextCursor, QTextDocument, QTextFormat, QTextOption)
from PyQt6.QtWidgets import QPlainTextEdit, QTextEdit, QToolTip, QWidget

from nucedit.minimap import Minimap
from nucedit.completion import CompletionPopup, SignatureHint, SnippetSession, filter_items, parse_snippet
from nucedit.languages import BY_ID, detect
from nucedit.languages.base import Completion, Language
from nucedit.reference import tooltip_html
from nucedit.themes import Theme

BRACKETS = {"(": ")", "[": "]", "{": "}"}
CLOSERS = {v: k for k, v in BRACKETS.items()}


PREFERRED_FAMILY = None   # set from settings by the main window


def mono_font(size: int) -> QFont:
    families = set(QFontDatabase.families())
    if PREFERRED_FAMILY and PREFERRED_FAMILY in families:
        f = QFont(PREFERRED_FAMILY, size)
        f.setStyleHint(QFont.StyleHint.Monospace)
        return f
    for fam in ("JetBrains Mono", "SF Mono", "Menlo", "Monaco", "JetBrains Mono", "Fira Code", "Consolas", "DejaVu Sans Mono",
                "Liberation Mono"):
        if fam in families:
            f = QFont(fam, size)
            break
    else:
        f = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        f.setPointSize(size)
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setFixedPitch(True)
    return f


class Gutter(QWidget):
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_gutter(event)

    def mousePressEvent(self, e):
        # click selects the line, like Sublime
        from PyQt6.QtCore import QPoint
        c = self.editor.cursorForPosition(QPoint(0, int(e.position().y())))
        c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        c.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(c)


class CodeEditor(QPlainTextEdit):
    lookupRequested = pyqtSignal(object, object)       # (Language, Lookup)
    definitionRequested = pyqtSignal()
    dirtyChanged = pyqtSignal(bool)
    languageChanged = pyqtSignal(object)
    statusChanged = pyqtSignal()

    untitled_counter = 0
    # view options (set by the main window from settings)
    opt_minimap = True
    opt_indent_guides = True
    opt_phase_caret = True
    opt_line_spacing = 115     # percent
    opt_change_markers = True
    MAX_HL_LINES = 150000

    def __init__(self, theme: Theme, font_size: int = 13, parent=None):
        super().__init__(parent)
        self.path: Optional[str] = None
        CodeEditor.untitled_counter += 1
        self.untitled_name = f"untitled {CodeEditor.untitled_counter}"
        self.theme = theme
        self.language: Language = BY_ID["plain"]
        self.highlighter = None
        self.show_inlays = True
        self.tab_width = 4
        self.find_selections: list = []
        self._inlay_cache = (None, {})
        self._words_cache = []
        self.mtime = None

        self.setFont(mono_font(font_size))
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setCursorWidth(0 if self.opt_phase_caret else 2)
        self.document().setDocumentMargin(6)
        self.setMouseTracking(True)
        self.setCenterOnScroll(False)

        self.gutter = Gutter(self)
        self.blockCountChanged.connect(self._update_gutter_width)
        self.updateRequest.connect(self._update_gutter)
        self.cursorPositionChanged.connect(self._refresh_extra)
        self.selectionChanged.connect(self._refresh_extra)
        self.document().modificationChanged.connect(self.dirtyChanged.emit)
        self.cursorPositionChanged.connect(self.statusChanged.emit)
        self.textChanged.connect(self._on_text_changed)

        self._rehl_timer = QTimer(self, singleShot=True, interval=250, timeout=self._delayed_rehighlight)

        # completion / snippets / parameter hints
        self.popup = CompletionPopup(self)
        self.snippet = None
        self._doc_words = set()
        self.sig = SignatureHint(self)
        self._sig_timer = QTimer(self, singleShot=True, interval=60, timeout=self._update_signature)
        self.cursorPositionChanged.connect(self._cursor_moved)
        self.textChanged.connect(self._sig_timer.start)
        self.verticalScrollBar().valueChanged.connect(lambda *_: (self.popup.hide(), self._sig_timer.start()))

        # eye candy: minimap, phase caret, change markers
        self.minimap = Minimap(self)
        self.minimap.setVisible(self.opt_minimap)
        self._caret_t0 = time.monotonic()
        self._caret_timer = QTimer(self, interval=40, timeout=self._caret_tick)
        self.cursorPositionChanged.connect(self._caret_reset)
        self._baseline = None
        self._marks = {}
        self._diff_timer = QTimer(self, singleShot=True, interval=450, timeout=self._compute_marks)
        self.textChanged.connect(self._diff_timer.start)

        self.apply_theme(theme)
        self.apply_line_spacing(initial=True)
        self._update_gutter_width()
        self.document().setModified(False)

    # ------------------------------------------------------------------ eye candy
    def set_margin(self, m: int):
        """setDocumentMargin marks the document modified; keep the flag as it was."""
        was = self.document().isModified()
        self.document().setDocumentMargin(m)
        self.document().setModified(was)

    def setPlainText(self, text):
        super().setPlainText(text)
        self.apply_line_spacing(initial=True)

    def apply_line_spacing(self, initial=False):
        doc = self.document()
        was = doc.isModified()
        if initial:
            doc.setUndoRedoEnabled(False)
        c = QTextCursor(doc)
        c.select(QTextCursor.SelectionType.Document)
        fmt = QTextBlockFormat()
        fmt.setLineHeight(float(self.opt_line_spacing), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        c.mergeBlockFormat(fmt)
        if initial:
            doc.setUndoRedoEnabled(True)
        doc.setModified(was)

    def set_baseline(self):
        self._baseline = self.toPlainText().split("\n") if self.path else None
        self._marks = {}
        self.gutter.update()

    def _compute_marks(self):
        if not self.opt_change_markers or self._baseline is None or self.blockCount() > 30000:
            if self._marks:
                self._marks = {}
                self.gutter.update()
            return
        cur = self.toPlainText().split("\n")
        marks = {}
        sm = difflib.SequenceMatcher(None, self._baseline, cur, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "insert":
                for j in range(j1, j2):
                    marks[j] = "add"
            elif tag == "replace":
                for j in range(j1, j2):
                    marks[j] = "mod" if j - j1 < i2 - i1 else "add"
            elif tag == "delete":
                marks.setdefault(max(0, j1 - 1) if j1 >= len(cur) else j1, "del")
        self._marks = marks
        self.gutter.update()

    def _caret_reset(self):
        self._caret_t0 = time.monotonic()
        self.viewport().update(self.cursorRect().adjusted(-3, -2, 3, 2))

    def _caret_tick(self):
        if self.hasFocus():
            self.viewport().update(self.cursorRect().adjusted(-3, -2, 3, 2))

    def _caret_alpha(self):
        dt = time.monotonic() - self._caret_t0
        if dt < 0.5:
            return 1.0
        # 'phase' style: smooth sine fade, 1.1 s period
        return 0.5 + 0.5 * math.cos((dt - 0.5) * 2 * math.pi / 1.1)

    # ------------------------------------------------------------------ files
    def display_name(self) -> str:
        return os.path.basename(self.path) if self.path else self.untitled_name

    def load(self, path: str):
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        self.path = os.path.abspath(path)
        self.setPlainText(text)
        self.document().setModified(False)
        self.mtime = os.path.getmtime(self.path)
        self.set_language(detect(self.path, text))
        self.set_baseline()

    def save(self, path: Optional[str] = None):
        if path:
            self.path = os.path.abspath(path)
        text = self.toPlainText()
        with open(self.path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        self.document().setModified(False)
        self.mtime = os.path.getmtime(self.path)
        if self.language.id == "plain":
            self.set_language(detect(self.path, text))
        self.set_baseline()

    # ------------------------------------------------------------------ language/theme
    def set_language(self, lang: Language):
        if self.highlighter is not None:
            self.highlighter.setDocument(None)
            self.highlighter = None
        self.language = lang
        # very large files (big outputs): skip syntax colouring to keep the editor responsive
        self.highlighter = lang.make_highlighter(self.document(), self.theme) if self.blockCount() <= self.MAX_HL_LINES else None
        self._inlay_cache = (None, {})
        self.languageChanged.emit(lang)
        self.viewport().update()
        if hasattr(self, "minimap"):
            self.minimap.timer.start(300)

    def apply_theme(self, theme: Theme):
        self.theme = theme
        pal = self.palette()
        from PyQt6.QtGui import QPalette
        pal.setColor(QPalette.ColorRole.Base, QColor(theme.background))
        pal.setColor(QPalette.ColorRole.Text, QColor(theme.foreground))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(theme.selection))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor(theme.foreground))
        self.setPalette(pal)
        self.setStyleSheet(f"QPlainTextEdit {{ background: {theme.background}; color: {theme.foreground}; border: none; }}")
        if self.highlighter is not None:
            self.highlighter.set_theme(theme)
        self.popup.set_theme(theme)
        self.sig.set_theme(theme)
        self._refresh_extra()
        self.gutter.update()
        if hasattr(self, "minimap"):
            self.minimap.timer.start(60)

    def set_font_size(self, size: int):
        f = self.font()
        f.setPointSize(max(6, min(40, size)))
        self.setFont(f)
        self._update_gutter_width()
        self.setTabStopDistance(QFontMetricsF(f).horizontalAdvance(" ") * self.tab_width)

    def font_size(self) -> int:
        return self.font().pointSize()

    def set_wrap(self, on: bool):
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth if on else QPlainTextEdit.LineWrapMode.NoWrap)

    # ------------------------------------------------------------------ gutter
    def gutter_width(self) -> int:
        if getattr(self, "_zen", False):
            return 0
        digits = max(3, len(str(self.blockCount())))
        return int(14 + self.fontMetrics().horizontalAdvance("9") * digits + 10)

    def set_minimap(self, on: bool):
        self.minimap.setVisible(on)
        self._update_gutter_width()
        self._place_overlays()

    def _update_gutter_width(self, *_):
        if getattr(self, "_zen", False):
            self.setViewportMargins(self._zen_margin, 0, self._zen_margin, 0)
            return
        mw = Minimap.WIDTH if hasattr(self, "minimap") and not self.minimap.isHidden() else 0
        self.setViewportMargins(self.gutter_width(), 0, mw, 0)

    def set_zen(self, on: bool, total_width: int = 0, columns: int = 100):
        """Distraction-free: hide gutter + minimap, centre a ~100-column text column."""
        self._zen = on
        cw = self.fontMetrics().horizontalAdvance("M")
        self._zen_margin = max(30, int((total_width - columns * cw) / 2)) if on else 0
        self.gutter.setVisible(not on)
        self.minimap.setVisible(not on and self.opt_minimap)
        self._update_gutter_width()
        self._place_overlays()
        self.viewport().update()

    def _update_gutter(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_gutter_width()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_overlays()

    def _place_overlays(self):
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))
        if hasattr(self, "minimap"):
            vg = self.viewport().geometry()
            self.minimap.setGeometry(QRect(vg.right() + 1, vg.top(), Minimap.WIDTH, vg.height()))

    def paint_gutter(self, event):
        t = self.theme
        p = QPainter(self.gutter)
        p.fillRect(event.rect(), QColor(t.gutter_bg))
        block = self.firstVisibleBlock()
        num = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        cur = self.textCursor().blockNumber()
        fh = self.fontMetrics().height()
        p.setFont(self.font())
        bold = QFont(self.font())
        bold.setBold(True)
        colors = {"add": QColor(t.diff_add), "mod": QColor(t.diff_mod), "del": QColor(t.diff_del)}
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                if num == cur:
                    p.setFont(bold)
                    p.setPen(QColor(t.gutter_fg_active))
                else:
                    p.setFont(self.font())
                    p.setPen(QColor(t.gutter_fg))
                p.drawText(0, top, self.gutter.width() - 12, fh, Qt.AlignmentFlag.AlignRight, str(num + 1))
                mk = self._marks.get(num)
                if mk == "del":
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(colors["del"])
                    y0 = bottom - 1
                    p.drawPolygon([QPointF(2, y0 - 4), QPointF(7, y0), QPointF(2, y0 + 4)])
                elif mk:
                    p.fillRect(QRectF(2, top + 1, 3, bottom - top - 2), colors[mk])
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            num += 1

    # ------------------------------------------------------------------ painting (rulers + inlays)
    def paintEvent(self, e):
        t = self.theme
        fm = QFontMetricsF(self.font())
        cw = fm.horizontalAdvance(" ")
        off = self.contentOffset()
        rulers = getattr(self.language, "rulers", ()) or ()
        margin = self.document().documentMargin()
        if rulers or self.opt_indent_guides:
            p = QPainter(self.viewport())
            p.setPen(QColor(t.ruler))
            for col in rulers:
                x = int(off.x() + margin + cw * col)
                p.drawLine(x, 0, x, self.viewport().height())
            if self.opt_indent_guides:
                self._paint_indent_guides(p, off, margin, cw, e.rect())
            p.end()
        super().paintEvent(e)
        if self.opt_phase_caret and self.hasFocus():
            r = self.cursorRect()
            a = self._caret_alpha()
            col = QColor(t.caret_c)
            col.setAlphaF(max(0.0, min(1.0, a)))
            p = QPainter(self.viewport())
            p.fillRect(QRectF(r.left(), r.top() + 1, 2, self.fontMetrics().height()), col)
            p.end()
        if self.document().characterCount() <= 1 and not self.path:
            self._paint_start_screen()
        if self.show_inlays:
            hints = self._inlays()
            if hints:
                p = QPainter(self.viewport())
                f = QFont(self.font())
                f.setItalic(True)
                f.setPointSizeF(max(6.0, self.font().pointSizeF() - 1))
                p.setFont(f)
                p.setPen(QColor(t.inlay))
                block = self.firstVisibleBlock()
                while block.isValid():
                    geo = self.blockBoundingGeometry(block).translated(off)
                    if geo.top() > e.rect().bottom():
                        break
                    h = hints.get(block.blockNumber())
                    if h:
                        line = block.layout().lineAt(0)
                        x = off.x() + self.document().documentMargin() + line.naturalTextWidth() + cw * 3
                        p.drawText(int(x), int(geo.top()), 2000, int(fm.height()),
                                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "◂ " + h)
                    block = block.next()
                p.end()

    def _paint_indent_guides(self, p, off, margin, cw, rect):
        col = QColor(self.theme.guide_c)
        pen = QPen(col, 1)
        pen.setStyle(Qt.PenStyle.DotLine)
        p.setPen(pen)
        blocks = []
        block = self.firstVisibleBlock()
        while block.isValid():
            geo = self.blockBoundingGeometry(block).translated(off)
            if geo.top() > rect.bottom():
                break
            blocks.append((block, geo))
            block = block.next()
        if not blocks:
            return
        tw = self.tab_width

        def indent_of(text):
            t2 = text.expandtabs(tw)
            return len(t2) - len(t2.lstrip(" ")) if t2.strip() else None

        levels = [indent_of(b.text()) for b, _ in blocks]
        # blank lines inherit min(previous, next) indentation
        prev = 0
        nxt = [None] * len(levels)
        last = None
        for i in range(len(levels) - 1, -1, -1):
            nxt[i] = last
            if levels[i] is not None:
                last = levels[i]
        for i, lv in enumerate(levels):
            if lv is None:
                n2 = nxt[i] if nxt[i] is not None else 0
                lv = min(prev, n2)
            else:
                prev = lv
            b, geo = blocks[i]
            for k in range(tw, lv, tw):
                x = int(off.x() + margin + cw * k) + 0.5
                p.drawLine(QPointF(x, geo.top()), QPointF(x, geo.bottom()))

    def _paint_start_screen(self):
        from nucedit.icons import draw_atom
        t = self.theme
        vp = self.viewport().rect()
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = min(170, vp.width() * 0.3, vp.height() * 0.3)
        cx, cy = vp.center().x(), vp.center().y() - 70
        orbit = QColor(t.gutter_fg)
        orbit.setAlpha(110)
        nucleus = QColor(t.accent)
        nucleus.setAlpha(200)
        draw_atom(p, QRectF(cx - size / 2, cy - size / 2, size, size), orbit, nucleus, max(1.5, size / 70))
        f = QFont(self.font())
        f.setPointSizeF(self.font().pointSizeF() * 2.0)
        f.setBold(True)
        p.setFont(f)
        tc = QColor(t.foreground)
        tc.setAlpha(120)
        p.setPen(tc)
        p.drawText(QRectF(0, cy + size / 2 + 8, vp.width(), 40), Qt.AlignmentFlag.AlignHCenter, "NucEdit")
        mod = "⌘" if sys.platform == "darwin" else "Ctrl+"
        rows = [(f"{mod}P", "Go to file"), (f"{mod}⇧P" if mod == "⌘" else "Ctrl+Shift+P", "Command palette"),
                ("F1", "Card reference at cursor"), (f"{mod}⌥M" if mod == "⌘" else "Ctrl+Alt+M", "Insert material from library"),
                ("File ▸ New from Template", "Serpent · MCNP · OpenMC · SOURCES-4C")]
        from PyQt6.QtWidgets import QApplication
        f2 = QFont(QApplication.font())
        f2.setPointSizeF(QApplication.font().pointSizeF() + 1)
        p.setFont(f2)
        y = cy + size / 2 + 60
        lh = self.fontMetrics().height() * 1.6
        kc = QColor(t.accent)
        kc.setAlpha(190)
        dc = QColor(t.gutter_fg)
        for k, d in rows:
            p.setPen(kc)
            p.drawText(QRectF(0, y, vp.width() / 2 - 12, lh), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, k)
            p.setPen(dc)
            p.drawText(QRectF(vp.width() / 2 + 12, y, vp.width() / 2, lh), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, d)
            y += lh
        p.end()

    def _inlays(self):
        rev = self.document().revision()
        if self._inlay_cache[0] != (rev, self.language.id):
            try:
                hints = self.language.inlay_hints(self.document()) or {}
            except Exception:
                hints = {}
            self._inlay_cache = ((rev, self.language.id), hints)
        return self._inlay_cache[1]

    # ------------------------------------------------------------------ extra selections
    def _refresh_extra(self):
        t = self.theme
        sels = []
        # current line
        if not self.textCursor().hasSelection():
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(QColor(t.current_line))
            s.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            s.cursor = self.textCursor()
            s.cursor.clearSelection()
            sels.append(s)
        # find matches
        for c in self.find_selections:
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(QColor(t.find_bg))
            s.cursor = c
            sels.append(s)
        # occurrences of selected word
        cur = self.textCursor()
        sel = cur.selectedText()
        if sel and len(sel) >= 2 and "\u2029" not in sel and re.fullmatch(r"[\w.\-:+]+", sel):
            doc = self.document()
            fc = QTextCursor(doc)
            flags = QTextDocument.FindFlag.FindCaseSensitively
            if re.fullmatch(r"\w+", sel):
                flags |= QTextDocument.FindFlag.FindWholeWords
            n = 0
            while n < 2000:
                fc = doc.find(sel, fc, flags)
                if fc.isNull():
                    break
                if fc.selectionStart() != cur.selectionStart():
                    s = QTextEdit.ExtraSelection()
                    s.format.setBackground(QColor(t.match_bg))
                    s.cursor = fc
                    sels.append(s)
                n += 1
        # bracket match
        sels.extend(self._bracket_selections())
        self.setExtraSelections(sels)

    def _bracket_selections(self):
        cur = self.textCursor()
        doc = self.document()
        pos = cur.position()
        text_at = lambda i: doc.characterAt(i) if 0 <= i < doc.characterCount() else ""
        for p0 in (pos, pos - 1):
            ch = text_at(p0)
            if ch in BRACKETS or ch in CLOSERS:
                m = self._match_bracket(p0, ch)
                out = []
                for q in (p0, m):
                    if q is None:
                        continue
                    s = QTextEdit.ExtraSelection()
                    s.format.setBackground(QColor(self.theme.bracket_bg))
                    c = QTextCursor(doc)
                    c.setPosition(q)
                    c.setPosition(q + 1, QTextCursor.MoveMode.KeepAnchor)
                    s.cursor = c
                    out.append(s)
                return out
        return []

    def _match_bracket(self, pos, ch):
        doc = self.document()
        if ch in BRACKETS:
            want, step, other = BRACKETS[ch], 1, ch
        else:
            want, step, other = CLOSERS[ch], -1, ch
        depth = 0
        i = pos
        n = doc.characterCount()
        limit = 200000
        while 0 <= i < n and limit:
            c = doc.characterAt(i)
            if c == other:
                depth += 1
            elif c == want:
                depth -= 1
                if depth == 0:
                    return i
            i += step
            limit -= 1
        return None

    # ------------------------------------------------------------------ text change hooks
    def _on_text_changed(self):
        if getattr(self.language, "rehighlight_on_change", False):
            self._rehl_timer.start()

    def _delayed_rehighlight(self):
        if self.highlighter is not None:
            self.highlighter.rehighlight()

    # ------------------------------------------------------------------ hover / lookup
    def lookup_at_cursor(self, cursor: Optional[QTextCursor] = None):
        c = cursor or self.textCursor()
        try:
            return self.language.lookup(self.document(), c.blockNumber(), c.positionInBlock())
        except Exception as exc:  # never let lookup errors break editing
            print("[nucedit] lookup error:", exc)
            return None

    def event(self, e):
        if e.type() == QEvent.Type.ToolTip:
            pos = e.pos()
            vp = self.viewport().mapFrom(self, pos)
            c = self.cursorForPosition(vp)
            # ignore hover beyond end of line
            rect = self.cursorRect(c)
            if abs(rect.center().x() - vp.x()) > self.fontMetrics().horizontalAdvance("M") * 2:
                QToolTip.hideText()
                return True
            lk = self.lookup_at_cursor(c)
            if lk and lk.entry:
                QToolTip.showText(e.globalPos(), tooltip_html(lk.entry, self.theme, lk.option, lk.context_html), self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        mods = e.modifiers()
        if e.button() == Qt.MouseButton.LeftButton and (mods & Qt.KeyboardModifier.ControlModifier or mods & Qt.KeyboardModifier.MetaModifier):
            self.definitionRequested.emit()

    # ------------------------------------------------------------------ completion
    def refresh_document_words(self):
        text = self.toPlainText()
        if len(text) > 2_000_000:
            return
        self._doc_words = {w for w in re.findall(r"[A-Za-z_][\w\-]{2,}", text)}

    def show_completions(self, force=False):
        self.trigger_completion(explicit=force, allow_empty=force)

    def _pos_to_line_col(self, pos):
        b = self.document().findBlock(pos)
        return b.blockNumber(), pos - b.position()

    def trigger_completion(self, explicit=False, allow_empty=False, field=None):
        c = self.textCursor()
        if c.hasSelection() and field is None:
            self.popup.hide()
            return
        pos = field.start if field else c.position()
        line, col = self._pos_to_line_col(pos)
        try:
            ctx = self.language.complete(self.document(), line, col, self.path)
        except Exception as exc:
            print("[nucedit] completion error:", exc)
            ctx = None
        if not ctx:
            self.popup.hide()
            return
        prefix = "" if field else ctx.prefix
        if not explicit and not prefix and not (ctx.auto and allow_empty):
            self.popup.hide()
            return
        if not explicit and prefix and not ctx.auto and len(prefix) < 2 and prefix[:1].isalpha():
            self.popup.hide()
            return
        items = list(ctx.items)
        if ctx.add_words and prefix[:1].isalpha():
            have = {i.label for i in items}
            items += [Completion(w, kind="word", sort=95) for w in self._doc_words if w not in have and w != prefix]
        items = filter_items(items, prefix)
        if not items:
            self.popup.hide()
            return
        rng = (field.start, field.end) if field else (ctx.start, pos)
        rc = QTextCursor(self.document())
        rc.setPosition(rng[0])
        self.popup.field_mode = field is not None
        self.popup.show_items(items, ctx, rng, self.cursorRect(rc))
        self._sig_timer.start()

    def accept_completion(self, item):
        if item is None:
            return
        rng = self.popup.replace_range
        field_mode = getattr(self.popup, "field_mode", False)
        self.popup.hide()
        if rng is None:
            return
        doc = self.document()
        c = QTextCursor(doc)
        c.setPosition(rng[0])
        c.setPosition(min(rng[1], doc.characterCount() - 1), QTextCursor.MoveMode.KeepAnchor)
        if item.action:
            if self.snippet:
                self.snippet.finish(False)
            self.setTextCursor(c)
            item.action(self, rng)
            return
        if item.snippet:
            if self.snippet:
                self.snippet.finish(False)
            self.insert_snippet(item, c)
            return
        c.insertText(item.insert if item.insert is not None else item.label)
        self.setTextCursor(c)
        if field_mode and self.snippet:
            self.snippet.next()
        elif item.retrigger:
            self.trigger_completion(allow_empty=True)

    def insert_snippet(self, item, cursor=None):
        c = cursor or self.textCursor()
        indent = re.match(r"[ \t]*", c.block().text()).group(0)
        text = item.insert if item.insert is not None else item.label
        if indent:
            text = text.replace("\n", "\n" + indent)
        plain, fields = parse_snippet(text)
        start = c.selectionStart()
        c.beginEditBlock()
        c.insertText(plain)
        c.endEditBlock()
        self.setTextCursor(c)
        if fields:
            self.snippet = SnippetSession(self, item, start, fields)
            self.snippet.next()
        elif item.on_finish:
            item.on_finish(self, {}, start)
        elif item.retrigger:
            self.trigger_completion(allow_empty=True)

    def on_field_entered(self, session, f):
        choices = session.completion.choices.get(f.idx)
        if choices:
            items = [Completion(v, detail=d, kind="value", sort=i) for i, (v, d) in enumerate(choices)]
            rc = QTextCursor(self.document())
            rc.setPosition(f.start)
            self.popup.field_mode = True
            self.popup.show_items(items, None, (f.start, f.end), self.cursorRect(rc))
        else:
            self.trigger_completion(allow_empty=True, field=f)
        self._update_signature()

    def _cursor_moved(self):
        pos = self.textCursor().position()
        if self.snippet and not self.snippet._internal and not self.snippet.contains(pos):
            self.snippet.finish(False)
        if self.popup.isVisible() and self.popup.replace_range:
            s, e = self.popup.replace_range
            slack = 0 if getattr(self.popup, "field_mode", False) else 1
            if pos < s or pos > e + slack:
                self.popup.hide()
        self._sig_timer.start()

    def _update_signature(self):
        if not self.hasFocus():
            self.sig.hide()
            return
        c = self.textCursor()
        try:
            sig = self.language.signature(self.document(), c.blockNumber(), c.positionInBlock())
        except Exception as exc:
            print("[nucedit] signature error:", exc)
            sig = None
        self.sig.show_signature(sig, self.cursorRect())

    def focusOutEvent(self, e):
        self.popup.hide()
        self.sig.hide()
        self._caret_timer.stop()
        super().focusOutEvent(e)
        self.viewport().update()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._sig_timer.start()
        if self.opt_phase_caret:
            self._caret_reset()
            self._caret_timer.start()

    def insert_at(self, pos, text):
        c = QTextCursor(self.document())
        c.setPosition(pos)
        c.insertText(text)
        return c

    # ------------------------------------------------------------------ key handling
    def keyPressEvent(self, e):
        key, mods = e.key(), e.modifiers()
        popup = self.popup
        if popup.isVisible():
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                popup.move_sel(1 if key == Qt.Key.Key_Down else -1)
                return
            if key in (Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                popup.move_sel(10 if key == Qt.Key.Key_PageDown else -10)
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
                self.accept_completion(popup.current())
                return
            if key == Qt.Key.Key_Escape:
                popup.hide()
                return
        if self.snippet and not popup.isVisible():
            if key == Qt.Key.Key_Tab and not mods:
                self.snippet.next()
                return
            if key == Qt.Key.Key_Backtab:
                self.snippet.next(-1)
                return
            if key == Qt.Key.Key_Escape:
                self.snippet.finish(False)
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                has_action = self.snippet.completion.on_finish is not None
                self.snippet.finish(run_action=has_action)
                if has_action:
                    return

        ctrl = bool(mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier))
        alt = bool(mods & Qt.KeyboardModifier.AltModifier)
        if (key == Qt.Key.Key_Space and ctrl) or (key == Qt.Key.Key_Slash and alt):
            self.trigger_completion(explicit=True, allow_empty=True)
            return
        if key == Qt.Key.Key_Tab and not mods:
            if self.textCursor().hasSelection() and "\u2029" in self.textCursor().selectedText():
                self.indent(True)
            else:
                self.insertPlainText(" " * (self.tab_width - self.textCursor().positionInBlock() % self.tab_width))
            return
        if key == Qt.Key.Key_Backtab:
            self.indent(False)
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not mods & Qt.KeyboardModifier.ShiftModifier:
            c = self.textCursor()
            line = c.block().text()
            indent = re.match(r"[ \t]*", line).group(0)
            if self.language.id == "openmc_py" and line[:c.positionInBlock()].rstrip().endswith(":"):
                indent += " " * self.tab_width
            super().keyPressEvent(e)
            self.insertPlainText(indent)
            self.trigger_completion(allow_empty=True)
            return
        if key == Qt.Key.Key_Backspace and not mods and not self.textCursor().hasSelection():
            c = self.textCursor()
            before = c.block().text()[:c.positionInBlock()]
            if before and before.strip() == "" and len(before) % self.tab_width == 0 and len(before) >= self.tab_width:
                for _ in range(self.tab_width):
                    c.deletePreviousChar()
                return
        # auto-close brackets
        txt = e.text()
        if txt in BRACKETS and not self.textCursor().hasSelection():
            super().keyPressEvent(e)
            self.insertPlainText(BRACKETS[txt])
            self.moveCursor(QTextCursor.MoveOperation.Left)
            self.trigger_completion(allow_empty=True)
            return
        if txt in CLOSERS:
            c = self.textCursor()
            nxt = self.document().characterAt(c.position())
            if nxt == txt:
                self.moveCursor(QTextCursor.MoveOperation.Right)
                return
        super().keyPressEvent(e)
        if txt and txt in "-#(:" and self.language.id in ("serpent", "mcnp"):
            self.trigger_completion(allow_empty=True)
        elif txt and (txt.isalnum() or txt in "_-:#*/"):
            self.trigger_completion()
        elif txt and txt in " =.<\"',[":
            self.trigger_completion(allow_empty=True)
        elif key == Qt.Key.Key_Backspace and popup.isVisible():
            self.trigger_completion(allow_empty=True)
        elif popup.isVisible() and txt:
            popup.hide()

    # ------------------------------------------------------------------ line operations
    def _selected_block_range(self):
        c = self.textCursor()
        doc = self.document()
        b1 = doc.findBlock(c.selectionStart()).blockNumber()
        endpos = c.selectionEnd()
        b2b = doc.findBlock(endpos)
        if c.hasSelection() and b2b.position() == endpos and b2b.blockNumber() > b1:
            b2b = b2b.previous()
        return b1, b2b.blockNumber()

    def indent(self, add: bool):
        b1, b2 = self._selected_block_range()
        c = self.textCursor()
        c.beginEditBlock()
        for n in range(b1, b2 + 1):
            blk = self.document().findBlockByNumber(n)
            bc = QTextCursor(blk)
            if add:
                bc.insertText(" " * self.tab_width)
            else:
                lead = len(blk.text()) - len(blk.text().lstrip(" "))
                k = min(lead, self.tab_width)
                if blk.text().startswith("\t"):
                    k = 1
                for _ in range(k):
                    bc.deleteChar()
        c.endEditBlock()
        self._select_blocks(b1, b2)

    def _select_blocks(self, b1, b2):
        doc = self.document()
        c = QTextCursor(doc.findBlockByNumber(b1))
        end = doc.findBlockByNumber(b2)
        c.setPosition(end.position() + len(end.text()), QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(c)

    def toggle_comment(self):
        lc = self.language.line_comment
        bc = self.language.block_comment
        b1, b2 = self._selected_block_range()
        doc = self.document()
        blocks = [doc.findBlockByNumber(n) for n in range(b1, b2 + 1)]
        c = self.textCursor()
        c.beginEditBlock()
        if lc:
            mark = lc.strip()
            nonblank = [b for b in blocks if b.text().strip()]
            if self.language.id == "mcnp":
                is_c = lambda t: bool(re.match(r"^[cC]( |$)", t))
                all_commented = nonblank and all(is_c(b.text()) for b in nonblank)
                for b in blocks:
                    t = b.text()
                    cur = QTextCursor(b)
                    if all_commented and is_c(t):
                        cur.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, 2 if len(t) > 1 else 1)
                        cur.removeSelectedText()
                    elif not all_commented and t.strip():
                        cur.insertText("c ")
            else:
                all_commented = nonblank and all(b.text().lstrip().startswith(mark) for b in nonblank)
                indent = min((len(b.text()) - len(b.text().lstrip()) for b in nonblank), default=0)
                for b in blocks:
                    t = b.text()
                    if not t.strip():
                        continue
                    cur = QTextCursor(b)
                    if all_commented:
                        i = t.find(mark)
                        n = len(mark) + (1 if t[i + len(mark):i + len(mark) + 1] == " " else 0)
                        cur.setPosition(b.position() + i)
                        cur.setPosition(b.position() + i + n, QTextCursor.MoveMode.KeepAnchor)
                        cur.removeSelectedText()
                    else:
                        cur.setPosition(b.position() + indent)
                        cur.insertText(lc)
        elif bc:
            first, last = blocks[0], blocks[-1]
            ft, lt = first.text(), last.text()
            o, cl = bc[0].strip(), bc[1].strip()
            if ft.lstrip().startswith(o) and lt.rstrip().endswith(cl):
                cur = QTextCursor(last)
                i = lt.rfind(cl)
                j = i - 1 if i > 0 and lt[i - 1] == " " else i
                cur.setPosition(last.position() + j)
                cur.setPosition(last.position() + i + len(cl), QTextCursor.MoveMode.KeepAnchor)
                cur.removeSelectedText()
                ft = first.text()
                cur = QTextCursor(first)
                i = ft.find(o)
                k = len(o) + (1 if ft[i + len(o):i + len(o) + 1] == " " else 0)
                cur.setPosition(first.position() + i)
                cur.setPosition(first.position() + i + k, QTextCursor.MoveMode.KeepAnchor)
                cur.removeSelectedText()
            else:
                cur = QTextCursor(last)
                cur.movePosition(QTextCursor.MoveOperation.EndOfBlock)
                cur.insertText(bc[1])
                cur = QTextCursor(first)
                cur.insertText(bc[0])
        c.endEditBlock()

    def duplicate_line(self):
        c = self.textCursor()
        if c.hasSelection():
            t = c.selectedText()
            c.setPosition(c.selectionEnd())
            c.insertText(t)
            return
        b1, b2 = self._selected_block_range()
        doc = self.document()
        text = "\n".join(doc.findBlockByNumber(n).text() for n in range(b1, b2 + 1))
        end = doc.findBlockByNumber(b2)
        col = c.positionInBlock()
        cur = QTextCursor(end)
        cur.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        cur.insertText("\n" + text)
        nb = doc.findBlockByNumber(b2 + 1)
        c.setPosition(nb.position() + min(col, len(nb.text())))
        self.setTextCursor(c)

    def delete_line(self):
        b1, b2 = self._selected_block_range()
        doc = self.document()
        c = QTextCursor(doc.findBlockByNumber(b1))
        end = doc.findBlockByNumber(b2)
        if end.next().isValid():
            c.setPosition(end.next().position(), QTextCursor.MoveMode.KeepAnchor)
        else:
            if b1 > 0:
                prev = doc.findBlockByNumber(b1 - 1)
                c.setPosition(prev.position() + len(prev.text()))
            c.setPosition(end.position() + len(end.text()), QTextCursor.MoveMode.KeepAnchor)
        c.removeSelectedText()
        self.setTextCursor(c)

    def move_lines(self, up: bool):
        b1, b2 = self._selected_block_range()
        doc = self.document()
        if (up and b1 == 0) or (not up and b2 >= doc.blockCount() - 1):
            return
        lines = [doc.findBlockByNumber(n).text() for n in range(doc.blockCount())]
        cur = self.textCursor()
        col = cur.positionInBlock()
        had_sel = cur.hasSelection()
        chunk = lines[b1:b2 + 1]
        if up:
            other = lines[b1 - 1]
            new = chunk + [other]
            rng = (b1 - 1, b2)
        else:
            other = lines[b2 + 1]
            new = [other] + chunk
            rng = (b1, b2 + 1)
        c = QTextCursor(doc.findBlockByNumber(rng[0]))
        endb = doc.findBlockByNumber(rng[1])
        c.beginEditBlock()
        c.setPosition(endb.position() + len(endb.text()), QTextCursor.MoveMode.KeepAnchor)
        c.insertText("\n".join(new))
        c.endEditBlock()
        nb1, nb2 = (b1 - 1, b2 - 1) if up else (b1 + 1, b2 + 1)
        if had_sel:
            self._select_blocks(nb1, nb2)
        else:
            blk = doc.findBlockByNumber(nb1)
            c = QTextCursor(blk)
            c.setPosition(blk.position() + min(col, len(blk.text())))
            self.setTextCursor(c)

    def select_next_occurrence(self):
        c = self.textCursor()
        if not c.hasSelection():
            c.select(QTextCursor.SelectionType.WordUnderCursor)
            self.setTextCursor(c)
            return
        sel = c.selectedText()
        f = self.document().find(sel, c, QTextDocument.FindFlag.FindCaseSensitively)
        if f.isNull():
            f = self.document().find(sel, 0, QTextDocument.FindFlag.FindCaseSensitively)
        if not f.isNull():
            self.setTextCursor(f)

    def select_line(self):
        c = self.textCursor()
        c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        c.movePosition(QTextCursor.MoveOperation.NextBlock, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(c)

    def goto_line(self, line: int, col: int = 0):
        blk = self.document().findBlockByNumber(max(0, line))
        if not blk.isValid():
            blk = self.document().lastBlock()
        c = QTextCursor(blk)
        c.setPosition(blk.position() + min(col, len(blk.text())))
        self.setTextCursor(c)
        self.centerCursor()
        self.setFocus()

    def join_lines(self):
        c = self.textCursor()
        c.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        nxt = c.block().next()
        if not nxt.isValid():
            return
        c.setPosition(nxt.position() + (len(nxt.text()) - len(nxt.text().lstrip())), QTextCursor.MoveMode.KeepAnchor)
        c.insertText(" ")
        self.setTextCursor(c)

    def change_case(self, upper: bool):
        c = self.textCursor()
        if not c.hasSelection():
            c.select(QTextCursor.SelectionType.WordUnderCursor)
        t = c.selectedText()
        s, e = c.selectionStart(), c.selectionEnd()
        c.insertText(t.upper() if upper else t.lower())
        c.setPosition(s)
        c.setPosition(e, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(c)

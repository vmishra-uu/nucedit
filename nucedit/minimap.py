"""Sublime-style minimap: a scaled, syntax-coloured overview of the document."""

from __future__ import annotations

import re

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QTextFormat
from PyQt6.QtWidgets import QWidget

WORD = re.compile(r"\S+")


class Minimap(QWidget):
    PITCH = 3          # pixels per line
    CHAR = 1.15        # pixels per character
    WIDTH = 104
    MAX_LINES = 40000

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.img = None
        self.hover = False
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.timer = QTimer(self, singleShot=True, interval=350, timeout=self.rebuild)
        editor.document().contentsChange.connect(lambda *_: self.timer.start())
        editor.verticalScrollBar().valueChanged.connect(lambda *_: self.update())

    # ------------------------------------------------------------------ rendering
    def rebuild(self):
        ed = self.editor
        doc = ed.document()
        n = doc.blockCount()
        if n > self.MAX_LINES or not self.isVisible():
            self.img = None
            self.update()
            return
        t = ed.theme
        w = max(10, self.width())
        img = QImage(w, max(1, n * self.PITCH), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        default = QColor(t.foreground)
        default.setAlpha(120)
        cache = {}
        block = doc.firstBlock()
        y = 0
        h = self.PITCH - 1
        fg_prop = QTextFormat.Property.ForegroundBrush
        while block.isValid():
            text = block.text()
            if text.strip():
                spans = []
                for r in block.layout().formats():
                    if r.format.hasProperty(fg_prop):
                        c = r.format.foreground().color()
                        key = c.rgba()
                        col = cache.get(key)
                        if col is None:
                            col = QColor(c)
                            col.setAlpha(215)
                            cache[key] = col
                        spans.append((r.start, r.start + r.length, col))
                for m in WORD.finditer(text.expandtabs(4)):
                    s = m.start()
                    x = 5 + s * self.CHAR
                    if x >= w - 2:
                        break
                    col = default
                    for a, b, c in spans:
                        if a <= s < b:
                            col = c
                            break
                    p.fillRect(QRectF(x, y, min(len(m.group(0)) * self.CHAR, w - 2 - x), h), col)
            y += self.PITCH
            block = block.next()
        p.end()
        self.img = img
        self.update()

    def _geometry(self):
        ed = self.editor
        total = self.img.height() if self.img else ed.document().blockCount() * self.PITCH
        vh = self.height()
        sb = ed.verticalScrollBar()
        off = 0.0
        if total > vh:
            off = (total - vh) * (sb.value() / max(1, sb.maximum()))
        first = ed.firstVisibleBlock().blockNumber()
        lh = max(1.0, ed.blockBoundingRect(ed.firstVisibleBlock()).height())
        visible = ed.viewport().height() / lh
        return off, first, visible

    def paintEvent(self, e):
        t = self.editor.theme
        p = QPainter(self)
        bg = QColor(t.background)
        p.fillRect(self.rect(), bg)
        line = QColor(t.foreground)
        line.setAlpha(18)
        p.fillRect(0, 0, 1, self.height(), line)
        off, first, visible = self._geometry()
        if self.img:
            p.drawImage(QRectF(0, 0, self.width(), self.height()), self.img,
                        QRectF(0, off, self.width(), self.height()))
        if self.editor.document().characterCount() <= 1:
            return
        y = first * self.PITCH - off
        hgt = max(8.0, visible * self.PITCH)
        sl = QColor(t.foreground)
        sl.setAlpha(34 if self.hover else 20)
        p.fillRect(QRectF(1, y, self.width() - 1, hgt), sl)
        edge = QColor(t.accent)
        edge.setAlpha(150 if self.hover else 80)
        p.fillRect(QRectF(1, y, 2, hgt), edge)

    # ------------------------------------------------------------------ interaction
    def _scroll_to(self, y):
        off, first, visible = self._geometry()
        line = (y + off) / self.PITCH
        sb = self.editor.verticalScrollBar()
        sb.setValue(int(max(0, line - visible / 2)))

    def mousePressEvent(self, e):
        self._scroll_to(e.position().y())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._scroll_to(e.position().y())

    def wheelEvent(self, e):
        self.editor.wheelEvent(e)

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def showEvent(self, e):
        self.timer.start(50)

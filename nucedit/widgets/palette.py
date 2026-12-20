"""Sublime-style quick panel: command palette, Go to Anything, Go to Symbol."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtCore import QRectF, QSize
from PyQt6.QtGui import QFontMetrics, QPainter, QPainterPath
from PyQt6.QtWidgets import QStyle, QStyledItemDelegate
from PyQt6.QtWidgets import (QDialog, QFrame, QGraphicsDropShadowEffect, QLineEdit, QListWidget, QListWidgetItem,
                             QVBoxLayout)


@dataclass
class PaletteItem:
    label: str
    detail: str = ""
    action: Optional[Callable] = None
    payload: object = None


def fuzzy_score(query: str, text: str) -> Optional[int]:
    """Subsequence match score (higher is better), None if no match."""
    if not query:
        return 0
    q = query.lower()
    t = text.lower()
    if q in t:
        return 1000 - t.index(q) * 2 - len(t) // 4 + (200 if t.startswith(q) else 0)
    score, ti, last = 0, 0, -1
    for ch in q:
        ti = t.find(ch, ti)
        if ti < 0:
            return None
        score += 10 if ti == last + 1 else 1
        if ti == 0 or t[ti - 1] in " _-./:":
            score += 8
        last = ti
        ti += 1
    return score - len(t) // 8


class _ItemDelegate(QStyledItemDelegate):
    """Label on the left, muted detail on the right, rounded accent selection."""

    def __init__(self, panel, theme):
        super().__init__(panel)
        self.t = theme

    def sizeHint(self, option, index):
        return QSize(100, QFontMetrics(option.font).height() + 14)

    def paint(self, p: QPainter, option, index):
        it = index.data(Qt.ItemDataRole.UserRole)
        t = self.t
        r = QRectF(option.rect).adjusted(2, 1, -2, -1)
        sel = bool(option.state & QStyle.StateFlag.State_Selected)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if sel:
            path = QPainterPath()
            path.addRoundedRect(r, 7, 7)
            p.fillPath(path, QColor(t.accent))
        fg = QColor(t.background if t.dark else "#FFFFFF") if sel else QColor(t.foreground)
        muted = QColor(fg)
        muted.setAlpha(170 if sel else 255)
        if not sel:
            muted = QColor(t.gutter_fg)
        f = QFont(option.font)
        f.setBold(True)
        p.setFont(f)
        p.setPen(fg)
        fm = QFontMetrics(f)
        lw = fm.horizontalAdvance(it.label)
        p.drawText(r.adjusted(12, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, it.label)
        if it.detail:
            p.setFont(option.font)
            p.setPen(muted)
            fm2 = QFontMetrics(option.font)
            avail = int(r.width() - lw - 48)
            if avail > 30:
                txt = fm2.elidedText(it.detail, Qt.TextElideMode.ElideLeft, avail)
                p.drawText(r.adjusted(12, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, txt)
        p.restore()


class QuickPanel(QDialog):
    """Frameless popup with a filter box and a result list.

    provider(query) -> list[PaletteItem]   (called on every keystroke)
    on_preview(item) optional (called when selection moves)
    """

    def __init__(self, parent, theme, placeholder: str, provider, on_preview=None, initial: str = ""):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.provider = provider
        self.on_preview = on_preview
        self.chosen = None
        t = theme
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        acc_fg = t.background if t.dark else "#FFFFFF"
        self.setStyleSheet(f"""
            QFrame#panel {{ background: {t.panel_bg}; border: 1px solid {t.border_c}; border-radius: 12px; }}
            QLineEdit {{ background: {t.background}; color: {t.foreground}; border: 1px solid {t.accent};
                         border-radius: 8px; padding: 8px 10px; font-size: 14px; }}
            QListWidget {{ background: transparent; color: {t.foreground}; border: none; font-size: 13px; }}
            QListWidget::item {{ padding: 6px 8px; border-radius: 6px; }}
            QListWidget::item:selected {{ background: {t.accent}; color: {acc_fg}; }}
            QListWidget::item:hover:!selected {{ background: {t.current_line}; }}
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 10, 18, 26)
        frame = QFrame(self)
        frame.setObjectName("panel")
        shadow = QGraphicsDropShadowEffect(frame)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 150 if t.dark else 70))
        frame.setGraphicsEffect(shadow)
        outer.addWidget(frame)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)
        self.edit = QLineEdit(frame)
        self.edit.setPlaceholderText(placeholder)
        self.list = QListWidget(frame)
        self.list.setUniformItemSizes(True)
        self.list.setItemDelegate(_ItemDelegate(self.list, t))
        lay.addWidget(self.edit)
        lay.addWidget(self.list)
        self.edit.textChanged.connect(self.refresh)
        self.edit.installEventFilter(self)
        self.list.itemActivated.connect(self._activate)
        self.list.currentItemChanged.connect(self._preview)
        self.detail_color = QColor(t.gutter_fg)
        w = min(760, int(parent.width() * 0.6)) if parent else 680
        self.resize(w, 460)
        if parent:
            g = parent.geometry()
            self.move(g.x() + (g.width() - w) // 2, g.y() + 70)
        self.edit.setText(initial)
        self.refresh(initial)

    def refresh(self, text=None):
        text = self.edit.text() if text is None else text
        self.list.clear()
        for it in self.provider(text)[:300]:
            li = QListWidgetItem(it.label)
            li.setData(Qt.ItemDataRole.UserRole, it)
            self.list.addItem(li)
        if self.list.count():
            self.list.setCurrentRow(0)

    def eventFilter(self, obj, e):
        from PyQt6.QtCore import QEvent
        if obj is self.edit and e.type() == QEvent.Type.KeyPress:
            k = e.key()
            if k in (Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                self.list.keyPressEvent(e)
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                it = self.list.currentItem()
                if it:
                    self._activate(it)
                elif self.edit.text():
                    self.chosen = PaletteItem(self.edit.text())
                    self.accept()
                return True
            if k == Qt.Key.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, e)

    def _preview(self, cur, _prev):
        if cur and self.on_preview:
            self.on_preview(cur.data(Qt.ItemDataRole.UserRole))

    def _activate(self, item):
        self.chosen = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

    def run(self) -> Optional[PaletteItem]:
        self.edit.setFocus()
        self.exec()
        return self.chosen

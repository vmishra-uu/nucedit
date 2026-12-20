"""Completion UI: popup list, snippet tab-stop sessions and the parameter hint."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QTextCursor
from PyQt6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate

from nucedit.languages.base import Completion
from nucedit.widgets.palette import fuzzy_score

KIND_TAGS = {
    "card": ("card", "card"), "snippet": ("snip", "type"), "option": ("opt", "option"),
    "value": ("val", "number"), "material": ("mat", "name"), "surface": ("surf", "type"),
    "universe": ("uni", "name"), "cell": ("cell", "name"), "library": ("lib", "nuclide"),
    "type": ("type", "type"), "keyword": ("kw", "builtin"), "word": ("abc", "comment"),
    "nuclide": ("nuc", "nuclide"), "file": ("file", "string"), "class": ("cls", "type"),
    "method": ("fn", "function"), "attr": ("attr", "attr"), "symbol": ("sym", "name"),
    "tally": ("tal", "name"), "distribution": ("dist", "name"),
}


# --------------------------------------------------------------------------
# filtering
# --------------------------------------------------------------------------

def filter_items(items: list[Completion], prefix: str, limit: int = 200) -> list[Completion]:
    p = prefix.lower()
    scored = []
    seen = set()
    for it in items:
        key = (it.label, it.insert)
        if key in seen:
            continue
        seen.add(key)
        text = (it.filter_text or it.label)
        t = text.lower()
        if not p:
            tier, s2 = 0, 0
        elif t.startswith(p):
            tier, s2 = 0, 0
        else:
            f = fuzzy_score(p, t)
            if f is None or f < len(p) * 2:
                continue
            tier, s2 = 1, -f
        scored.append(((tier, it.sort, s2, len(t) if p else 0, it.label.lower()), id(it), it))
    scored.sort(key=lambda x: (x[0], x[1]))
    out = [x[2] for x in scored[:limit]]
    # hide a lone exact match of what's already typed (nothing to complete)
    if len(out) == 1 and not out[0].snippet and not out[0].action and (out[0].insert or out[0].label) == prefix:
        return []
    return out


# --------------------------------------------------------------------------
# popup
# --------------------------------------------------------------------------

class _Delegate(QStyledItemDelegate):
    def __init__(self, popup):
        super().__init__(popup)
        self.popup = popup

    def sizeHint(self, option, index):
        fm = QFontMetrics(self.popup.font())
        return QSize(200, fm.height() + 6)

    def paint(self, p: QPainter, option, index):
        it: Completion = index.data(Qt.ItemDataRole.UserRole)
        t = self.popup.theme
        r = option.rect
        sel = bool(option.state & QStyle.StateFlag.State_Selected)
        p.save()
        p.fillRect(r, QColor(t.selection if sel else t.panel_bg))
        fm = QFontMetrics(self.popup.font())
        tag, fmtkey = KIND_TAGS.get(it.kind, ("", "comment"))
        tag_color = QColor((t.formats.get(fmtkey) or (t.gutter_fg,))[0] or t.gutter_fg)
        small = QFont(self.popup.font())
        small.setPointSizeF(max(7.0, small.pointSizeF() - 2))
        p.setFont(small)
        p.setPen(tag_color)
        p.drawText(QRect(r.x() + 6, r.y(), 38, r.height()), Qt.AlignmentFlag.AlignVCenter, tag)
        p.setFont(self.popup.font())
        p.setPen(QColor(t.foreground))
        label_w = fm.horizontalAdvance(it.label)
        p.drawText(QRect(r.x() + 46, r.y(), r.width() - 50, r.height()), Qt.AlignmentFlag.AlignVCenter, it.label)
        if it.detail:
            p.setPen(QColor(t.gutter_fg))
            x = r.x() + 46 + label_w + 18
            avail = r.right() - x - 8
            if avail > 40:
                txt = fm.elidedText(it.detail, Qt.TextElideMode.ElideRight, avail)
                p.drawText(QRect(x, r.y(), avail, r.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, txt)
        p.restore()


class CompletionPopup(QListWidget):
    """Non-focus popup; the editor forwards navigation keys to it."""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.theme = editor.theme
        self.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setItemDelegate(_Delegate(self))
        self.setUniformItemSizes(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.itemClicked.connect(lambda it: self.editor.accept_completion(it.data(Qt.ItemDataRole.UserRole)))
        self.ctx = None
        self.replace_range = None

    def set_theme(self, theme):
        self.theme = theme
        self.setStyleSheet(f"QListWidget {{ background: {theme.panel_bg}; border: 1px solid {theme.selection}; }}")

    def show_items(self, items, ctx, replace_range, anchor_rect):
        self.clear()
        self.ctx = ctx
        self.replace_range = replace_range
        for it in items:
            li = QListWidgetItem()
            li.setData(Qt.ItemDataRole.UserRole, it)
            self.addItem(li)
        self.setCurrentRow(0)
        self.setFont(self.editor.font())
        fm = QFontMetrics(self.font())
        widest = max((fm.horizontalAdvance(it.label) + fm.horizontalAdvance(it.detail) for it in items[:60]), default=200)
        w = min(max(320, widest + 110), 720)
        rows = min(len(items), 11)
        h = rows * (fm.height() + 6) + 4
        self.resize(w, h)
        pos = self.editor.viewport().mapToGlobal(anchor_rect.bottomLeft())
        screen = self.editor.screen().availableGeometry() if self.editor.screen() else None
        if screen and pos.y() + h > screen.bottom():
            pos = self.editor.viewport().mapToGlobal(anchor_rect.topLeft())
            pos.setY(pos.y() - h)
        self.move(pos.x() - 46, pos.y() + 2)
        self.show()
        self.raise_()

    def current(self):
        it = self.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def move_sel(self, delta):
        n = self.count()
        if not n:
            return
        r = (self.currentRow() + delta) % n if abs(delta) == 1 else max(0, min(n - 1, self.currentRow() + delta))
        self.setCurrentRow(r)


# --------------------------------------------------------------------------
# snippets
# --------------------------------------------------------------------------

_FIELD = re.compile(r"\$\{(\d+)(?::([^}]*))?\}|\$(\d+)")


@dataclass
class Field:
    idx: int
    start: int
    end: int


def parse_snippet(snippet: str):
    """Return (plain_text, [(idx, start, end)]) — offsets relative to snippet start."""
    out, fields, pos, last = [], [], 0, 0
    for m in _FIELD.finditer(snippet):
        out.append(snippet[last:m.start()])
        pos += len(snippet[last:m.start()])
        idx = int(m.group(1) or m.group(3))
        default = m.group(2) or ""
        fields.append((idx, pos, pos + len(default)))
        out.append(default)
        pos += len(default)
        last = m.end()
    out.append(snippet[last:])
    return "".join(out), fields


class SnippetSession:
    def __init__(self, editor, completion: Completion, start: int, fields):
        self.editor = editor
        self.completion = completion
        self.start = start
        seen = set()
        fl = []
        for idx, s, e in fields:
            if idx in seen:
                continue
            seen.add(idx)
            fl.append(Field(idx, start + s, start + e))
        numbered = sorted([f for f in fl if f.idx > 0], key=lambda f: f.idx)
        final = [f for f in fl if f.idx == 0]
        self.fields = numbered + final
        self.i = -1
        self._internal = False
        editor.document().contentsChange.connect(self._on_change)

    # keep field offsets in sync with edits
    def _on_change(self, pos, removed, added):
        d = added - removed
        for f in self.fields:
            if pos + removed <= f.start and pos < f.start:
                f.start += d
                f.end += d
            elif f.start <= pos <= f.end:
                f.end = max(f.start, f.end + d)
            elif pos < f.start < pos + removed:   # deletion swallowed the field start
                f.start = pos
                f.end = max(pos, f.end + d)

    def current(self):
        return self.fields[self.i] if 0 <= self.i < len(self.fields) else None

    def contains(self, pos):
        return any(f.start <= pos <= f.end for f in self.fields)

    def select(self, i):
        self.i = i
        f = self.fields[i]
        self._internal = True
        c = self.editor.textCursor()
        c.setPosition(f.start)
        c.setPosition(f.end, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(c)
        self._internal = False
        if f.idx == 0:
            self.finish(run_action=True)
            return
        self.editor.on_field_entered(self, f)

    def next(self, step=1):
        j = self.i + step
        if j < 0:
            j = 0
        if j >= len(self.fields):
            self.finish(run_action=True)
            return
        self.select(j)

    def is_last(self):
        nums = [f for f in self.fields if f.idx > 0]
        return self.current() is nums[-1] if nums else True

    def values(self):
        doc = self.editor.document()
        out = {}
        for f in self.fields:
            c = QTextCursor(doc)
            c.setPosition(f.start)
            c.setPosition(f.end, QTextCursor.MoveMode.KeepAnchor)
            out[f.idx] = c.selectedText()
        return out

    def finish(self, run_action=False):
        try:
            self.editor.document().contentsChange.disconnect(self._on_change)
        except TypeError:
            pass
        vals = self.values()
        end_field = next((f for f in self.fields if f.idx == 0), None)
        self.editor.snippet = None
        if end_field is not None:
            c = self.editor.textCursor()
            c.setPosition(end_field.start)
            self.editor.setTextCursor(c)
        elif run_action and self.fields:
            c = self.editor.textCursor()
            c.setPosition(max(f.end for f in self.fields))
            self.editor.setTextCursor(c)
        if run_action and self.completion.on_finish:
            self.completion.on_finish(self.editor, vals, self.start)
        elif run_action and self.completion.retrigger:
            self.editor.trigger_completion(explicit=False, allow_empty=True)


# --------------------------------------------------------------------------
# signature / parameter hint
# --------------------------------------------------------------------------

class SignatureHint(QLabel):
    def __init__(self, editor):
        super().__init__(editor.viewport())
        self.editor = editor
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def set_theme(self, t):
        self.theme = t
        self.setStyleSheet(f"QLabel {{ background: {t.panel_bg}; color: {t.gutter_fg}; border: 1px solid {t.selection};"
                           f" border-radius: 4px; padding: 2px 7px; }}")

    def show_signature(self, sig, cursor_rect):
        if sig is None:
            self.hide()
            return
        t = self.theme
        on = t.formats["option"][0] or t.accent
        parts = []
        for i, p in enumerate(sig.params):
            e = html.escape(p)
            parts.append(f"<b style='color:{on}'><u>{e}</u></b>" if i == sig.active else e)
        txt = f"<span style='color:{t.foreground}'>{html.escape(sig.head)}</span> " + " ".join(parts)
        if sig.doc:
            d = sig.doc if len(sig.doc) <= 120 else sig.doc[:117].rsplit(" ", 1)[0] + "…"
            txt += f"&nbsp;&nbsp;<span style='color:{t.foreground}'>— {html.escape(d)}</span>"
        self.setText(txt)
        self.setFont(self.editor.font())
        self.adjustSize()
        w = min(self.sizeHint().width(), self.editor.viewport().width() - 20)
        self.resize(w, self.sizeHint().height())
        x = max(4, min(cursor_rect.left() - 20, self.editor.viewport().width() - w - 6))
        y = cursor_rect.top() - self.height() - 3
        pop = self.editor.popup
        popup_above = pop.isVisible() and pop.y() < self.editor.viewport().mapToGlobal(cursor_rect.topLeft()).y()
        if y < 0 or popup_above:
            y = cursor_rect.bottom() + 3
            if y + self.height() > self.editor.viewport().height():
                # no room above (popup) or below: put it on the cursor's own line, to the right
                y = cursor_rect.top() - 1
                x = min(cursor_rect.right() + 24, max(4, self.editor.viewport().width() - w - 6))
        self.move(x, y)
        self.show()
        self.raise_()

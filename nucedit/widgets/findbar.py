"""Find / replace bar (bottom panel) with regex, case and whole-word toggles."""

from __future__ import annotations

import re

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QTextCursor, QTextDocument
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QToolButton, QVBoxLayout, QWidget


class FindBar(QWidget):
    closed = pyqtSignal()

    def __init__(self, get_editor, parent=None):
        super().__init__(parent)
        self.get_editor = get_editor
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 6)
        lay.setSpacing(4)

        row1 = QHBoxLayout()
        self.regex = self._toggle(".*", "Regular expression")
        self.case = self._toggle("Aa", "Case sensitive")
        self.word = self._toggle("“ab”", "Whole word")
        self.find_edit = QLineEdit(placeholderText="Find")
        self.count = QLabel("")
        self.count.setMinimumWidth(90)
        prev_b = QToolButton(text="Find Prev")
        next_b = QToolButton(text="Find")
        all_b = QToolButton(text="Find All")
        close_b = QToolButton(text="✕")
        for w in (self.regex, self.case, self.word, self.find_edit, self.count, prev_b, next_b, all_b, close_b):
            row1.addWidget(w)
        row1.setStretch(3, 1)

        self.replace_row = QWidget()
        row2 = QHBoxLayout(self.replace_row)
        row2.setContentsMargins(0, 0, 0, 0)
        self.replace_edit = QLineEdit(placeholderText="Replace")
        rep_b = QToolButton(text="Replace")
        rep_all_b = QToolButton(text="Replace All")
        spacer = QLabel("")
        spacer.setFixedWidth(self.regex.sizeHint().width() * 3 + 12)
        row2.addWidget(spacer)
        row2.addWidget(self.replace_edit, 1)
        row2.addWidget(rep_b)
        row2.addWidget(rep_all_b)

        lay.addLayout(row1)
        lay.addWidget(self.replace_row)

        self.find_edit.textChanged.connect(self.highlight_all)
        self.find_edit.returnPressed.connect(lambda: self.find(forward=True))
        self.replace_edit.returnPressed.connect(self.replace_one)
        for t in (self.regex, self.case, self.word):
            t.toggled.connect(self.highlight_all)
        prev_b.clicked.connect(lambda: self.find(forward=False))
        next_b.clicked.connect(lambda: self.find(forward=True))
        all_b.clicked.connect(self.select_all_matches)
        rep_b.clicked.connect(self.replace_one)
        rep_all_b.clicked.connect(self.replace_all)
        close_b.clicked.connect(self.close_bar)

    def _toggle(self, text, tip):
        b = QToolButton(text=text)
        b.setCheckable(True)
        b.setToolTip(tip)
        return b

    # ----------------------------------------------------------------
    def open(self, replace=False):
        ed = self.get_editor()
        self.replace_row.setVisible(replace)
        self.show()
        if ed and ed.textCursor().hasSelection() and "\u2029" not in ed.textCursor().selectedText():
            self.find_edit.setText(ed.textCursor().selectedText())
        self.find_edit.setFocus()
        self.find_edit.selectAll()
        self.highlight_all()

    def close_bar(self):
        ed = self.get_editor()
        if ed:
            ed.find_selections = []
            ed._refresh_extra()
            ed.setFocus()
        self.hide()
        self.closed.emit()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close_bar()
            return
        super().keyPressEvent(e)

    def _pattern(self):
        q = self.find_edit.text()
        if not q:
            return None
        pat = q if self.regex.isChecked() else re.escape(q)
        if self.word.isChecked():
            pat = rf"\b{pat}\b"
        flags = 0 if self.case.isChecked() else re.IGNORECASE
        try:
            return re.compile(pat, flags | re.MULTILINE)
        except re.error:
            return None

    def _matches(self, ed):
        pat = self._pattern()
        if not pat:
            return []
        return [(m.start(), m.end()) for m in pat.finditer(ed.toPlainText()) if m.end() > m.start()][:20000]

    def highlight_all(self, *_):
        ed = self.get_editor()
        if not ed:
            return
        ms = self._matches(ed)
        cursors = []
        for s, e in ms[:5000]:
            c = QTextCursor(ed.document())
            c.setPosition(s)
            c.setPosition(e, QTextCursor.MoveMode.KeepAnchor)
            cursors.append(c)
        ed.find_selections = cursors
        ed._refresh_extra()
        if self.find_edit.text() and self._pattern() is None:
            self.count.setText("bad regex")
        else:
            self.count.setText(f"{len(ms)} match{'es' if len(ms) != 1 else ''}" if self.find_edit.text() else "")

    def find(self, forward=True):
        ed = self.get_editor()
        if not ed:
            return
        ms = self._matches(ed)
        if not ms:
            return
        c = ed.textCursor()
        pos = c.selectionEnd() if forward else c.selectionStart()
        if forward:
            nxt = next(((s, e) for s, e in ms if s >= pos), ms[0])
        else:
            nxt = next(((s, e) for s, e in reversed(ms) if e < pos or (e <= pos and s < c.selectionStart())), ms[-1])
        c.setPosition(nxt[0])
        c.setPosition(nxt[1], QTextCursor.MoveMode.KeepAnchor)
        ed.setTextCursor(c)
        ed.centerCursor()
        idx = ms.index(nxt) + 1
        self.count.setText(f"{idx} of {len(ms)}")

    def select_all_matches(self):
        # QPlainTextEdit has a single cursor; Find All highlights every match and selects the first.
        self.highlight_all()
        self.find(True)

    def _replacement(self, m):
        rep = self.replace_edit.text()
        if self.regex.isChecked():
            return m.expand(rep.replace("$", "\\"))
        return rep

    def replace_one(self):
        ed = self.get_editor()
        pat = self._pattern()
        if not ed or not pat:
            return
        c = ed.textCursor()
        sel = c.selectedText()
        m = pat.fullmatch(sel) if sel else None
        if m:
            c.insertText(self._replacement(m))
        self.find(True)
        self.highlight_all()

    def replace_all(self):
        ed = self.get_editor()
        pat = self._pattern()
        if not ed or not pat:
            return
        text = ed.toPlainText()
        new, n = pat.subn(self._replacement, text)
        if n:
            c = ed.textCursor()
            pos = c.position()
            c.beginEditBlock()
            c.select(QTextCursor.SelectionType.Document)
            c.insertText(new)
            c.endEditBlock()
            c.setPosition(min(pos, len(new)))
            ed.setTextCursor(c)
        self.highlight_all()
        self.count.setText(f"replaced {n}")

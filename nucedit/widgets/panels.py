"""Side panels: card reference browser, symbol outline, find-in-files results."""

from __future__ import annotations

import os
import re

from PyQt6.QtCore import QThread, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QSplitter, QTextBrowser, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                             QWidget)

from nucedit.languages import LANGUAGES
from nucedit.reference import render_html


class ReferencePanel(QWidget):
    """Searchable card reference with an HTML detail view."""

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.langs = [l for l in LANGUAGES if l.reference]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        top = QHBoxLayout()
        self.lang_box = QComboBox()
        for l in self.langs:
            self.lang_box.addItem(l.name, l.id)
        self.search = QLineEdit(placeholderText="Search cards…  (e.g. mat, set pop, SDEF, Tally)")
        top.addWidget(self.lang_box)
        top.addWidget(self.search, 1)
        lay.addLayout(top)
        split = QSplitter(Qt.Orientation.Vertical)
        self.list = QListWidget()
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.anchorClicked.connect(self._link)
        split.addWidget(self.list)
        split.addWidget(self.view)
        split.setSizes([160, 500])
        lay.addWidget(split, 1)
        self.search.textChanged.connect(self._fill)
        self.lang_box.currentIndexChanged.connect(lambda *_: self._fill())
        self.list.currentItemChanged.connect(self._show_item)
        self._current = None
        self._fill()

    def lang(self):
        lid = self.lang_box.currentData()
        return next(l for l in self.langs if l.id == lid)

    def set_language(self, lang):
        if lang and lang.reference:
            i = self.lang_box.findData(lang.id)
            if i >= 0 and i != self.lang_box.currentIndex():
                self.lang_box.setCurrentIndex(i)

    def _fill(self, *_):
        lang = self.lang()
        self.list.blockSignals(True)
        self.list.clear()
        for e in lang.search_reference(self.search.text()):
            it = QListWidgetItem(f"{e['key']}  —  {e['title']}")
            it.setData(Qt.ItemDataRole.UserRole, e)
            self.list.addItem(it)
        self.list.blockSignals(False)
        if self.list.count() and self.search.text():
            self.list.setCurrentRow(0)

    def _show_item(self, cur, _prev):
        if cur:
            self.show_entry(cur.data(Qt.ItemDataRole.UserRole))

    def show_entry(self, entry, option=None, context_html=None, lang=None):
        lang = lang or self.lang()
        self._current = (entry, option, context_html, lang)
        self.view.setHtml(render_html(entry, self.theme, option, context_html, lang.name))
        if option:
            self.view.find(option)
            self.view.moveCursor(self.view.textCursor().MoveOperation.StartOfLine)
            self.view.ensureCursorVisible()

    def show_lookup(self, lang, lookup):
        self.set_language(lang)
        self.show_entry(lookup.entry, lookup.option, lookup.context_html, lang)

    def apply_theme(self, theme):
        self.theme = theme
        if self._current:
            self.show_entry(*self._current)

    def _link(self, url: QUrl):
        s = url.toString()
        if s.startswith("ref:"):
            key = s[4:]
            lang = self._current[3] if self._current else self.lang()
            e = lang.reference.get(key)
            if e:
                self.show_entry(e, lang=lang)
        else:
            QDesktopServices.openUrl(url)


class SymbolPanel(QWidget):
    jump = pyqtSignal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        self.filter = QLineEdit(placeholderText="Filter symbols…")
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        lay.addWidget(self.filter)
        lay.addWidget(self.tree, 1)
        self.filter.textChanged.connect(self._apply_filter)
        self.tree.itemActivated.connect(self._activate)
        self.tree.itemClicked.connect(self._activate)
        self._symbols = []

    def set_symbols(self, symbols):
        self._symbols = symbols
        expanded = {self.tree.topLevelItem(i).text(0).split(" (")[0]
                    for i in range(self.tree.topLevelItemCount()) if not self.tree.topLevelItem(i).isExpanded()}
        self.tree.clear()
        groups = {}
        for s in symbols:
            groups.setdefault(s.kind, []).append(s)
        for kind, items in groups.items():
            top = QTreeWidgetItem([f"{kind} ({len(items)})"])
            self.tree.addTopLevelItem(top)
            for s in items:
                ch = QTreeWidgetItem([f"{s.name}" + (f"   {s.detail}" if s.detail else "")])
                ch.setData(0, Qt.ItemDataRole.UserRole, (s.line, s.col))
                ch.setToolTip(0, f"line {s.line + 1}")
                top.addChild(ch)
            top.setExpanded(kind not in expanded)
        self._apply_filter(self.filter.text())

    def _apply_filter(self, text):
        t = text.lower()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            vis = 0
            for j in range(top.childCount()):
                ch = top.child(j)
                hide = bool(t) and t not in ch.text(0).lower()
                ch.setHidden(hide)
                vis += not hide
            top.setHidden(vis == 0)

    def _activate(self, item, *_):
        d = item.data(0, Qt.ItemDataRole.UserRole)
        if d:
            self.jump.emit(*d)


class _SearchWorker(QThread):
    found = pyqtSignal(str, int, str)
    done = pyqtSignal(int, int)

    SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".idea"}
    SKIP_EXT = {".h5", ".png", ".jpg", ".pdf", ".gz", ".zip", ".so", ".o", ".exe", ".bin", ".npy", ".pyc"}

    def __init__(self, root, pattern):
        super().__init__()
        self.root, self.pattern = root, pattern
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        nfiles = nhits = 0
        for dirpath, dirnames, files in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d not in self.SKIP_DIRS and not d.startswith(".")]
            for fn in files:
                if self._stop:
                    return
                if os.path.splitext(fn)[1].lower() in self.SKIP_EXT:
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    if os.path.getsize(p) > 20_000_000:
                        continue
                    with open(p, "r", encoding="utf-8", errors="strict") as fh:
                        nfiles += 1
                        for i, line in enumerate(fh):
                            if self.pattern.search(line):
                                self.found.emit(p, i, line.rstrip("\n")[:200])
                                nhits += 1
                                if nhits > 5000:
                                    self.done.emit(nfiles, nhits)
                                    return
                except (UnicodeDecodeError, OSError):
                    continue
        self.done.emit(nfiles, nhits)


class FindInFilesPanel(QWidget):
    open_at = pyqtSignal(str, int)

    def __init__(self, get_root, parent=None):
        super().__init__(parent)
        self.get_root = get_root
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        row = QHBoxLayout()
        self.query = QLineEdit(placeholderText="Find in folder…")
        self.regex = QToolButton(text=".*", checkable=True)
        self.case = QToolButton(text="Aa", checkable=True)
        go = QToolButton(text="Search")
        row.addWidget(self.query, 1)
        row.addWidget(self.regex)
        row.addWidget(self.case)
        row.addWidget(go)
        lay.addLayout(row)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        lay.addWidget(self.tree, 1)
        go.clicked.connect(self.search)
        self.query.returnPressed.connect(self.search)
        self.tree.itemActivated.connect(self._act)
        self.tree.itemDoubleClicked.connect(self._act)
        self.worker = None
        self._file_items = {}

    def focus(self, text=""):
        if text:
            self.query.setText(text)
        self.query.setFocus()
        self.query.selectAll()

    def search(self):
        root = self.get_root()
        if not root:
            self.status.setText("Open a folder first (File ▸ Open Folder).")
            return
        q = self.query.text()
        if not q:
            return
        try:
            pat = re.compile(q if self.regex.isChecked() else re.escape(q), 0 if self.case.isChecked() else re.I)
        except re.error as e:
            self.status.setText(f"Bad regex: {e}")
            return
        if self.worker:
            self.worker.stop()
            self.worker.wait(500)
        self.tree.clear()
        self._file_items = {}
        self.status.setText(f"Searching {root} …")
        self.worker = _SearchWorker(root, pat)
        self.worker.found.connect(self._add)
        self.worker.done.connect(lambda nf, nh: self.status.setText(f"{nh} matches in {nf} files searched"))
        self.root = root
        self.worker.start()

    def _add(self, path, line, text):
        top = self._file_items.get(path)
        if top is None:
            top = QTreeWidgetItem([os.path.relpath(path, self.root)])
            top.setData(0, Qt.ItemDataRole.UserRole, (path, 0))
            self.tree.addTopLevelItem(top)
            top.setExpanded(True)
            self._file_items[path] = top
        ch = QTreeWidgetItem([f"{line + 1:>6}:  {text.strip()}"])
        ch.setData(0, Qt.ItemDataRole.UserRole, (path, line))
        top.addChild(ch)

    def _act(self, item, *_):
        d = item.data(0, Qt.ItemDataRole.UserRole)
        if d:
            self.open_at.emit(*d)

"""Output Inspector: parsed summary, interactive plot, data table and outline for output files."""

from __future__ import annotations

import csv
import html
import io

from PyQt6.QtCore import QThread, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser, QToolButton,
                             QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from nucedit.outputs.model import Dim
from nucedit.widgets.plot import PlotWidget


class _Worker(QThread):
    done = pyqtSignal(object, object, object)   # key, inspection, error

    def __init__(self, key, lang, text, path):
        super().__init__()
        self.key, self.lang, self.text, self.path = key, lang, text, path

    def run(self):
        try:
            ins = self.lang.inspect(self.text, self.path)
            self.done.emit(self.key, ins, None)
        except Exception as exc:   # parsing must never take the editor down
            import traceback
            traceback.print_exc()
            self.done.emit(self.key, None, exc)


class MultiPick(QWidget):
    """Filterable checkable list for multi-select dims (e.g. nuclides)."""
    changed = pyqtSignal()

    def __init__(self, dim: Dim, options, default):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        self.filter = QLineEdit(placeholderText=f"Filter {dim.name.lower()}…")
        self.list = QListWidget()
        self.list.setMaximumHeight(96)
        lay.addWidget(self.filter)
        lay.addWidget(self.list)
        self.set_options(options, default)
        self.filter.textChanged.connect(self._filter)
        self.list.itemChanged.connect(lambda *_: self.changed.emit())

    def set_options(self, options, default=None):
        """(Re)fill the list; default None → first six options checked."""
        self.list.blockSignals(True)
        self.list.clear()
        chosen = set(default if default is not None else list(options)[:6])
        for o in options:
            it = QListWidgetItem(str(o))
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if o in chosen else Qt.CheckState.Unchecked)
            self.list.addItem(it)
        # chosen items first
        self._sort()
        self.list.blockSignals(False)
        self.setVisible(bool(options))

    def _sort(self):
        items = [self.list.takeItem(0) for _ in range(self.list.count())]
        items.sort(key=lambda it: it.checkState() != Qt.CheckState.Checked)
        for it in items:
            self.list.addItem(it)

    def _filter(self, text):
        t = text.lower()
        for k in range(self.list.count()):
            it = self.list.item(k)
            it.setHidden(bool(t) and t not in it.text().lower())

    def value(self):
        return [self.list.item(k).text() for k in range(self.list.count())
                if self.list.item(k).checkState() == Qt.CheckState.Checked]


class OutputInspector(QWidget):
    jump = pyqtSignal(int)

    PLACEHOLDER = ("<div style='padding:14px'><b>Output Inspector</b><br><br>Open an output file to see its key results, "
                   "plots and data:<ul><li>Serpent <code>_res.m</code>, <code>_dep.m</code>, <code>_det.m</code>, "
                   "<code>_his.m</code></li><li>Serpent <code>.bumat</code></li><li>SOURCES-4C <code>tape6</code></li>"
                   "<li>MCNP output (<code>outp</code>, <code>*.o</code>)</li>"
                   "<li>SCALE output (<code>*.out</code>): KENO, TRITON, XSDRNPM, ORIGEN</li></ul></div>")

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.ins = None
        self.widgets = {}
        self._cache = {}       # (id(editor), revision) -> inspection
        self._worker = None
        self._editor = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)
        head = QHBoxLayout()
        self.title = QLabel("")
        f = self.title.font()
        f.setBold(True)
        self.title.setFont(f)
        self.refresh_btn = QToolButton(text="⟳")
        self.refresh_btn.setToolTip("Re-parse")
        head.addWidget(self.title, 1)
        head.addWidget(self.refresh_btn)
        lay.addLayout(head)

        split = QSplitter(Qt.Orientation.Vertical)
        self.summary = QTextBrowser()
        self.summary.setOpenLinks(False)
        self.summary.anchorClicked.connect(self._anchor)
        split.addWidget(self.summary)

        lower = QWidget()
        ll = QVBoxLayout(lower)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(4)
        self.dims_box = QWidget()
        self.dims_lay = QVBoxLayout(self.dims_box)
        self.dims_lay.setContentsMargins(0, 0, 0, 0)
        self.dims_lay.setSpacing(4)
        ll.addWidget(self.dims_box)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.plot = PlotWidget(theme)
        self.table = QTableWidget()
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        self.outline = QTreeWidget()
        self.outline.setHeaderLabels(["name", "value"])
        self.outline.setColumnWidth(0, 200)
        self.outline.itemActivated.connect(self._outline_jump)
        self.outline.itemClicked.connect(self._outline_jump)
        self.tabs.addTab(self.plot, "Plot")
        self.tabs.addTab(self.table, "Table")
        self.tabs.addTab(self.outline, "Outline")
        ll.addWidget(self.tabs, 1)
        btns = QHBoxLayout()
        self.csv_btn = QToolButton(text="Copy CSV")
        self.save_csv_btn = QToolButton(text="Save CSV…")
        self.png_btn = QToolButton(text="Save PNG…")
        for b in (self.csv_btn, self.save_csv_btn, self.png_btn):
            btns.addWidget(b)
        btns.addStretch(1)
        ll.addLayout(btns)
        split.addWidget(lower)
        split.setSizes([210, 520])
        lay.addWidget(split, 1)

        self.csv_btn.clicked.connect(self.copy_csv)
        self.save_csv_btn.clicked.connect(self.save_csv)
        self.png_btn.clicked.connect(self.save_png)
        self.refresh_btn.clicked.connect(lambda: self.request(self._editor, force=True))
        self.tabs.currentChanged.connect(lambda *_: self._refresh_views())
        self._replot = QTimer(self, singleShot=True, interval=120, timeout=self._refresh_views)
        self.show_placeholder()

    # ------------------------------------------------------------------ requests
    def show_placeholder(self):
        self.ins = None
        self.title.setText("OUTPUT INSPECTOR")
        self.summary.setHtml(self._css() + self.PLACEHOLDER)
        self._clear_dims()
        self.plot.set_data(None, "No output file selected")
        self.table.clear()
        self.table.setRowCount(0)
        self.outline.clear()

    def request(self, editor, force=False):
        self._editor = editor
        if editor is None or not getattr(editor.language, "is_output", False):
            self.show_placeholder()
            return
        key = (id(editor), editor.document().revision())
        if not force and key in self._cache:
            self._show(self._cache[key])
            return
        self.title.setText(f"Parsing {editor.display_name()} …")
        if self._worker is not None and self._worker.isRunning():
            self._worker.done.disconnect()
            self._worker.wait(50)
        self._worker = _Worker(key, editor.language, editor.toPlainText(), editor.path or "")
        self._worker.done.connect(self._finished)
        self._worker.start()

    def show_inspection(self, ins):
        """Show an inspection that does not come from a file (plots made by the Claude assistant)."""
        self._editor = None
        self._show(ins)

    def _finished(self, key, ins, err):
        if err is not None or ins is None:
            self.title.setText("Could not parse this file")
            self.summary.setHtml(self._css() + f"<p>Parser error: {html.escape(str(err))}</p>")
            return
        self._cache = {k: v for k, v in self._cache.items() if k[0] != key[0]}
        self._cache[key] = ins
        if self._editor is not None and key[0] == id(self._editor):
            self._show(ins)

    # ------------------------------------------------------------------ rendering
    def _css(self):
        t = self.theme
        return f"""<style>
          body {{ color:{t.foreground}; font-size:12px; }}
          table {{ border-collapse:collapse; width:100%; }}
          td {{ padding:3px 6px; border-bottom:1px solid {t.current_line}; vertical-align:top; }}
          td.k {{ color:{t.gutter_fg}; white-space:nowrap; }}
          td.v {{ color:{t.foreground}; font-weight:600; }}
          a {{ color:{t.foreground}; text-decoration:none; }}
          .warn {{ background:{t.formats['error'][3] if len(t.formats['error']) > 3 else t.selection}; padding:5px 8px;
                   border-left:3px solid {t.diff_mod}; margin:2px 0; }}
          .error {{ background:{t.formats['error'][3] if len(t.formats['error']) > 3 else t.selection}; padding:5px 8px;
                    border-left:3px solid {t.diff_del}; margin:2px 0; }}
          .info {{ background:{t.current_line}; padding:5px 8px; border-left:3px solid {t.accent}; margin:2px 0; }}
          code {{ color:{t.formats['type'][0]}; }}
        </style>"""

    def _show(self, ins):
        self.ins = ins
        self.title.setText(ins.kind.upper())
        parts = [self._css(), "<body>"]
        for lvl, text, line in ins.notes[:12]:
            link = f"<a href='line:{line}'>{html.escape(text)}</a>" if line is not None else html.escape(text)
            parts.append(f"<div class='{lvl}'>{link}</div>")
        parts.append("<table>")
        for label, val, line in ins.summary:
            v = html.escape(str(val))
            if line is not None:
                v = f"<a href='line:{line}'>{v}</a>"
            parts.append(f"<tr><td class='k'>{html.escape(label)}</td><td class='v'>{v}</td></tr>")
        parts.append("</table></body>")
        self.summary.setHtml("".join(parts))
        self._build_dims(ins)
        self._fill_outline(ins)
        self._refresh_views()

    def _clear_dims(self):
        while self.dims_lay.count():
            it = self.dims_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
            elif it.layout():
                lay = it.layout()
                while lay.count():
                    w2 = lay.takeAt(0).widget()
                    if w2:
                        w2.deleteLater()
        self.widgets = {}

    def _build_dims(self, ins):
        self._clear_dims()
        row = QHBoxLayout()
        row.setSpacing(6)
        multis = []
        for d in ins.dims:
            opts = d.options(self.selection()) if callable(d.options) else d.options
            if d.multi:
                w = MultiPick(d, opts, d.default)
                w.changed.connect(self._replot.start)
                multis.append((d, w))
            else:
                lab = QLabel(d.name)
                lab.setStyleSheet(f"color:{self.theme.gutter_fg};")
                cb = QComboBox()
                cb.addItems([str(o) for o in opts])
                if d.default is not None and str(d.default) in [str(o) for o in opts]:
                    cb.setCurrentText(str(d.default))
                cb.currentIndexChanged.connect(lambda *_a, name=d.name: self._dim_changed(name))
                row.addWidget(lab)
                row.addWidget(cb)
                cb._label = lab
                lab.setVisible(bool(opts))
                cb.setVisible(bool(opts))
                w = cb
            self.widgets[d.name] = w
        row.addStretch(1)
        self.dims_lay.addLayout(row)
        for d, w in multis:
            self.dims_lay.addWidget(w)
        self._sync_dims(None)

    def _sync_dims(self, name):
        """Refresh options of dependent (callable) dims; hide selectors with nothing to choose."""
        if not self.ins:
            return
        for d in self.ins.dims:
            if not callable(d.options) or d.name == name:
                continue
            w = self.widgets.get(d.name)
            if w is None:
                continue
            opts = [str(o) for o in d.options(self.selection())]
            if d.multi:
                if [w.list.item(k).text() for k in range(w.list.count())] != opts:
                    w.set_options(opts, d.default)
                continue
            cur = w.currentText()
            if [w.itemText(k) for k in range(w.count())] != opts:
                w.blockSignals(True)
                w.clear()
                w.addItems(opts)
                if cur in opts:
                    w.setCurrentText(cur)
                elif d.default is not None and str(d.default) in opts:
                    w.setCurrentText(str(d.default))
                w.blockSignals(False)
            w.setVisible(bool(opts))
            if getattr(w, "_label", None) is not None:
                w._label.setVisible(bool(opts))

    def _dim_changed(self, name):
        self._sync_dims(name)
        self._replot.start()

    def selection(self):
        sel = {}
        for name, w in self.widgets.items():
            sel[name] = w.value() if isinstance(w, MultiPick) else w.currentText()
        return sel

    def _refresh_views(self):
        if not self.ins:
            return
        sel = self.selection()
        idx = self.tabs.currentIndex()
        if idx == 0 and self.ins.plot:
            try:
                pd = self.ins.plot(sel)
            except Exception as exc:
                pd = None
                print("[nucedit] plot error:", exc)
            self.plot.set_data(pd, "Nothing to plot for this selection")
        elif idx == 1 and self.ins.table:
            headers, rows = self._table_data()
            self.table.clear()
            self.table.setColumnCount(len(headers))
            self.table.setHorizontalHeaderLabels([str(h) for h in headers])
            self.table.setRowCount(min(len(rows), 20000))
            for r, row in enumerate(rows[:20000]):
                for c, v in enumerate(row):
                    txt = f"{v:.6g}" if isinstance(v, float) else str(v)
                    self.table.setItem(r, c, QTableWidgetItem(txt))
            self.table.resizeColumnsToContents()

    def _fill_outline(self, ins):
        self.outline.clear()
        for group, items in ins.outline.items():
            if not items:
                continue
            top = QTreeWidgetItem([f"{group} ({len(items)})", ""])
            self.outline.addTopLevelItem(top)
            for name, detail, line in items[:5000]:
                ch = QTreeWidgetItem([str(name), str(detail)])
                ch.setData(0, Qt.ItemDataRole.UserRole, line)
                top.addChild(ch)
            top.setExpanded(len(items) < 40)

    # ------------------------------------------------------------------ actions
    def _anchor(self, url: QUrl):
        s = url.toString()
        if s.startswith("line:"):
            self.jump.emit(int(s[5:]))

    def _outline_jump(self, item, *_):
        line = item.data(0, Qt.ItemDataRole.UserRole)
        if line is not None:
            self.jump.emit(int(line))

    def _table_data(self):
        if not self.ins or not self.ins.table:
            return [], []
        try:
            return self.ins.table(self.selection())
        except Exception as exc:
            print("[nucedit] table error:", exc)
            return [], []

    def _csv_text(self):
        headers, rows = self._table_data()
        buf = io.StringIO()
        w = csv.writer(buf)
        if headers:
            w.writerow(headers)
        w.writerows(rows)
        return buf.getvalue()

    def copy_csv(self):
        QGuiApplication.clipboard().setText(self._csv_text())

    def save_csv(self):
        p, _ = QFileDialog.getSaveFileName(self, "Save CSV", "data.csv", "CSV (*.csv)")
        if p:
            with open(p, "w", newline="") as fh:
                fh.write(self._csv_text())

    def save_png(self):
        p, _ = QFileDialog.getSaveFileName(self, "Save plot", "plot.png", "PNG (*.png)")
        if p:
            self.plot.grab().save(p)

    def apply_theme(self, theme):
        self.theme = theme
        self.plot.set_theme(theme)
        if self.ins:
            self._show(self.ins)
        else:
            self.show_placeholder()

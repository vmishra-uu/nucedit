"""NucEdit main window."""

from __future__ import annotations

import os
import sys
from functools import partial

from PyQt6.QtCore import QDir, QFileSystemWatcher, QSettings, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QFileSystemModel, QFont, QIcon, QKeySequence
from PyQt6.QtWidgets import (QApplication, QDialog, QDockWidget, QFileDialog, QInputDialog, QLabel, QMainWindow,
                             QMenu, QMessageBox, QTabWidget, QToolButton, QTreeView, QVBoxLayout, QWidget)

from nucedit import APP_NAME, __version__
from nucedit import editor as editor_mod
from nucedit.editor import CodeEditor
from nucedit.icons import FileIcons, app_icon, badge_icon
from nucedit.languages import BY_ID, LANGUAGES, detect, reload_reference
from nucedit.reference import USER_REF_DIR
from nucedit.templates import TEMPLATES
from nucedit.themes import DEFAULT_THEME, THEMES, app_stylesheet
from nucedit.widgets.findbar import FindBar
from nucedit.widgets.palette import PaletteItem, QuickPanel, fuzzy_score
from nucedit.widgets.inspector import OutputInspector
from nucedit.widgets.panels import FindInFilesPanel, ReferencePanel, SymbolPanel

IS_MAC = sys.platform == "darwin"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("nucedit", "NucEdit")
        self.theme = THEMES.get(self.settings.value("theme", DEFAULT_THEME), THEMES[DEFAULT_THEME])
        self.font_size = int(self.settings.value("font_size", 13))
        self.root_folder = None
        self.actions = {}  # name -> QAction (for command palette)
        BY_ID["mcnp"].column_limit = int(self.settings.value("mcnp_limit", 80))
        BY_ID["scale"].version_setting = str(self.settings.value("scale_version", "auto"))
        b = lambda k, d: str(self.settings.value(k, d)).lower() == "true"
        CodeEditor.opt_minimap = b("minimap", True)
        CodeEditor.opt_indent_guides = b("indent_guides", True)
        CodeEditor.opt_phase_caret = b("phase_caret", True)
        CodeEditor.opt_change_markers = b("change_markers", True)
        CodeEditor.opt_line_spacing = int(self.settings.value("line_spacing", 115))
        editor_mod.PREFERRED_FAMILY = self.settings.value("font_family", None) or None
        self._zen = False
        self.setWindowIcon(app_icon())

        self.setWindowTitle(APP_NAME)
        self.resize(1400, 880)
        self.setAcceptDrops(True)

        # --- central: tabs + find bar
        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.setIconSize(self.tabs.iconSize())
        self.tabs.setElideMode(Qt.TextElideMode.ElideMiddle)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.findbar = FindBar(self.editor)
        self.findbar.hide()
        lay.addWidget(self.tabs, 1)
        lay.addWidget(self.findbar)
        self.setCentralWidget(central)

        # --- docks
        self.fs_model = QFileSystemModel()
        self.fs_model.setRootPath(QDir.homePath())
        self.tree = QTreeView()
        self.tree.setModel(self.fs_model)
        for c in (1, 2, 3):
            self.tree.hideColumn(c)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setAnimated(True)
        self.tree.setIconSize(self.tree.iconSize() * 1)
        self.tree.doubleClicked.connect(self._tree_open)
        self.tree.activated.connect(self._tree_open)
        self.folder_dock = self._dock("FOLDERS", self.tree, Qt.DockWidgetArea.LeftDockWidgetArea)

        self.symbols = SymbolPanel()
        self.symbols.jump.connect(lambda l, c: self.editor() and self.editor().goto_line(l, c))
        self.symbol_dock = self._dock("SYMBOLS", self.symbols, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.tabifyDockWidget(self.folder_dock, self.symbol_dock)
        self.folder_dock.raise_()

        self.reference = ReferencePanel(self.theme)
        self.ref_dock = self._dock("CARD REFERENCE", self.reference, Qt.DockWidgetArea.RightDockWidgetArea)

        self.inspector = OutputInspector(self.theme)
        self.inspector.jump.connect(lambda l: self.editor() and self.editor().goto_line(l))
        self.insp_dock = self._dock("OUTPUT INSPECTOR", self.inspector, Qt.DockWidgetArea.RightDockWidgetArea)
        self.tabifyDockWidget(self.ref_dock, self.insp_dock)
        self.ref_dock.raise_()
        self.inspect_timer = QTimer(self, singleShot=True, interval=1800, timeout=self._inspect_current)

        from nucedit.widgets.assistant import AssistantPanel
        self.assistant = AssistantPanel(self, self.theme)
        self.ai_dock = self._dock("CLAUDE", self.assistant, Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.ai_dock, Qt.Orientation.Horizontal)  # own column
        self.ai_dock.hide()

        from nucedit.widgets.runpanel import JobsPanel, RunController
        self.runs = RunController(self)
        self.jobs_panel = JobsPanel(self.runs)
        self.jobs_dock = self._dock("JOBS", self.jobs_panel, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.jobs_dock.hide()

        self.fif = FindInFilesPanel(lambda: self.root_folder)
        self.fif.open_at.connect(self.open_file_at)
        self.fif_dock = self._dock("FIND IN FILES", self.fif, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.fif_dock.hide()

        # --- status bar
        self.pos_label = QLabel("")
        self.sel_label = QLabel("")
        self.lang_button = QToolButton()
        self.lang_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.lang_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        lang_menu = QMenu(self)
        for lang in LANGUAGES:
            lang_menu.addAction(lang.name, partial(self.set_syntax, lang.id))
        self.lang_button.setMenu(lang_menu)
        self.statusBar().addWidget(self.pos_label)
        self.statusBar().addWidget(self.sel_label)
        self.statusBar().addPermanentWidget(QLabel("Spaces: 4"))
        self.statusBar().addPermanentWidget(self.lang_button)

        # --- timers & watcher
        self.symbol_timer = QTimer(self, singleShot=True, interval=500, timeout=self.refresh_symbols)
        self.words_timer = QTimer(self, singleShot=True, interval=1500, timeout=self._refresh_words)
        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(self._file_changed_on_disk)

        self._build_menus()
        self.apply_theme(self.theme)
        self._restore_session()
        if self.tabs.count() == 0:
            self.new_file()

    # ================================================================ helpers
    def _dock(self, title, widget, area):
        d = QDockWidget(title, self)
        d.setObjectName(title)
        d.setWidget(widget)
        d.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable | QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.addDockWidget(area, d)
        return d

    def editor(self) -> CodeEditor | None:
        w = self.tabs.currentWidget()
        return w if isinstance(w, CodeEditor) else None

    def editors(self):
        return [self.tabs.widget(i) for i in range(self.tabs.count())]

    def _act(self, menu, name, slot, shortcut=None, checkable=False, checked=False):
        a = QAction(name, self)
        if shortcut:
            if isinstance(shortcut, (list, tuple)):
                a.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                a.setShortcut(QKeySequence(shortcut))
        a.setCheckable(checkable)
        if checkable:
            a.setChecked(checked)
            a.toggled.connect(slot)
        else:
            a.triggered.connect(lambda *_: slot())
        menu.addAction(a)
        self.actions[f"{menu.title().replace('&', '')}: {name.replace('&', '')}"] = a
        return a

    def _ed(self, method, *args):
        def f():
            ed = self.editor()
            if ed:
                getattr(ed, method)(*args)
        return f

    def _focus(self, method):
        """Standard edit actions apply to whichever text widget has focus."""
        def f():
            w = QApplication.focusWidget()
            if w is not None and hasattr(w, method):
                getattr(w, method)()
            elif self.editor():
                getattr(self.editor(), method)()
        return f

    # ================================================================ menus
    def _build_menus(self):
        mb = self.menuBar()
        K = QKeySequence.StandardKey

        m = mb.addMenu("&File")
        self._act(m, "New File", self.new_file, K.New)
        tm = m.addMenu("New from Template")
        for name in TEMPLATES:
            a = tm.addAction(name, partial(self.new_from_template, name))
            self.actions[f"Template: {name}"] = a
        self._act(m, "Open File…", self.open_dialog, K.Open)
        self._act(m, "Open Folder…", self.open_folder_dialog, "Ctrl+Shift+O")
        self.recent_menu = m.addMenu("Open Recent")
        m.addSeparator()
        self._act(m, "Save", self.save, K.Save)
        self._act(m, "Save As…", self.save_as, K.SaveAs)
        self._act(m, "Save All", self.save_all, "Ctrl+Alt+S")
        m.addSeparator()
        self._act(m, "Reload from Disk", self.reload_current)
        self._act(m, "Close Tab", lambda: self.close_tab(self.tabs.currentIndex()), K.Close)
        self._act(m, "Quit", self.close, K.Quit)

        m = mb.addMenu("&Edit")
        self._act(m, "Undo", self._focus("undo"), K.Undo)
        self._act(m, "Redo", self._focus("redo"), K.Redo)
        m.addSeparator()
        self._act(m, "Cut", self._focus("cut"), K.Cut)
        self._act(m, "Copy", self._focus("copy"), K.Copy)
        self._act(m, "Paste", self._focus("paste"), K.Paste)
        self._act(m, "Select All", self._focus("selectAll"), K.SelectAll)
        m.addSeparator()
        self._act(m, "Toggle Comment", self._ed("toggle_comment"), "Ctrl+/")
        self._act(m, "Duplicate Line", self._ed("duplicate_line"), "Ctrl+Shift+D")
        self._act(m, "Delete Line", self._ed("delete_line"), "Ctrl+Shift+K")
        self._act(m, "Move Line Up", self._ed("move_lines", True), ["Ctrl+Meta+Up", "Alt+Up"] if IS_MAC else ["Ctrl+Shift+Up", "Alt+Up"])
        self._act(m, "Move Line Down", self._ed("move_lines", False), ["Ctrl+Meta+Down", "Alt+Down"] if IS_MAC else ["Ctrl+Shift+Down", "Alt+Down"])
        self._act(m, "Join Lines", self._ed("join_lines"), "Ctrl+J")
        self._act(m, "Select Line", self._ed("select_line"), "Ctrl+L")
        self._act(m, "Select Next Occurrence", self._ed("select_next_occurrence"), "Ctrl+D")
        self._act(m, "Indent", self._ed("indent", True), "Ctrl+]")
        self._act(m, "Unindent", self._ed("indent", False), "Ctrl+[")
        self._act(m, "Upper Case", self._ed("change_case", True), "Ctrl+K, Ctrl+U")
        self._act(m, "Lower Case", self._ed("change_case", False), "Ctrl+K, Ctrl+L")
        self._act(m, "Show Completions", self._ed("show_completions", True), "Alt+/")
        m.addSeparator()
        self._act(m, "Insert Material from Library…", self.insert_material, "Ctrl+Alt+M")
        self._act(m, "Insert Lattice Grid (Serpent lat card)", self.insert_lattice_grid)

        m = mb.addMenu("F&ind")
        self._act(m, "Find…", lambda: self.findbar.open(False), K.Find)
        self._act(m, "Replace…", lambda: self.findbar.open(True), "Ctrl+Alt+F" if IS_MAC else "Ctrl+H")
        self._act(m, "Find Next", lambda: self.findbar.find(True), ["F3", "Ctrl+G"] if IS_MAC else ["F3"])
        self._act(m, "Find Previous", lambda: self.findbar.find(False), ["Shift+F3", "Ctrl+Shift+G"] if IS_MAC else ["Shift+F3"])
        self._act(m, "Find in Files…", self.find_in_files, "Ctrl+Shift+F")
        m.addSeparator()
        self._act(m, "Go to Anything…", self.goto_anything, "Ctrl+P")
        self._act(m, "Go to Symbol…", self.goto_symbol, "Ctrl+R")
        self._act(m, "Go to Line…", self.goto_line, "Meta+G" if IS_MAC else "Ctrl+G")
        self._act(m, "Go to Definition", self.goto_definition, "F12")

        m = mb.addMenu("&View")
        self._act(m, "Command Palette…", self.command_palette, "Ctrl+Shift+P")
        m.addSeparator()
        self._act(m, "Toggle Sidebar", lambda: self._toggle_dock(self.folder_dock), "Ctrl+K, Ctrl+B")
        self._act(m, "Toggle Symbols", lambda: self._toggle_dock(self.symbol_dock))
        self._act(m, "Toggle Card Reference", lambda: self._toggle_dock(self.ref_dock), "Ctrl+Shift+R")
        self._act(m, "Toggle Find in Files Panel", lambda: self._toggle_dock(self.fif_dock))
        self._act(m, "Toggle Output Inspector", lambda: self._toggle_dock(self.insp_dock), "Ctrl+Shift+I")
        self._act(m, "Toggle Claude Assistant", self.toggle_assistant, "Ctrl+Shift+L")
        m.addSeparator()
        sm = m.addMenu("Syntax")
        for lang in LANGUAGES:
            a = sm.addAction(lang.name, partial(self.set_syntax, lang.id))
            self.actions[f"Set Syntax: {lang.name}"] = a
        self._act(m, "Select Theme…", self.pick_theme, "Ctrl+K, Ctrl+T")
        thm = m.addMenu("Theme")
        g = QActionGroup(self)
        groups = [("Dark", [n for n, t in THEMES.items() if t.dark and not t.original]),
                  ("Light", [n for n, t in THEMES.items() if not t.dark and not t.original]),
                  ("NucEdit originals", [n for n, t in THEMES.items() if t.original])]
        for gi, (title, names) in enumerate(groups):
            if gi:
                thm.addSeparator()
            sec = thm.addAction(title)
            sec.setEnabled(False)
            for name in names:
                a = thm.addAction(name, partial(self.set_theme, name))
                self._theme_actions = getattr(self, "_theme_actions", {})
                self._theme_actions[name] = a
                a.setCheckable(True)
                a.setChecked(name == self.theme.name)
                g.addAction(a)
                self.actions[f"Theme: {name}"] = a
        mm = m.addMenu("MCNP Line Limit")
        g2 = QActionGroup(self)
        for lim, lab in ((80, "80 columns (MCNP5/MCNPX)"), (128, "128 columns (MCNP6.2+)")):
            a = mm.addAction(lab, partial(self.set_mcnp_limit, lim))
            a.setCheckable(True)
            a.setChecked(BY_ID["mcnp"].column_limit == lim)
            g2.addAction(a)
            self.actions[f"MCNP line limit: {lab}"] = a
        sv = m.addMenu("SCALE Version")
        g4 = QActionGroup(self)
        for val, lab in (("auto", "Detect from the input (libraries, sequences)"), ("6.1", "SCALE 6.1"), ("6.3", "SCALE 6.3")):
            a = sv.addAction(lab, partial(self.set_scale_version, val))
            a.setCheckable(True)
            a.setChecked(BY_ID["scale"].version_setting == val)
            g4.addAction(a)
            self.actions[f"SCALE version: {lab}"] = a
        m.addSeparator()
        self.wrap_action = self._act(m, "Word Wrap", self.set_wrap, "Alt+Z", checkable=True,
                                     checked=self.settings.value("wrap", "false") == "true")
        self.inlay_action = self._act(m, "Inline Card Hints", self.set_inlays, checkable=True,
                                      checked=self.settings.value("inlays", "true") == "true")
        self.minimap_action = self._act(m, "Minimap", lambda on: self._set_opt("minimap", on), checkable=True,
                                        checked=CodeEditor.opt_minimap)
        self._act(m, "Indent Guides", lambda on: self._set_opt("indent_guides", on), checkable=True,
                  checked=CodeEditor.opt_indent_guides)
        self._act(m, "Animated Caret", lambda on: self._set_opt("phase_caret", on), checkable=True,
                  checked=CodeEditor.opt_phase_caret)
        self._act(m, "Change Markers in Gutter", lambda on: self._set_opt("change_markers", on), checkable=True,
                  checked=CodeEditor.opt_change_markers)
        ls = m.addMenu("Line Spacing")
        g3 = QActionGroup(self)
        for pct, lab in ((100, "Compact (100 %)"), (115, "Comfortable (115 %)"), (130, "Relaxed (130 %)")):
            a = ls.addAction(lab, partial(self.set_line_spacing, pct))
            a.setCheckable(True)
            a.setChecked(CodeEditor.opt_line_spacing == pct)
            g3.addAction(a)
            self.actions[f"Line spacing: {lab}"] = a
        self._act(m, "Font…", self.pick_font)
        self._act(m, "Distraction-Free Mode", self.toggle_zen, "Ctrl+Meta+Shift+F" if IS_MAC else "Shift+F11")
        m.addSeparator()
        self._act(m, "Zoom In", lambda: self.set_font_size(self.font_size + 1), [K.ZoomIn, "Ctrl+="])
        self._act(m, "Zoom Out", lambda: self.set_font_size(self.font_size - 1), K.ZoomOut)
        self._act(m, "Reset Zoom", lambda: self.set_font_size(13), "Ctrl+0")

        m = mb.addMenu("&Run")
        self._act(m, "Run Current File…", self.run_current, "Ctrl+B")
        self._act(m, "Run Again", self.run_again, "Ctrl+Shift+B")
        m.addSeparator()
        self._act(m, "Toggle Jobs Panel", lambda: self._toggle_dock(self.jobs_dock), "Ctrl+Shift+J")
        self._act(m, "Servers…", self.edit_servers)

        m = mb.addMenu("&Help")
        self._act(m, "Card Reference for Word at Cursor", self.lookup_at_cursor, "F1")
        self._act(m, "Search Card Reference…", self.search_reference, "Ctrl+Shift+F1" if not IS_MAC else "Ctrl+Alt+R")
        self._act(m, "Open User Reference Folder", self.open_user_ref_dir)
        self._act(m, "Reload User Reference Files", self.reload_reference)
        m.addSeparator()
        self._act(m, "Ask Claude…", self.toggle_assistant)
        self._act(m, "Ask Claude about Selection", self.ask_claude_selection)
        self._act(m, "Claude Assistant Settings…", lambda: self.assistant.open_settings())
        m.addSeparator()
        self._act(m, "Keyboard Shortcuts", self.show_shortcuts)
        self._act(m, f"About {APP_NAME}", self.about)

    # ================================================================ tabs/files
    def _wire(self, ed: CodeEditor):
        ed.dirtyChanged.connect(lambda *_: self._update_tab_title(ed))
        ed.statusChanged.connect(self._update_status)
        ed.languageChanged.connect(lambda *_: (self._update_status(), self.refresh_symbols()))
        ed.textChanged.connect(self.symbol_timer.start)
        ed.textChanged.connect(self.words_timer.start)
        ed.textChanged.connect(lambda e=ed: getattr(e.language, "is_output", False) and self.inspect_timer.start())
        ed.languageChanged.connect(lambda lang, e=ed: e is self.editor() and self._inspect_current(raise_dock=True))
        ed.definitionRequested.connect(self.goto_definition)
        ed.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        ed.customContextMenuRequested.connect(lambda pos, e=ed: self._editor_menu(e, pos))
        ed.show_inlays = self.inlay_action.isChecked()
        ed.set_wrap(self.wrap_action.isChecked())

    def _add_editor(self, ed: CodeEditor):
        self._wire(ed)
        ed.languageChanged.connect(lambda lang, e=ed: self._set_tab_icon(e))
        i = self.tabs.addTab(ed, ed.display_name())
        self._set_tab_icon(ed)
        self.tabs.setCurrentIndex(i)
        self._update_tab_title(ed)
        ed.setFocus()
        return ed

    def new_file(self, text="", lang_id=None):
        ed = CodeEditor(self.theme, self.font_size)
        if text:
            ed.setPlainText(text)
        ed.set_language(BY_ID[lang_id] if lang_id else BY_ID["plain"])
        return self._add_editor(ed)

    def new_from_template(self, name):
        lang_id, text = TEMPLATES[name]
        ed = self.new_file(text, lang_id)
        ed.document().setModified(True)

    def find_open(self, path):
        ap = os.path.abspath(path)
        for i, ed in enumerate(self.editors()):
            if ed.path == ap:
                return i
        return -1

    def open_file(self, path, quiet=False):
        if os.path.isdir(path):
            self.set_root_folder(path)
            return None
        i = self.find_open(path)
        if i >= 0:
            self.tabs.setCurrentIndex(i)
            return self.tabs.widget(i)
        try:
            if os.path.getsize(path) > 200_000_000:
                raise OSError("file is larger than 200 MB")
            ed = CodeEditor(self.theme, self.font_size)
            ed.load(path)
        except Exception as exc:
            if not quiet:
                QMessageBox.warning(self, APP_NAME, f"Could not open {path}:\n{exc}")
            return None
        # replace a pristine untitled tab
        cur = self.editor()
        if cur and cur.path is None and not cur.document().isModified() and not cur.toPlainText() and self.tabs.count() == 1:
            self.tabs.removeTab(0)
        self._add_editor(ed)
        self.watcher.addPath(ed.path)
        self._add_recent(ed.path)
        return ed

    def open_external(self, paths):
        """Files handed over by the OS (Finder, Explorer) or a second launch; also brings the window forward."""
        for p in paths:
            if os.path.exists(p):
                self.open_file(p)
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def open_file_at(self, path, line):
        ed = self.open_file(path)
        if ed:
            ed.goto_line(line)

    def open_dialog(self):
        start = self.root_folder or os.path.dirname(self.editor().path) if self.editor() and self.editor().path else (self.root_folder or QDir.homePath())
        paths, _ = QFileDialog.getOpenFileNames(self, "Open File", start)
        for p in paths:
            self.open_file(p)

    def open_folder_dialog(self):
        d = QFileDialog.getExistingDirectory(self, "Open Folder", self.root_folder or QDir.homePath())
        if d:
            self.set_root_folder(d)

    def set_root_folder(self, d):
        self.root_folder = os.path.abspath(d)
        self.fs_model.setRootPath(self.root_folder)
        self.tree.setRootIndex(self.fs_model.index(self.root_folder))
        self.folder_dock.setWindowTitle(f"FOLDERS  ·  {os.path.basename(self.root_folder).upper()}")
        self.folder_dock.show()
        self.folder_dock.raise_()
        self._file_index = None

    def _tree_open(self, idx):
        p = self.fs_model.filePath(idx)
        if os.path.isfile(p):
            self.open_file(p)

    def save(self, ed=None):
        ed = ed or self.editor()
        if not ed:
            return False
        if not ed.path:
            return self.save_as(ed)
        try:
            self.watcher.removePath(ed.path)
            ed.save()
            self.watcher.addPath(ed.path)
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, f"Could not save:\n{exc}")
            return False
        self._update_tab_title(ed)
        self.statusBar().showMessage(f"Saved {ed.path}", 3000)
        return True

    def save_as(self, ed=None):
        ed = ed or self.editor()
        if not ed:
            return False
        start = ed.path or os.path.join(self.root_folder or QDir.homePath(), ed.display_name())
        p, _ = QFileDialog.getSaveFileName(self, "Save As", start)
        if not p:
            return False
        if ed.path:
            self.watcher.removePath(ed.path)
        ed.save(p)
        self.watcher.addPath(ed.path)
        self._add_recent(ed.path)
        self._update_tab_title(ed)
        return True

    def save_all(self):
        for ed in self.editors():
            if ed.document().isModified():
                self.save(ed)

    def reload_current(self):
        ed = self.editor()
        if ed and ed.path:
            c = ed.textCursor().position()
            ed.load(ed.path)
            cur = ed.textCursor()
            cur.setPosition(min(c, len(ed.toPlainText())))
            ed.setTextCursor(cur)

    def close_tab(self, i):
        if i < 0:
            return True
        ed = self.tabs.widget(i)
        if ed.document().isModified():
            self.tabs.setCurrentIndex(i)
            r = QMessageBox.question(self, APP_NAME, f"Save changes to {ed.display_name()}?",
                                     QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
            if r == QMessageBox.StandardButton.Cancel:
                return False
            if r == QMessageBox.StandardButton.Save and not self.save(ed):
                return False
        if ed.path:
            self.watcher.removePath(ed.path)
        self.tabs.removeTab(i)
        ed.deleteLater()
        if self.tabs.count() == 0:
            self.new_file()
        return True

    def _set_tab_icon(self, ed):
        i = self.tabs.indexOf(ed)
        if i >= 0:
            self.tabs.setTabIcon(i, badge_icon(ed.language.id))
        if ed is self.editor():
            self.lang_button.setIcon(badge_icon(ed.language.id))

    def _update_tab_title(self, ed):
        i = self.tabs.indexOf(ed)
        if i < 0:
            return
        name = ed.display_name()
        self.tabs.setTabText(i, ("● " if ed.document().isModified() else "") + name)
        self.tabs.setTabToolTip(i, ed.path or name)
        if ed is self.editor():
            self.setWindowTitle(f"{name} — {APP_NAME}")

    def _tab_changed(self, i):
        ed = self.editor()
        if not ed:
            return
        self._update_tab_title(ed)
        self._update_status()
        self.refresh_symbols()
        self.reference.set_language(ed.language)
        self.findbar.highlight_all() if self.findbar.isVisible() else None
        self._inspect_current(raise_dock=True)

    def _file_changed_on_disk(self, path):
        i = self.find_open(path)
        if i < 0 or not os.path.exists(path):
            return
        ed = self.tabs.widget(i)
        try:
            mt = os.path.getmtime(path)
        except OSError:
            return
        if ed.mtime and abs(mt - ed.mtime) < 1e-6:
            return
        if not ed.document().isModified():
            pos = ed.textCursor().position()
            ed.load(path)
            c = ed.textCursor()
            c.setPosition(min(pos, len(ed.toPlainText())))
            ed.setTextCursor(c)
            self.statusBar().showMessage(f"Reloaded {os.path.basename(path)} (changed on disk)", 4000)
        else:
            r = QMessageBox.question(self, APP_NAME, f"{os.path.basename(path)} changed on disk. Reload and lose your edits?")
            if r == QMessageBox.StandardButton.Yes:
                ed.load(path)
            else:
                ed.mtime = mt
        if path not in self.watcher.files():
            self.watcher.addPath(path)

    def _add_recent(self, path):
        rec = [p for p in (self.settings.value("recent", []) or []) if p != path]
        rec.insert(0, path)
        self.settings.setValue("recent", rec[:15])
        self._fill_recent()

    def _fill_recent(self):
        self.recent_menu.clear()
        for p in self.settings.value("recent", []) or []:
            self.recent_menu.addAction(p, partial(self.open_file, p))

    # ================================================================ status
    def _update_status(self):
        ed = self.editor()
        if not ed:
            return
        c = ed.textCursor()
        col = c.positionInBlock() + 1
        txt = f"Line {c.blockNumber() + 1}, Column {col}"
        if ed.language.id == "mcnp":
            lim = BY_ID["mcnp"].column_limit
            ln = len(c.block().text())
            if ln > lim:
                txt += f"   ⚠ line is {ln} chars (> {lim})"
        self.pos_label.setText(txt)
        sel = c.selectedText()
        self.sel_label.setText(f"{len(sel)} characters selected" if sel else "")
        name = ed.language.name
        if ed.language.id == "scale":
            v = ed.language.effective_version(ed.toPlainText())
            auto = ed.language.version_setting == "auto"
            name += f" {v}" + (" (detected)" if auto else "") if v else " (version not detected)"
        self.lang_button.setText(name)
        self.lang_button.setIcon(badge_icon(ed.language.id))

    # ================================================================ symbols
    def refresh_symbols(self):
        ed = self.editor()
        if not ed:
            return
        try:
            syms = ed.language.symbols(ed.toPlainText())
        except Exception as exc:
            print("[nucedit] symbol error:", exc)
            syms = []
        self.symbols.set_symbols(syms)

    def _refresh_words(self):
        ed = self.editor()
        if ed:
            ed.refresh_document_words()

    # ================================================================ lookup / navigation
    def lookup_at_cursor(self):
        ed = self.editor()
        if not ed:
            return
        lk = ed.lookup_at_cursor()
        self.ref_dock.show()
        self.ref_dock.raise_()
        if lk and lk.entry:
            self.reference.show_lookup(ed.language, lk)
        else:
            self.reference.set_language(ed.language)
            c = ed.textCursor()
            c.select(c.SelectionType.WordUnderCursor)
            self.reference.search.setText(c.selectedText())
            self.statusBar().showMessage("No card found at cursor — showing search results", 3000)

    def search_reference(self):
        ed = self.editor()
        lang = ed.language if ed and ed.language.reference else BY_ID["serpent"]

        def provider(q):
            items = []
            for e in lang.search_reference(""):
                s = fuzzy_score(q, e["key"] + " " + e["title"])
                if s is not None:
                    items.append((s, PaletteItem(e["key"], e["title"], payload=e)))
            items.sort(key=lambda x: -x[0])
            return [i for _, i in items]

        it = QuickPanel(self, self.theme, f"Search {lang.name} cards…", provider).run()
        if it and it.payload:
            self.ref_dock.show()
            self.reference.set_language(lang)
            self.reference.show_entry(it.payload, lang=lang)

    def goto_definition(self):
        ed = self.editor()
        if not ed:
            return
        c = ed.textCursor()
        try:
            s = ed.language.definition(ed.document(), c.blockNumber(), c.positionInBlock())
        except Exception as exc:
            print("[nucedit] definition error:", exc)
            s = None
        if s:
            self._jump_history = (ed, c.position())
            ed.goto_line(s.line, s.col)
            self.statusBar().showMessage(f"{s.kind} {s.name} — line {s.line + 1}", 3000)
        else:
            self.statusBar().showMessage("No definition found", 2000)

    def goto_line(self):
        ed = self.editor()
        if not ed:
            return
        n, ok = QInputDialog.getInt(self, "Go to Line", "Line:", ed.textCursor().blockNumber() + 1, 1, ed.blockCount())
        if ok:
            ed.goto_line(n - 1)

    def _symbol_items(self, ed, q):
        out = []
        for s in ed.language.symbols(ed.toPlainText()):
            sc = fuzzy_score(q, f"{s.name} {s.kind} {s.detail}")
            if sc is not None:
                out.append((sc, PaletteItem(f"{s.name}", f"{s.kind} · line {s.line + 1}  {s.detail}", payload=s)))
        out.sort(key=lambda x: -x[0])
        return [i for _, i in out]

    def goto_symbol(self):
        ed = self.editor()
        if not ed:
            return
        start = ed.textCursor().position()
        prev = lambda it: it and it.payload and ed.goto_line(it.payload.line)
        it = QuickPanel(self, self.theme, "Go to symbol (material, surface, cell, universe, tally…)",
                        lambda q: self._symbol_items(ed, q), on_preview=prev).run()
        if it and it.payload:
            ed.goto_line(it.payload.line, it.payload.col)
        else:
            c = ed.textCursor()
            c.setPosition(start)
            ed.setTextCursor(c)
            ed.centerCursor()

    def _files_in_root(self):
        if getattr(self, "_file_index", None) is not None:
            return self._file_index
        files = []
        if self.root_folder:
            for dp, dn, fn in os.walk(self.root_folder):
                dn[:] = [d for d in dn if not d.startswith(".") and d not in ("__pycache__", "node_modules")]
                for f in fn:
                    files.append(os.path.join(dp, f))
                if len(files) > 50000:
                    break
        self._file_index = files
        return files

    def goto_anything(self):
        ed = self.editor()

        def provider(q):
            if q.startswith(":") and ed:
                try:
                    n = int(q[1:])
                    return [PaletteItem(f"Go to line {n}", payload=("line", n))]
                except ValueError:
                    return []
            if q.startswith("@") and ed:
                return self._symbol_items(ed, q[1:])
            if q.startswith("?"):
                lang = ed.language if ed and ed.language.reference else BY_ID["serpent"]
                return [PaletteItem(e["key"], e["title"], payload=("ref", e)) for e in lang.search_reference(q[1:])]
            items = []
            seen = set()
            for e2 in self.editors():
                if e2.path:
                    seen.add(e2.path)
                    sc = fuzzy_score(q, os.path.basename(e2.path))
                    if sc is not None:
                        items.append((sc + 50, PaletteItem(os.path.basename(e2.path), "open · " + e2.path, payload=("file", e2.path))))
            for p in self._files_in_root():
                if p in seen:
                    continue
                rel = os.path.relpath(p, self.root_folder)
                sc = fuzzy_score(q, rel)
                if sc is not None:
                    items.append((sc, PaletteItem(os.path.basename(p), rel, payload=("file", p))))
            items.sort(key=lambda x: -x[0])
            return [i for _, i in items[:200]]

        it = QuickPanel(self, self.theme, "Go to file   (:line   @symbol   ?card)", provider).run()
        if not it or not it.payload:
            return
        if isinstance(it.payload, tuple):
            kind, val = it.payload
            if kind == "file":
                self.open_file(val)
            elif kind == "line" and ed:
                ed.goto_line(val - 1)
            elif kind == "ref":
                self.ref_dock.show()
                self.reference.show_entry(val, lang=ed.language if ed else None)
        else:
            ed.goto_line(it.payload.line, it.payload.col)

    def command_palette(self):
        def provider(q):
            items = []
            for name, a in self.actions.items():
                sc = fuzzy_score(q, name)
                if sc is not None and a.isEnabled():
                    items.append((sc, PaletteItem(name, a.shortcut().toString(QKeySequence.SequenceFormat.NativeText), payload=a)))
            items.sort(key=lambda x: -x[0])
            return [i for _, i in items]

        it = QuickPanel(self, self.theme, "Command palette", provider).run()
        if it and it.payload:
            a = it.payload
            if a.isCheckable():
                a.toggle()
            else:
                a.trigger()

    def find_in_files(self):
        self.fif_dock.show()
        self.fif_dock.raise_()
        ed = self.editor()
        sel = ed.textCursor().selectedText() if ed else ""
        self.fif.focus(sel if "\u2029" not in sel else "")

    # ================================================================ layout fixes
    def _fix_tabbars(self):
        """Qt sometimes leaves a stale dock tab bar visible after the window is resized; hide any that
        overlap a docked panel (real dock tab bars sit beside their docks, never on top)."""
        from PyQt6.QtWidgets import QTabBar
        docks = [d for d in self.findChildren(QDockWidget) if d.isVisible() and not d.isFloating()]
        for tb in self.findChildren(QTabBar):
            if tb.parent() is self and tb.isVisible() and any(tb.geometry().intersects(d.geometry()) for d in docks):
                tb.hide()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._fix_tabbars)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._fix_tabbars)

    # ================================================================ output inspector
    def _inspect_current(self, raise_dock=False):
        ed = self.editor()
        is_out = bool(ed and getattr(ed.language, "is_output", False))
        self.inspector.request(ed if is_out else None)
        if is_out and raise_dock:
            self.insp_dock.show()
            self.insp_dock.raise_()
            if not getattr(self, "_insp_sized", False) and self.insp_dock.width() < 480:
                self.resizeDocks([self.insp_dock], [min(600, max(480, self.width() // 3))], Qt.Orientation.Horizontal)
                self._insp_sized = True
            QTimer.singleShot(0, self._fix_tabbars)

    # ================================================================ running codes
    def _runnable_editor(self):
        ed = self.editor()
        if not ed:
            return None
        if not ed.path or ed.document().isModified():
            if not ed.path:
                QMessageBox.information(self, "Run", "Save the file first: the code runs on the saved file.")
            if not self.save(ed):
                return None
        if getattr(ed.language, "is_output", False):
            QMessageBox.information(self, "Run", f"{ed.display_name()} is an output file. Open the input deck to run it.")
            return None
        return ed

    def run_current(self):
        from nucedit.widgets.runpanel import RunDialog
        ed = self._runnable_editor()
        if not ed:
            return
        dlg = RunDialog(self.runs, ed.path, ed.language.id, ed.toPlainText(), self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.runs.start(dlg.result_job, dlg.result_profile)

    def run_again(self):
        from nucedit.widgets.runpanel import run_with_last
        ed = self._runnable_editor()
        if ed and not run_with_last(self.runs, ed.path, ed.language.id):
            self.run_current()

    def show_jobs(self, jid=None):
        self.jobs_dock.show()
        self.jobs_dock.raise_()
        if jid:
            self.jobs_panel.select_job(jid)

    def edit_servers(self):
        from nucedit.widgets.runpanel import ServersDialog
        ServersDialog(self.runs, self).exec()

    # ================================================================ Claude assistant
    def toggle_assistant(self):
        if self.ai_dock.isVisible() and self.assistant.input.hasFocus():
            self.ai_dock.hide()
            return
        first = str(self.settings.value("ai/dock_placed", "false")) != "true"
        if first or self.ai_dock.isFloating() or self.ai_dock.geometry().x() < 0:
            # first use, or a layout from an older version: give the chat its own column on the right
            self.ai_dock.setFloating(False)
            self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.ai_dock, Qt.Orientation.Horizontal)
            self.settings.setValue("ai/dock_placed", "true")
            first = True
        self.ai_dock.show()
        self.ai_dock.raise_()
        if first or self.ai_dock.width() < 300:
            self.resizeDocks([self.ai_dock], [min(460, max(380, self.width() // 4))], Qt.Orientation.Horizontal)
        self.assistant.input.setFocus()
        QTimer.singleShot(0, self._fix_tabbars)

    def ask_claude_selection(self):
        ed = self.editor()
        if not ed or not ed.textCursor().hasSelection():
            self.statusBar().showMessage("Select some text first", 3000)
            return
        self.toggle_assistant() if not self.ai_dock.isVisible() else self.ai_dock.raise_()
        self.assistant.ask_about_selection(ed)

    def show_assistant_plot(self, ins):
        self.inspector.show_inspection(ins)
        self.insp_dock.show()
        self.insp_dock.raise_()
        self.inspector.tabs.setCurrentIndex(0)

    def _editor_menu(self, ed, pos):
        menu = ed.createStandardContextMenu()
        menu.addSeparator()
        a = menu.addAction("Ask Claude about Selection", lambda: (self.tabs.setCurrentWidget(ed), self.ask_claude_selection()))
        a.setEnabled(ed.textCursor().hasSelection())
        menu.addAction("Ask Claude…", self.toggle_assistant)
        menu.exec(ed.mapToGlobal(pos))

    # ================================================================ generators
    def insert_material(self, key=None, replace_card=False, name=None, number=None):
        from nucedit.widgets.material_dialog import MaterialDialog
        ed = self.editor()
        if not ed:
            return
        lang = ed.language.id
        if lang not in ("serpent", "mcnp", "openmc_py", "scale"):
            QMessageBox.information(self, APP_NAME, "The material library generates Serpent, MCNP, OpenMC (Python) "
                                                    "or SCALE materials. Set the file's syntax first (View ▸ Syntax).")
            return
        dlg = MaterialDialog(self, lang, ed.toPlainText(), preselect=key, name=name, number=number)
        dlg.setStyleSheet(QApplication.instance().styleSheet())
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        text = dlg.text()
        c = ed.textCursor()
        c.beginEditBlock()
        if replace_card:
            c.movePosition(c.MoveOperation.StartOfBlock)
            c.movePosition(c.MoveOperation.EndOfBlock, c.MoveMode.KeepAnchor)
            c.insertText(text)
        elif c.block().text().strip():
            c.movePosition(c.MoveOperation.EndOfBlock)
            c.insertText("\n" + text)
        else:
            c.movePosition(c.MoveOperation.StartOfBlock)
            c.movePosition(c.MoveOperation.EndOfBlock, c.MoveMode.KeepAnchor)
            c.insertText(text)
        c.endEditBlock()
        ed.setTextCursor(c)
        ed.setFocus()

    def insert_lattice_grid(self):
        from nucedit.languages.serpent_complete import lattice_grid
        ed = self.editor()
        if not ed or ed.language.id != "serpent":
            return
        toks = ed.textCursor().block().text().split("%")[0].split()
        try:
            if toks[0] != "lat" or toks[2] not in ("1", "2", "3"):
                raise ValueError
            nx, ny = int(toks[5]), int(toks[6])
        except (IndexError, ValueError):
            self.statusBar().showMessage("Put the cursor on a 'lat NAME 1|2|3 X0 Y0 NX NY P' line", 4000)
            return
        unis = [s.name for s in ed.language.symbols(ed.toPlainText()) if s.kind == "universe" and s.name not in (toks[1], "0")]
        c = ed.textCursor()
        c.movePosition(c.MoveOperation.EndOfBlock)
        c.insertText("\n" + lattice_grid(int(toks[2]), nx, ny, unis[0] if unis else "U"))
        ed.setTextCursor(c)

    # ================================================================ view settings
    def _toggle_dock(self, d):
        d.setVisible(not d.isVisible())
        if d.isVisible():
            d.raise_()

    def set_syntax(self, lang_id):
        ed = self.editor()
        if ed:
            ed.set_language(BY_ID[lang_id])
            self.reference.set_language(ed.language)

    def set_theme(self, name):
        self.apply_theme(THEMES[name])
        self.settings.setValue("theme", name)
        a = getattr(self, "_theme_actions", {}).get(name)
        if a:
            a.setChecked(True)

    def apply_theme(self, theme):
        self.theme = theme
        QApplication.instance().setStyleSheet(app_stylesheet(theme))
        for ed in self.editors():
            ed.apply_theme(theme)
        self.reference.apply_theme(theme)
        self.inspector.apply_theme(theme)
        self.assistant.apply_theme(theme)
        self.fs_model.setIconProvider(FileIcons(theme.accent))
        self.tree.viewport().update()

    def pick_theme(self):
        original = self.theme.name

        def provider(q):
            items = []
            for name, t in THEMES.items():
                sc = fuzzy_score(q, name + " " + t.tagline)
                kind = ("dark" if t.dark else "light") + (f" · ✦ {t.tagline}" if t.original else "")
                if sc is not None:
                    items.append((sc, PaletteItem(name, kind + ("   ✓ current" if name == original else ""), payload=name)))
            items.sort(key=lambda x: -x[0] if q else 0)
            return [i for _, i in items]

        it = QuickPanel(self, self.theme, "Select theme (↑↓ to preview)", provider,
                        on_preview=lambda it: it and it.payload and self.apply_theme(THEMES[it.payload])).run()
        self.set_theme(it.payload if it and it.payload in THEMES else original)

    def _set_opt(self, key, on):
        setattr(CodeEditor, f"opt_{key}", on)
        self.settings.setValue(key, "true" if on else "false")
        for ed in self.editors():
            if key == "minimap":
                ed.set_minimap(on)
            elif key == "phase_caret":
                ed.setCursorWidth(0 if on else 2)
                (ed._caret_timer.start() if on and ed.hasFocus() else ed._caret_timer.stop())
            elif key == "change_markers":
                ed._compute_marks()
            ed.viewport().update()

    def set_line_spacing(self, pct):
        CodeEditor.opt_line_spacing = pct
        self.settings.setValue("line_spacing", pct)
        for ed in self.editors():
            ed.apply_line_spacing()

    def pick_font(self):
        from PyQt6.QtWidgets import QFontDialog
        ed = self.editor()
        cur = ed.font() if ed else editor_mod.mono_font(self.font_size)
        font, ok = QFontDialog.getFont(cur, self, "Editor font", QFontDialog.FontDialogOption.MonospacedFonts)
        if not ok:
            return
        editor_mod.PREFERRED_FAMILY = font.family()
        self.settings.setValue("font_family", font.family())
        self.font_size = font.pointSize()
        self.settings.setValue("font_size", self.font_size)
        for e2 in self.editors():
            f = QFont(font)
            e2.setFont(f)
            e2._update_gutter_width()
            e2._place_overlays()

    def toggle_zen(self):
        self._zen = not self._zen
        if self._zen:
            self._zen_state = self.saveState()
            for d in (self.folder_dock, self.symbol_dock, self.ref_dock, self.fif_dock):
                d.hide()
            self.statusBar().hide()
            self.menuBar().hide() if not IS_MAC else None
            self.tabs.tabBar().hide()
            self.showFullScreen()
            width = self.screen().geometry().width() if self.screen() else self.width()
            for ed in self.editors():
                ed.set_zen(True, width)
            self.statusBar().showMessage("Distraction-free mode — same shortcut to leave", 3000)
        else:
            self.showNormal()
            self.restoreState(self._zen_state)
            self.statusBar().show()
            self.menuBar().show()
            self.tabs.tabBar().show()
            for ed in self.editors():
                ed.set_zen(False)

    def set_font_size(self, size):
        self.font_size = max(6, min(40, size))
        for ed in self.editors():
            ed.set_font_size(self.font_size)
        self.settings.setValue("font_size", self.font_size)

    def set_wrap(self, on):
        for ed in self.editors():
            ed.set_wrap(on)
        self.settings.setValue("wrap", "true" if on else "false")

    def set_inlays(self, on):
        for ed in self.editors():
            ed.show_inlays = on
            ed.viewport().update()
        self.settings.setValue("inlays", "true" if on else "false")

    def set_mcnp_limit(self, lim):
        BY_ID["mcnp"].column_limit = lim
        self.settings.setValue("mcnp_limit", lim)
        for ed in self.editors():
            if ed.language.id == "mcnp":
                ed.set_language(ed.language)

    def set_scale_version(self, val):
        """Library / sequence checks, completion and hints follow this SCALE version."""
        BY_ID["scale"].version_setting = val
        self.settings.setValue("scale_version", val)
        for ed in self.editors():
            if ed.language.id == "scale":
                ed._inlay_cache = (None, {})
                ed.viewport().update()
        self._update_status()
        self.statusBar().showMessage("SCALE checks: " + ("auto-detect" if val == "auto" else f"SCALE {val}"), 3000)

    def open_user_ref_dir(self):
        USER_REF_DIR.mkdir(parents=True, exist_ok=True)
        example = USER_REF_DIR / "README.txt"
        if not example.exists():
            example.write_text(
                "Add or override card reference entries per language:\n"
                "  serpent.json  mcnp.json  openmc_py.json  openmc_xml.json  sources4c.json\n\n"
                "Each file is a JSON list of entries, e.g.\n"
                '[{"key": "set mycard", "title": "My option", "syntax": "set mycard X",\n'
                '  "summary": "What it does.", "params": [["X", "meaning"]],\n'
                '  "options": [["kw", "kw VALUE", "meaning"]], "example": "set mycard 1",\n'
                '  "url": "https://..."}]\n\n'
                "For Serpent, 'set' options use the key 'set <name>'. MCNP keys are upper-case mnemonics.\n"
                "Then use Help > Reload User Reference Files.\n")
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(USER_REF_DIR)))

    def reload_reference(self):
        reload_reference()
        self.reference._fill()
        self.statusBar().showMessage("Reference reloaded", 2000)

    def show_shortcuts(self):
        rows = []
        for name, a in sorted(self.actions.items()):
            sc = a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            if sc:
                rows.append(f"<tr><td>{name}</td><td style='padding-left:20px'><b>{sc}</b></td></tr>")
        extra = ("<tr><td>Hover a card / option</td><td style='padding-left:20px'><b>tooltip</b></td></tr>"
                 "<tr><td>Cmd/Ctrl + click</td><td style='padding-left:20px'><b>go to definition</b></td></tr>"
                 "<tr><td>Completion</td><td style='padding-left:20px'><b>type 2+ letters, Ctrl+Space or Alt+/</b></td></tr>"
                 "<tr><td>Snippet fields</td><td style='padding-left:20px'><b>Tab / Shift+Tab, Enter finishes, Esc leaves</b></td></tr>")
        QMessageBox.information(self, "Keyboard Shortcuts", "<table>" + extra + "".join(rows) + "</table>")

    def about(self):
        from nucedit.icons import app_icon_pixmap
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        pm = app_icon_pixmap(256)
        pm.setDevicePixelRatio(2.0)
        box.setIconPixmap(pm)
        box.setText(f"<b>{APP_NAME} {__version__}</b><br>Editor for Serpent 2, MCNP, OpenMC, SCALE and SOURCES-4C "
                    "inputs and outputs, with a built-in card reference.<br><br>Reference text is condensed from the "
                    "codes' manuals; always check your code version's documentation.<br><br>"
                    "Released under the MIT License. Built with PyQt6 (GPL v3) and Qt 6 (LGPL v3); "
                    "see THIRD-PARTY-NOTICES.md.<br><br>"
                    "Developed by Vaibhav Mishra with the help of Claude, an AI assistant by Anthropic.")
        box.exec()

    # ================================================================ session / events
    def _restore_session(self):
        geo = self.settings.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        st = self.settings.value("state")
        if st is not None:
            self.restoreState(st)
        root = self.settings.value("root")
        if root and os.path.isdir(root):
            self.set_root_folder(root)
        for p in self.settings.value("open_files", []) or []:
            if os.path.isfile(p):
                self.open_file(p, quiet=True)
        idx = int(self.settings.value("current", 0) or 0)
        if 0 <= idx < self.tabs.count():
            self.tabs.setCurrentIndex(idx)
        self._fill_recent()

    def closeEvent(self, e):
        for i in range(self.tabs.count() - 1, -1, -1):
            ed = self.tabs.widget(i)
            if ed.document().isModified():
                self.tabs.setCurrentIndex(i)
                r = QMessageBox.question(self, APP_NAME, f"Save changes to {ed.display_name()}?",
                                         QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
                if r == QMessageBox.StandardButton.Cancel or (r == QMessageBox.StandardButton.Save and not self.save(ed)):
                    e.ignore()
                    return
        if not self.runs.shutdown():
            e.ignore()
            return
        self.assistant.shutdown()
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("state", self.saveState())
        self.settings.setValue("open_files", [ed.path for ed in self.editors() if ed.path])
        self.settings.setValue("current", self.tabs.currentIndex())
        self.settings.setValue("root", self.root_folder or "")
        e.accept()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if p:
                self.open_file(p)


# --------------------------------------------------------------------------------------------------
# application entry point: single instance, Finder / Explorer "open with", login-shell environment
# --------------------------------------------------------------------------------------------------
class NucEditApp(QApplication):
    """QApplication that also accepts macOS Finder open requests (QFileOpenEvent)."""

    def __init__(self, argv):
        super().__init__(argv)
        self.window = None
        self.pending = []

    def event(self, e):
        from PyQt6.QtCore import QEvent
        if e.type() == QEvent.Type.FileOpen:
            path = e.file()
            if path:
                if self.window is not None:
                    self.window.open_external([path])
                else:
                    self.pending.append(path)
            return True
        return super().event(e)


def _server_name():
    import getpass
    try:
        user = getpass.getuser()
    except Exception:
        user = "user"
    return f"nucedit-{user}"


def _forward_to_running_instance(paths) -> bool:
    """If NucEdit is already running, hand it the paths and return True."""
    from PyQt6.QtNetwork import QLocalSocket
    sock = QLocalSocket()
    sock.connectToServer(_server_name())
    if not sock.waitForConnected(300):
        return False
    sock.write(("\n".join(paths) + "\n").encode("utf-8"))
    sock.flush()
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


def _start_instance_server(app):
    from PyQt6.QtNetwork import QLocalServer
    server = QLocalServer(app)
    name = _server_name()
    if not server.listen(name):
        QLocalServer.removeServer(name)        # stale socket left by a crash
        if not server.listen(name):
            return None

    def on_connection():
        conn = server.nextPendingConnection()
        if conn is None:
            return
        conn.waitForReadyRead(1000)
        data = bytes(conn.readAll()).decode("utf-8", "replace")
        conn.disconnectFromServer()
        paths = [p for p in data.split("\n") if p.strip()]
        if app.window is not None:
            app.window.open_external(paths)

    server.newConnection.connect(on_connection)
    return server


def _import_login_environment(keys=("SERPENT_DATA", "SERPENT_ACELIB", "OPENMC_CROSS_SECTIONS", "DATAPATH")):
    """Apps started from the Finder/Dock do not see variables set in ~/.zshrc; read them from a login shell."""
    if sys.platform != "darwin" or all(k in os.environ for k in keys):
        return

    def work():
        import subprocess
        shell = os.environ.get("SHELL", "/bin/zsh")
        try:
            out = subprocess.run([shell, "-ilc", "env"], capture_output=True, text=True, timeout=5).stdout
        except Exception:
            return
        for line in out.splitlines():
            k, _, v = line.partition("=")
            if k in keys and k not in os.environ:
                os.environ[k] = v

    import threading
    threading.Thread(target=work, daemon=True).start()


def _selftest(app) -> int:
    """Exercise every language, completion, hover and output parser (used to check frozen builds)."""
    import traceback
    from PyQt6.QtGui import QTextDocument
    from nucedit.completion import parse_snippet
    from nucedit.outputs import scale_out
    failures = 0
    samples = {k: v for k, v in TEMPLATES.items()}
    for title, (lang_id, text) in samples.items():
        try:
            lang = BY_ID[lang_id]
            doc = QTextDocument(text)
            lang.make_highlighter(doc, THEMES[DEFAULT_THEME])
            lang.symbols(text)
            lines = text.split("\n")
            for i in range(0, len(lines), max(1, len(lines) // 8)):
                lang.lookup(doc, i, 2)
                lang.complete(doc, i, len(lines[i]))
                lang.signature(doc, i, len(lines[i]))
            print(f"ok   {title}")
        except Exception:
            failures += 1
            print(f"FAIL {title}")
            traceback.print_exc()
    try:
        ins = scale_out.inspect("    module csas5 will be called\n best estimate system k-eff 1.0 + or - 0.001\n", "x.out")
        assert ins.summary
        w = MainWindow()
        w.close()
        print("ok   output parser, main window")
    except Exception:
        failures += 1
        traceback.print_exc()
    try:
        from nucedit import ai
        from nucedit.ai import session as ai_session, tools as ai_tools
        err = ai.sdk_error()
        assert err is None, err
        import anthropic
        import keyring
        keyring.get_keyring()
        anthropic.Anthropic(api_key="sk-ant-selftest")
        text = "    module csas5 will be called\n best estimate system k-eff 1.0 + or - 0.001\n"
        ctx = ai_tools.ToolContext(buffers=[ai_tools.Buffer(key="untitled:x.out", name="x.out", path=None,
                                                             lang_id="scale_out", text=text, active=True)])
        out = ai_tools.execute("inspect_output", {"path": "x.out"}, ctx)
        assert not out.is_error, out.text
        assert not ai_tools.execute("statistics", {"values": [1, 2, 3], "errors": [0.1, 0.1, 0.1]}, ctx).is_error
        ai_session.ChatSession().request_kwargs()
        print(f"ok   Claude assistant (anthropic {anthropic.__version__}, keyring backend {type(keyring.get_keyring()).__name__})")
    except Exception:
        failures += 1
        traceback.print_exc()
    try:
        import paramiko
        from nucedit.run import codes as run_codes, jobs as run_jobs, profiles as run_profiles, ssh as run_ssh  # noqa: F401
        prof = run_profiles.Profile(name="x", kind="ssh", host="example.org", env_setup="export A=1")
        for cid in run_codes.CODES:
            job = run_jobs.Job(code=cid, input_name="deck.inp", launch="slurm", remote_dir="/tmp/run", threads=2, mpi=4)
            job.command = run_jobs.make_command(job, prof, slurm=True)
            assert job.command and "#SBATCH" in run_jobs.remote_script(job, prof)
        assert paramiko.RSAKey.generate(1024).get_bits() == 1024     # exercises the cryptography backend
        print(f"ok   running codes (paramiko {paramiko.__version__})")
    except Exception:
        failures += 1
        traceback.print_exc()
    print("selftest:", "PASSED" if not failures else f"{failures} FAILED")
    return 1 if failures else 0


def main():
    argv = sys.argv[1:]
    new_instance = "--new-instance" in argv
    paths = [os.path.abspath(a) for a in argv if not a.startswith("-") and os.path.exists(a)]
    app = NucEditApp(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("nucedit")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(app_icon())
    app.setStyle("Fusion")
    if "--selftest" in argv:
        return _selftest(app)
    if not new_instance and _forward_to_running_instance(paths):
        return 0
    app._server = None if new_instance else _start_instance_server(app)
    _import_login_environment()
    w = MainWindow()
    app.window = w
    for p in paths + app.pending:
        w.open_file(p)
    app.pending.clear()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

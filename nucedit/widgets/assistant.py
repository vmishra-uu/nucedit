"""Claude assistant dock: chat with Claude about the open files, with approvals before any file is read."""

from __future__ import annotations

import html
import os

from PyQt6.QtCore import QSettings, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFrame, QHBoxLayout,
                             QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea,
                             QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from nucedit import ai
from nucedit.ai import tools as T

MAX_ROUNDS = 30          # API round trips per user message
KEYS_URL = "https://platform.claude.com/settings/keys"
CONSENT_KEY = "ai/consent_v1"


def _describe(name, args):
    """Short running label for a tool call in the transcript."""
    base = lambda p: os.path.basename(str(p or "")) or str(p or "")
    if name == "list_files":
        return "Listing open tabs" if args.get("scope", "open") == "open" else \
            f"Listing files in {base(args.get('folder')) or 'the project folder'}"
    if name == "read_file":
        s, e = args.get("start_line"), args.get("end_line")
        return f"Reading {base(args.get('path'))}" + (f" lines {s or 1}–{e}" if e else (f" from line {s}" if s else ""))
    if name == "search_files":
        return f"Searching for /{args.get('pattern', '')}/"
    if name == "inspect_output":
        return f"Parsing {base(args.get('path'))}"
    if name == "get_output_data":
        return f"Getting data from {base(args.get('path'))}"
    if name == "summarize_outputs":
        n = len(args.get("paths") or [])
        return f"Summarizing {n} output files" if n else f"Summarizing output files ({args.get('pattern') or 'all'})"
    if name == "statistics":
        return f"Computing statistics on {len(args.get('values') or [])} values"
    if name == "lookup_card":
        return f"Looking up '{args.get('keyword', '')}' ({args.get('language', '')})"
    if name == "show_plot":
        return f"Plotting “{args.get('title', '')}”"
    if name == "insert_text":
        return "Proposing an edit"
    return name


# =============================================================================================== workers
class StreamWorker(QThread):
    text = pyqtSignal(str)
    done = pyqtSignal(object)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, session, client):
        super().__init__()
        self.session, self.client = session, client
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        from nucedit.ai.session import Cancelled, friendly_error
        try:
            res = self.session.stream_round(self.client, self.text.emit, lambda: self._stop)
            self.done.emit(res)
        except Cancelled:
            self.cancelled.emit()
        except Exception as exc:
            if self._stop:
                self.cancelled.emit()
            else:
                self.failed.emit(friendly_error(exc))


class ToolWorker(QThread):
    done = pyqtSignal(object)

    def __init__(self, name, args, ctx):
        super().__init__()
        self.name, self.args, self.ctx = name, args, ctx

    def run(self):
        self.done.emit(T.execute(self.name, self.args, self.ctx))


class KeyTestWorker(QThread):
    done = pyqtSignal(bool, str)

    def __init__(self, key, model):
        super().__init__()
        self.key, self.model = key, model

    def run(self):
        try:
            import anthropic
            from nucedit.ai.session import friendly_error
            c = anthropic.Anthropic(api_key=self.key, max_retries=1, timeout=20)
            try:
                m = c.models.retrieve(self.model)
                self.done.emit(True, f"Key works · {getattr(m, 'display_name', self.model)} is available.")
            except Exception as exc:
                self.done.emit(False, friendly_error(exc))
        except Exception as exc:
            self.done.emit(False, str(exc))


# =============================================================================================== transcript items
class Bubble(QFrame):
    """One message. Assistant text is Markdown."""

    def __init__(self, role, text="", parent=None):
        super().__init__(parent)
        self.role = role
        self.setObjectName("bubble_" + role)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 8)
        lay.setSpacing(2)
        who = QLabel({"user": "You", "assistant": "Claude", "error": "Problem", "info": ""}.get(role, role))
        who.setObjectName("bubble_who")
        if role != "info":
            lay.addWidget(who)
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.TextFormat.MarkdownText if role in ("assistant", "info") else Qt.TextFormat.PlainText)
        self.body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse |
                                          Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.body.setOpenExternalLinks(True)
        self.body.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        lay.addWidget(self.body)
        self.set_text(text)

    def set_text(self, text):
        self.text = text
        self.body.setText(text if text else ("…" if self.role == "assistant" else ""))


class ToolLine(QLabel):
    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setObjectName("toolline")
        self.setWordWrap(True)
        self.set(text, "run")

    def set(self, text, state):
        icon = {"run": "◌", "ok": "✓", "err": "✕", "deny": "⊘"}[state]
        self.setText(f"{icon}  {text}")
        self.setProperty("state", state)
        self.style().unpolish(self)
        self.style().polish(self)


class ApprovalCard(QFrame):
    decided = pyqtSignal(str)     # allow | allow_all | deny

    def __init__(self, title, items, preview=None, edit=False, parent=None):
        super().__init__(parent)
        self.setObjectName("approval")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)
        t = QLabel(title)
        t.setWordWrap(True)
        t.setObjectName("approval_title")
        lay.addWidget(t)
        if items:
            shown = items[:8]
            lst = QLabel("<br>".join("• " + html.escape(s) for s in shown) +
                         (f"<br>… and {len(items) - 8} more" if len(items) > 8 else ""))
            lst.setTextFormat(Qt.TextFormat.RichText)
            lst.setWordWrap(True)
            lay.addWidget(lst)
        if preview is not None:
            pv = QPlainTextEdit(preview)
            pv.setReadOnly(True)
            pv.setObjectName("approval_preview")
            n = preview.count("\n") + 1
            pv.setFixedHeight(min(260, 18 * n + 14))
            pv.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            lay.addWidget(pv)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.buttons = []
        self.edit = edit
        if edit:
            specs = [("Apply", "allow", True), ("Reject", "deny", False)]
        else:
            specs = [("Allow", "allow", True), ("Allow all this chat", "allow_all", False), ("Deny", "deny", False)]
        for label, val, primary in specs:
            b = QPushButton(label)
            b.setObjectName("primary" if primary else "")
            b.clicked.connect(lambda _=False, v=val: self._pick(v))
            row.addWidget(b)
            self.buttons.append(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.result_label = QLabel("")
        self.result_label.setObjectName("approval_result")
        self.result_label.hide()
        lay.addWidget(self.result_label)

    def _pick(self, v):
        for b in self.buttons:
            b.setEnabled(False)
            b.hide()
        if self.edit:
            self.result_label.setText("Applied" if v == "allow" else "Rejected")
        else:
            self.result_label.setText({"allow": "Allowed", "allow_all": "Allowed for the rest of this chat",
                                       "deny": "Declined"}[v])
        self.result_label.show()
        self.decided.emit(v)


class ChatInput(QPlainTextEdit):
    submit = pyqtSignal()

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self.submit.emit()
            return
        super().keyPressEvent(e)


# =============================================================================================== settings
class AssistantSettings(QDialog):
    def __init__(self, settings: QSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("Claude Assistant Settings")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        intro = QLabel("The assistant uses the Claude API with your own API key, billed to your Claude Console account. "
                       f"Create a key at <a href='{KEYS_URL}'>platform.claude.com/settings/keys</a>.")
        intro.setWordWrap(True)
        intro.setOpenExternalLinks(True)
        lay.addWidget(intro)

        key, src = ai.load_api_key()
        self.env_key = src.startswith("the ANTHROPIC")
        row = QHBoxLayout()
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("sk-ant-…")
        if key and not self.env_key:
            self.key_edit.setText(key)
        show = QCheckBox("Show")
        show.toggled.connect(lambda on: self.key_edit.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        self.test_btn = QPushButton("Test")
        self.test_btn.clicked.connect(self._test)
        row.addWidget(QLabel("API key"))
        row.addWidget(self.key_edit, 1)
        row.addWidget(show)
        row.addWidget(self.test_btn)
        lay.addLayout(row)
        where = ("Stored in your system keychain (macOS Keychain / Windows Credential Manager)."
                 if not self.env_key else "Using the ANTHROPIC_API_KEY environment variable; it takes priority.")
        self.key_note = QLabel(where)
        self.key_note.setObjectName("muted")
        self.key_note.setWordWrap(True)
        lay.addWidget(self.key_note)

        mrow = QHBoxLayout()
        mrow.addWidget(QLabel("Model"))
        self.model = QComboBox()
        cur = settings.value("ai/model", ai.DEFAULT_MODEL)
        for mid, label in ai.MODELS:
            self.model.addItem(label, mid)
        if self.model.findData(cur) < 0:
            self.model.addItem(cur, cur)
        self.model.setCurrentIndex(self.model.findData(cur))
        mrow.addWidget(self.model, 1)
        lay.addLayout(mrow)

        self.thinking = QCheckBox("Extended thinking (better on hard analysis; slower, uses more tokens)")
        self.thinking.setChecked(str(settings.value("ai/thinking", "false")).lower() == "true")
        lay.addWidget(self.thinking)

        lay.addWidget(QLabel("<b>File access</b>"))
        self.ask_each = QRadioButton("Ask before Claude reads each file or folder (recommended)")
        self.allow_project = QRadioButton("Let Claude read open tabs and the project folder without asking")
        g = QButtonGroup(self)
        g.addButton(self.ask_each)
        g.addButton(self.allow_project)
        (self.allow_project if settings.value("ai/access", "ask") == "project" else self.ask_each).setChecked(True)
        lay.addWidget(self.ask_each)
        lay.addWidget(self.allow_project)
        note = QLabel("Approved file data is sent to Anthropic's API. Check your organisation's rules before sending "
                      "export-controlled or confidential input decks. Edits Claude proposes always need your OK.")
        note.setWordWrap(True)
        note.setObjectName("muted")
        lay.addWidget(note)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.clear_btn = bb.addButton("Remove Key", QDialogButtonBox.ButtonRole.ResetRole)
        self.clear_btn.clicked.connect(self._clear)
        self.clear_btn.setEnabled(not self.env_key)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._tester = None

    def _key(self):
        k = self.key_edit.text().strip()
        if not k and self.env_key:
            k = ai.load_api_key()[0] or ""
        return k

    def _test(self):
        k = self._key()
        if not k:
            self.status.setText("Enter a key first.")
            return
        self.status.setText("Testing…")
        self.test_btn.setEnabled(False)
        self._tester = KeyTestWorker(k, self.model.currentData())
        self._tester.done.connect(lambda ok, msg: (self.status.setText(("✓ " if ok else "✕ ") + msg),
                                                   self.test_btn.setEnabled(True)))
        self._tester.start()

    def _clear(self):
        err = ai.save_api_key("")
        self.key_edit.clear()
        self.status.setText("Key removed from the keychain." if not err else f"Could not remove the key: {err}")

    def _save(self):
        k = self.key_edit.text().strip()
        if k and not self.env_key:
            err = ai.save_api_key(k)
            if err:
                QMessageBox.warning(self, "Claude Assistant", f"Could not store the key in the system keychain:\n{err}")
                return
        self.settings.setValue("ai/model", self.model.currentData())
        self.settings.setValue("ai/thinking", "true" if self.thinking.isChecked() else "false")
        self.settings.setValue("ai/access", "project" if self.allow_project.isChecked() else "ask")
        self.accept()


# =============================================================================================== panel
class AssistantPanel(QWidget):
    """Chat dock. `window` is the MainWindow (editors, root folder, inspector)."""

    SUGGESTIONS = [
        "Summarize the results in the active output file",
        "Compare k-eff across all output files in this folder",
        "Check this input for likely mistakes",
        "Explain the card at my cursor",
    ]

    def __init__(self, window, theme, parent=None):
        super().__init__(parent)
        self.window = window
        self.theme = theme
        self.settings = QSettings("nucedit", "NucEdit")
        self.session = None
        self.client = None
        self.worker = None
        self.tool_worker = None
        self.busy = False
        self.stop_requested = False
        self.rounds = 0
        self.queue, self.results = [], []
        self.approved, self.approve_all = set(), False
        self._threads = []          # keep finished QThreads alive until Qt is done with them

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)
        head = QHBoxLayout()
        self.title = QLabel("CLAUDE")
        f = self.title.font()
        f.setBold(True)
        self.title.setFont(f)
        self.new_btn = QToolButton(text="New chat")
        self.new_btn.setToolTip("Start a new conversation")
        self.new_btn.clicked.connect(self.new_chat)
        self.gear = QToolButton(text="⚙")
        self.gear.setToolTip("Claude Assistant settings: API key, model, file access")
        self.gear.clicked.connect(self.open_settings)
        head.addWidget(self.title, 1)
        head.addWidget(self.new_btn)
        head.addWidget(self.gear)
        lay.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setObjectName("chat_scroll")
        self.inner = QWidget()
        self.inner.setObjectName("chat_inner")
        self.items = QVBoxLayout(self.inner)
        self.items.setContentsMargins(2, 2, 6, 2)
        self.items.setSpacing(8)
        self.items.addStretch(1)
        self.scroll.setWidget(self.inner)
        lay.addWidget(self.scroll, 1)
        self.scroll.verticalScrollBar().rangeChanged.connect(self._autoscroll)

        self.input = ChatInput()
        self.input.setPlaceholderText("Ask about your files…  (Enter to send, Shift+Enter for a new line)")
        self.input.setFixedHeight(74)
        self.input.submit.connect(self.send_from_input)
        lay.addWidget(self.input)
        row = QHBoxLayout()
        self.footer = QLabel("")
        self.footer.setObjectName("muted")
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("primary")
        self.send_btn.clicked.connect(self._send_or_stop)
        row.addWidget(self.footer, 1)
        row.addWidget(self.send_btn)
        lay.addLayout(row)

        self._pending_text = ""
        self._bubble = None
        self._flush = QTimer(self, singleShot=True, interval=60, timeout=self._flush_text)
        self._stick = True
        self.apply_theme(theme)
        self.new_chat()

    # ------------------------------------------------------------------ state / ui helpers
    def _model(self):
        return str(self.settings.value("ai/model", ai.DEFAULT_MODEL))

    def _model_label(self):
        for mid, lab in ai.MODELS:
            if mid == self._model():
                return lab.split(" —")[0]
        return self._model()

    def _update_footer(self):
        mode = "asks before reading files" if self.settings.value("ai/access", "ask") != "project" else "reads project files"
        use = f" · {self.session.usage.text()}" if self.session and self.session.usage.total_in else ""
        self.footer.setText(f"{self._model_label()}{use} · {mode}")

    def _add(self, w):
        self.items.insertWidget(self.items.count() - 1, w)
        return w

    def _autoscroll(self, _lo, hi):
        if self._stick:
            self.scroll.verticalScrollBar().setValue(hi)

    def _set_busy(self, on):
        self.busy = on
        self.send_btn.setText("Stop" if on else "Send")
        self.send_btn.setObjectName("" if on else "primary")
        self.send_btn.style().unpolish(self.send_btn)
        self.send_btn.style().polish(self.send_btn)
        self.new_btn.setEnabled(not on)
        self._update_footer()

    def _clear_items(self):
        while self.items.count() > 1:
            it = self.items.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()

    def new_chat(self):
        if self.busy:
            return
        from nucedit.ai.session import ChatSession
        self._clear_items()
        self.session = ChatSession(model=self._model(),
                                   thinking=str(self.settings.value("ai/thinking", "false")).lower() == "true")
        self.approved, self.approve_all = set(), False
        self._welcome()
        self._update_footer()

    def _welcome(self):
        problem = self.unavailable_reason()
        if problem:
            self._add(Bubble("info", problem))
            return
        key, _ = ai.load_api_key()
        w = QFrame()
        w.setObjectName("welcome")
        l = QVBoxLayout(w)
        l.setContentsMargins(10, 10, 10, 10)
        l.setSpacing(6)
        t = QLabel("<b>Ask Claude about your inputs and outputs</b>")
        l.addWidget(t)
        d = QLabel("Claude reads files through NucEdit's parsers and asks before it reads anything. "
                   "It can compare runs, compute statistics, explain cards and plot results in the Output Inspector.")
        d.setWordWrap(True)
        d.setObjectName("muted")
        l.addWidget(d)
        if not key:
            b = QPushButton("Add your API key…")
            b.setObjectName("primary")
            b.clicked.connect(self.open_settings)
            l.addWidget(b)
        else:
            for s in self.SUGGESTIONS:
                b = QPushButton(s)
                b.setObjectName("suggestion")
                b.clicked.connect(lambda _=False, s=s: self.send(s))
                l.addWidget(b)
        self._add(w)

    def unavailable_reason(self):
        if ai.disabled_by_policy():
            return "The Claude assistant is turned off on this computer (NUCEDIT_DISABLE_AI is set)."
        err = ai.sdk_error()
        if err:
            return err
        return None

    # ------------------------------------------------------------------ settings & consent
    def open_settings(self):
        dlg = AssistantSettings(self.settings, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.client = None
            if self.session is not None:
                self.session.model = self._model()
                self.session.thinking = str(self.settings.value("ai/thinking", "false")).lower() == "true"
            if self.session is None or not self.session.messages:
                self.new_chat()
            self._update_footer()

    def _ensure_ready(self) -> bool:
        problem = self.unavailable_reason()
        if problem:
            self._add(Bubble("error", problem))
            return False
        key, _ = ai.load_api_key()
        if not key:
            self.open_settings()
            key, _ = ai.load_api_key()
            if not key:
                return False
        if str(self.settings.value(CONSENT_KEY, "false")).lower() != "true":
            box = QMessageBox(self)
            box.setWindowTitle("Claude Assistant")
            box.setIcon(QMessageBox.Icon.Information)
            box.setText("<b>Before you start</b>")
            box.setInformativeText(
                "Your messages, and the file data you approve, are sent to Anthropic's Claude API under your own API "
                "account and billed there.<br><br>"
                "NucEdit asks before Claude reads any file or folder, and every edit Claude proposes needs your OK. "
                "Check your organisation's rules before sharing export-controlled or confidential input decks.<br><br>"
                "Claude can make mistakes: check important numbers against the files.")
            ok = box.addButton("Continue", QMessageBox.ButtonRole.AcceptRole)
            box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is not ok:
                return False
            self.settings.setValue(CONSENT_KEY, "true")
        if self.client is None:
            import anthropic
            self.client = anthropic.Anthropic(api_key=key, max_retries=2, timeout=600)
        return True

    # ------------------------------------------------------------------ context snapshot
    def snapshot(self) -> T.ToolContext:
        win = self.window
        cur = win.editor()
        bufs = []
        for ed in win.editors():
            c = ed.textCursor()
            key = ed.path if ed.path else f"untitled:{ed.display_name()}"
            bufs.append(T.Buffer(key=key, name=ed.display_name(), path=ed.path, lang_id=ed.language.id,
                                 text=ed.toPlainText(), active=ed is cur, modified=ed.document().isModified(),
                                 cursor_line=c.blockNumber() + 1, selection=c.selectedText().replace("\u2029", "\n")))
        approved = set(self.approved)
        if self.settings.value("ai/access", "ask") == "project":
            approved |= {b.key for b in bufs}
            if win.root_folder:
                approved.add(win.root_folder)
        return T.ToolContext(buffers=bufs, root=win.root_folder, approved=approved, approve_all=self.approve_all)

    def context_note(self) -> str:
        win = self.window
        ed = win.editor()
        lines = []
        if ed is not None:
            c = ed.textCursor()
            n = ed.blockCount()
            lines.append(f"Active tab: {ed.display_name()} ({ed.language.name})" +
                         (f", path {ed.path}" if ed.path else ", not saved yet") +
                         f", cursor on line {c.blockNumber() + 1} of {n}" +
                         (", unsaved changes" if ed.document().isModified() else ""))
            if c.hasSelection():
                a = ed.document().findBlock(c.selectionStart()).blockNumber() + 1
                b = ed.document().findBlock(c.selectionEnd()).blockNumber() + 1
                lines.append(f"Selection: lines {a}-{b}")
        lines.append(f"Project folder: {win.root_folder or '(none open)'}")
        tabs = [e.display_name() for e in win.editors()]
        if tabs:
            lines.append("Open tabs: " + ", ".join(tabs[:30]) + (" …" if len(tabs) > 30 else ""))
        return "\n".join(lines)

    # ------------------------------------------------------------------ sending
    def _send_or_stop(self):
        if self.busy:
            self.stop()
        else:
            self.send_from_input()

    def send_from_input(self):
        text = self.input.toPlainText().strip()
        if text and self.send(text):
            self.input.clear()

    def ask_about_selection(self, ed, question=""):
        """Editor context menu: quote the selection (the user chose to share it) and focus the input."""
        c = ed.textCursor()
        sel = c.selectedText().replace("\u2029", "\n")
        if not sel.strip():
            return
        a = ed.document().findBlock(c.selectionStart()).blockNumber() + 1
        quoted = f"From {ed.display_name()}, lines {a}-{a + sel.count(chr(10))}:\n```\n{sel}\n```\n"
        self.input.setPlainText(quoted + (question or ""))
        self.input.setFocus()
        cur = self.input.textCursor()
        cur.movePosition(cur.MoveOperation.End)
        self.input.setTextCursor(cur)

    def send(self, text) -> bool:
        if self.busy or not text.strip():
            return False
        if not self._ensure_ready():
            return False
        if not self.session.messages:
            self._clear_items()
        self.session.close_open_tool_calls()
        self._add(Bubble("user", text))
        self.session.add_user(text, self.context_note())
        self.rounds = 0
        self.stop_requested = False
        self._stick = True
        self._set_busy(True)
        self._start_round()
        return True

    def _start_round(self):
        self.rounds += 1
        if self.rounds > MAX_ROUNDS:
            self.session.messages.append({"role": "assistant", "content": [
                {"type": "text", "text": "(Stopped: too many steps for one question.)"}]})
            self._add(Bubble("error", f"Stopped after {MAX_ROUNDS} steps. Ask a narrower question or continue."))
            self._finish()
            return
        self._bubble = self._add(Bubble("assistant", ""))
        self._pending_text = ""
        w = StreamWorker(self.session, self.client)
        w.text.connect(self._on_text)
        w.done.connect(self._on_done)
        w.failed.connect(self._on_failed)
        w.cancelled.connect(self._on_cancelled)
        self._keep(w)
        self.worker = w
        w.start()

    def _keep(self, th):
        self._threads = [t for t in self._threads if t.isRunning()]
        self._threads.append(th)

    def _on_text(self, t):
        self._pending_text += t
        if not self._flush.isActive():
            self._flush.start()

    def _flush_text(self):
        if self._bubble is not None:
            self._bubble.set_text(self._pending_text)

    def _drop_empty_bubble(self):
        if self._bubble is not None and not self._pending_text.strip():
            self._bubble.hide()
            self._bubble.deleteLater()
        self._bubble = None

    def _on_done(self, res):
        self._flush.stop()
        self._flush_text()
        self._drop_empty_bubble()
        self._update_footer()
        if self.stop_requested:
            self.session.close_open_tool_calls()
            self._finish()
            return
        if res.tool_uses:
            self.queue = list(res.tool_uses)
            self.results = []
            self._next_tool()
            return
        if res.stop_reason == "max_tokens":
            self._add(Bubble("error", "The answer hit the length limit. Ask Claude to continue."))
        elif res.stop_reason == "refusal":
            self._add(Bubble("error", "Claude declined to answer this request."))
        self._finish()

    def _on_failed(self, msg):
        self._flush.stop()
        self._drop_empty_bubble()
        # the user turn stays in the history; drop it so a retry does not send it twice
        if self.session.messages and self.session.messages[-1]["role"] == "user" and \
                not any(b.get("type") == "tool_result" for b in self.session.messages[-1]["content"]):
            self.session.messages.pop()
        elif self.session.messages and self.session.messages[-1]["role"] == "user":
            self.session.messages.append({"role": "assistant", "content": [{"type": "text", "text": "(request failed)"}]})
        self._add(Bubble("error", msg))
        self._finish()

    def _on_cancelled(self):
        self._flush.stop()
        partial = self._pending_text.strip()
        if self._bubble is not None and partial:
            self._bubble.set_text(partial + "\n\n*(stopped)*")
            self._bubble = None
        else:
            self._drop_empty_bubble()
        self.session.messages.append({"role": "assistant", "content": [
            {"type": "text", "text": (partial or "") + "\n[stopped by the user]"}]})
        self._finish()

    def stop(self):
        self.stop_requested = True
        if self.worker is not None and self.worker.isRunning():
            self.worker.stop()
        for card in self.inner.findChildren(ApprovalCard):
            if any(b.isEnabled() for b in card.buttons):
                card._pick("deny")

    def _finish(self):
        self.worker = None
        self.queue, self.results = [], []
        self._set_busy(False)

    # ------------------------------------------------------------------ tools
    def _next_tool(self):
        if self.stop_requested:
            for tid, _n, _a in self.queue:
                self.results.append((tid, "Stopped by the user.", True))
            self.queue = []
            self.session.add_tool_results(self.results)
            self._finish()
            return
        if not self.queue:
            self.session.add_tool_results(self.results)
            self._start_round()
            return
        tid, name, args = self.queue.pop(0)
        ctx = self.snapshot()
        try:
            acc = T.access_needed(name, args, ctx)
        except T.ToolError as exc:
            self._add(ToolLine(_describe(name, args))).set(str(exc), "err")
            self.results.append((tid, str(exc), True))
            QTimer.singleShot(0, self._next_tool)
            return
        pending = [a for a in acc if a.kind == "edit" or not ctx.is_approved(a.key)]
        if not pending:
            self._run_tool(tid, name, args, ctx, self._add(ToolLine(_describe(name, args))))
            return
        card = self._approval_card(name, args, pending)
        card.decided.connect(lambda v, tid=tid, name=name, args=args, pending=pending:
                             self._decided(v, tid, name, args, pending))
        self._add(card)

    def _approval_card(self, name, args, pending):
        if pending[0].kind == "edit":
            mode = args.get("mode", "cursor")
            where = {"cursor": "insert this at the cursor", "replace_selection": "replace the selected text with this",
                     "new_tab": "open this in a new tab"}.get(mode, mode)
            title = f"<b>Claude wants to {where}</b>" + (f"<br>{html.escape(args.get('explanation', ''))}"
                                                          if args.get("explanation") else "")
            return ApprovalCard(title, [], preview=args.get("text", ""), edit=True)
        folders = [a for a in pending if a.kind == "folder"]
        files = [a for a in pending if a.kind == "file"]
        verb = {"search_files": "search the contents of", "summarize_outputs": "parse the output files in",
                "list_files": "list the files in"}.get(name, "read")
        if folders:
            title = f"<b>Claude wants to {verb} this folder</b>"
            items = [a.label for a in folders]
        elif len(files) == 1:
            what = {"inspect_output": "parse", "get_output_data": "read data from"}.get(name, "read")
            title = f"<b>Claude wants to {what} {html.escape(files[0].label)}</b>"
            items = []
        else:
            title = f"<b>Claude wants to read {len(files)} files</b>"
            items = [a.label for a in files]
        return ApprovalCard(title, items)

    def _decided(self, v, tid, name, args, pending):
        if v == "deny":
            what = "the edit" if pending[0].kind == "edit" else "access to " + ", ".join(a.label for a in pending[:5])
            self.results.append((tid, f"The user declined {what}.", True))
            QTimer.singleShot(0, self._next_tool)
            return
        if v == "allow_all":
            self.approve_all = True
        if pending[0].kind != "edit":
            self.approved |= {a.key for a in pending}
        self._run_tool(tid, name, args, self.snapshot(), self._add(ToolLine(_describe(name, args))))

    def _run_tool(self, tid, name, args, ctx, line):
        if name == "insert_text":       # applies to the live editor: run on the GUI thread
            self._tool_done(T.execute(name, args, ctx), tid, line)
            return
        w = ToolWorker(name, args, ctx)
        w.done.connect(lambda out, tid=tid, line=line: self._tool_done(out, tid, line))
        self._keep(w)
        self.tool_worker = w
        w.start()

    def _tool_done(self, out, tid, line):
        text, err = out.text, out.is_error
        if out.action and not err:
            try:
                self._perform(out.action)
            except Exception as exc:
                text, err = f"NucEdit could not apply this: {exc}", True
        line.set(out.status or ("failed" if err else "done"), "err" if err else "ok")
        self.results.append((tid, text, err))
        self._update_footer()
        self._next_tool()

    def _perform(self, action):
        kind = action[0]
        win = self.window
        if kind == "plot":
            from nucedit.outputs.model import Inspection
            _, pd, title, headers, rows = action
            ins = Inspection(kind=f"Claude · {title}",
                             summary=[("Plot", title, None), ("Series", ", ".join(s.label for s in pd.series[:8]), None),
                                      ("Source", "Claude assistant (check the numbers against the files)", None)],
                             plot=lambda sel, pd=pd: pd, table=lambda sel, h=headers, r=rows: (h, r))
            win.show_assistant_plot(ins)
        elif kind == "insert":
            _, text, mode, lang = action
            if mode == "new_tab":
                from nucedit.languages import BY_ID
                win.new_file(text, lang if lang in BY_ID else None)
                return
            ed = win.editor()
            if ed is None:
                raise RuntimeError("no active editor")
            c = ed.textCursor()
            if mode == "cursor" and c.hasSelection():
                c.clearSelection()
            c.beginEditBlock()
            c.insertText(text)
            c.endEditBlock()
            ed.setTextCursor(c)

    def shutdown(self):
        """Called when the window closes: stop any running request so no thread outlives the app."""
        self.stop_requested = True
        if self.worker is not None and self.worker.isRunning():
            self.worker.stop()
        for t in self._threads:
            if t.isRunning():
                t.wait(3000)

    # ------------------------------------------------------------------ theme
    def apply_theme(self, t):
        self.theme = t
        user_bg = t.selection
        asst_bg = t.sidebar_bg
        self.setStyleSheet(f"""
            QScrollArea#chat_scroll, QWidget#chat_inner {{ background: {t.panel_bg}; border: none; }}
            QFrame#bubble_user {{ background: {user_bg}; border-radius: 8px; }}
            QFrame#bubble_assistant {{ background: {asst_bg}; border-radius: 8px; }}
            QFrame#bubble_error {{ background: {asst_bg}; border-left: 3px solid {t.diff_del}; border-radius: 4px; }}
            QFrame#bubble_info, QFrame#welcome {{ background: {asst_bg}; border-radius: 8px; }}
            QFrame#approval {{ background: {asst_bg}; border: 1px solid {t.accent}; border-radius: 8px; }}
            QLabel#bubble_who {{ color: {t.gutter_fg_active}; font-size: 11px; font-weight: 600; background: transparent; }}
            QFrame QLabel {{ background: transparent; }}
            QLabel#toolline {{ color: {t.gutter_fg}; font-size: 11px; padding: 0 4px; }}
            QLabel#toolline[state="err"] {{ color: {t.diff_del}; }}
            QLabel#toolline[state="deny"] {{ color: {t.diff_mod}; }}
            QLabel#muted, QLabel#approval_result {{ color: {t.gutter_fg}; font-size: 11px; }}
            QPushButton#suggestion {{ text-align: left; padding: 6px 8px; }}
            QPlainTextEdit {{ background: {t.background}; color: {t.foreground}; border: 1px solid {t.current_line};
                              border-radius: 6px; padding: 4px; }}
        """)

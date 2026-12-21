"""Run codes from the editor: Run dialog, Jobs panel, server profiles, SSH login prompts."""

from __future__ import annotations

import copy
import os
import time

from PyQt6.QtCore import QObject, QSettings, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QTextCursor
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                             QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog,
                             QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
                             QRadioButton, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QToolButton,
                             QVBoxLayout, QWidget)

from nucedit.run import jobs as J
from nucedit.run import profiles as P
from nucedit.run.codes import CODES, code_for, input_files

KEYRING_SERVICE = "NucEdit SSH"
STATE_TEXT = {"preparing": "Preparing", "uploading": "Uploading", "queued": "Queued", "running": "Running",
              "downloading": "Downloading", "done": "Done", "failed": "Failed", "cancelled": "Cancelled",
              "unknown": "Unknown"}
STATE_ICON = {"preparing": "◌", "uploading": "↑", "queued": "⏸", "running": "▶", "downloading": "↓",
              "done": "✓", "failed": "✕", "cancelled": "⊘", "unknown": "?"}


def mono_font(size=11):
    import sys
    f = QFont("Menlo" if sys.platform == "darwin" else ("Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"))
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setPointSize(size)
    return f


def _ssh():
    from nucedit.run import ssh
    return ssh


def ssh_available():
    try:
        import paramiko  # noqa: F401
        return True
    except Exception:
        return False


# ============================================================================================= threads
class Task(QThread):
    ok = pyqtSignal(object)
    err = pyqtSignal(object)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.ok.emit(self.fn())
        except Exception as exc:
            self.err.emit(exc)


class _Bridge(QObject):
    output = pyqtSignal(str, str)     # job id, text
    exited = pyqtSignal(str, int)     # job id, code


# ============================================================================================= prompts
def ask_secret(parent, kind, target, message=""):
    """Password / passphrase dialog. Returns (secret, remember) or (None, False)."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("SSH login")
    lay = QVBoxLayout(dlg)
    what = "Password for" if kind == "password" else "Passphrase for your SSH key, to log in to"
    t = QLabel(f"<b>{what} {target}</b>" + (f"<br><span style='color:#E06C75'>{message}</span>" if message else ""))
    t.setWordWrap(True)
    lay.addWidget(t)
    edit = QLineEdit()
    edit.setEchoMode(QLineEdit.EchoMode.Password)
    lay.addWidget(edit)
    remember = QCheckBox("Remember in the system keychain")
    lay.addWidget(remember)
    note = QLabel("Tip: with an SSH key (ssh-keygen, then ssh-copy-id) you won't need to type a password.")
    note.setWordWrap(True)
    note.setStyleSheet("color: gray; font-size: 11px;")
    lay.addWidget(note)
    bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addWidget(bb)
    edit.setFocus()
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return None, False
    return edit.text(), remember.isChecked()


def ask_host_key(parent, exc):
    box = QMessageBox(parent)
    box.setWindowTitle("New server")
    box.setIcon(QMessageBox.Icon.Question)
    box.setText(f"<b>First connection to {exc.host}</b>")
    box.setInformativeText(
        f"NucEdit has not seen this server before. Its {exc.key_type} key fingerprint is:<br><br>"
        f"<code>{exc.fingerprint}</code><br><br>"
        "If you are unsure, ask the server's administrator to confirm it (ssh-keygen -lf on the server's host key). "
        "Trust this server and connect?")
    yes = box.addButton("Trust and Connect", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes


# ============================================================================================= controller
class RunController(QObject):
    """Owns profiles and jobs; talks to the backends in worker threads."""
    changed = pyqtSignal()                 # jobs list or a job state changed
    log = pyqtSignal(str, str, bool)       # job id, text, reset

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.settings = QSettings("nucedit", "NucEdit")
        self.profiles = P.load_profiles(self.settings)
        self.jobs = J.load_jobs(self.settings)
        self.logs = {}
        self.local = {}                   # job id -> LocalProcess
        self.busy = set()                 # job ids with a remote operation in flight
        self._tasks = []
        self._last_poll = {}
        self.bridge = _Bridge()
        self.bridge.output.connect(self._local_output)
        self.bridge.exited.connect(self._local_exit)
        self.timer = QTimer(self, interval=3000, timeout=self._tick)
        self.timer.start()
        for j in self.jobs:
            j.log_offset = 0
            if j.active and j.launch == "local":     # NucEdit was closed while it ran: we lost the process
                j.state, j.message = "unknown", "NucEdit was closed while this ran; check the output files"
        QTimer.singleShot(1500, lambda: self.refresh(quiet=True))

    # ---------------------------------------------------------------- helpers
    def profile(self, name):
        return P.find(self.profiles, name)

    def save_profiles(self):
        P.save_profiles(self.settings, self.profiles)

    def save(self):
        J.save_jobs(self.settings, self.jobs)
        self.changed.emit()

    def job(self, jid):
        return next((j for j in self.jobs if j.id == jid), None)

    def _append_log(self, job, text, reset=False):
        if reset:
            self.logs[job.id] = ""
        cur = self.logs.get(job.id, "") + text
        if len(cur) > 400_000:
            cur = "…\n" + cur[-380_000:]
        self.logs[job.id] = cur
        self.log.emit(job.id, text, reset)

    def _status(self, msg, ms=5000):
        self.window.statusBar().showMessage(msg, ms)

    def _task(self, fn, ok, err):
        t = Task(fn)
        t.ok.connect(ok)
        t.err.connect(err)
        self._tasks = [x for x in self._tasks if x.isRunning()]
        self._tasks.append(t)
        t.start()
        return t

    # ---------------------------------------------------------------- remote with login prompts
    def remote(self, profile, fn, ok, err, quiet=False, _tries=0):
        """Run fn(connection) in a thread; ask for host-key trust / password on the GUI thread and retry."""
        ssh = _ssh()

        def work():
            conn = ssh.connection(profile)
            return fn(conn)

        def failed(exc):
            if isinstance(exc, ssh.HostKeyUnknown) and not quiet and _tries < 3:
                if ask_host_key(self.window, exc):
                    ssh.trust_host_key(exc.host, exc.port, exc.key)
                    self.remote(profile, fn, ok, err, quiet, _tries + 1)
                else:
                    err(RuntimeError("Connection cancelled: the server's host key was not trusted."))
                return
            if isinstance(exc, ssh.AuthRequired):
                stored = self._keyring_get(exc.target, exc.kind) if _tries == 0 else None
                if stored is not None:
                    ssh.CREDENTIALS.setdefault(exc.target, {})[exc.kind] = stored
                    self.remote(profile, fn, ok, err, quiet, _tries + 1)
                    return
                if quiet or _tries >= 5:
                    err(RuntimeError(f"Login needed for {exc.target}" + (f": {exc.message}" if exc.message else "")))
                    return
                secret, remember = ask_secret(self.window, exc.kind, exc.target, exc.message)
                if secret is None:
                    err(RuntimeError("Login cancelled."))
                    return
                ssh.CREDENTIALS.setdefault(exc.target, {})[exc.kind] = secret
                if remember:
                    self._keyring_set(exc.target, exc.kind, secret)
                self.remote(profile, fn, ok, err, quiet, _tries + 1)
                return
            if isinstance(exc, (OSError, EOFError)) or type(exc).__name__ in ("SSHException", "ChannelException"):
                ssh.drop(profile)        # stale connection: reconnect next time
            err(exc)

        self._task(work, ok, failed)

    def _keyring_get(self, target, kind):
        try:
            import keyring
            return keyring.get_password(KEYRING_SERVICE, f"{kind}:{target}")
        except Exception:
            return None

    def _keyring_set(self, target, kind, secret):
        try:
            import keyring
            keyring.set_password(KEYRING_SERVICE, f"{kind}:{target}", secret)
        except Exception:
            pass

    # ---------------------------------------------------------------- starting jobs
    def start(self, job, profile):
        self.jobs.append(job)
        self.logs[job.id] = ""
        self.save()
        self.window.show_jobs(job.id)
        if not profile.remote:
            try:
                proc = J.LocalProcess(job, profile, lambda t, jid=job.id: self.bridge.output.emit(jid, t),
                                      lambda rc, jid=job.id: self.bridge.exited.emit(jid, rc))
                self._append_log(job, f"[nucedit] {time.strftime('%H:%M:%S')} running in {job.local_dir}\n"
                                      f"[nucedit] {job.command}\n")
                proc.start()
                self.local[job.id] = proc
                job.message = f"PID {job.pid}"
            except Exception as exc:
                job.state, job.message = "failed", str(exc)
                self._append_log(job, f"[nucedit] could not start: {exc}\n")
            self.save()
            return
        if not ssh_available():
            job.state, job.message = "failed", "SSH support (paramiko) is not installed: pip install paramiko"
            self.save()
            return
        self.busy.add(job.id)

        def fn(conn):
            script = J.upload(conn, profile, job, lambda m: None)
            J.submit(conn, job)
            return script

        def ok(script):
            self.busy.discard(job.id)
            self._append_log(job, f"[nucedit] run folder {job.where}:{job.remote_dir}\n[nucedit] {job.message}\n")
            self._status(f"Started {job.input_name} on {job.where} ({job.message})")
            self._last_poll[job.id] = time.time()
            self.save()

        def err(exc):
            self.busy.discard(job.id)
            job.state, job.message = "failed", f"Could not start: {exc}"
            job.ended = time.time()
            self._append_log(job, f"[nucedit] {job.message}\n")
            self.save()

        self.remote(profile, fn, ok, err)

    # ---------------------------------------------------------------- local callbacks
    def _local_output(self, jid, text):
        j = self.job(jid)
        if j:
            self._append_log(j, text)

    def _local_exit(self, jid, rc):
        j = self.job(jid)
        proc = self.local.pop(jid, None)
        if not j:
            return
        j.ended = time.time()
        j.exit_code = rc
        if proc and proc.cancelled:
            j.state, j.message = "cancelled", "Cancelled"
        else:
            j.state = "done" if rc == 0 else "failed"
            j.message = "Finished" if rc == 0 else f"Exit code {rc}"
        self._append_log(j, f"\n[nucedit] {time.strftime('%H:%M:%S')} finished, exit code {rc}\n")
        self.save()
        self._finished(j)

    # ---------------------------------------------------------------- polling
    def _tick(self):
        now = time.time()
        for j in self.jobs:
            if j.launch == "local" or not j.active or j.id in self.busy or j.state in ("uploading", "preparing"):
                continue
            every = 15 if j.state == "queued" else 6
            if now - self._last_poll.get(j.id, 0) >= every:
                self.poll(j, quiet=True)

    def refresh(self, quiet=False):
        for j in self.jobs:
            if j.launch != "local" and j.active and j.id not in self.busy:
                self.poll(j, quiet=quiet)

    def poll(self, job, quiet=True):
        prof = self.profile(job.profile)
        if prof is None or not ssh_available():
            return
        self.busy.add(job.id)
        self._last_poll[job.id] = time.time()
        reset_first = job.log_offset == 0 and not self.logs.get(job.id)

        def fn(conn):
            ended = J.poll(conn, job)
            text, reset = J.read_log(conn, job)
            return ended, text, reset or reset_first

        def ok(res):
            self.busy.discard(job.id)
            ended, text, reset = res
            if text or reset:
                self._append_log(job, text, reset)
            self.save()
            if ended:
                self._finished(job)

        def err(exc):
            self.busy.discard(job.id)
            if "Login needed" in str(exc):
                job.message = "Log in to check this job: press Refresh"
            else:
                job.message = f"Could not check: {exc}"
            self.changed.emit()

        self.remote(prof, fn, ok, err, quiet=quiet)

    # ---------------------------------------------------------------- end of a job
    def _finished(self, job):
        ok = job.state == "done"
        self._status(f"{job.input_name}: {STATE_TEXT.get(job.state, job.state).lower()}"
                     + (f" ({job.message})" if job.message and not ok else ""), 10000)
        QApplication.alert(self.window, 0)
        if job.launch != "local" and job.auto_download and job.state in ("done", "failed"):
            self.download(job, then_open=ok and job.open_output)
        elif ok and job.open_output:
            self._open_output(job)

    def _open_output(self, job):
        out = J.main_output(job)
        if out:
            self.window.open_file(out)

    def download(self, job, then_open=False):
        prof = self.profile(job.profile)
        if prof is None or not job.remote_dir:
            return
        self.busy.add(job.id)
        prev = job.state
        job.state = "downloading"
        self.changed.emit()

        def fn(conn):
            return J.download(conn, prof, job)

        def ok(res):
            self.busy.discard(job.id)
            got, skipped = res
            msg = f"[nucedit] downloaded {len(got)} file(s) to {job.results_dir}\n"
            for rel, size, why in skipped:
                msg += f"[nucedit] not downloaded: {rel} ({size / 1e6:.1f} MB, {why})\n"
            self._append_log(job, msg)
            self.save()
            if then_open:
                self._open_output(job)

        def err(exc):
            self.busy.discard(job.id)
            job.state = prev
            job.message = f"Download failed: {exc}"
            self._append_log(job, f"[nucedit] {job.message}\n")
            self.save()

        self.remote(prof, fn, ok, err)

    def cancel(self, job):
        if job.launch == "local":
            p = self.local.get(job.id)
            if p:
                p.cancel()
            return
        prof = self.profile(job.profile)
        if prof is None:
            return
        self.busy.add(job.id)

        def ok(_):
            self.busy.discard(job.id)
            self._append_log(job, "[nucedit] cancelled\n")
            self.save()

        def err(exc):
            self.busy.discard(job.id)
            job.message = f"Could not cancel: {exc}"
            self.changed.emit()

        self.remote(prof, lambda conn: J.cancel_remote(conn, job), ok, err)

    def remove(self, job):
        if job.active:
            return False
        self.jobs.remove(job)
        self.logs.pop(job.id, None)
        self.save()
        return True

    def shutdown(self):
        """Window closing: ask about running local jobs. Returns False to keep the window open."""
        running = [j for j in self.jobs if j.launch == "local" and j.active]
        if running:
            r = QMessageBox.question(
                self.window, "Jobs running",
                f"{len(running)} job(s) are running on this computer. Stop them and quit?\n\n"
                "Jobs on servers keep running; NucEdit checks them again when it starts.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            if r != QMessageBox.StandardButton.Yes:
                return False
            for j in running:
                self.cancel(j)
                j.state, j.message = "cancelled", "Stopped when NucEdit quit"
        self.timer.stop()
        J.save_jobs(self.settings, self.jobs)
        for t in self._tasks:
            if t.isRunning():
                t.wait(2000)
        if ssh_available():
            _ssh().close_all()
        return True


# ============================================================================================= jobs panel
class JobsPanel(QWidget):
    def __init__(self, ctl: RunController, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)
        bar = QHBoxLayout()
        self.buttons = {}
        for key, label, tip in [("run", "Run…", "Run the current file (⌘B)"),
                                ("refresh", "Refresh", "Check running server jobs now"),
                                ("cancel", "Cancel", "Stop the selected job"),
                                ("download", "Download", "Copy the results from the server again"),
                                ("open", "Open Output", "Open the main output file"),
                                ("folder", "Show Folder", "Show the results folder"),
                                ("copy", "Copy Path", "Copy the run folder (server path for server jobs)"),
                                ("remove", "Remove", "Remove finished jobs from the list")]:
            b = QToolButton(text=label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: self._act(k))
            bar.addWidget(b)
            self.buttons[key] = b
        bar.addStretch(1)
        self.servers_btn = QToolButton(text="Servers…")
        self.servers_btn.setToolTip("Set up this computer and SSH servers")
        self.servers_btn.clicked.connect(lambda: ctl.window.edit_servers())
        bar.addWidget(self.servers_btn)
        lay.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Job", "Where", "Status", "Time", "Details"])
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        h = self.table.horizontalHeader()
        for i, mode in enumerate([QHeaderView.ResizeMode.ResizeToContents] * 4 + [QHeaderView.ResizeMode.Stretch]):
            h.setSectionResizeMode(i, mode)
        self.table.itemSelectionChanged.connect(self._select)
        self.table.doubleClicked.connect(lambda _: self._act("open"))
        self.logview = QPlainTextEdit()
        self.logview.setReadOnly(True)
        self.logview.setMaximumBlockCount(20000)
        self.logview.setFont(mono_font(11))
        self.logview.setPlaceholderText("The selected job's output appears here.")
        split.addWidget(self.table)
        split.addWidget(self.logview)
        split.setSizes([520, 480])
        lay.addWidget(split, 1)
        self.current = None
        ctl.changed.connect(self.reload)
        ctl.log.connect(self._log)
        self.clock = QTimer(self, interval=1000, timeout=self._update_times)
        self.clock.start()
        self.reload()

    def select_job(self, jid):
        for r in range(self.table.rowCount()):
            if self.table.item(r, 0).data(Qt.ItemDataRole.UserRole) == jid:
                self.table.selectRow(r)
                return

    def _job(self):
        return self.ctl.job(self.current) if self.current else None

    def reload(self):
        jobs = list(reversed(self.ctl.jobs))
        keep = self.current
        self.table.blockSignals(True)
        self.table.setRowCount(len(jobs))
        for r, j in enumerate(jobs):
            cells = [j.label, j.where + (" · Slurm" if j.launch == "slurm" else ""),
                     f"{STATE_ICON.get(j.state, '')}  {STATE_TEXT.get(j.state, j.state)}",
                     J.fmt_elapsed(j.elapsed()) if j.started else "", j.message]
            for c, text in enumerate(cells):
                it = self.table.item(r, c)
                if it is None:
                    it = QTableWidgetItem()
                    self.table.setItem(r, c, it)
                it.setText(text)
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, j.id)
                    it.setToolTip(j.input_path)
                if c == 2:
                    col = {"done": "#73C991", "failed": "#E06C75", "cancelled": "#D19A66", "unknown": "#D19A66"}.get(j.state)
                    it.setForeground(QColor(col) if col else QGuiApplication.palette().text())
        self.table.blockSignals(False)
        if keep:
            self.select_job(keep)
        elif jobs:
            self.table.selectRow(0)
        self._buttons()

    def _update_times(self):
        for r in range(self.table.rowCount()):
            j = self.ctl.job(self.table.item(r, 0).data(Qt.ItemDataRole.UserRole))
            if j and j.active and j.started:
                self.table.item(r, 3).setText(J.fmt_elapsed(j.elapsed()))

    def _select(self):
        rows = self.table.selectionModel().selectedRows()
        jid = self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None
        if jid != self.current:
            self.current = jid
            self.logview.setPlainText(self.ctl.logs.get(jid, "") if jid else "")
            self.logview.moveCursor(QTextCursor.MoveOperation.End)
            j = self._job()
            if j and j.launch != "local" and not self.ctl.logs.get(jid) and j.remote_dir and not j.active:
                j.log_offset = 0
                self._fetch_log(j)
        self._buttons()

    def _fetch_log(self, j):
        prof = self.ctl.profile(j.profile)
        if prof is None:
            return

        def ok(res):
            text, _ = res
            self.ctl._append_log(j, text, True)

        self.ctl.remote(prof, lambda conn: J.read_log(conn, j), ok, lambda e: None, quiet=True)

    def _log(self, jid, text, reset):
        if jid != self.current:
            return
        sb = self.logview.verticalScrollBar()
        at_end = sb.value() >= sb.maximum() - 4
        if reset:
            self.logview.setPlainText(self.ctl.logs.get(jid, ""))
        else:
            c = self.logview.textCursor()
            c.movePosition(QTextCursor.MoveOperation.End)
            c.insertText(text)
        if at_end or reset:
            self.logview.moveCursor(QTextCursor.MoveOperation.End)
            sb.setValue(sb.maximum())

    def _buttons(self):
        j = self._job()
        self.buttons["cancel"].setEnabled(bool(j and j.active and j.state not in ("downloading",)))
        self.buttons["download"].setEnabled(bool(j and j.launch != "local" and j.remote_dir and not j.active))
        self.buttons["open"].setEnabled(bool(j and J.main_output(j)))
        self.buttons["folder"].setEnabled(bool(j and os.path.isdir(j.results_dir or j.local_dir)))
        self.buttons["copy"].setEnabled(bool(j))
        self.buttons["remove"].setEnabled(any(not x.active for x in self.ctl.jobs))

    def _act(self, key):
        j = self._job()
        w = self.ctl.window
        if key == "run":
            w.run_current()
        elif key == "refresh":
            self.ctl.refresh(quiet=False)
        elif key == "cancel" and j:
            if QMessageBox.question(self, "Cancel job", f"Stop {j.label} on {j.where}?") == QMessageBox.StandardButton.Yes:
                self.ctl.cancel(j)
        elif key == "download" and j:
            self.ctl.download(j)
        elif key == "open" and j:
            self.ctl._open_output(j)
        elif key == "folder" and j:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(j.results_dir or j.local_dir))
        elif key == "copy" and j:
            QApplication.clipboard().setText(f"{j.where}:{j.remote_dir}" if j.launch != "local" else j.local_dir)
            w.statusBar().showMessage("Path copied", 2000)
        elif key == "remove":
            if j and not j.active:
                self.ctl.remove(j)
                self.current = None
            else:
                for x in [x for x in self.ctl.jobs if not x.active]:
                    self.ctl.remove(x)
                self.current = None


# ============================================================================================= run dialog
class RunDialog(QDialog):
    def __init__(self, ctl: RunController, path, lang_id, text, parent=None):
        super().__init__(parent)
        self.ctl, self.path, self.text = ctl, path, text
        self.setWindowTitle(f"Run {os.path.basename(path)}")
        self.setMinimumWidth(640)
        last = ctl.settings.value(f"run/last/{path}", {}) or {}
        if isinstance(last, str):
            import json
            try:
                last = json.loads(last)
            except ValueError:
                last = {}
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.code = QComboBox()
        for c in CODES.values():
            self.code.addItem(c.name, c.id)
        guess = last.get("code") or code_for(lang_id, path) or "serpent"
        self.code.setCurrentIndex(max(0, self.code.findData(guess)))
        form.addRow("Code", self.code)
        row = QHBoxLayout()
        self.where = QComboBox()
        for p in ctl.profiles:
            self.where.addItem(p.name if not p.remote else f"{p.name}  ({p.where()})", p.name)
        i = self.where.findData(last.get("profile", P.LOCAL_NAME))
        self.where.setCurrentIndex(max(0, i))
        srv = QPushButton("Servers…")
        srv.clicked.connect(self._servers)
        row.addWidget(self.where, 1)
        row.addWidget(srv)
        form.addRow("Run on", row)
        mrow = QHBoxLayout()
        self.direct = QRadioButton("Directly on the server")
        self.slurm = QRadioButton("Submit to Slurm")
        mrow.addWidget(self.direct)
        mrow.addWidget(self.slurm)
        mrow.addStretch(1)
        self.mode_row = QWidget()
        self.mode_row.setLayout(mrow)
        mrow.setContentsMargins(0, 0, 0, 0)
        form.addRow("Start", self.mode_row)
        prow = QHBoxLayout()
        self.threads = QSpinBox(minimum=1, maximum=1024)
        self.mpi = QSpinBox(minimum=0, maximum=100000)
        self.mpi.setSpecialValueText("none")
        prow.addWidget(QLabel("OpenMP threads"))
        prow.addWidget(self.threads)
        prow.addSpacing(16)
        prow.addWidget(QLabel("MPI processes"))
        prow.addWidget(self.mpi)
        prow.addStretch(1)
        form.addRow("Parallel", prow)
        self.args = QLineEdit(last.get("args", ""))
        self.args.setPlaceholderText("extra command-line arguments (optional)")
        form.addRow("Arguments", self.args)
        lay.addLayout(form)

        self.slurm_box = QGroupBox("Slurm")
        g = QGridLayout(self.slurm_box)
        self.partition = QLineEdit()
        self.time = QLineEdit()
        self.nodes = QSpinBox(minimum=1, maximum=10000)
        self.account = QLineEdit()
        self.extra = QPlainTextEdit()
        self.extra.setPlaceholderText("more #SBATCH options, one per line, e.g. --mem=16G")
        self.extra.setFixedHeight(46)
        g.addWidget(QLabel("Partition"), 0, 0)
        g.addWidget(self.partition, 0, 1)
        g.addWidget(QLabel("Time limit"), 0, 2)
        g.addWidget(self.time, 0, 3)
        g.addWidget(QLabel("Nodes"), 1, 0)
        g.addWidget(self.nodes, 1, 1)
        g.addWidget(QLabel("Account"), 1, 2)
        g.addWidget(self.account, 1, 3)
        g.addWidget(self.extra, 2, 0, 1, 4)
        lay.addWidget(self.slurm_box)

        self.files_box = QGroupBox("Files to copy to the server")
        fl = QVBoxLayout(self.files_box)
        self.files = QListWidget()
        self.files.setFixedHeight(90)
        fl.addWidget(self.files)
        add = QPushButton("Add Files…")
        add.clicked.connect(self._add_files)
        frow = QHBoxLayout()
        self.files_note = QLabel("")
        self.files_note.setStyleSheet("color: gray; font-size: 11px;")
        frow.addWidget(self.files_note, 1)
        frow.addWidget(add)
        fl.addLayout(frow)
        lay.addWidget(self.files_box)

        lay.addWidget(QLabel("Run script"))
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFixedHeight(150)
        self.preview.setFont(mono_font(10))
        lay.addWidget(self.preview)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color: gray; font-size: 11px;")
        lay.addWidget(self.hint)
        orow = QHBoxLayout()
        self.open_out = QCheckBox("Open the main output when finished")
        self.open_out.setChecked(last.get("open_output", True))
        self.subfolder = QCheckBox("Put server results in a new sub-folder")
        self.subfolder.setChecked(last.get("subfolder", False))
        orow.addWidget(self.open_out)
        orow.addWidget(self.subfolder)
        orow.addStretch(1)
        lay.addLayout(orow)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run_btn = bb.addButton("Run", QDialogButtonBox.ButtonRole.AcceptRole)
        self.run_btn.setDefault(True)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

        self._last = last
        self.code.currentIndexChanged.connect(self._code_changed)
        self.where.currentIndexChanged.connect(self._profile_changed)
        for w in (self.direct, self.slurm):
            w.toggled.connect(self._update)
        for w in (self.threads, self.mpi, self.nodes):
            w.valueChanged.connect(self._update)
        for w in (self.args, self.partition, self.time, self.account):
            w.textChanged.connect(self._update)
        self.extra.textChanged.connect(self._update)
        self._profile_changed(first=True)
        self._code_changed()

    # ---------------------------------------------------------------- state
    def profile(self):
        return self.ctl.profile(self.where.currentData()) or self.ctl.profiles[0]

    def _servers(self):
        cur = self.where.currentData()
        self.ctl.window.edit_servers()
        self.where.blockSignals(True)
        self.where.clear()
        for p in self.ctl.profiles:
            self.where.addItem(p.name if not p.remote else f"{p.name}  ({p.where()})", p.name)
        self.where.setCurrentIndex(max(0, self.where.findData(cur)))
        self.where.blockSignals(False)
        self._profile_changed()

    def _profile_changed(self, *_a, first=False):
        p = self.profile()
        remote = p.remote
        self.mode_row.setVisible(remote)
        self.files_box.setVisible(remote)
        self.subfolder.setVisible(remote)
        same = first and self._last.get("profile") == p.name
        launch = self._last.get("launch") if same and self._last.get("launch") in ("direct", "slurm") else p.launch
        (self.slurm if launch == "slurm" else self.direct).setChecked(True)
        self.threads.setValue(int(self._last.get("threads", p.threads)) if same else p.threads)
        self.mpi.setValue(int(self._last.get("mpi", 0)) if same else 0)
        s = dict(p.slurm)
        if same:
            s.update(self._last.get("slurm") or {})
        self.partition.setText(s.get("partition", ""))
        self.time.setText(s.get("time", ""))
        self.nodes.setValue(int(s.get("nodes") or 1))
        self.account.setText(s.get("account", ""))
        self.extra.setPlainText(s.get("extra", ""))
        self._update()

    def _code_changed(self):
        cid = self.code.currentData()
        self.files.clear()
        found = input_files(cid, self.path, self.text)
        prev = set(self._last.get("uploads", [])) if self._last.get("code") == cid else set()
        folder = os.path.dirname(self.path)
        for rel in found + sorted(prev - set(found)):
            if os.path.isfile(os.path.join(folder, rel)):
                it = QListWidgetItem(rel)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked)
                self.files.addItem(it)
        self.files_note.setText(f"{os.path.basename(self.path)} is always copied." +
                                (f" Found {len(found)} file(s) it refers to." if found else
                                 " Add any other files it reads (included files, source files…)."))
        self.hint.setText(CODES[cid].hint)
        self._update()

    def _add_files(self):
        folder = os.path.dirname(self.path)
        names, _ = QFileDialog.getOpenFileNames(self, "Files to copy to the server", folder)
        for n in names:
            rel = os.path.relpath(n, folder)
            if rel.startswith(".."):
                QMessageBox.warning(self, "Run", f"{n} is outside the input's folder; copy it next to the input first.")
                continue
            if not self.files.findItems(rel, Qt.MatchFlag.MatchExactly):
                it = QListWidgetItem(rel)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked)
                self.files.addItem(it)

    def uploads(self):
        return [self.files.item(i).text() for i in range(self.files.count())
                if self.files.item(i).checkState() == Qt.CheckState.Checked]

    def slurm_opts(self):
        return {"partition": self.partition.text().strip(), "time": self.time.text().strip(),
                "nodes": self.nodes.value(), "account": self.account.text().strip(),
                "extra": self.extra.toPlainText().strip()}

    def make_job(self):
        p = self.profile()
        folder = os.path.dirname(os.path.abspath(self.path))
        name = os.path.basename(self.path)
        launch = "local" if not p.remote else ("slurm" if self.slurm.isChecked() else "direct")
        job = J.Job(code=self.code.currentData(), profile=p.name, where=p.where(), launch=launch,
                    input_path=os.path.abspath(self.path), input_name=name, local_dir=folder,
                    results_dir=folder, uploads=self.uploads() if p.remote else [],
                    threads=self.threads.value(), mpi=self.mpi.value(), open_output=self.open_out.isChecked())
        if p.remote and self.subfolder.isChecked():
            job.results_dir = os.path.join(folder, f"{os.path.splitext(name)[0]}_{time.strftime('%Y%m%d-%H%M%S')}")
        job.command = J.make_command(job, p, self.args.text().strip(), launch == "slurm")
        return job, p

    def _update(self):
        self.slurm_box.setVisible(self.profile().remote and self.slurm.isChecked())
        job, p = self.make_job()
        if p.remote:
            prof = copy.deepcopy(p)
            prof.slurm = self.slurm_opts()
            import shlex
            stamp = time.strftime("%Y%m%d-%H%M%S")
            job.remote_dir = f"{p.workdir.rstrip('/')}/{os.path.splitext(job.input_name)[0]}_{stamp}"
            text = J.remote_script(job, prof).replace(f"cd {shlex.quote(job.remote_dir)} ||",
                                                      f"cd {job.remote_dir} ||")
            self.preview.setPlainText(text.replace(job.remote_dir, job.remote_dir + "_…"))
        else:
            self.preview.setPlainText(f"# runs in {job.local_dir}\n" + J.local_script(job, p))
        self.adjustSize()

    def accept(self):
        p = self.profile()
        self.ctl.settings.setValue(f"run/last/{self.path}", __import__("json").dumps({
            "code": self.code.currentData(), "profile": p.name,
            "launch": "slurm" if self.slurm.isChecked() else "direct", "threads": self.threads.value(),
            "mpi": self.mpi.value(), "args": self.args.text(), "slurm": self.slurm_opts(),
            "uploads": self.uploads(), "open_output": self.open_out.isChecked(),
            "subfolder": self.subfolder.isChecked()}))
        if p.remote and self.slurm.isChecked():
            # this run's Slurm settings go into the script
            p2 = copy.deepcopy(p)
            p2.slurm = self.slurm_opts()
            self.result_profile = p2
        else:
            self.result_profile = p
        self.result_job = self.make_job()[0]
        super().accept()


def run_with_last(ctl, path, lang_id):
    """⌘⇧B: run again with the settings last used for this file, without the dialog. Returns False if none."""
    import json
    raw = ctl.settings.value(f"run/last/{path}", "")
    try:
        last = json.loads(raw) if raw else None
    except ValueError:
        last = None
    if not last:
        return False
    p = ctl.profile(last.get("profile")) or ctl.profiles[0]
    folder = os.path.dirname(os.path.abspath(path))
    name = os.path.basename(path)
    launch = "local" if not p.remote else last.get("launch", p.launch)
    job = J.Job(code=last.get("code") or code_for(lang_id, path), profile=p.name, where=p.where(), launch=launch,
                input_path=os.path.abspath(path), input_name=name, local_dir=folder, results_dir=folder,
                uploads=[u for u in last.get("uploads", []) if os.path.isfile(os.path.join(folder, u))] if p.remote else [],
                threads=int(last.get("threads", p.threads)), mpi=int(last.get("mpi", 0)),
                open_output=last.get("open_output", True))
    if p.remote and last.get("subfolder"):
        job.results_dir = os.path.join(folder, f"{os.path.splitext(name)[0]}_{time.strftime('%Y%m%d-%H%M%S')}")
    if launch == "slurm":
        p = copy.deepcopy(p)
        p.slurm.update(last.get("slurm") or {})
    job.command = J.make_command(job, p, last.get("args", ""), launch == "slurm")
    ctl.start(job, p)
    return True


# ============================================================================================= servers
class ServersDialog(QDialog):
    def __init__(self, ctl: RunController, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.setWindowTitle("Run Servers")
        self.resize(860, 640)
        self.profiles = [copy.deepcopy(p) for p in ctl.profiles]
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._load)
        left.addWidget(self.list, 1)
        brow = QHBoxLayout()
        for label, fn in [("Add Server", self._add), ("Duplicate", self._dup), ("Delete", self._del)]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            brow.addWidget(b)
        left.addLayout(brow)
        lw = QWidget()
        lw.setLayout(left)
        lw.setFixedWidth(260)
        lay.addWidget(lw)

        right = QVBoxLayout()
        tabs = QTabWidget()
        # connection tab
        conn = QWidget()
        f = QFormLayout(conn)
        self.name = QLineEdit()
        self.host = QLineEdit()
        self.host.setPlaceholderText("galactica.example.org, an IP, or a Host alias from ~/.ssh/config")
        self.port = QSpinBox(minimum=1, maximum=65535)
        self.user = QLineEdit()
        self.auth = QComboBox()
        self.auth.addItem("Automatic: SSH agent and keys, then ask for a password", "auto")
        self.auth.addItem("SSH key only", "key")
        self.auth.addItem("Password", "password")
        krow = QHBoxLayout()
        self.key = QLineEdit()
        self.key.setPlaceholderText("default: your agent and ~/.ssh/id_* keys")
        kb = QPushButton("Browse…")
        kb.clicked.connect(self._browse_key)
        krow.addWidget(self.key, 1)
        krow.addWidget(kb)
        self.jump = QLineEdit()
        self.jump.setPlaceholderText("optional: user@gateway:22")
        self.workdir = QLineEdit()
        self.launch = QComboBox()
        self.launch.addItem("Directly on the server (background process)", "direct")
        self.launch.addItem("Submit to Slurm (sbatch)", "slurm")
        self.threads = QSpinBox(minimum=1, maximum=1024)
        self.conn_rows = []
        for label, w in [("Name", self.name), ("Host", self.host), ("Port", self.port), ("User", self.user),
                         ("Login", self.auth), ("Key file", krow), ("Jump host", self.jump),
                         ("Run folder", self.workdir), ("Start jobs", self.launch), ("Default threads", self.threads)]:
            f.addRow(label, w)
            self.conn_rows.append((label, w))
        tabs.addTab(conn, "Connection")
        # environment + executables
        envw = QWidget()
        ev = QVBoxLayout(envw)
        ev.addWidget(QLabel("Environment set-up, run before each job (shell lines):"))
        self.env = QPlainTextEdit()
        self.env.setPlaceholderText("export SERPENT_DATA=/opt/serpent/xsdata\nexport SERPENT_ACELIB=sss_endfb71.xsdata\n"
                                    "export DATAPATH=/opt/mcnp/MCNP_DATA\nmodule load openmpi")
        ev.addWidget(self.env, 1)
        g = QGridLayout()
        g.addWidget(QLabel("<b>Code</b>"), 0, 0)
        g.addWidget(QLabel("<b>Executable</b>"), 0, 1)
        g.addWidget(QLabel("<b>Command template</b> (blank = default)"), 0, 2)
        self.exe_edits, self.tpl_edits = {}, {}
        for r, c in enumerate(CODES.values(), 1):
            g.addWidget(QLabel(c.name), r, 0)
            e = QLineEdit()
            e.setPlaceholderText(c.exe)
            t = QLineEdit()
            t.setPlaceholderText(c.template)
            g.addWidget(e, r, 1)
            g.addWidget(t, r, 2)
            self.exe_edits[c.id], self.tpl_edits[c.id] = e, t
        g.setColumnStretch(2, 1)
        ev.addLayout(g)
        tip = QLabel("Template placeholders: {exe} {input} {stem} {threads} {mpi} {mpirun} {args}")
        tip.setStyleSheet("color: gray; font-size: 11px;")
        ev.addWidget(tip)
        tabs.addTab(envw, "Codes and environment")
        # slurm + downloads
        sw = QWidget()
        sf = QFormLayout(sw)
        self.s_part = QLineEdit()
        self.s_time = QLineEdit()
        self.s_nodes = QSpinBox(minimum=1, maximum=10000)
        self.s_acct = QLineEdit()
        self.s_extra = QPlainTextEdit()
        self.s_extra.setPlaceholderText("--mem=16G\n--exclusive")
        self.s_extra.setFixedHeight(70)
        self.exclude = QLineEdit()
        self.maxmb = QSpinBox(minimum=0, maximum=10_000_000)
        self.maxmb.setSuffix(" MB")
        self.maxmb.setSpecialValueText("no limit")
        for label, w in [("Partition", self.s_part), ("Time limit", self.s_time), ("Nodes", self.s_nodes),
                         ("Account", self.s_acct), ("Other #SBATCH options", self.s_extra),
                         ("Don't download", self.exclude), ("Skip files larger than", self.maxmb)]:
            sf.addRow(label, w)
        tabs.addTab(sw, "Slurm and downloads")
        right.addWidget(tabs, 1)
        trow = QHBoxLayout()
        self.test_btn = QPushButton("Test Connection")
        self.test_btn.clicked.connect(self._test)
        trow.addWidget(self.test_btn)
        trow.addStretch(1)
        right.addLayout(trow)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setFixedHeight(130)
        self.result.setPlaceholderText("Test Connection logs in, then looks for each code's executable and for sbatch.")
        right.addWidget(self.result)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        right.addWidget(bb)
        rw = QWidget()
        rw.setLayout(right)
        lay.addWidget(rw, 1)
        self.cur = -1
        self._fill_list()
        self.list.setCurrentRow(0)

    def _fill_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        for p in self.profiles:
            self.list.addItem(("🖥  " if not p.remote else "🌐  ") + p.name)
        self.list.blockSignals(False)

    def _browse_key(self):
        f, _ = QFileDialog.getOpenFileName(self, "SSH private key", os.path.expanduser("~/.ssh"))
        if f:
            self.key.setText(f)

    def _store(self):
        if not (0 <= self.cur < len(self.profiles)):
            return
        p = self.profiles[self.cur]
        if p.remote:
            p.name = self.name.text().strip() or p.host or "Server"
        p.host, p.port, p.user = self.host.text().strip(), self.port.value(), self.user.text().strip()
        p.auth, p.key_file, p.jump = self.auth.currentData(), self.key.text().strip(), self.jump.text().strip()
        p.workdir, p.launch, p.threads = self.workdir.text().strip() or "~/nucedit-runs", self.launch.currentData(), self.threads.value()
        p.env_setup = self.env.toPlainText()
        p.exes = {k: e.text().strip() for k, e in self.exe_edits.items() if e.text().strip()}
        p.templates = {k: e.text().strip() for k, e in self.tpl_edits.items() if e.text().strip()}
        p.slurm = {"partition": self.s_part.text().strip(), "time": self.s_time.text().strip(),
                   "nodes": self.s_nodes.value(), "account": self.s_acct.text().strip(),
                   "extra": self.s_extra.toPlainText().strip()}
        p.exclude, p.max_download_mb = self.exclude.text().strip(), self.maxmb.value()

    def _load(self, row):
        self._store()
        self.cur = row
        if not (0 <= row < len(self.profiles)):
            return
        p = self.profiles[row]
        self._fill_list()
        self.list.blockSignals(True)
        self.list.setCurrentRow(row)
        self.list.blockSignals(False)
        remote = p.remote
        for label, w in self.conn_rows:
            if label not in ("Default threads",):
                wid = w if isinstance(w, QWidget) else None
                if wid is not None:
                    wid.setEnabled(remote)
                else:
                    for i in range(w.count()):
                        if w.itemAt(i).widget():
                            w.itemAt(i).widget().setEnabled(remote)
        self.name.setText(p.name)
        self.host.setText(p.host)
        self.port.setValue(int(p.port or 22))
        self.user.setText(p.user)
        self.auth.setCurrentIndex(max(0, self.auth.findData(p.auth)))
        self.key.setText(p.key_file)
        self.jump.setText(p.jump)
        self.workdir.setText(p.workdir)
        self.launch.setCurrentIndex(max(0, self.launch.findData(p.launch)))
        self.threads.setValue(p.threads)
        self.env.setPlainText(p.env_setup)
        for k, e in self.exe_edits.items():
            e.setText(p.exes.get(k, ""))
        for k, e in self.tpl_edits.items():
            e.setText(p.templates.get(k, ""))
        s = p.slurm
        self.s_part.setText(s.get("partition", ""))
        self.s_time.setText(s.get("time", ""))
        self.s_nodes.setValue(int(s.get("nodes") or 1))
        self.s_acct.setText(s.get("account", ""))
        self.s_extra.setPlainText(s.get("extra", ""))
        self.exclude.setText(p.exclude)
        self.maxmb.setValue(int(p.max_download_mb or 0))
        self.result.clear()

    def _add(self):
        self._store()
        names = {p.name for p in self.profiles}
        n = 1
        while f"Server {n}" in names:
            n += 1
        self.profiles.append(P.Profile(name=f"Server {n}", kind="ssh"))
        self._fill_list()
        self.cur = -1
        self.list.setCurrentRow(len(self.profiles) - 1)
        self.host.setFocus()

    def _dup(self):
        self._store()
        if 0 <= self.cur < len(self.profiles) and self.profiles[self.cur].remote:
            p = copy.deepcopy(self.profiles[self.cur])
            p.name += " copy"
            self.profiles.append(p)
            self._fill_list()
            self.cur = -1
            self.list.setCurrentRow(len(self.profiles) - 1)

    def _del(self):
        if 0 <= self.cur < len(self.profiles) and self.profiles[self.cur].remote:
            del self.profiles[self.cur]
            self.cur = -1
            self._fill_list()
            self.list.setCurrentRow(0)

    def _test(self):
        self._store()
        p = copy.deepcopy(self.profiles[self.cur])
        exes = [(c.name, p.exe(c.id)) for c in CODES.values()]
        self.result.setPlainText("Testing…")
        self.test_btn.setEnabled(False)
        if not p.remote:
            def work():
                lines = ["This computer:"]
                for name, exe in exes:
                    path = J.which_local(exe, p)
                    lines.append(f"  {'✓' if path else '✕'} {name}: {path or exe + ' not found'}")
                return "\n".join(lines)
            self.ctl._task(work, self._tested, lambda e: self._tested(f"✕ {e}"))
            return
        if not ssh_available():
            self._tested("✕ SSH support (paramiko) is not installed.")
            return

        def fn(conn):
            import shlex
            env = p.env_setup.strip()
            script = (env + "\n" if env else "") + "echo \"HOST:$(hostname) $(uname -sm)\"\n" + "".join(
                f"printf 'EXE:%s\\t%s\\n' {shlex.quote(exe)} \"$(command -v {shlex.quote(exe)} 2>/dev/null)\"\n"
                for _n, exe in exes) + "printf 'EXE:sbatch\\t%s\\n' \"$(command -v sbatch 2>/dev/null)\"\n"
            rc, out, err = conn.run(script, timeout=60)
            found = dict(ln[4:].split("\t", 1) for ln in out.splitlines() if ln.startswith("EXE:") and "\t" in ln)
            host = next((ln[5:] for ln in out.splitlines() if ln.startswith("HOST:")), "")
            lines = [f"✓ Logged in to {conn.target} ({host.strip()})", f"  Run folder: {conn.expand(p.workdir)}"]
            for name, exe in exes:
                path = found.get(exe, "")
                lines.append(f"  {'✓' if path else '✕'} {name}: {path or exe + ' not found (set the executable or the environment)'}")
            sb = found.get("sbatch", "")
            lines.append(f"  {'✓' if sb else '–'} Slurm: {sb or 'sbatch not found (start jobs directly)'}")
            if err.strip():
                lines.append("  stderr: " + err.strip()[:300])
            return "\n".join(lines)

        self.ctl.remote(p, fn, self._tested, lambda e: self._tested(f"✕ {e}"))

    def _tested(self, text):
        self.test_btn.setEnabled(True)
        self.result.setPlainText(text)

    def _save(self):
        self._store()
        names = [p.name for p in self.profiles]
        if len(set(names)) != len(names):
            QMessageBox.warning(self, "Run Servers", "Each server needs a different name.")
            return
        for p in self.profiles:
            if p.remote and not p.host:
                QMessageBox.warning(self, "Run Servers", f"“{p.name}” needs a host.")
                return
        self.ctl.profiles[:] = self.profiles
        self.ctl.save_profiles()
        if ssh_available():
            for p in self.profiles:
                _ssh().drop(p)
        self.accept()

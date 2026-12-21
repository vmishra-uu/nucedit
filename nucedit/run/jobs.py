"""Jobs: run a code on this computer or on an SSH server (directly or through Slurm) and fetch the results.

Nothing here uses Qt, so it can be tested headless. Remote functions take a connected ssh.Connection.
"""

from __future__ import annotations

import fnmatch
import json
import os
import posixpath
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Optional

from nucedit.run.codes import CODES, build_command

ACTIVE = ("preparing", "uploading", "queued", "running", "downloading")
SCRIPT = "nucedit_run.sh"
LOG = "nucedit.log"
EXIT = ".nucedit_exit"


@dataclass
class Job:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    code: str = ""
    profile: str = ""
    where: str = ""
    launch: str = "local"            # local | direct | slurm
    input_path: str = ""
    input_name: str = ""
    local_dir: str = ""
    results_dir: str = ""
    remote_dir: str = ""
    uploads: list = field(default_factory=list)
    command: str = ""
    threads: int = 1
    mpi: int = 0
    state: str = "preparing"
    message: str = ""
    pid: int = 0
    slurm_id: str = ""
    exit_code: Optional[int] = None
    created: float = field(default_factory=time.time)
    started: float = 0.0
    ended: float = 0.0
    log_offset: int = 0
    downloaded: list = field(default_factory=list)
    auto_download: bool = True
    open_output: bool = True

    @property
    def active(self):
        return self.state in ACTIVE

    @property
    def label(self):
        return f"{self.input_name} · {CODES[self.code].name if self.code in CODES else self.code}"

    def elapsed(self):
        if not self.started:
            return 0.0
        return (self.ended or time.time()) - self.started

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


def save_jobs(settings, jobs, keep=60):
    settings.setValue("run/jobs", json.dumps([j.to_dict() for j in jobs[-keep:]]))


def load_jobs(settings):
    try:
        return [Job.from_dict(d) for d in json.loads(settings.value("run/jobs", "") or "[]")]
    except (TypeError, ValueError):
        return []


def fmt_elapsed(sec):
    sec = int(sec)
    if sec < 60:
        return f"{sec}s"
    if sec < 3600:
        return f"{sec // 60}m {sec % 60:02d}s"
    return f"{sec // 3600}h {(sec % 3600) // 60:02d}m"


# ============================================================================================= scripts
def make_command(job, profile, args="", slurm=False):
    code = CODES[job.code]
    run_name = "tape1" if job.code == "sources4c" else job.input_name
    return build_command(code, run_name, profile.exe(job.code), job.threads, job.mpi, args,
                         profile.templates.get(job.code, ""), slurm)


def remote_script(job, profile, slurm_opts=None):
    """Bash script run on the server, in the run folder. Writes the exit code to .nucedit_exit."""
    lines = ["#!/bin/bash"]
    if job.launch == "slurm":
        s = dict(profile.slurm)
        s.update(slurm_opts or {})
        lines += [f"#SBATCH --job-name={_slurm_name(job.input_name)}", f"#SBATCH --output={LOG}",
                  f"#SBATCH --chdir={job.remote_dir}"]
        ntasks = job.mpi if job.mpi and job.mpi > 1 else 1
        lines.append(f"#SBATCH --ntasks={ntasks}")
        lines.append(f"#SBATCH --cpus-per-task={max(1, job.threads)}")
        if s.get("nodes"):
            lines.append(f"#SBATCH --nodes={s['nodes']}")
        if s.get("partition"):
            lines.append(f"#SBATCH --partition={s['partition']}")
        if s.get("time"):
            lines.append(f"#SBATCH --time={s['time']}")
        if s.get("account"):
            lines.append(f"#SBATCH --account={s['account']}")
        for ln in (s.get("extra") or "").splitlines():
            ln = ln.strip()
            if ln:
                lines.append(ln if ln.startswith("#SBATCH") else f"#SBATCH {ln}")
    lines += ["", "# Written by NucEdit. Edit the run settings in NucEdit rather than this file.",
              f"cd {shlex.quote(job.remote_dir)} || exit 1",
              f"export OMP_NUM_THREADS={max(1, job.threads)}"]
    if profile.env_setup.strip():
        lines += ["", "# environment set-up from the server profile", profile.env_setup.strip()]
    lines += ["", 'echo "[nucedit] $(date) start on $(hostname) in $PWD"',
              f"printf '%s\\n' {shlex.quote('[nucedit] ' + job.command)}",
              job.command,
              "rc=$?",
              f"echo $rc > {EXIT}",
              'echo "[nucedit] $(date) finished, exit code $rc"',
              "exit $rc", ""]
    return "\n".join(lines)


def _slurm_name(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)[:40] or "nucedit"


def local_script(job, profile):
    if sys.platform == "win32":      # cmd.exe runs one line: chain the set-up commands
        return " && ".join([ln.strip() for ln in profile.env_setup.splitlines() if ln.strip()] + [job.command])
    lines = [f"export OMP_NUM_THREADS={max(1, job.threads)}"]
    if profile.env_setup.strip():
        lines.append(profile.env_setup.strip())
    lines.append(job.command)
    return "\n".join(lines)


# ============================================================================================= local
_LOGIN_ENV = None


def login_env():
    """The environment of the user's login shell (apps started from the macOS Finder miss ~/.zshrc settings)."""
    global _LOGIN_ENV
    if _LOGIN_ENV is not None:
        return dict(_LOGIN_ENV)
    env = dict(os.environ)
    if sys.platform == "darwin":
        shell = os.environ.get("SHELL", "/bin/zsh")
        try:
            out = subprocess.run([shell, "-ilc", "env"], capture_output=True, text=True, timeout=8,
                                 stdin=subprocess.DEVNULL).stdout
            for line in out.splitlines():
                k, sep, v = line.partition("=")
                if sep and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
                    env[k] = v
        except Exception:
            pass
    _LOGIN_ENV = env
    return dict(env)


class LocalProcess:
    """Runs a job in its input folder; streams output to on_output(text) and calls on_exit(code)."""

    def __init__(self, job, profile, on_output, on_exit):
        self.job, self.profile = job, profile
        self.on_output, self.on_exit = on_output, on_exit
        self.proc = None
        self.cancelled = False

    def start(self):
        job = self.job
        if job.code == "sources4c" and job.input_name != "tape1":
            dst = os.path.join(job.local_dir, "tape1")
            src = os.path.join(job.local_dir, job.input_name)
            if os.path.exists(dst) and open(dst, "rb").read() != open(src, "rb").read():
                raise RuntimeError("SOURCES-4C reads its input from a file called tape1, and this folder already has a "
                                   "different tape1. Rename or move it, or name your input tape1.")
            shutil.copyfile(src, dst)
        script = local_script(job, self.profile)
        env = login_env()
        env["OMP_NUM_THREADS"] = str(max(1, job.threads))
        if sys.platform == "win32":
            self.proc = subprocess.Popen(script, shell=True, cwd=job.local_dir, env=env, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                         creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                                         | getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            self.proc = subprocess.Popen(["/bin/bash", "-c", script], cwd=job.local_dir, env=env,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                         start_new_session=True)
        job.pid = self.proc.pid
        job.started = time.time()
        job.state = "running"
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        fd = self.proc.stdout
        while True:
            chunk = fd.read1(65536) if hasattr(fd, "read1") else fd.read(4096)
            if not chunk:
                break
            self.on_output(chunk.decode("utf-8", "replace"))
        rc = self.proc.wait()
        self.on_exit(rc)

    def cancel(self):
        self.cancelled = True
        if self.proc is None or self.proc.poll() is not None:
            return
        try:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], capture_output=True)
            else:
                os.killpg(self.proc.pid, signal.SIGTERM)
                threading.Timer(8, self._kill_hard).start()
        except Exception:
            self.proc.terminate()

    def _kill_hard(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except Exception:
                pass


def which_local(exe, profile):
    """Path of an executable as the run would see it (env set-up applied), or ''."""
    if sys.platform == "win32":
        return shutil.which(exe, path=login_env().get("PATH")) or ""
    script = (profile.env_setup.strip() + "\n" if profile.env_setup.strip() else "") + f"command -v {shlex.quote(exe)}"
    try:
        r = subprocess.run(["/bin/bash", "-c", script], capture_output=True, text=True, timeout=15, env=login_env(),
                           stdin=subprocess.DEVNULL)
        return r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else ""
    except Exception:
        return ""


# ============================================================================================= remote
def remote_run_dir(conn, profile, job):
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(job.created))
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.splitext(job.input_name)[0])[:40] or "run"
    return posixpath.join(conn.expand(profile.workdir), f"{safe}_{stamp}_{job.id[:4]}")


def upload(conn, profile, job, progress=lambda msg: None):
    """Create the run folder, copy the input and its files, write the run script."""
    job.state = "uploading"
    job.remote_dir = remote_run_dir(conn, profile, job)
    conn.check(f"mkdir -p {shlex.quote(job.remote_dir)}")
    files = [job.input_name] + [u for u in job.uploads if u != job.input_name]
    dirs = sorted({posixpath.dirname(f.replace(os.sep, "/")) for f in files} - {""})
    if dirs:
        conn.check("mkdir -p " + " ".join(shlex.quote(posixpath.join(job.remote_dir, d)) for d in dirs))
    for f in files:
        progress(f"Uploading {f}")
        conn.put(os.path.join(job.local_dir, f), posixpath.join(job.remote_dir, f.replace(os.sep, "/")))
    if job.code == "sources4c" and job.input_name != "tape1":
        conn.put(os.path.join(job.local_dir, job.input_name), posixpath.join(job.remote_dir, "tape1"))
    script = remote_script(job, profile)
    conn.put_text(script, posixpath.join(job.remote_dir, SCRIPT), 0o755)
    return script


def submit(conn, job):
    d = shlex.quote(job.remote_dir)
    if job.launch == "slurm":
        out = conn.check(f"cd {d} && sbatch --parsable {SCRIPT}")
        m = re.search(r"(\d+)", out.strip().splitlines()[-1] if out.strip() else "")
        if not m:
            raise RuntimeError(f"sbatch did not return a job id: {out.strip()[:300]}")
        job.slurm_id = m.group(1)
        job.state = "queued"
        job.message = f"Slurm job {job.slurm_id}"
    else:
        cmd = (f"cd {d} && if command -v setsid >/dev/null 2>&1; then "
               f"setsid nohup bash {SCRIPT} > {LOG} 2>&1 < /dev/null & "
               f"else nohup bash {SCRIPT} > {LOG} 2>&1 < /dev/null & fi; echo $!")
        out = conn.check(cmd)
        job.pid = int(re.findall(r"\d+", out)[-1])
        job.state = "running"
        job.started = time.time()
        job.message = f"PID {job.pid}"


def poll(conn, job):
    """Update job.state / exit_code from the server. Returns True when the job has ended."""
    d = shlex.quote(job.remote_dir)
    if job.launch == "slurm":
        cmd = (f"st=$(squeue -h -j {job.slurm_id} -o %T 2>/dev/null | head -1); echo \"Q:$st\"; "
               f"if [ -f {d}/{EXIT} ]; then echo \"E:$(cat {d}/{EXIT})\"; fi; "
               f"if [ -z \"$st\" ]; then echo \"A:$(sacct -n -X -P -j {job.slurm_id} -o State 2>/dev/null | head -1)\"; fi")
    else:
        cmd = (f"if [ -f {d}/{EXIT} ]; then echo \"E:$(cat {d}/{EXIT})\"; "
               f"elif kill -0 {job.pid} 2>/dev/null; then echo R; else echo G; fi")
    rc, out, err = conn.run(cmd, timeout=60, login=job.launch == "slurm")
    lines = {ln[:2]: ln[2:].strip() for ln in out.splitlines() if len(ln) >= 2}
    ended = False
    if "E:" in lines:
        try:
            job.exit_code = int(lines["E:"])
        except ValueError:
            job.exit_code = -1
        ended = True
    elif job.launch == "slurm":
        q = lines.get("Q:", "")
        if q in ("PENDING", "CONFIGURING", "REQUEUED", "SUSPENDED", "RESV_DEL_HOLD", "REQUEUE_HOLD"):
            job.state = "queued"
            job.message = f"Slurm job {job.slurm_id}: {q.lower()}"
        elif q in ("RUNNING", "COMPLETING", "STAGE_OUT"):
            if job.state != "running" or not job.started:
                job.started = time.time()
            job.state = "running"
            job.message = f"Slurm job {job.slurm_id}: {q.lower()}"
        elif not q:
            acct = lines.get("A:", "").split()[0] if lines.get("A:") else ""
            ended = True
            job.exit_code = None
            job.message = f"Slurm job {job.slurm_id} ended" + (f": {acct.lower()}" if acct else " without an exit code")
            if acct.startswith("CANCELLED"):
                job.state = "cancelled"
    else:
        if "R" in out.split():
            job.state = "running"
        elif "G" in out.split():
            ended = True
            job.exit_code = None
            job.message = "The process stopped without writing an exit code (killed?)"
    if ended:
        job.ended = job.ended or time.time()
        if not job.started:          # finished between two checks: count from submission
            job.started = job.created
        if job.state != "cancelled":
            job.state = "done" if job.exit_code == 0 else "failed"
        if job.exit_code not in (None, 0):
            job.message = f"Exit code {job.exit_code}"
        elif job.exit_code == 0:
            job.message = f"Slurm job {job.slurm_id} finished" if job.launch == "slurm" else "Finished"
    return ended


def read_log(conn, job, limit=256 * 1024):
    data, start = conn.read_from(posixpath.join(job.remote_dir, LOG), job.log_offset, limit)
    reset = start != job.log_offset
    job.log_offset = start + len(data)
    return data.decode("utf-8", "replace"), reset


def cancel_remote(conn, job):
    if job.launch == "slurm":
        conn.run(f"scancel {job.slurm_id}", timeout=60)
    elif job.pid:
        conn.run(f"kill -TERM -- -{job.pid} 2>/dev/null || kill -TERM {job.pid} 2>/dev/null; true", timeout=30, login=False)
    job.state = "cancelled"
    job.ended = time.time()
    job.message = "Cancelled"


def download(conn, profile, job, progress=lambda msg: None):
    """Copy new files from the run folder into job.results_dir. Returns (downloaded, skipped)."""
    final = job.state if job.state in ("done", "failed", "cancelled") else "done"
    job.state = "downloading"
    os.makedirs(job.results_dir, exist_ok=True)
    patterns = [p for p in re.split(r"[\s,]+", profile.exclude or "") if p]
    uploaded = {u.replace(os.sep, "/") for u in job.uploads} | {job.input_name}
    if job.code == "sources4c":
        uploaded.add("tape1")
    limit = (profile.max_download_mb or 0) * 1024 * 1024
    got, skipped = [], []
    for rel, size, _mt in conn.walk(job.remote_dir):
        base = posixpath.basename(rel)
        if rel in uploaded or base in (SCRIPT, EXIT):
            continue
        if any(fnmatch.fnmatch(base, p) for p in patterns):
            skipped.append((rel, size, "excluded by the profile's don't-download list"))
            continue
        if limit and size > limit:
            skipped.append((rel, size, f"larger than {profile.max_download_mb} MB"))
            continue
        local_rel = f"{job.input_name}.log" if rel == LOG else rel
        dest = os.path.join(job.results_dir, *local_rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        progress(f"Downloading {rel}")
        conn.get(posixpath.join(job.remote_dir, rel), dest)
        got.append(local_rel)
    job.downloaded = got
    job.state = final
    return got, skipped


def main_output(job):
    """Local path of the file to open after the run, or None."""
    code = CODES.get(job.code)
    if not code:
        return None
    paths = [os.path.join(job.results_dir or job.local_dir, n) for n in code.main_outputs(job.input_name)]
    paths = [p for p in paths if os.path.isfile(p)]
    fresh = [p for p in paths if job.started and os.path.getmtime(p) >= job.started - 5]
    return (fresh or paths or [None])[0]

"""SSH connections to run servers (paramiko): agent and key login, password login, jump hosts, host-key checks.

NucEdit checks host keys against ~/.ssh/known_hosts and its own ~/.nucedit/known_hosts. Keys you accept in
NucEdit are written only to its own file, never to ~/.ssh/known_hosts.
"""

from __future__ import annotations

import base64
import hashlib
import os
import posixpath
import shlex
import stat
import threading

KNOWN_HOSTS = os.path.join(os.path.expanduser("~"), ".nucedit", "known_hosts")
_LOCK = threading.RLock()
_POOL: dict = {}
CREDENTIALS: dict = {}       # "user@host" -> {"password": …, "passphrase": …}  (memory only)


class HostKeyUnknown(Exception):
    def __init__(self, host, port, key):
        self.host, self.port, self.key = host, port, key
        super().__init__(f"Unknown host key for {host}")

    @property
    def fingerprint(self):
        return "SHA256:" + base64.b64encode(hashlib.sha256(self.key.asbytes()).digest()).decode().rstrip("=")

    @property
    def key_type(self):
        return self.key.get_name()


class HostKeyChanged(Exception):
    pass


class AuthRequired(Exception):
    """A password (kind 'password') or a key passphrase (kind 'passphrase') is needed."""

    def __init__(self, kind, target, message=""):
        self.kind, self.target, self.message = kind, target, message
        super().__init__(message or f"{kind} needed for {target}")


class ConnectError(Exception):
    pass


def known_name(host, port):
    return host if int(port) == 22 else f"[{host}]:{port}"


def trust_host_key(host, port, key):
    import paramiko
    os.makedirs(os.path.dirname(KNOWN_HOSTS), exist_ok=True)
    hk = paramiko.HostKeys()
    if os.path.exists(KNOWN_HOSTS):
        hk.load(KNOWN_HOSTS)
    hk.add(known_name(host, port), key.get_name(), key)
    hk.save(KNOWN_HOSTS)


def _ssh_config(alias):
    import paramiko
    path = os.path.join(os.path.expanduser("~"), ".ssh", "config")
    if not os.path.exists(path):
        return {}
    try:
        return paramiko.SSHConfig.from_path(path).lookup(alias)
    except Exception:
        return {}


def resolve(profile):
    """Host, port, user, key files, jump, proxy command after applying ~/.ssh/config."""
    cfg = _ssh_config(profile.host)
    host = cfg.get("hostname", profile.host)
    port = int(profile.port) if profile.port and int(profile.port) != 22 else int(cfg.get("port", 22))
    user = profile.user or cfg.get("user") or os.environ.get("USER") or os.environ.get("USERNAME") or ""
    keys = [os.path.expanduser(profile.key_file)] if profile.key_file else \
        [os.path.expanduser(k) for k in cfg.get("identityfile", []) if os.path.exists(os.path.expanduser(k))]
    jump = profile.jump or cfg.get("proxyjump", "")
    if jump and jump.lower() == "none":
        jump = ""
    proxy = cfg.get("proxycommand") if not jump else None
    return host, port, user, keys, jump.split(",")[0].strip() if jump else "", proxy


class _Reject:
    pass


def _client(host, port, user, keys, auth, password, passphrase, sock=None):
    import paramiko

    class Policy(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self, client, hostname, key):
            raise HostKeyUnknown(host, port, key)

    target = f"{user}@{host}"
    c = paramiko.SSHClient()
    try:
        c.load_system_host_keys()
    except Exception:
        pass
    if os.path.exists(KNOWN_HOSTS):
        try:
            c.get_host_keys().load(KNOWN_HOSTS)
        except Exception:
            pass
    c.set_missing_host_key_policy(Policy())
    kw = dict(hostname=host, port=port, username=user, timeout=20, banner_timeout=30, auth_timeout=30, sock=sock)
    if auth == "password":
        if password is None:
            raise AuthRequired("password", target)
        kw.update(password=password, look_for_keys=False, allow_agent=False)
    else:
        kw.update(key_filename=keys or None, look_for_keys=not keys, allow_agent=True, passphrase=passphrase,
                  password=password if auth == "auto" else None)
    try:
        c.connect(**kw)
    except HostKeyUnknown:
        c.close()
        raise
    except paramiko.BadHostKeyException as exc:
        c.close()
        raise HostKeyChanged(
            f"The host key of {host} has CHANGED since you last connected. This can mean someone is intercepting the "
            f"connection, or that the server was reinstalled. Check with the server's administrator, then remove the old "
            f"key from ~/.ssh/known_hosts (or {KNOWN_HOSTS}). ({exc})")
    except paramiko.PasswordRequiredException:
        c.close()
        raise AuthRequired("passphrase", target, "Your SSH key is protected by a passphrase.")
    except paramiko.AuthenticationException as exc:
        c.close()
        if auth == "key":
            raise ConnectError(f"The server did not accept your SSH key ({exc}).")
        raise AuthRequired("password", target, "" if password is None else "The password was not accepted.")
    except (OSError, paramiko.SSHException) as exc:
        c.close()
        if "No authentication methods available" in str(exc):
            if auth == "key":
                raise ConnectError("No SSH key found. Set a key file in the server profile, or add your key to the agent.")
            raise AuthRequired("password", target)
        raise ConnectError(f"Could not connect to {host}:{port}: {exc}")
    return c


class Connection:
    def __init__(self, profile):
        self.profile = profile
        self.host, self.port, self.user, self.keys, self.jump, self.proxy = resolve(profile)
        self.target = f"{self.user}@{self.host}"
        self.client = None
        self.jump_client = None
        self._sftp = None
        self._home = None
        self.lock = threading.RLock()

    # ---------------------------------------------------------------- connect
    def connect(self):
        creds = CREDENTIALS.get(self.target, {})
        sock = None
        if self.jump:
            ju, _, jh = self.jump.rpartition("@")
            jh, _, jp = jh.partition(":")
            jcreds = CREDENTIALS.get(f"{ju or self.user}@{jh}", creds)
            self.jump_client = _client(jh, int(jp or 22), ju or self.user, self.keys, self.profile.auth,
                                       jcreds.get("password"), jcreds.get("passphrase"))
            sock = self.jump_client.get_transport().open_channel("direct-tcpip", (self.host, self.port), ("127.0.0.1", 0))
        elif self.proxy:
            import paramiko
            sock = paramiko.ProxyCommand(self.proxy.replace("%h", self.host).replace("%p", str(self.port))
                                         .replace("%r", self.user))
        self.client = _client(self.host, self.port, self.user, self.keys, self.profile.auth,
                              creds.get("password"), creds.get("passphrase"), sock)
        self.client.get_transport().set_keepalive(30)
        return self

    def alive(self):
        t = self.client.get_transport() if self.client else None
        return bool(t and t.is_active())

    def close(self):
        for c in (self._sftp, self.client, self.jump_client):
            try:
                if c:
                    c.close()
            except Exception:
                pass
        self._sftp = self.client = self.jump_client = None

    # ---------------------------------------------------------------- commands
    def run(self, command, timeout=120, login=True):
        """Run a command; with login=True through `bash -lc` so the user's profile (PATH, modules) is loaded."""
        cmd = f"bash -lc {shlex.quote(command)}" if login else command
        with self.lock:
            stdin, stdout, stderr = self.client.exec_command(cmd, timeout=timeout)
            stdin.close()
            out = stdout.read().decode("utf-8", "replace")
            err = stderr.read().decode("utf-8", "replace")
            rc = stdout.channel.recv_exit_status()
        return rc, out, err

    def check(self, command, timeout=120):
        rc, out, err = self.run(command, timeout)
        if rc != 0:
            raise ConnectError(f"`{command[:120]}` failed on {self.host} (exit {rc}): {(err or out).strip()[:500]}")
        return out

    def home(self):
        if self._home is None:
            self._home = self.run("printf %s \"$HOME\"", login=False)[1].strip() or "."
        return self._home

    def expand(self, path):
        path = path.strip() or "~/nucedit-runs"
        if path == "~":
            return self.home()
        if path.startswith("~/"):
            return posixpath.join(self.home(), path[2:])
        if not path.startswith("/"):
            return posixpath.join(self.home(), path)
        return path

    # ---------------------------------------------------------------- files
    def sftp(self):
        with self.lock:
            if self._sftp is None:
                self._sftp = self.client.open_sftp()
            return self._sftp

    def put(self, local, remote, mode=None):
        s = self.sftp()
        s.put(local, remote)
        if mode is not None:
            s.chmod(remote, mode)

    def put_text(self, text, remote, mode=0o644):
        s = self.sftp()
        with s.open(remote, "w") as fh:
            fh.write(text.encode("utf-8"))
        s.chmod(remote, mode)

    def read_from(self, remote, offset, limit=512 * 1024):
        """Bytes of a remote file from offset (b'' if it does not exist yet)."""
        s = self.sftp()
        try:
            with s.open(remote, "r") as fh:
                size = fh.stat().st_size
                if offset > size:          # file was truncated / replaced
                    offset = 0
                fh.seek(offset)
                return fh.read(min(limit, size - offset)), offset
        except FileNotFoundError:
            return b"", offset
        except IOError as exc:
            if getattr(exc, "errno", None) == 2:
                return b"", offset
            raise

    def walk(self, root, depth=3):
        """[(relative path, size, mtime)] of files under root."""
        s = self.sftp()
        out = []

        def rec(d, rel, level):
            for a in s.listdir_attr(d):
                r = posixpath.join(rel, a.filename) if rel else a.filename
                if stat.S_ISDIR(a.st_mode or 0):
                    if level < depth:
                        rec(posixpath.join(d, a.filename), r, level + 1)
                elif stat.S_ISREG(a.st_mode or 0):
                    out.append((r, a.st_size or 0, a.st_mtime or 0))
        rec(root, "", 0)
        return out

    def get(self, remote, local):
        self.sftp().get(remote, local)


def connection(profile, fresh=False):
    """A connected Connection for the profile, reused while it stays alive."""
    key = (profile.name, profile.host, profile.port, profile.user, profile.auth, profile.key_file, profile.jump)
    with _LOCK:
        c = _POOL.get(key)
        if c is not None and not fresh and c.alive():
            return c
        if c is not None:
            c.close()
        c = Connection(profile).connect()
        _POOL[key] = c
        return c


def drop(profile):
    with _LOCK:
        for k in [k for k in _POOL if k[0] == profile.name]:
            _POOL.pop(k).close()


def close_all():
    with _LOCK:
        for c in _POOL.values():
            c.close()
        _POOL.clear()

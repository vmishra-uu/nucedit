"""Where codes run: this computer or SSH servers. Stored as JSON in the Qt settings (never passwords)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from nucedit.run.codes import CODES

LOCAL_NAME = "This computer"


def _default_slurm():
    return {"partition": "", "time": "24:00:00", "nodes": 1, "account": "", "extra": ""}


@dataclass
class Profile:
    name: str = LOCAL_NAME
    kind: str = "local"                  # local | ssh
    host: str = ""                       # host name, IP or a Host alias from ~/.ssh/config
    port: int = 22
    user: str = ""
    auth: str = "auto"                   # auto (agent and keys, then password) | key | password
    key_file: str = ""
    jump: str = ""                       # optional jump host: [user@]host[:port]
    workdir: str = "~/nucedit-runs"      # remote folder; each run gets a sub-folder
    launch: str = "direct"               # direct | slurm
    slurm: dict = field(default_factory=_default_slurm)
    env_setup: str = ""                  # shell lines run before the code (export …, module load …, source …)
    exes: dict = field(default_factory=dict)        # code id -> executable
    templates: dict = field(default_factory=dict)   # code id -> command template override
    threads: int = 4
    exclude: str = "runtp* *.r srctp* core core.*"   # never downloaded (glob patterns)
    max_download_mb: int = 2000

    @property
    def remote(self) -> bool:
        return self.kind == "ssh"

    def exe(self, code_id: str) -> str:
        return (self.exes.get(code_id) or "").strip() or CODES[code_id].exe

    def where(self) -> str:
        if not self.remote:
            return LOCAL_NAME
        u = f"{self.user}@" if self.user else ""
        return f"{u}{self.host}" + (f":{self.port}" if self.port and int(self.port) != 22 else "")

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Profile":
        known = {k: v for k, v in (d or {}).items() if k in cls.__dataclass_fields__}
        p = cls(**known)
        s = _default_slurm()
        s.update(p.slurm or {})
        p.slurm = s
        try:
            p.port = int(p.port or 22)
        except (TypeError, ValueError):
            p.port = 22
        return p


def load_profiles(settings) -> list:
    raw = settings.value("run/profiles", "")
    try:
        items = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        items = []
    profs = [Profile.from_dict(d) for d in items if isinstance(d, dict)]
    if not any(p.kind == "local" for p in profs):
        profs.insert(0, Profile())
    return profs


def save_profiles(settings, profiles: list):
    settings.setValue("run/profiles", json.dumps([p.to_dict() for p in profiles]))


def find(profiles: list, name: str):
    return next((p for p in profiles if p.name == name), None)

"""How to run each code: default executable, command template, outputs and the files an input needs."""

from __future__ import annotations

import glob
import os
import re
from dataclasses import dataclass

# Placeholders in command templates:
#   {exe} executable  {input} input file name  {stem} input name without extension
#   {threads} OpenMP threads  {mpi} MPI processes  {mpirun} "mpirun -np N" (or "srun" under Slurm)
#   {args} extra arguments typed in the Run dialog


@dataclass(frozen=True)
class CodeSpec:
    id: str
    name: str
    langs: tuple
    exe: str
    template: str          # serial / threaded
    mpi_template: str      # with MPI
    hint: str

    def stem(self, input_name: str) -> str:
        if self.id == "serpent":
            return input_name          # Serpent appends _res.m etc. to the full input name
        return os.path.splitext(input_name)[0]

    def main_outputs(self, input_name: str) -> list:
        """Files to open when the run finishes, in order of preference."""
        s = self.stem(input_name)
        return {
            "serpent": [f"{input_name}_res.m", f"{input_name}_dep.m", f"{input_name}_det0.m"],
            "mcnp": [f"{s}.o", "outp"],
            "scale": [f"{s}.out"],
            "openmc": ["tallies.out"],
            "openmc_py": ["tallies.out"],
            "sources4c": ["tape6"],
        }.get(self.id, [])


CODES = {
    "serpent": CodeSpec(
        "serpent", "Serpent 2", ("serpent",), "sss2",
        "{exe} -omp {threads} {args} {input}",
        "{mpirun} {exe} -omp {threads} {args} {input}",
        "Writes <input>_res.m, _dep.m, _det0.m. Needs SERPENT_DATA / SERPENT_ACELIB in the environment."),
    "mcnp": CodeSpec(
        "mcnp", "MCNP", ("mcnp",), "mcnp6",
        "{exe} i={input} o={stem}.o r={stem}.r tasks {threads} {args}",
        "{mpirun} {exe} i={input} o={stem}.o r={stem}.r tasks {threads} {args}",
        "OpenMP threads via 'tasks'. For MPI use the MPI build (often mcnp6.mpi); MCNP needs more than 2 ranks. "
        "Needs DATAPATH (xsdir) in the environment."),
    "scale": CodeSpec(
        "scale", "SCALE", ("scale",), "scalerte",
        "{exe} {args} {input}",
        "{exe} -N {mpi} {args} {input}",
        "SCALE 6.2/6.3 run with scalerte; for SCALE 6.1 set the executable to batch6.1. Writes <stem>.out."),
    "openmc": CodeSpec(
        "openmc", "OpenMC", ("openmc_xml",), "openmc",
        "{exe} -s {threads} {args}",
        "{mpirun} {exe} -s {threads} {args}",
        "Runs in the input's folder using its XML files. Needs OPENMC_CROSS_SECTIONS in the environment."),
    "openmc_py": CodeSpec(
        "openmc_py", "OpenMC (Python script)", ("openmc_py",), "python3",
        "{exe} {input} {args}",
        "{exe} {input} {args}",
        "Runs the script with Python; the script builds the model and usually calls openmc.run()."),
    "sources4c": CodeSpec(
        "sources4c", "SOURCES-4C", ("sources4c",), "sources4c",
        "{exe} {args}",
        "{exe} {args}",
        "SOURCES-4C reads tape1 from the run folder (NucEdit copies the input there as tape1) and writes tape6–tape9."),
}
LANG_TO_CODE = {lang: c.id for c in CODES.values() for lang in c.langs}


def code_for(lang_id: str, path: str = "") -> str | None:
    if path.lower().endswith(".py") and lang_id == "openmc_py":
        return "openmc_py"
    return LANG_TO_CODE.get(lang_id)


def build_command(code: CodeSpec, input_name: str, exe: str = "", threads: int = 1, mpi: int = 0,
                  args: str = "", template: str = "", slurm: bool = False) -> str:
    tpl = template or (code.mpi_template if mpi and mpi > 1 else code.template)
    mpirun = "srun" if slurm else f"mpirun -np {mpi}"
    cmd = tpl.format(exe=exe or code.exe, input=_q(input_name), stem=_q(code.stem(input_name)),
                     threads=max(1, int(threads or 1)), mpi=int(mpi or 0), mpirun=mpirun, args=args or "")
    return re.sub(r"[ \t]{2,}", " ", cmd).strip()


def _q(name: str) -> str:
    """Quote a file name for sh if it needs it."""
    if re.fullmatch(r"[A-Za-z0-9_.+,@%=/:-]+", name):
        return name
    return "'" + name.replace("'", "'\\''") + "'"


# ----------------------------------------------------------------------------------------- input files
def input_files(code_id: str, path: str, text: str | None = None) -> list:
    """Other local files this input needs on the server (relative paths, best effort)."""
    folder = os.path.dirname(os.path.abspath(path))
    if text is None:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            text = ""
    found = []

    def add(rel):
        rel = rel.strip()
        if not rel or os.path.isabs(rel):
            return
        full = os.path.normpath(os.path.join(folder, rel))
        if os.path.isfile(full) and full != os.path.abspath(path):
            r = os.path.relpath(full, folder)
            if not r.startswith("..") and r not in found:
                found.append(r)

    if code_id == "serpent":
        # every quoted name that is a file next to the input (include, pbed, ifc, det files …), recursively
        todo, seen = [(path, text)], set()
        while todo:
            p, t = todo.pop()
            if p in seen:
                continue
            seen.add(p)
            t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
            t = re.sub(r"%.*", "", t)
            for m in re.finditer(r'"([^"\n]+)"', t):
                before = len(found)
                add(m.group(1))
                if len(found) > before and re.search(r"\binclude\s*$", t[:m.start()].rsplit("\n", 1)[-1]):
                    inc = os.path.join(folder, found[-1])
                    try:
                        with open(inc, "r", encoding="utf-8", errors="replace") as fh:
                            todo.append((inc, fh.read()))
                    except OSError:
                        pass
    elif code_id == "mcnp":
        for m in re.finditer(r"^\s*read\b.*?\bfile\s*=\s*(\S+)", text, re.I | re.M):
            add(m.group(1))
    elif code_id == "scale":
        for m in re.finditer(r"\$\{?INPDIR\}?[/\\]([^\s'\"]+)", text):
            add(m.group(1))
    elif code_id == "openmc":
        for f in sorted(glob.glob(os.path.join(folder, "*.xml"))):
            add(os.path.basename(f))
    return found

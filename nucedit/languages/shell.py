"""Shell / Slurm job scripts (handy for cluster submission scripts)."""

import re

from nucedit.languages.base import Language, RuleHighlighter, Symbol
from nucedit.reference import build, card

SLURM_URL = "https://slurm.schedmd.com/sbatch.html"
SB = [
    ("--job-name", "-J NAME", "Job name."),
    ("--nodes", "-N N", "Number of nodes."),
    ("--ntasks", "-n N", "Number of tasks (MPI ranks)."),
    ("--ntasks-per-node", "N", "Tasks per node."),
    ("--cpus-per-task", "-c N", "Threads per task (OpenMP: export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK)."),
    ("--time", "-t D-HH:MM:SS", "Wall-time limit."),
    ("--mem", "SIZE", "Memory per node, e.g. 64G."),
    ("--partition", "-p NAME", "Partition / queue."),
    ("--output", "-o FILE", "stdout file (%j = job id)."),
    ("--error", "-e FILE", "stderr file."),
    ("--array", "-a 0-9", "Job array."),
    ("--exclusive", "", "Exclusive node access."),
    ("--mail-type", "BEGIN,END,FAIL", "E-mail notifications."),
]
REFERENCE = build([card("#SBATCH", "Slurm batch directive", "#SBATCH --option=value",
                        "Directive read by sbatch before the script runs.",
                        options=SB, url=SLURM_URL,
                        example="""#!/bin/bash
#SBATCH -J serpent_pin
#SBATCH -N 1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=32
#SBATCH -t 24:00:00
sss2 -omp $SLURM_CPUS_PER_TASK input""")]
                   + [card(k, f"sbatch {k}", f"#SBATCH {k}={s}" if s else f"#SBATCH {k}", d, url=SLURM_URL) for k, s, d in SB])

KW = ("if then else elif fi for while until do done case esac function in return export local source "
      "module srun mpirun mpiexec sbatch cd echo exit set unset").split()


class ShellHighlighter(RuleHighlighter):
    def build_rules(self):
        return [
            (r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", "number", 0),
            (rf"\b(?:{'|'.join(KW)})\b", "card", 0),
            (r"\$\{?\w+\}?", "builtin", 0),
            (r"(?<=\s)--?[\w\-]+", "option", 0),
            (r"\b(sss2|sss|mcnp6|mcnp5|mcnp|openmc|sources|python3?)\b", "function", 0),
            (r"\"(?:[^\"\\]|\\.)*\"|'[^']*'", "string", 0),
            (r"(?<!\$)#.*$", "comment", 0),
            (r"^\s*(#SBATCH|#PBS|#\$)\b", "card", 1),
            (r"^\s*#SBATCH\s+(--?[\w\-]+)", "option", 1),
        ]


class Shell(Language):
    id = "shell"
    name = "Shell / Slurm"
    extensions = (".sh", ".bash", ".slurm", ".sbatch", ".job", ".pbs", ".zsh")
    line_comment = "# "
    word_pattern = re.compile(r"#SBATCH|--?[\w\-]+")
    highlighter_class = ShellHighlighter
    reference = REFERENCE

    def detect(self, path, text):
        s = super().detect(path, text)
        if text.startswith("#!") and ("sh" in text.split("\n", 1)[0]):
            s = max(s, 55)
        return s

    def lookup(self, doc, line, col):
        from nucedit.languages.base import Lookup, token_at
        text = doc.findBlockByNumber(line).text()
        if not text.lstrip().startswith("#SBATCH"):
            return None
        tok = token_at(text, col, self.word_pattern)
        if not tok:
            return None
        if tok.text == "#SBATCH":
            return Lookup(self.reference["#SBATCH"])
        long = {"-J": "--job-name", "-N": "--nodes", "-n": "--ntasks", "-c": "--cpus-per-task", "-t": "--time",
                "-p": "--partition", "-o": "--output", "-e": "--error", "-a": "--array"}.get(tok.text, tok.text)
        return Lookup(self.reference["#SBATCH"], option=long)

    def symbols(self, text):
        return [Symbol(m.group(1), "function", text[:m.start()].count("\n"))
                for m in re.finditer(r"(?m)^\s*(?:function\s+)?(\w+)\s*\(\)\s*\{", text)]

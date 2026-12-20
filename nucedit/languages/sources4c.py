"""SOURCES-4C tape1 language: positional, so highlighting and lookup use the parser."""

from __future__ import annotations

import html
import re

from PyQt6.QtGui import QTextDocument

from nucedit.languages.base import Completion, CompletionContext, Language, Lookup, RuleHighlighter, Signature, Symbol, tokens
from nucedit.reference import load_user_entries
from nucedit.reference import sources4c as ref
from nucedit.reference.elements import SYMBOLS

ZAID_VARS = {"jq", "idt", "idb", "idc"}
Z_VARS = {"jzm", "jzq", "jzt", "jza", "jzb", "jzc"}
COUNT_VARS = {"idd", "id", "nz", "nzq", "nzt", "nza", "nzb", "nzc", "nq", "nt", "ntb", "ntc", "nng", "nag", "naq", "neg"}
NUMTOK = re.compile(r"[^\s,]+")

SOURCE_NUCLIDES = [(922340, "U-234"), (922350, "U-235"), (922360, "U-236"), (922380, "U-238"), (902320, "Th-232"),
                   (902280, "Th-228"), (932370, "Np-237"), (942380, "Pu-238"), (942390, "Pu-239"), (942400, "Pu-240"),
                   (942410, "Pu-241"), (942420, "Pu-242"), (952410, "Am-241"), (952421, "Am-242m"), (952430, "Am-243"),
                   (962420, "Cm-242"), (962440, "Cm-244"), (962460, "Cm-246"), (982520, "Cf-252"), (882260, "Ra-226"),
                   (842100, "Po-210")]
TARGET_NUCLIDES = [(30060, "Li-6"), (30070, "Li-7"), (40090, "Be-9"), (50100, "B-10"), (50110, "B-11"), (60130, "C-13"),
                   (70140, "N-14"), (80170, "O-17"), (80180, "O-18"), (90190, "F-19"), (110230, "Na-23"),
                   (120250, "Mg-25"), (120260, "Mg-26"), (130270, "Al-27"), (140290, "Si-29"), (140300, "Si-30")]
VALUE_CHOICES = {
    "idd": [("1", "homogeneous mixture"), ("2", "two-region interface"), ("3", "alpha beam"), ("4", "three-region interface")],
    "id": [("1", "magnitudes only"), ("2", "magnitudes and spectra")],
    "erg": [("1", "ascending spectrum bins"), ("-1", "descending")],
    "isg": [("0", "solid stopping cross sections"), ("1", "gas")],
    "nag": [("4000", "recommended number of alpha groups")],
}
for _k in ("isgq", "isgt", "isga", "isgb", "isgc"):
    VALUE_CHOICES[_k] = VALUE_CHOICES["isg"]


class SourcesHighlighter(RuleHighlighter):
    """Colours each token by the variable it represents; flags unparsed lines."""

    def build_rules(self):
        return [(r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eEdD][-+]?\d+)?(?![\w.])", "number", 0)]

    def __init__(self, document, theme):
        self._cache_rev = -1
        self._parsed = {}
        super().__init__(document, theme)

    def parsed(self):
        doc = self.document()
        if doc.revision() != self._cache_rev:
            self._parsed = ref.parse(doc.toPlainText().split("\n"))
            self._cache_rev = doc.revision()
        return self._parsed

    def highlightBlock(self, text):
        self.setCurrentBlockState(0)
        line = self.currentBlock().blockNumber()
        p = self.parsed().get(line)
        if p is None:
            self.apply_rules(text)
            if text.strip() and self._parsed and line > max(self._parsed):
                self.setFormat(0, len(text), self.fmt["error"])
            return
        if p.key.startswith("title"):
            self.setFormat(0, len(text), self.fmt["title"])
            return
        toks = tokens(text, NUMTOK)
        for i, t in enumerate(toks):
            var = p.variables[i] if i < len(p.variables) else (p.variables[-1] if p.key == "enb" else None)
            key = "number"
            if var in ZAID_VARS:
                key = "nuclide"
            elif var in Z_VARS:
                key = "type"
            elif var in COUNT_VARS:
                key = "card"
            elif var is None:
                key = "error"
            self.setFormat(t.start, t.end - t.start, self.fmt[key])
        if p.key != "enb" and len(toks) < len(p.variables) and p.key not in ("idd",):
            self.setFormat(0, len(text), self.fmt["error"])


class Sources4C(Language):
    id = "sources4c"
    name = "SOURCES-4C"
    extensions = (".s4c", ".src4c", ".tape1")
    filenames = ("tape1",)
    line_comment = None
    word_pattern = NUMTOK
    highlighter_class = SourcesHighlighter
    rehighlight_on_change = True

    def __init__(self):
        self.reference = load_user_entries(self.id, dict(ref.REFERENCE))

    def detect(self, path, text):
        s = super().detect(path, text)
        if "tape1" in path.lower() or "sources" in path.lower():
            s = max(s, 45)
        return s

    def _parse(self, doc):
        return ref.parse(doc.toPlainText().split("\n"))

    @staticmethod
    def _describe_value(var, val_text):
        try:
            v = int(float(val_text))
        except ValueError:
            return ""
        if var in ZAID_VARS:
            return " → " + html.escape(ref.zaid_name(v))
        if var in Z_VARS and 0 < v < len(SYMBOLS):
            return f" → {SYMBOLS[v]}"
        if var == "idd":
            return " → " + ref.IDD.get(v, "?")
        if var == "id":
            return " → " + {1: "magnitudes only", 2: "magnitudes + spectra"}.get(v, "?")
        if var in ("isg", "isgq", "isgt", "isga", "isgb", "isgc"):
            return " → " + {0: "solid stopping", 1: "gas stopping"}.get(v, "?")
        return ""

    def lookup(self, doc: QTextDocument, line: int, col: int):
        p = self._parse(doc).get(line)
        if p is None:
            return Lookup(self.reference["tape1"], context_html="This line is not part of the parsed tape1 structure "
                          "(extra line, or a count on an earlier card doesn't match).")
        text = doc.findBlockByNumber(line).text()
        e = self.reference.get(f"card {p.key}", self.reference["tape1"])
        ctx = f"<b>Card {p.card}</b> — {html.escape(p.help)}"
        if not p.key.startswith("title"):
            toks = tokens(text, NUMTOK)
            for i, t in enumerate(toks):
                if t.start <= col <= t.end:
                    var = p.variables[i] if i < len(p.variables) else (p.variables[-1] if p.key == "enb" else "(extra value)")
                    ctx = (f"<b>{html.escape(var)}</b> = {html.escape(t.text)}{self._describe_value(var, t.text)}"
                           f"<br><span>Card {p.card}: {html.escape(p.help)}</span>")
                    break
        return Lookup(e, option=None, context_html=ctx)

    def inlay_hints(self, doc):
        hints = {}
        for ln, p in self._parse(doc).items():
            label = p.label
            if p.values and p.key in ("jq", "idt", "idb", "idc") and p.values:
                label += f"  [{ref.zaid_name(int(p.values[0]))}]"
            elif p.values and p.key in ("jzm", "jzq", "jzt", "jza", "jzb", "jzc"):
                z = int(p.values[0])
                if 0 < z < len(SYMBOLS):
                    label += f"  [{SYMBOLS[z]}]"
            elif p.key == "idd" and p.values:
                label += f"  [{ref.IDD.get(int(p.values[0]), '?')}]"
            hints[ln] = label
        return hints

    def symbols(self, text):
        out = []
        for ln, p in ref.parse(text.split("\n")).items():
            if p.key in ("jq",) and p.values:
                out.append(Symbol(ref.zaid_name(int(p.values[0])), "source nuclide", ln))
            elif p.key in ("idt", "idb", "idc") and p.values:
                out.append(Symbol(ref.zaid_name(int(p.values[0])), "target nuclide", ln))
            elif p.key.startswith("title"):
                out.append(Symbol(text.split("\n")[ln].strip()[:40] or "(title)", "title", ln))
        return out

    def definition(self, doc, line, col):
        return None

    def _expected(self, doc, line):
        """CardLine describing what belongs on `line` (also for a new, still-empty line)."""
        lines = doc.toPlainText().split("\n")
        probe = lines[:line] + ["1 1 1 1"]
        return ref.parse(probe).get(line)

    def _slot(self, doc, line, col):
        p = self._expected(doc, line)
        if not p:
            return None, None, ""
        text = doc.findBlockByNumber(line).text()
        toks = tokens(text, NUMTOK)
        k = sum(1 for t in toks if t.end < col)
        if any(t.start <= col <= t.end for t in toks):
            k = next(i for i, t in enumerate(toks) if t.start <= col <= t.end)
        return p, k, text

    def complete(self, doc, line, col, path=None):
        p, k, text = self._slot(doc, line, col)
        if p is None or p.key.startswith("title"):
            return None
        var = p.variables[k] if k < len(p.variables) else None
        block = doc.findBlockByNumber(line)
        m = re.search(r"[^\s,]*$", text[:col])
        prefix = m.group(0)
        start = block.position() + col - len(prefix)
        items = []
        if var in ("jq",):
            items = [Completion(str(z), detail=n, kind="nuclide", filter_text=f"{z} {n}") for z, n in SOURCE_NUCLIDES]
        elif var in ("idt", "idb", "idc"):
            items = [Completion(str(z), detail=n, kind="nuclide", filter_text=f"{z} {n}") for z, n in TARGET_NUCLIDES]
        elif var in Z_VARS:
            items = [Completion(str(z), detail=SYMBOLS[z], kind="value", sort=z, filter_text=f"{z} {SYMBOLS[z]}")
                     for z in (1, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 17, 26, 40, 90, 92, 93, 94, 95, 96)]
        elif var in VALUE_CHOICES:
            items = [Completion(v, detail=d, kind="value", sort=i) for i, (v, d) in enumerate(VALUE_CHOICES[var])]
        if not items:
            return None
        return CompletionContext(items, prefix, start, auto=True, add_words=False)

    def signature(self, doc, line, col):
        p, k, text = self._slot(doc, line, col)
        if p is None:
            return None
        if p.key.startswith("title"):
            return Signature(f"card {p.card}", ["title"], 0, p.help)
        return Signature(f"card {p.card}", p.variables, min(k, len(p.variables) - 1) if p.key != "enb" else 0, p.help)

    def completions(self):
        return []

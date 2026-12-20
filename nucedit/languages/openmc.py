"""OpenMC: Python API scripts and XML input files."""

from __future__ import annotations

import html
import keyword
import re
from typing import Optional

from PyQt6.QtGui import QTextDocument

from nucedit.languages.base import Language, Lookup, RuleHighlighter, Symbol, token_at
from nucedit.reference import load_user_entries
from nucedit.reference import openmc as ref


# --------------------------------------------------------------------------
# Python
# --------------------------------------------------------------------------

BUILTINS = ("True False None self cls print len range enumerate zip list dict set tuple int float str "
            "open isinstance super sum min max abs sorted reversed any all map filter").split()


class PythonHighlighter(RuleHighlighter):
    STATE_TRIPLE_D = 2
    STATE_TRIPLE_S = 3

    def build_rules(self):
        kw = "|".join(keyword.kwlist)
        return [
            (r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?j?(?![\w.])", "number", 0),
            (rf"\b(?:{kw})\b", "card", 0),
            (rf"\b(?:{'|'.join(BUILTINS)})\b", "builtin", 0),
            (r"\b([A-Za-z_]\w*)\s*(?=\()", "function", 1),
            (r"\bopenmc(?:\.\w+)+", "type", 0),
            (r"\b(?:def|class)\s+(\w+)", "name", 1),
            (r"(?<![=!<>])\b([A-Za-z_]\w*)(?==(?!=))", "attr", 1),
            (r"@\w+(?:\.\w+)*", "operator", 0),
            (r"[rRbBfFuU]{0,2}\"(?:[^\"\\\n]|\\.)*\"", "string", 0),
            (r"[rRbBfFuU]{0,2}'(?:[^'\\\n]|\\.)*'", "string", 0),
        ]

    @staticmethod
    def comment_start(text):
        q = None
        i = 0
        while i < len(text):
            c = text[i]
            if q:
                if c == "\\":
                    i += 1
                elif text.startswith(q, i):
                    i += len(q) - 1
                    q = None
            elif text.startswith('"""', i) or text.startswith("'''", i):
                q = text[i:i + 3]
                i += 2
            elif c in "\"'":
                q = c
            elif c == "#":
                return i
            i += 1
        return -1

    def highlightBlock(self, text):
        self.setCurrentBlockState(0)
        self.apply_rules(text)
        cs = self.comment_start(text) if self.previousBlockState() not in (2, 3) else -1
        if cs >= 0:
            self.setFormat(cs, len(text) - cs, self.fmt["comment"])
        self._triple(text, '"""', self.STATE_TRIPLE_D)
        if self.currentBlockState() == 0:
            self._triple(text, "'''", self.STATE_TRIPLE_S)

    def _triple(self, text, delim, state):
        f = self.fmt["string"]
        start = 0
        if self.previousBlockState() == state:
            e = text.find(delim)
            if e == -1:
                self.setFormat(0, len(text), f)
                self.setCurrentBlockState(state)
                return
            self.setFormat(0, e + 3, f)
            start = e + 3
        while True:
            s = text.find(delim, start)
            if s == -1:
                return
            hashpos = text.find("#", start, s)
            if hashpos != -1 and text[:hashpos].count('"') % 2 == 0 and text[:hashpos].count("'") % 2 == 0:
                return
            e = text.find(delim, s + 3)
            if e == -1:
                self.setFormat(s, len(text) - s, f)
                self.setCurrentBlockState(state)
                return
            self.setFormat(s, e + 3 - s, f)
            start = e + 3


ASSIGN_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*(openmc(?:\.\w+)+)\s*\(", re.M)
DEF_RE = re.compile(r"^\s*(def|class)\s+(\w+)", re.M)
VAR_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=(?!=)", re.M)


class OpenMCPython(Language):
    id = "openmc_py"
    name = "Python (OpenMC)"
    extensions = (".py", ".pyw")
    line_comment = "# "
    word_pattern = re.compile(r"[A-Za-z_][\w.]*")
    highlighter_class = PythonHighlighter

    def __init__(self):
        self.reference = load_user_entries(self.id, dict(ref.REFERENCE))

    def detect(self, path, text):
        s = super().detect(path, text)
        if s and "openmc" in text[:50000]:
            s += 20
        return s

    def _var_types(self, text):
        out = {}
        for m in ASSIGN_RE.finditer(text):
            out.setdefault(m.group(1), m.group(2))
        return out

    def lookup(self, doc: QTextDocument, line: int, col: int) -> Optional[Lookup]:
        text = doc.findBlockByNumber(line).text()
        hash_pos = text.find("#")
        if 0 <= hash_pos < col:
            return None
        tok = token_at(text, col, self.word_pattern)
        if not tok:
            return None
        word = tok.text
        # part of dotted path under the cursor
        rel = col - tok.start
        parts = word.split(".")
        upto, acc = [], 0
        for p in parts:
            upto.append(p)
            acc += len(p) + 1
            if acc > rel:
                break
        dotted = ".".join(upto)
        full = word
        for cand in (full, dotted):
            if cand in self.reference:
                return Lookup(self.reference[cand])
        # openmc.<Class>.<method>
        if len(parts) >= 3 and ".".join(parts[:-1]) in self.reference:
            e = self.reference[".".join(parts[:-1])]
            return Lookup(e, option=parts[-1])
        # variable.attribute → resolve variable type
        types = self._var_types(doc.toPlainText())
        if len(parts) >= 2 and parts[0] in types:
            e = self.reference.get(types[parts[0]])
            if e:
                attr = parts[-1] if rel > len(parts[0]) else None
                if attr:
                    return Lookup(e, option=attr)
                return Lookup(e, context_html=f"<b>{html.escape(parts[0])}</b> is an {html.escape(types[parts[0]])}")
        if parts[0] in types and len(parts) == 1:
            e = self.reference.get(types[parts[0]])
            if e:
                return Lookup(e, context_html=f"<b>{html.escape(parts[0])}</b> = {html.escape(types[parts[0]])}(...)")
        # short alias (Material, add_nuclide ...)
        short = parts[-1]
        if short in ref.ALIASES:
            e = self.reference[ref.ALIASES[short]]
            opt = short if short != e["key"].split(".")[-1] else None
            return Lookup(e, option=opt)
        return None

    def symbols(self, text):
        out = []
        types = {}
        for i, ln in enumerate(text.split("\n")):
            m = re.match(r"^\s*([A-Za-z_]\w*)\s*=\s*(openmc(?:\.\w+)+)\s*\(", ln)
            if m and m.group(1) not in types:
                types[m.group(1)] = 1
                out.append(Symbol(m.group(1), m.group(2).split(".")[-1], i, detail=m.group(2)))
                continue
            m = re.match(r"^\s*(def|class)\s+(\w+)", ln)
            if m:
                out.append(Symbol(m.group(2), "function" if m.group(1) == "def" else "class", i))
        return out

    def definition(self, doc, line, col):
        text = doc.toPlainText()
        tok = token_at(doc.findBlockByNumber(line).text(), col, self.word_pattern)
        if not tok:
            return None
        name = tok.text.split(".")[0]
        for i, ln in enumerate(text.split("\n")):
            if i == line:
                continue
            m = re.match(rf"^\s*(?:def|class)\s+{re.escape(name)}\b|^\s*{re.escape(name)}\s*=(?!=)", ln)
            if m:
                return Symbol(name, "definition", i)
        return None

    def complete(self, doc, line, col, path=None):
        from nucedit.languages import openmc_complete
        return openmc_complete.complete_python(self, doc, line, col, path)

    def signature(self, doc, line, col):
        from nucedit.languages import openmc_complete
        return openmc_complete.signature_python(self, doc, line, col)

    def completions(self):
        return sorted(set(ref.PY_NAMES) | set(keyword.kwlist) | {"openmc", "openmc.stats", "openmc.deplete", "openmc.model"})


# --------------------------------------------------------------------------
# XML
# --------------------------------------------------------------------------

class XMLHighlighter(RuleHighlighter):
    block_comment = ("<!--", "-->")

    def build_rules(self):
        return [
            (r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.])", "number", 0),
            (r"</?\s*([\w:\-]+)", "tag", 1),
            (r"<\?\s*([\w:\-]+)", "tag", 1),
            (r"[<>/?]+", "operator", 0),
            (r"\s([\w:\-]+)\s*=", "attr", 1),
            (r"\"[^\"]*\"|'[^']*'", "string", 0),
            (r"&\w+;", "builtin", 0),
        ]


class OpenMCXML(Language):
    id = "openmc_xml"
    name = "OpenMC XML"
    extensions = (".xml",)
    block_comment = ("<!-- ", " -->")
    word_pattern = re.compile(r"[\w:\-]+")
    highlighter_class = XMLHighlighter

    def __init__(self):
        self.reference = load_user_entries(self.id, dict(ref.XML_REF))

    def detect(self, path, text):
        s = super().detect(path, text)
        if s and re.search(r"<(materials|geometry|settings|tallies|plots|model)\b", text[:5000]):
            s += 25
        return s

    def lookup(self, doc, line, col):
        text = doc.findBlockByNumber(line).text()
        tok = token_at(text, col, self.word_pattern)
        if not tok:
            return None
        before = text[:tok.start].rstrip()
        if before.endswith("<") or before.endswith("</"):
            e = self.reference.get(f"<{tok.text}>")
            return Lookup(e) if e else None
        # attribute or text: find enclosing tag on this line or above
        full = doc.toPlainText()
        pos = doc.findBlockByNumber(line).position() + col
        m = None
        for m in re.finditer(r"<\s*([\w\-]+)", full[:pos]):
            pass
        if m:
            e = self.reference.get(f"<{m.group(1)}>")
            if e:
                return Lookup(e, context_html=f"<b>{html.escape(tok.text)}</b> inside &lt;{m.group(1)}&gt;")
        return None

    def symbols(self, text):
        out = []
        for i, ln in enumerate(text.split("\n")):
            for m in re.finditer(r"<\s*(material|surface|cell|lattice|hex_lattice|tally|filter|mesh|plot)\b([^>]*)", ln):
                idm = re.search(r"\bid\s*=\s*\"([^\"]+)\"", m.group(2))
                if idm:
                    nm = re.search(r"\bname\s*=\s*\"([^\"]*)\"", m.group(2))
                    kind = "lattice" if m.group(1) == "hex_lattice" else m.group(1)
                    out.append(Symbol(idm.group(1), kind, i, detail=nm.group(1) if nm else ""))
            for m in re.finditer(r"\buniverse\s*=\s*\"(\w+)\"", ln):
                if not any(s.kind == "universe" and s.name == m.group(1) for s in out):
                    out.append(Symbol(m.group(1), "universe", i))
        return out

    def definition(self, doc, line, col):
        text = doc.findBlockByNumber(line).text()
        tok = token_at(text, col, re.compile(r"[-\w]+"))
        if not tok:
            return None
        before = text[:tok.start]
        am = re.search(r"(\w+)\s*=\s*\"[^\"]*$", before)
        if not am:
            return None
        attr = am.group(1)
        kinds = {"material": ("material",), "region": ("surface",), "fill": ("universe", "lattice"),
                 "filters": ("filter",), "mesh": ("mesh",), "outer": ("universe",), "universe": ("universe",)}.get(attr)
        if not kinds:
            return None
        name = tok.text.lstrip("-+~")
        for s in self.symbols(doc.toPlainText()):
            if s.name == name and s.kind in kinds and s.line != line:
                return s
        return None

    def complete(self, doc, line, col, path=None):
        from nucedit.languages import openmc_complete
        return openmc_complete.complete_xml(self, doc, line, col, path)

    def completions(self):
        return sorted(ref.XML_TAGS)

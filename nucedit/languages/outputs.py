"""Output-file languages: Serpent .m results, Serpent .bumat, SOURCES-4C tape6, MCNP output listings.

Each provides highlighting, hover explanations (with values decoded from the file) and an
`inspect(text, path)` method used by the Output Inspector panel.
"""

from __future__ import annotations

import html
import os
import re
from typing import Optional

from PyQt6.QtCore import QRegularExpression

from nucedit.languages.base import Language, Lookup, RuleHighlighter, Symbol, Token, cached_symbols, token_at, tokens
from nucedit.languages.serpent import Serpent
from nucedit.outputs import others, serpent_m
from nucedit.outputs.model import fmt_num, keff_text
from nucedit.reference import card
from nucedit.reference import outputs as ref
from nucedit.reference.elements import zaid_to_name

NUMRX = r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.])"
DET_COLS = ["index", "energy bin", "universe bin", "cell bin", "material bin", "lattice bin", "reaction bin",
            "z bin", "y bin", "x bin", "value", "relative error"]
ANA_KEFF_PARTS = ["total", "prompt", "delayed"]


class OutputLanguage(Language):
    is_output = True

    def inspect(self, text: str, path: str):
        return None


# ==========================================================================
# Serpent .m
# ==========================================================================

class SerpentMHighlighter(RuleHighlighter):
    line_comment_char = "%"

    def build_rules(self):
        return [
            (NUMRX, "number", 0),
            (r"\b(if|else|end|exist)\b", "builtin", 0),
            (r"\bidx\b", "builtin", 0),
            (r"[\[\]();]", "operator", 0),
            (r"^\s*([A-Za-z_]\w*)(?=\s*(\(\s*idx|=))", "card", 1),
            (r"'[^'\n]*'", "string", 0),
        ]

    def __init__(self, document, theme):
        super().__init__(document, theme)
        self._num = QRegularExpression(NUMRX)

    def highlight_line(self, text):
        self.apply_rules(text)
        # dim the relative errors in "NAME (idx, [1: N]) = [ v e v e ... ];"
        if "(idx" in text and "[" in text:
            lb = text.find("[", text.find("="))
            rb = text.rfind("]")
            if lb > 0 and rb > lb:
                it = self._num.globalMatch(text[lb:rb])
                vals = []
                while it.hasNext():
                    m = it.next()
                    vals.append((lb + m.capturedStart(0), m.capturedLength(0), m.captured(0)))
                if len(vals) >= 2 and len(vals) % 2 == 0:
                    errs = vals[1::2]
                    try:
                        if all(0 <= float(e[2]) < 1 for e in errs):
                            for s, ln, v in errs:
                                fmt = self.fmt["error"] if float(v) > 0.05 else self.fmt["comment"]
                                self.setFormat(s, ln, fmt)
                    except ValueError:
                        pass
        ci = self._comment_start(text)
        if ci >= 0:
            self.setFormat(ci, len(text) - ci, self.fmt["comment"])

    @staticmethod
    def _comment_start(s):
        q = False
        for i, c in enumerate(s):
            if c == "'":
                q = not q
            elif c == "%" and not q:
                return i
        return -1


class SerpentOutput(OutputLanguage):
    id = "serpent_out"
    name = "Serpent output (.m)"
    extensions = (".m",)
    line_comment = "% "
    word_pattern = re.compile(r"[A-Za-z_]\w*|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
    highlighter_class = SerpentMHighlighter
    reference = {}

    def __init__(self):
        self._cache = (None, None)
        self.reference = {n: ref.serpent_var_entry(n) for n in ref.SERPENT_VARS}

    def detect(self, path, text):
        base = os.path.basename(path or "").lower()
        if re.search(r"_(res|dep|det\d*|his\d*|arr\d*|core\d*|gsens\d*|sens\d*|fmtx\d*|ifp\d*)\.m$", base):
            return 75
        if base.endswith(".m") and ("exist('idx'" in text[:3000] or "NNUC" in text[:3000] or "DET" in text[:3000]):
            return 65
        return 0

    # ------------------------------------------------------------------ helpers
    def _meta(self, doc):
        """NAMES and DAYS of a dep.m (cached by revision)."""
        rev = doc.revision()
        if self._cache[0] == rev:
            return self._cache[1]
        text = doc.toPlainText()
        names, days = [], []
        m = re.search(r"^NAMES\s*=\s*\[(.*?)\];", text, re.S | re.M)
        if m:
            names = [s.strip() for s in re.findall(r"'([^']*)'", m.group(1))]
        m = re.search(r"^DAYS\s*=\s*\[(.*?)\];", text, re.S | re.M)
        if m:
            days = [float(x) for x in re.findall(r"[-+]?\d+\.?\d*(?:[eE][-+]?\d+)?", m.group(1))]
        meta = {"names": names, "days": days}
        self._cache = (rev, meta)
        return meta

    def _enclosing(self, doc, line):
        """Variable owning a line inside a multi-line [ ... ] block: (name, first data line)."""
        for k in range(line, max(-1, line - 20000), -1):
            t = doc.findBlockByNumber(k).text()
            if k < line and "];" in t:
                return None
            m = re.match(r"^\s*([A-Za-z_]\w*)\s*=\s*\[(.*)$", t)
            if m:
                return m.group(1), (k if re.search(r"\d", m.group(2)) else k + 1)
        return None

    # ------------------------------------------------------------------ hover
    def lookup(self, doc, line, col):
        text = doc.findBlockByNumber(line).text()
        ci = SerpentMHighlighter._comment_start(text)
        if 0 <= ci < col:
            return None
        tok = token_at(text, col, self.word_pattern)
        if not tok:
            return None
        m = re.match(r"^\s*([A-Za-z_]\w*)\s*(\(\s*idx[^)]*\))?\s*=\s*(.*)$", text)
        if m:
            name = m.group(1)
            entry = ref.serpent_var_entry(name) or card(name, "Serpent output variable", text.strip()[:90],
                                                         "Variable written by Serpent.", url=ref.SERPENT_OUT)
            ctx = self._value_context(name, m.group(3), tok, text)
            return Lookup(entry, context_html=ctx)
        enc = self._enclosing(doc, line)
        if enc:
            name, first = enc
            entry = ref.serpent_var_entry(name) or card(name, "Serpent output array", f"{name} = [ … ];", "Array data.",
                                                         url=ref.SERPENT_OUT)
            nums = [t for t in tokens(text, re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"))]
            ci_ = next((k for k, t in enumerate(nums) if t.start <= col <= t.end), None)
            row = line - first
            ctx = None
            if ci_ is not None:
                val = nums[ci_].text
                if name.startswith("DET") and not name.endswith("E") and len(nums) >= 12:
                    ctx = f"<b>{DET_COLS[ci_] if ci_ < 12 else 'column ' + str(ci_ + 1)}</b> = {html.escape(val)}"
                    if ci_ == 10 and len(nums) > 11:
                        try:
                            v, r = float(nums[10].text), float(nums[11].text)
                            ctx += f"<br>= {fmt_num(v)} ± {fmt_num(abs(v * r))} (1σ, {r * 100:.2g} %)"
                        except ValueError:
                            pass
                elif re.match(r"(MAT_.+|TOT)_(ADENS|MDENS|A|H|SF|GSRC|ING_TOX|INH_TOX)$", name):
                    meta = self._meta(doc)
                    nuc = meta["names"][row] if 0 <= row < len(meta["names"]) else f"row {row + 1}"
                    day = meta["days"][ci_] if ci_ < len(meta["days"]) else None
                    ctx = (f"<b>{html.escape(nuc)}</b> at step {ci_}" + (f" ({fmt_num(day)} days)" if day is not None else "") +
                           f": {html.escape(val)}")
                else:
                    ctx = f"row {row + 1}, column {ci_ + 1}: {html.escape(val)}"
            return Lookup(entry, context_html=ctx)
        return None

    def _value_context(self, name, rhs, tok, line_text):
        nums = re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", rhs.split("%")[0])
        if "'" in rhs:
            sm = re.search(r"'([^']*)'", rhs)
            return f"= '{html.escape(sm.group(1))}'" if sm else None
        if name in serpent_m.NOT_PAIRS and nums:
            if name == "BURNUP" and len(nums) >= 2:
                return f"cumulative (history): <b>{nums[0]}</b> MWd/kgU<br>cumulative (realised): <b>{nums[1]}</b> MWd/kgU"
            return "= " + ", ".join(f"<b>{x}</b>" for x in nums[:8])
        if len(nums) >= 2 and len(nums) % 2 == 0 and "[" in rhs:
            try:
                vals = [float(x) for x in nums]
            except ValueError:
                return None
            pairs = [(vals[k], vals[k + 1]) for k in range(0, len(vals), 2)]
            if all(0 <= e < 1 for _, e in pairs):
                rows = []
                for k, (v, e) in enumerate(pairs[:12]):
                    lab = ANA_KEFF_PARTS[k] if name == "ANA_KEFF" and k < 3 else (f"group {k + 1}" if name.startswith(("INF_", "B1_", "CMM_")) else f"#{k + 1}")
                    if "KEFF" in name or "KINF" in name:
                        rows.append(f"{lab}: <b>{keff_text(v, e)}</b>")
                    else:
                        rows.append(f"{lab}: <b>{fmt_num(v)}</b> ± {e * 100:.2g} %")
                return "<br>".join(rows)
        if len(nums) == 1:
            return f"= <b>{html.escape(nums[0])}</b>"
        return None

    # ------------------------------------------------------------------ inlay hints: decoded k-eff / burnup
    def inlay_hints(self, doc):
        hints = {}
        block = doc.firstBlock()
        n = 0
        while block.isValid() and n < 400000:
            t = block.text()
            if t[:1].isupper() and "(idx" in t:
                m = re.match(r"^(ANA_KEFF|IMP_KEFF|COL_KEFF|ABS_KEFF|ABS_KINF|INF_KINF|B1_KINF)\s*\(idx[^=]*=\s*\[\s*(\S+)\s+(\S+)", t)
                if m:
                    try:
                        hints[block.blockNumber()] = keff_text(float(m.group(2)), float(m.group(3)))
                    except ValueError:
                        pass
                elif t.startswith("ADJ_IFP_IMP_BETA_EFF"):
                    m = re.search(r"\[\s*(\S+)\s+(\S+)", t)
                    if m:
                        try:
                            b = float(m.group(1))
                            hints[block.blockNumber()] = f"β_eff = {b * 1e5:.0f} pcm ± {float(m.group(2)) * 100:.2g} %"
                        except ValueError:
                            pass
            block = block.next()
            n += 1
        return hints

    # ------------------------------------------------------------------ symbols / outline
    @cached_symbols
    def symbols(self, text):
        out, seen = [], set()
        is_dep = "NNUC" in text[:5000]
        for m in re.finditer(r"(?m)^([A-Za-z_]\w*)\s*(?:\(\s*idx[^)]*\))?\s*=", text):
            name = m.group(1)
            if name in seen or name == "idx" or re.fullmatch(r"i[A-Z][a-z]?\d+\w*|i\d+", name):
                continue
            seen.add(name)
            line = text.count("\n", 0, m.start())
            mm = re.match(r"MAT_(.+?)_[A-Z_]+$", name)
            if mm:
                kind = f"material {mm.group(1)}"
            elif name.startswith("DET"):
                kind = "detector"
            elif is_dep and name.startswith("TOT_"):
                kind = "totals"
            elif is_dep:
                kind = "global"
            else:
                kind = serpent_m.res_section(name)
            out.append(Symbol(name, kind, line))
        return out

    def definition(self, doc, line, col):
        return None

    def completions(self):
        return sorted(ref.SERPENT_VARS)

    def inspect(self, text, path):
        return serpent_m.inspect(text, path)


# ==========================================================================
# Serpent .bumat
# ==========================================================================

class SerpentBumat(Serpent):
    id = "serpent_bumat"
    name = "Serpent BUMAT"
    is_output = True
    extensions = ()

    def detect(self, path, text):
        base = os.path.basename(path or "").lower()
        if re.search(r"\.bumat\d*$", base) or ".bumat" in base:
            return 80
        return 0

    def inspect(self, text, path):
        return others.inspect_bumat(text, path)


# ==========================================================================
# SOURCES-4C tape6 (and tape7-9)
# ==========================================================================

class Tape6Highlighter(RuleHighlighter):
    def build_rules(self):
        return [
            (NUMRX, "number", 0),
            (r"(?i)\b(?:[a-z]{1,2}\s?\d{1,3}m?)\b(?=\s)", "type", 0),
            (r"(?i)^.*\btable\s+i{1,3}\b.*$", "card", 0),
            (r"(?i)^.*\b(sources\s*4\w*|neutron source magnitudes|neutron source spectra)\b.*$", "title", 0),
            (r"(?i)total\s*(\((this target|all targets)\))?\s*:", "option", 0),
            (r"(?i)^\s*title:.*$", "title", 0),
            (r"(?i)\b(alpha|neutron|alphas|neutrons|sec|cm\^?3|mev|target|source|fraction|energy|rate|yield)\b", "comment", 0),
        ]

    def highlight_line(self, text):
        self.apply_rules(text)
        low = text.lower()
        if "total" in low and ":" in low:
            c = text.find(":")
            for m in re.finditer(NUMRX, text[c:]):
                self.setFormat(c + m.start(), m.end() - m.start(), self.fmt["nuclide"])


class Sources4COutput(OutputLanguage):
    id = "sources4c_out"
    name = "SOURCES-4C output"
    filenames = ("tape6", "tape7", "tape8", "tape9", "outp2")
    extensions = (".tape6",)
    word_pattern = re.compile(r"[A-Za-z()]+(?:\s\((?:this target|all targets)\))?|\S+")
    highlighter_class = Tape6Highlighter
    reference = ref.TAPE6_REF

    def detect(self, path, text):
        base = os.path.basename(path or "").lower()
        if base in self.filenames or base.startswith("tape6"):
            return 70
        if re.search(r"(?i)sources\s*4", text[:3000]) and re.search(r"(?i)neutron source", text[:5000]):
            return 62
        return 0

    def lookup(self, doc, line, col):
        text = doc.findBlockByNumber(line).text()
        low = text.lower()
        mt = re.search(r"\btable\s+(i{1,3})\b", low)
        if mt:
            return Lookup(self.reference["Table " + mt.group(1).upper()])
        for key in ("Total (all targets)", "Total (this target)"):
            if key.lower() in low:
                nums = re.findall(NUMRX, text[text.lower().find(key.lower()):])
                return Lookup(self.reference[key], context_html=f"= <b>{nums[-1]}</b> n/s/cm³" if nums else None)
        if re.match(r"\s*total\s*:", low):
            sec = self._section(doc, line)
            nums = re.findall(NUMRX, text)
            e = self.reference.get({"sf": "Table II", "dn": "Table III"}.get(sec, "Table I"))
            what = {"sf": "spontaneous fission", "dn": "delayed neutron"}.get(sec, "(α,n) source subtotal")
            return Lookup(e, context_html=f"Total {what}: <b>{nums[-1] if nums else '?'}</b> n/s/cm³")
        m = re.search(r"(?i)\b([a-z]{1,2})\s?(\d{1,3})(m?)\b", text[max(0, col - 6):col + 6])
        if m:
            from nucedit.reference.elements import SYMBOLS
            sym = m.group(1).capitalize()
            if sym in SYMBOLS:
                sec = self._section(doc, line)
                e = self.reference.get({"sf": "Table II", "dn": "Table III"}.get(sec, "Table I"))
                return Lookup(e, context_html=f"<b>{sym}-{m.group(2)}{m.group(3)}</b>")
        return None

    def _section(self, doc, line):
        for k in range(line, -1, -1):
            low = doc.findBlockByNumber(k).text().lower()
            mt = re.search(r"\btable\s+(i{1,3})\b", low)
            if mt:
                return {"i": "an", "ii": "sf", "iii": "dn"}[mt.group(1)]
        return None

    @cached_symbols
    def symbols(self, text):
        out = []
        for i, ln in enumerate(text.split("\n")):
            low = ln.lower()
            if re.search(r"\btable\s+i{1,3}\b", low):
                out.append(Symbol(ln.strip()[:60], "tables", i))
            elif "total (" in low or re.match(r"\s*total\s*:", low):
                out.append(Symbol(ln.strip()[:60], "totals", i))
        return out

    def definition(self, doc, line, col):
        return None

    def completions(self):
        return []

    def inspect(self, text, path):
        return others.inspect_tape6(text, path)


# ==========================================================================
# MCNP output
# ==========================================================================

class MCNPOutHighlighter(RuleHighlighter):
    def build_rules(self):
        return [
            (NUMRX, "number", 0),
            (r"^\s+(\d+-)\s{3,}", "comment", 1),
            (r"(?i)^\s+\d+-\s{3,}\s{0,4}c(\s.*)?$", "comment", 0),
            (r"(?i)\b(tally type|particle\(s\):|energy|volumes|areas|cell|surface|detector)\b", "option", 0),
            (r"(?i)^\s+total\b", "option", 0),
            (r"^1tally\s+\d+.*$", "card", 0),
            (r"^1.*print table\s+\d+.*$", "card", 0),
            (r"(?i)^.*final estimated combined collision/absorption/track-length keff.*$", "title", 0),
            (r"(?i)^.*(the estimated 68, 95, & 99 percent keff confidence intervals).*$", "title", 0),
            (r"(?i)\byes\b", "type", 0),
            (r"(?i)(?<=\s)no\b", "operator", 0),
            (r"(?i)^.*\bwarning\..*$", "nuclide", 0),
            (r"(?i)^.*\bcomment\..*$", "comment", 0),
            (r"(?i)^.*(fatal error|bad trouble).*$", "error", 0),
            (r"(?i)^.*(run terminated when|computer time =|mcnp\s+version).*$", "section", 0),
        ]


class MCNPOutput(OutputLanguage):
    id = "mcnp_out"
    name = "MCNP output"
    extensions = (".o", ".out", ".outp", ".mcnpo")
    filenames = ("outp", "outq", "outr", "outs")
    word_pattern = re.compile(r"\S+")
    highlighter_class = MCNPOutHighlighter
    reference = ref.MCNP_OUT_REF

    def detect(self, path, text):
        base = os.path.basename(path or "").lower()
        head = text[:6000].lower()
        if ("mcnp" in head and ("probid" in head or "code name & version" in head)):
            return 75
        if base in self.filenames and "mcnp" in head:
            return 70
        return 0

    def lookup(self, doc, line, col):
        text = doc.findBlockByNumber(line).text()
        low = text.lower()
        if "final estimated combined" in low:
            m = re.search(r"keff\s*=\s*(\S+)\s+with an estimated standard deviation of\s+(\S+)", low)
            ctx = None
            if m:
                try:
                    ctx = f"k-eff = <b>{float(m.group(1)):.5f} ± {float(m.group(2)) * 1e5:.0f} pcm</b> (1σ)"
                except ValueError:
                    pass
            return Lookup(self.reference["keff"], context_html=ctx)
        mt = re.match(r"^1(\S.*?)\s+print table\s+(\d+)", text)
        if mt:
            return Lookup(self.reference["print table"],
                          context_html=f"Print table <b>{mt.group(2)}</b>: {html.escape(ref.MCNP_TABLES.get(mt.group(2), mt.group(1)))}")
        if text.startswith("1tally"):
            m = re.match(r"^1tally\s+(\d+)", text)
            num = m.group(1) if m else "?"
            return Lookup(self.reference["tally"],
                          context_html=f"Tally <b>F{num}</b>: type {num[-1]} = {others.TALLY_TYPES.get(num[-1], '?')}")
        if "statistical checks" in low or low.strip().startswith("passed?"):
            return Lookup(self.reference["tfc"])
        if " warning." in low:
            return Lookup(self.reference["warning"])
        if "fatal error" in low or "bad trouble" in low:
            return Lookup(self.reference["fatal"])
        nums = re.findall(NUMRX, text)
        if re.match(r"^\s+(total\s+)?" + NUMRX[len("(?<![\\w.])"):], text) and len(nums) in (2, 3):
            try:
                if len(nums) == 3:
                    e, v, r = float(nums[0]), float(nums[1]), float(nums[2])
                    lab = f"bin up to <b>{fmt_num(e)} MeV</b>: "
                else:
                    v, r = float(nums[0]), float(nums[1])
                    lab = "total: " if "total" in low else ""
                where = self._where(doc, line)
                return Lookup(self.reference["tally"],
                              context_html=f"{where}{lab}<b>{fmt_num(v)}</b> ± {fmt_num(abs(v * r))} (rel. err {r:.4f})")
            except ValueError:
                pass
        return None

    def _where(self, doc, line):
        seg = tally = None
        for k in range(line, max(-1, line - 3000), -1):
            t = doc.findBlockByNumber(k).text()
            if seg is None:
                m = re.match(r"^\s*(cell|surface|detector located at)\s+(.+?)\s*$", t, re.I)
                if m:
                    seg = f"{m.group(1)} {m.group(2)}"
            m = re.match(r"^1tally\s+(\d+)", t)
            if m:
                tally = m.group(1)
                break
        parts = [p for p in (f"F{tally}" if tally else None, seg) if p]
        return (" · ".join(parts) + "<br>") if parts else ""

    @cached_symbols
    def symbols(self, text):
        out = []
        nwarn = 0
        for m in re.finditer(r"(?m)^(1tally\s+(\d+).*|1(\S.*?)\s+print table\s+(\d+).*|.*\bwarning\..*|.*fatal error.*|.*final estimated combined.*)$", text):
            ln = m.group(0)
            line = text.count("\n", 0, m.start())
            if m.group(2):
                out.append(Symbol(f"F{m.group(2)}", "tallies", line))
            elif m.group(4):
                out.append(Symbol(f"table {m.group(4)}  {m.group(3).strip()}", "print tables", line))
            elif "fatal error" in ln.lower():
                out.append(Symbol(ln.strip()[:70], "fatal errors", line))
            elif "final estimated combined" in ln:
                out.append(Symbol("final k-eff", "results", line))
            elif nwarn < 300:
                nwarn += 1
                out.append(Symbol(ln.strip()[:70], "warnings", line))
        return out

    def definition(self, doc, line, col):
        return None

    def completions(self):
        return []

    def inspect(self, text, path):
        return others.inspect_mcnp(text, path)

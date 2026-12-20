"""SCALE input language (SCALE 6.1 and 6.3).

One file can hold several sequences (=csas5 … end, =origen … end, #origens …), each with its own
input style, so a light scanner first assigns every line its sequence, input family and the
stack of open 'read …' blocks.  Highlighting, hover, symbols and completion all use that scan.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Optional

from PyQt6.QtGui import QTextDocument

from nucedit.languages.base import Language, Lookup, RuleHighlighter, Symbol, Token, cached_symbols, token_at, tokens
from nucedit.reference import load_user_entries
from nucedit.reference import scale as ref

SEQ_RE = re.compile(r"^\s*([=#])\s*([A-Za-z][\w.\-]*)")
READ_RE = re.compile(r"(?i)\bread\s+([a-z_]+)")
END_RE = re.compile(r"(?i)\bend\s+([a-z_]+)")
WORD = re.compile(r"""'[^']*'|"[^"]*"|![^!]*!|[^\s=]+=?|=""")
KENOVA_SEQS = ("csas5", "csas25", "csas5-shift", "t5-depl", "t5-depl-shift", "kenova", "tsunami-3d-k5")
NUCLIDE_RE = re.compile(r"(?i)^([a-z]{1,2})-?(\d{1,3})(m\d?)?$")
FAMILY_CODE = {"none": 0, "classic": 1, "origen": 2, "polaris": 3, "fido": 4, "shell": 5}
BLOCK_IDS = {b: i + 1 for i, b in enumerate(sorted(set(ref.BLOCK_SYNONYMS.values())))}
ELEMENTS = set("h he li be b c n o f ne na mg al si p s cl ar k ca sc ti v cr mn fe co ni cu zn ga ge as se br kr rb sr "
               "y zr nb mo tc ru rh pd ag cd in sn sb te i xe cs ba la ce pr nd pm sm eu gd tb dy ho er tm yb lu hf ta w re "
               "os ir pt au hg tl pb bi po at rn fr ra ac th pa u np pu am cm bk cf es fm".split())


@dataclass
class LineInfo:
    seq: Optional[str] = None       # sequence name, e.g. "csas5"
    family: str = "none"
    blocks: tuple = ()              # open blocks (canonical names), innermost last
    kind: str = "body"              # seq | title | library | comment | read | end | body | blank
    seq_line: int = -1


@dataclass
class Scan:
    lines: list = field(default_factory=list)   # LineInfo per line
    texts: list = field(default_factory=list)


def is_comment(text: str, family: str) -> bool:
    s = text.lstrip()
    if s.startswith("'"):
        return True
    return family in ("origen", "polaris") and s.startswith("%")


def strip_comment(text: str, family: str) -> str:
    if is_comment(text, family):
        return ""
    if family in ("origen", "polaris"):
        out, q = [], None
        for c in text:
            if q:
                if c == q:
                    q = None
            elif c in "\"'":
                q = c
            elif c == "%":
                break
            out.append(c)
        return "".join(out)
    return text


def scan(text: str) -> Scan:
    sc = Scan(texts=text.split("\n"))
    seq, fam, stack, seq_line = None, "none", [], -1
    header = 0          # classic: 1 → next line is the title, 2 → next line may be the library
    for i, t in enumerate(sc.texts):
        s = t.strip()
        info = LineInfo(seq, fam, tuple(stack), "body", seq_line)
        m = SEQ_RE.match(t)
        if m and (m.group(1) == "=" or fam in ("none", "fido", "shell") or i == 0):
            name = m.group(2).lower()
            seq, seq_line = name, i
            fam = (ref.SEQUENCES.get(name) or ("classic",))[0]
            stack = []
            header = 1 if fam == "classic" and name not in ("shell",) else 0
            sc.lines.append(LineInfo(seq, fam, (), "seq", i))
            continue
        if not s:
            info.kind = "blank"
        elif is_comment(t, fam):
            info.kind = "comment"
        elif fam == "classic" and header == 1 and READ_RE.match(s):
            header = 0           # no title/library lines (trimmed deck): straight into data blocks
        elif fam == "classic" and header == 1:
            info.kind, header = "title", 2
        elif fam == "classic" and header == 2:
            header = 0
            w = s.split()[0].lower()
            if (w in ref.LIBRARIES or re.match(r"(?i)^(v\d|ce_|\d+group|xn\d|fine_|vfine_|test-)", w)) and not READ_RE.match(s):
                info.kind = "library"
            else:
                info.kind = "body"
        if info.kind in ("body",) and fam in ("classic", "polaris", "origen", "fido", "shell"):
            low = strip_comment(t, fam).lower()
            rm = READ_RE.search(low) if fam == "classic" else None
            em = END_RE.search(low) if fam == "classic" else None
            if rm:
                name = ref.BLOCK_SYNONYMS.get(rm.group(1).split("[")[0], rm.group(1))
                info.kind = "read"
                stack.append(name)
                info.blocks = tuple(stack)
                # one-line block: read bias id=500 2 8 end bias
                if em and em.start() > rm.start():
                    stack.pop()
            elif em and em.group(1) not in ("fill", "zone", "centrmdata", "data", "fill_", "loop"):
                info.kind = "end"
                name = ref.BLOCK_SYNONYMS.get(em.group(1), em.group(1))
                if name in stack:
                    while stack and stack[-1] != name:
                        stack.pop()
                    stack.pop()
                elif name == "model":
                    stack.clear()
            elif re.fullmatch(r"\s*end\s*", low) or re.fullmatch(r"\s*end\s+data\s*", low):
                info.kind = "end"
                if "data" not in low:      # bare 'end' closes the sequence
                    if fam == "classic" and not stack or fam != "classic":
                        seq, fam, stack, header = None, "none", [], 0
                else:
                    stack.clear()
        sc.lines.append(info)
    return sc


_scan_cache: dict = {}


def cached_scan(text: str) -> Scan:
    key = hash(text)
    sc = _scan_cache.get(key)
    if sc is None:
        if len(_scan_cache) > 8:
            _scan_cache.clear()
        sc = _scan_cache[key] = scan(text)
    return sc


def keno_flavour(seq: Optional[str]) -> str:
    if not seq:
        return "vi"
    return "va" if seq in KENOVA_SEQS else "vi"


def nuclide_name(word: str) -> Optional[str]:
    m = NUCLIDE_RE.match(word)
    if m and m.group(1).lower() in ELEMENTS:
        return f"{m.group(1).capitalize()}-{m.group(2)}{m.group(3) or ''}"
    if re.fullmatch(r"\d{4,6}", word):
        z, a = int(word) // 1000, int(word) % 1000
        if 1 <= z <= 100:
            from nucedit.reference.elements import SYMBOLS
            sym = SYMBOLS[z] if z < len(SYMBOLS) else str(z)
            return f"{sym}-{a}" if a else f"{sym} (natural)"
    return None


# ==========================================================================
# Highlighter
# ==========================================================================

_alt = lambda words: "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


class ScaleHighlighter(RuleHighlighter):
    NUM = r"(?<![\w.\-$])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.])"

    def build_rules(self):
        return []

    def __init__(self, document, theme):
        from PyQt6.QtCore import QRegularExpression as R
        self._rev = -1
        self._scan = None
        I = R.PatternOption.CaseInsensitiveOption
        shapes_va = _alt(ref.KENOVA_SHAPES)
        shapes_vi = _alt(set(ref.KENOVI_SHAPES) | {"media", "boundary"})
        unit_words = _alt(set(ref.KENOVA_UNIT_WORDS) | set(ref.KENOVI_WORDS) - {"media", "boundary"})
        self.rx = {
            "num": R(self.NUM),
            "num_after_rep": R(r"(?<=\d[rpRP])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"),
            "fido_rep": R(r"(?<![\w.])\d+[rpzRPZ](?=[-+.\d\s]|$)|(?<![\w.])[aAfF]\d+(?![\w.])"),
            "kv": R(r"(?i)(?<![\w$])([a-z_][\w]*)\s*(?==)"),
            "str": R(r"'[^']*'|\"[^\"]*\"|![^!]*!"),
            "alias": R(r"\$[\w\-]+"),
            "read": R(r"(?i)\b(read|end)\s+([a-z_]+(?:\[[^\]]*\])?)"),
            "end": R(r"(?i)^\s*end\b"),
            "endfill": R(r"(?i)\bend\s+(fill|zone|centrmdata|loop)\b"),
            "fill": R(r"(?i)\b(fill|ara|nux|nuy|nuz|typ|place)\b"),
            "yesno": R(r"(?i)(?<==)\s*(yes|no|true|false|keff|b1|mirror|vacuum|white|periodic|reflective)\b"),
            "shape_va": R(rf"(?i)^\s*({shapes_va})(?=\s|$)"),
            "shape_vi": R(rf"(?i)^\s*({shapes_vi})(?=\s|$)"),
            "unitw": R(rf"(?i)^\s*(?:global\s+)?({unit_words})\b"),
            "global": R(r"(?i)^\s*(global)\b"),
            "comp_head": R(r"(?i)^\s*([a-z][\w\-()]*)\s+(\$?[\w\-]+)"),
            "cellw": R(rf"(?i)\b({_alt([k for k in ref.CELLDATA_WORDS if ' ' not in k])})\b"),
            "seq": R(r"^\s*[=#]\s*\S+"),
            "parm": R(r"(?i)\bparm\s*=\s*(\([^)]*\)|\S+)"),
            "pct": R(r"%.*$"),
            "ocall": R(r"(?i)\b([a-z_][\w]*)\s*(?=[{(])"),
            "brack": R(r"[{}\[\]()]"),
            "nucl": R(r"(?i)(?<![\w.$])[a-z]{1,2}-\d{1,3}m?\d?(?![\w.])"),
            "pcard": R(rf"(?i)^\s*({_alt(set(ref.POLARIS_CARDS) | set(ref.POLARIS_ALIAS))})(?=\s|$|:)"),
            "pname": R(r"(?<![\w.])[A-Za-z][A-Za-z0-9_]*\.\d+(?![\w.])"),
            "colon": R(r":"),
            "fido": R(r"\b\d+(\$\$|\*\*|##)"),
            "fido_t": R(r"(?i)(?<![\w.])[te](?![\w.])"),
            "hashmod": R(r"^\s*#\s*\S+"),
        }
        self._I = I
        super().__init__(document, theme)

    def scan(self):
        doc = self.document()
        if doc.revision() != self._rev or self._scan is None:
            self._scan = cached_scan(doc.toPlainText())
            self._rev = doc.revision()
        return self._scan

    def _a(self, text, key, fmt, group=0):
        self.apply(text, self.rx[key], fmt, group)

    def highlightBlock(self, text):
        n = self.currentBlock().blockNumber()
        sc = self.scan()
        info = sc.lines[n] if n < len(sc.lines) else LineInfo()
        inner = info.blocks[-1] if info.blocks else ""
        state = FAMILY_CODE.get(info.family, 0) * 256 + BLOCK_IDS.get(inner, 0) * 2 + (info.kind == "title")
        self.setCurrentBlockState(state)
        f = self.fmt
        if info.kind == "seq":
            self.setFormat(0, len(text), f["card"])
            self._a(text, "parm", "option")
            m = re.search(r"(?i)parm\s*=", text)
            if m:
                self.setFormat(m.start(), m.end() - m.start(), f["option"])
            return
        if info.kind == "comment":
            self.setFormat(0, len(text), f["comment"])
            return
        if info.kind == "title":
            self.setFormat(0, len(text), f["title"])
            return
        if info.kind == "library":
            w = text.split()[0] if text.split() else ""
            st = text.find(w)
            self.setFormat(st, len(w), f["type"] if w.lower() in ref.LIBRARIES else f["error"])
            return
        fam = info.family
        if fam == "classic":
            self._classic(text, info, inner)
        elif fam == "origen":
            self._origen(text)
        elif fam == "polaris":
            self._polaris(text)
        elif fam == "fido":
            self._fido(text)
        elif fam == "shell":
            self._a(text, "end", "section")
        else:
            self._a(text, "num", "number")
            self._a(text, "end", "section")

    # ------------------------------------------------------------------ families
    def _classic(self, text, info, inner):
        a = self._a
        a(text, "num", "number")
        a(text, "fido_rep", "operator")
        a(text, "num_after_rep", "number")
        a(text, "kv", "option", 1)
        a(text, "yesno", "builtin", 1)
        if inner == "comp":
            m = self.rx["comp_head"].match(text)
            if m.hasMatch() and m.captured(1).lower() not in ("read", "end"):
                w = m.captured(1).lower()
                key = "nuclide" if (nuclide_name(w) or w in ref.STD_COMPS or w[:4] in ("atom", "wtpt", "arbm")) else "type"
                self.setFormat(m.capturedStart(1), m.capturedLength(1), self.fmt[key])
                self.setFormat(m.capturedStart(2), m.capturedLength(2), self.fmt["name"])
        elif inner == "geom":
            va = keno_flavour(info.seq) == "va" and "model" not in info.blocks
            a(text, "shape_va" if va else "shape_vi", "type", 1)
            a(text, "unitw", "card", 1)
            a(text, "global", "card", 1)
        elif inner == "celldata":
            a(text, "cellw", "type", 1)
        elif inner == "array":
            a(text, "fill", "card", 1)
        elif inner in ("depletion", "opus"):
            a(text, "nucl", "nuclide")
        a(text, "alias", "name")
        a(text, "endfill", "section")
        a(text, "read", "section")
        a(text, "end", "section")
        a(text, "str", "string")

    def _origen(self, text):
        a = self._a
        a(text, "num", "number")
        a(text, "nucl", "nuclide")
        a(text, "kv", "option", 1)
        a(text, "ocall", "card", 1)
        a(text, "brack", "operator")
        a(text, "str", "string")
        a(text, "end", "section")
        a(text, "pct", "comment")

    def _polaris(self, text):
        a = self._a
        a(text, "num", "number")
        a(text, "kv", "option", 1)
        a(text, "pname", "name")
        a(text, "colon", "operator")
        a(text, "pcard", "card", 1)
        a(text, "str", "string")
        a(text, "end", "section")
        a(text, "pct", "comment")

    def _fido(self, text):
        a = self._a
        a(text, "num", "number")
        a(text, "fido_rep", "operator")
        a(text, "fido_t", "operator")
        a(text, "fido", "card")
        a(text, "hashmod", "card")
        a(text, "nucl", "nuclide")
        a(text, "end", "section")


# ==========================================================================
# Language
# ==========================================================================

class Scale(Language):
    id = "scale"
    name = "SCALE"
    extensions = (".scale", ".scl")
    line_comment = "' "
    word_pattern = re.compile(r"[^\s=\[\]{}(),]+=?|=")
    highlighter_class = ScaleHighlighter
    version_setting = "auto"          # "auto" | "6.1" | "6.3" (set from the View menu)

    def __init__(self):
        self.reference = load_user_entries(self.id, dict(ref.REFERENCE))

    # ---------------------------------------------------------- detection
    def detect(self, path, text):
        score = super().detect(path, text)
        head = text[:20000]
        names = "|".join(re.escape(s) for s in sorted(ref.SEQUENCES, key=len, reverse=True))
        if re.search(rf"(?im)^\s*[=#]\s*({names})\b", head):
            score = max(score, 72)
        elif re.search(r"(?im)^\s*read\s+(comp|composition|celldata|geom|geometry|param|parameter)\b", head):
            score = max(score, 45)
        return score

    def search_reference(self, query):
        """Group the card list: sequences, blocks, libraries, geometry, parameters, compositions, ORIGEN, Polaris."""
        res = super().search_reference(query)

        def rank(e):
            k = e["key"]
            order = (k.startswith("="), k.startswith("read "), k in ref.LIBRARIES,
                     k.split(" ")[0] in ref.KENOVA_SHAPES or k.split(" ")[0] in ref.KENOVI_SHAPES,
                     k.endswith("="), k in ref.STD_COMPS, k.startswith("origen:"), k.startswith("polaris:"))
            for i, flag in enumerate(order):
                if flag:
                    return i
            return len(order)
        q = query.lower().strip()
        res.sort(key=lambda e: (bool(q) and not e["key"].lower().lstrip("=").startswith(q), rank(e), e["key"].lower()))
        return res

    # ---------------------------------------------------------- version
    def effective_version(self, text: str) -> Optional[str]:
        if self.version_setting in (ref.V61, ref.V63):
            return self.version_setting
        return detect_version(text)

    # ---------------------------------------------------------- helpers
    def _ctx(self, doc: QTextDocument, line: int):
        sc = cached_scan(doc.toPlainText())
        info = sc.lines[line] if line < len(sc.lines) else LineInfo()
        return sc, info

    @staticmethod
    def line_tokens(text: str) -> list[Token]:
        return [Token(m.group(0), m.start(), m.end()) for m in WORD.finditer(text)]

    # ---------------------------------------------------------- lookup
    def lookup(self, doc, line, col):
        sc, info = self._ctx(doc, line)
        raw = sc.texts[line] if line < len(sc.texts) else ""
        text = strip_comment(raw, info.family)
        if info.kind == "comment" or col > len(text) + 1:
            return None
        R = self.reference
        ver = self.effective_version(doc.toPlainText())
        if info.kind == "seq":
            m = SEQ_RE.match(raw)
            name = m.group(2).lower() if m else ""
            mp = re.search(r"(?i)parm\s*=\s*\(?([^)]*)\)?", raw)
            if mp and col >= mp.start():
                return Lookup(R["parm"], option=_word_at(raw, col))
            e = R.get(f"={name}")
            if not e:
                return Lookup(card_unknown(f"={name}", "Unknown sequence / module name"))
            return Lookup(e, context_html=_version_note(ref.SEQUENCES[name][1], ver, "sequence"))
        if info.kind == "title":
            return Lookup(R.get("=" + (info.seq or "")) or R["end"], context_html="Problem title line (first line after the sequence name).")
        if info.kind == "library":
            w = text.split()[0].lower()
            e = R.get(w)
            if e:
                return Lookup(e, context_html=_version_note(ref.LIBRARIES[w][0], ver, "library"))
            return None
        tok = token_at(text, col, self.word_pattern)
        if not tok:
            return None
        word = tok.text.lower()
        bare = word.rstrip("=")
        inner = info.blocks[-1] if info.blocks else ""
        fam = info.family
        # read / end block keywords
        m = re.search(r"(?i)\b(read|end)\s+([a-z_]+)", text)
        if m and m.start() <= col <= m.end():
            name = ref.BLOCK_SYNONYMS.get(m.group(2).lower(), m.group(2).lower())
            e = R.get(f"read {name}")
            if e:
                return Lookup(e)
        if fam == "origen":
            e = R.get(f"origen:{bare}")
            if e:
                return Lookup(e)
            if word.endswith("=") or bare in ref.ORIGEN_KEYS:
                blk = _enclosing_call(sc.texts, line, col)
                e = R.get(f"origen:{blk}") if blk else None
                if e:
                    return Lookup(e, context_html=f"<b>{html.escape(bare)}</b> inside <b>{blk}{{…}}</b>")
            nn = nuclide_name(bare)
            return Lookup(R["origen:mat"], context_html=f"<b>{html.escape(tok.text)}</b> → {nn}") if nn else None
        if fam == "polaris":
            key = ref.POLARIS_ALIAS.get(bare, bare)
            e = R.get(f"polaris:{key}")
            if e:
                return Lookup(e)
            return None
        if fam == "fido":
            if word.endswith("$$") or word.endswith("**"):
                return Lookup(R[word[-2:]], context_html=f"array <b>{html.escape(word[:-2])}</b> ({'integer' if word.endswith('$$') else 'real'})")
            return None
        # ---- classic
        if word.endswith("=") and bare in {**ref.KENOVI_WORDS, **ref.KENOVA_UNIT_WORDS}:
            return Lookup(R[bare])
        if word.endswith("="):
            for key in (f"{bare}=",):
                e = R.get(key)
                if e:
                    blk = R.get(f"read {inner}") if inner in ("param", "burndata", "celldata") else None
                    if blk and any(o[0] == bare for o in blk["options"]):
                        return Lookup(blk, option=bare)
                    return Lookup(e)
            if bare == "den":
                return Lookup(R.get("uo2"), option="den=")
            if bare == "com":
                return Lookup(R["com"])
            if bare in ("mix", "pn") and inner == "materials":
                return Lookup(R["read materials"])
        toks = self.line_tokens(text)
        idx = next((i for i, t in enumerate(toks) if t.start <= col <= t.end), None)
        if inner == "geom" and idx is not None:
            # positional index ignoring keyword=value tokens (sides=, origin x= …)
            pos = [t for t in toks if not t.text.endswith("=") and "=" not in t.text]
            if toks[idx] in pos:
                toks, idx = pos, pos.index(toks[idx])
        if inner == "comp" and idx is not None and toks:
            head = toks[0].text.lower()
            e = R.get(head) or (R["nuclide composition"] if nuclide_name(head) else None)
            if head.startswith(("atom", "wtpt", "arbm")):
                e = R[head[:4]]
            if idx == 0:
                nn = nuclide_name(head)
                ctx = f"<b>{html.escape(toks[0].text)}</b> → {nn}" if nn else None
                return Lookup(e or R["read comp"], context_html=ctx)
            if idx == 1:
                return Lookup(e or R["read comp"], option="MIX",
                              context_html=self._mix_context(doc.toPlainText(), toks[1].text, line))
            return Lookup(e or R["read comp"])
        if inner == "geom" and toks:
            head = toks[0].text.lower()
            flav = "va" if keno_flavour(info.seq) == "va" and "model" not in info.blocks else "vi"
            shapes = ref.KENOVA_SHAPES if flav == "va" else ref.KENOVI_SHAPES
            if head in shapes:
                params, desc = shapes[head]
                key = head if (flav == "va" or head not in ref.KENOVA_SHAPES) else f"{head} (KENO-VI)"
                e = R.get(key)
                if idx and idx >= 1:
                    names = params.split()
                    k = idx - 1
                    pname = names[k] if k < len(names) else ("origin / chord / option" if flav == "va" else "modifier")
                    ctx = f"<b>{html.escape(toks[idx].text)}</b> = <b>{html.escape(pname)}</b> of {head}"
                    if pname == "MIX":
                        ctx += "<br>" + (self._mix_context(doc.toPlainText(), toks[idx].text, line) or "")
                    return Lookup(e, context_html=ctx)
                return Lookup(e)
            if head == "media" and idx:
                names = ["MIX", "BIAS", "REGION…"]
                pname = names[min(idx - 1, 2)]
                ctx = f"<b>{html.escape(toks[idx].text)}</b> = {pname}"
                if pname == "MIX":
                    ctx += "<br>" + (self._mix_context(doc.toPlainText(), toks[idx].text, line) or "")
                elif pname.startswith("REGION"):
                    ctx = f"<b>{html.escape(toks[idx].text)}</b>: {'outside' if toks[idx].text.startswith('-') else 'inside'} shape {html.escape(toks[idx].text.lstrip('-+'))}"
                return Lookup(R["media"], context_html=ctx)
            if head == "hole" and idx == 1:
                return Lookup(R["hole"], context_html=self._sym_context(doc.toPlainText(), toks[1].text, "unit", line))
        if bare in ref.CELLDATA_WORDS and R.get(bare):
            return Lookup(R[bare])
        for key in (bare, f"read {bare}"):
            if key in R and key not in ("end",):
                return Lookup(R[key])
        if bare.startswith("$"):
            return Lookup(R["read alias"], context_html=self._sym_context(doc.toPlainText(), bare, "alias", line))
        nn = nuclide_name(bare)
        if nn and inner in ("depletion", "opus", "comp"):
            return Lookup(R["nuclide composition"], context_html=f"<b>{html.escape(tok.text)}</b> → {nn}")
        kind = self.ref_kind(sc, line, text, tok)
        ctx = None
        if kind == "mixture":
            ctx = self._mix_context(doc.toPlainText(), tok.text.split("=")[-1], line)
        elif kind:
            ctx = self._sym_context(doc.toPlainText(), tok.text.lstrip("-+"), kind, line)
        if inner:
            e = R.get(f"read {inner}")
            if e:
                return Lookup(e, context_html=ctx)
        if bare == "end":
            return Lookup(R["end"])
        return None

    def _mix_context(self, text, num, line):
        syms = self.symbols(text)
        for s in syms:
            if s.kind == "mixture" and s.name == num:
                return f"mixture <b>{html.escape(num)}</b>: {html.escape(s.detail)} (line {s.line + 1})"
        for a in syms:     # TRITON alias ($fuel 1 11 21 end) holding this mixture number
            if a.kind == "alias" and num in a.detail.split():
                for s in syms:
                    if s.kind == "mixture" and s.name == a.name:
                        return (f"mixture <b>{html.escape(num)}</b> (via {html.escape(a.name)}): {html.escape(s.detail)} "
                                f"(line {s.line + 1})")
        return f"mixture <b>{html.escape(num)}</b> is not defined in a read comp block" if num.isdigit() and num != "0" else None

    def _sym_context(self, text, name, kind, line):
        for s in self.symbols(text):
            if s.kind == kind and s.name == name:
                return f"{kind} <b>{html.escape(name)}</b> defined on line {s.line + 1}"
        return None

    # ---------------------------------------------------------- symbols
    @cached_symbols
    def symbols(self, text: str) -> list[Symbol]:
        sc = cached_scan(text)
        out: list[Symbol] = []
        seen = set()
        title_for = {}
        for i, (info, raw) in enumerate(zip(sc.lines, sc.texts)):
            if info.kind == "seq":
                m = SEQ_RE.match(raw)
                out.append(Symbol(f"{m.group(1)}{m.group(2)}", "sequence", i, detail=""))
                title_for[i] = len(out) - 1
                continue
            if info.kind == "title" and info.seq_line in title_for:
                out[title_for[info.seq_line]].detail = raw.strip()[:50]
                continue
            if info.kind in ("comment", "blank", "library"):
                continue
            fam = info.family
            text_ = strip_comment(raw, fam)
            toks = text_.split()
            if not toks:
                continue
            inner = info.blocks[-1] if info.blocks else ""
            low0 = toks[0].lower()
            if info.kind == "read":
                m = READ_RE.search(text_)
                out.append(Symbol(f"read {m.group(1).lower()}", "block", i, detail=info.seq or ""))
                continue
            if fam == "classic":
                if inner == "comp" and len(toks) >= 2 and low0 not in ("end", "read"):
                    mix = toks[1]
                    key = ("mixture", info.seq_line, mix)
                    if key not in seen:
                        seen.add(key)
                        out.append(Symbol(mix, "mixture", i, detail=low0))
                    else:
                        for s in reversed(out):
                            if s.kind == "mixture" and s.name == mix:
                                if low0 not in s.detail.split(", ") and len(s.detail) < 60:
                                    s.detail += f", {low0}"
                                break
                elif inner == "alias" and low0.startswith("$"):
                    out.append(Symbol(low0, "alias", i, detail=" ".join(toks[1:-1])))
                elif inner == "geom":
                    m = re.match(r"(?i)^\s*(?:global\s+)?unit\s+(\d+)", text_)
                    if m:
                        out.append(Symbol(m.group(1), "unit", i, detail="global" if "global" in text_.lower() else ""))
                elif inner == "array":
                    for m in re.finditer(r"(?i)\bara\s*=\s*(\d+)", text_):
                        out.append(Symbol(m.group(1), "array", i))
                elif inner == "materials":
                    m = re.search(r"(?i)\bmix\s*=\s*(\S+)", text_)
                    c = re.search(r"""(?i)\bcom\s*=\s*['"!]([^'"!]*)""", text_)
                    if m and c:
                        for s in out:
                            if s.kind == "mixture" and s.name == m.group(1) and c.group(1) not in s.detail:
                                s.detail = f"{c.group(1)} · {s.detail}"
            elif fam == "origen":
                for m in re.finditer(r"(?i)\bcase\s*\(\s*([^)]*)\)", text_):
                    out.append(Symbol(m.group(1) or "case", "case", i))
            elif fam == "polaris":
                key = ref.POLARIS_ALIAS.get(low0, low0)
                if key in ("material", "composition", "pin", "geometry") and len(toks) > 1:
                    out.append(Symbol(toks[1], {"material": "material", "composition": "composition",
                                                "pin": "pin", "geometry": "geometry"}[key], i))
        return out

    def definition(self, doc, line, col):
        sc, info = self._ctx(doc, line)
        raw = sc.texts[line]
        text = strip_comment(raw, info.family)
        tok = token_at(text, col, self.word_pattern)
        if not tok:
            return None
        name = tok.text.strip("'\"=").lstrip("-+")
        kind = self.ref_kind(sc, line, text, tok)
        if not kind:
            return None
        for s in self.symbols(doc.toPlainText()):
            if s.kind == kind and s.name.lower() == name.lower() and s.line != line:
                return s
        return None

    def ref_kind(self, sc, line, text, tok) -> Optional[str]:
        """What kind of symbol is expected at this token (mixture, unit, alias…)?"""
        info = sc.lines[line]
        inner = info.blocks[-1] if info.blocks else ""
        toks = self.line_tokens(text)
        idx = next((i for i, t in enumerate(toks) if t.start == tok.start), None)
        w = tok.text
        if w.startswith("$"):
            return "alias"
        if info.family == "polaris":
            return None
        prev = toks[idx - 1].text.lower() if idx else ""
        if prev in ("mix=", "cellmix=") or re.match(r"(?i)^mix=", w):
            return "mixture"
        if inner == "geom" and toks:
            head = toks[0].text.lower()
            if head == "media" and idx == 1:
                return "mixture"
            if head in ("hole",) and idx == 1:
                return "unit"
            if head in ("array", "core") and idx == 1:
                return "array"
            flav = keno_flavour(info.seq) == "va" and "model" not in info.blocks
            if flav and head in ref.KENOVA_SHAPES and idx == 1:
                return "mixture"
        if inner == "array":
            # numbers inside fill … end fill are units
            before = text[:tok.start].lower()
            if "fill" in before or re.fullmatch(r"\d+", w):
                return "unit"
        if inner in ("depletion",) and re.fullmatch(r"\d+", w):
            return "mixture"
        if inner == "celldata" and (re.fullmatch(r"\d+", w) or w.startswith("$")) and idx is not None and idx >= 2:
            if re.fullmatch(r"(?i)(pitch|hpitch|fuelr|gapr|cladr|fueld|gapd|cladd|imodr|imodd)=", toks[idx - 2].text):
                return "mixture"
        if inner == "celldata" and re.fullmatch(r"\d+", w) and idx is not None and idx > 0:
            prevt = toks[idx - 1].text
            if "=" in prevt and prevt.lower().rstrip("0123456789.e+-=").endswith(("pitch=", "fuelr=", "gapr=", "cladr=",
                                                                                  "fueld=", "gapd=", "cladd=", "imodr=", "imodd=")):
                return "mixture"
            if re.match(r"(?i)(pitch|fuelr|gapr|cladr|fueld|gapd|cladd|imodr|imodd|hpitch)=", prevt):
                return "mixture"
        return None

    # ---------------------------------------------------------- completion / hints
    def completions(self):
        return sorted({k for k in self.reference if " " not in k and ":" not in k} | set(ref.LIBRARIES))

    def complete(self, doc, line, col, path=None):
        from nucedit.languages import scale_complete
        return scale_complete.complete(self, doc, line, col, path)

    def signature(self, doc, line, col):
        from nucedit.languages import scale_complete
        return scale_complete.signature(self, doc, line, col)

    def inlay_hints(self, doc):
        text = doc.toPlainText()
        sc = cached_scan(text)
        ver = self.effective_version(text)
        hints = {}
        for i, (info, raw) in enumerate(zip(sc.lines, sc.texts)):
            if info.kind == "library":
                w = raw.split()[0].lower()
                lib = ref.LIBRARIES.get(w)
                if not lib:
                    hints[i] = "unknown library name"
                    continue
                vers, groups, data, _ = lib
                h = f"{data} · {groups}"
                if ver and ver not in vers:
                    h += f"  ⚠ not in the SCALE {ver} library list"
                hints[i] = h
            elif info.kind == "seq":
                m = SEQ_RE.match(raw)
                s = ref.SEQUENCES.get(m.group(2).lower())
                if not s:
                    hints[i] = "unknown sequence"
                elif ver and ver not in s[1]:
                    hints[i] = f"⚠ {s[2].split('–')[0].strip()} is not available in SCALE {ver}"
        return hints


# ==========================================================================
# helpers
# ==========================================================================

def detect_version(text: str) -> Optional[str]:
    """Guess 6.1 vs 6.3 from library names and sequences used."""
    sc = cached_scan(text)
    v61 = v63 = 0
    for info, raw in zip(sc.lines, sc.texts):
        if info.kind == "library":
            vs = ref.library_versions(raw.split()[0])
            if vs == (ref.V61,):
                v61 += 1
            elif vs == (ref.V63,):
                v63 += 1
        elif info.kind == "seq":
            m = SEQ_RE.match(raw)
            s = ref.SEQUENCES.get(m.group(2).lower())
            if s and s[1] == (ref.V61,):
                v61 += 1
            elif s and s[1] == (ref.V63,):
                v63 += 1
    if v61 > v63:
        return ref.V61
    if v63 > v61:
        return ref.V63
    return None


def _version_note(vers, ver, what):
    avail = ref._vers(vers)
    if ver and ver not in vers:
        return f"<b style='color:#e06c75'>⚠ This {what} is not listed for SCALE {ver}.</b> Listed for: {avail}."
    return f"Listed for: {avail}." + (f" Checking against SCALE {ver}." if ver else "")


def _enclosing_call(texts, line, col):
    """Name of the innermost open 'name{' / 'name(' block before (line, col) in ORIGEN input."""
    stack = []
    for i in range(0, line + 1):
        t = strip_comment(texts[i], "origen")
        if i == line:
            t = t[:col]
        for m in re.finditer(r"([A-Za-z_]\w*)\s*\{|\{|\}", t):
            if m.group(0) == "}":
                if stack:
                    stack.pop()
            else:
                stack.append(m.group(1) or "")
    return stack[-1] if stack else None


def _word_at(text, col):
    t = token_at(text, col, re.compile(r"[A-Za-z0-9_\-]+"))
    return t.text if t else None


def card_unknown(key, title):
    from nucedit.reference import card
    return card(key, title, key, "Not in NucEdit's SCALE sequence list. Check the spelling or the SCALE manual.")

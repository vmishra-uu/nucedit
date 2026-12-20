"""MCNP input language (MCNP5 / MCNPX / MCNP6).

The deck is block structured: [message block +blank], title line, cell
cards, blank line, surface cards, blank line, data cards. The
highlighter tracks the block in QTextBlock user state so colouring is
section-aware.
"""

from __future__ import annotations

import html
import re
from typing import Optional

from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QTextDocument

from nucedit.languages.base import Language, Lookup, RuleHighlighter, Symbol, Token, token_at, tokens, cached_symbols
from nucedit.reference import load_user_entries
from nucedit.reference import mcnp as ref
from nucedit.reference.elements import zaid_to_name

MSG, TITLE, CELLS, SURFS, DATA, END = range(6)
SECTION_NAMES = {MSG: "message block", TITLE: "title", CELLS: "cell cards", SURFS: "surface cards",
                 DATA: "data cards", END: "after data block (ignored)"}

COMMENT_RE = re.compile(r"^\s{0,4}[cC](\s|$)")
DATA_MNEM_RE = re.compile(r"^[*+]?([A-Za-z]+)(\d*)((?::[A-Za-z#|,/*]+)?)")
_alt = lambda words: "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


def is_blank(text: str) -> bool:
    return not text.strip()


def is_comment(text: str) -> bool:
    return bool(COMMENT_RE.match(text))


def sections(lines: list[str]) -> list[int]:
    """Section index for each line (same logic as the highlighter)."""
    out = []
    sec, prev_blank = None, False
    for i, ln in enumerate(lines):
        if sec is None:
            sec = MSG if ln.strip().lower().startswith("message:") else TITLE
        elif sec == MSG and prev_blank:
            sec = TITLE
        elif sec == TITLE:
            sec = CELLS
        elif prev_blank and sec in (CELLS, SURFS, DATA):
            sec += 1
        out.append(sec)
        prev_blank = is_blank(ln) and sec != TITLE
    return out


def geom_subtoken(tok: Token, col: int) -> Token:
    """Split a geometry token like '-4:5:(-6 #3)' at union/paren boundaries."""
    if "=" in tok.text or not re.search(r"[:()]", tok.text):
        return tok
    for m in re.finditer(r"#?[-+]?[^\s:()#]+|#", tok.text):
        s, e = tok.start + m.start(), tok.start + m.end()
        if s <= col <= e:
            return Token(m.group(0), s, e)
    return tok


def strip_dollar(text: str) -> str:
    i = text.find("$")
    return text if i < 0 else text[:i]


class MCNPHighlighter(RuleHighlighter):
    column_limit = 80

    def build_rules(self):
        return []

    def __init__(self, document, theme):
        super().__init__(document, theme)
        R = QRegularExpression
        self.r_number = R(r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.])")
        self.r_zaid = R(r"(?<![\w.\-])\d{4,6}(?:\.\d{2,3}[a-zA-Z])?(?![\w.+\-])")
        self.r_zaid_lib = R(r"(?<![\w.])\d{4,6}\.\d{2,3}[a-zA-Z](?![\w.+\-])")
        self.r_sab = R(r"(?<![\w.])[a-zA-Z][\w\-]*\.\d{2,3}t(?![\w.])")
        self.r_kw = R(r"(?i)(?<![\w*])\*?([a-z]+(?::[a-z,#|/]+)?)\s*=")
        self.r_repeat = R(r"(?i)(?<![\w.])\d*(?:r|i|m|j|ilog|log)(?![\w.])")
        self.r_like = R(r"(?i)\b(like|but)\b")
        self.r_geomop = R(r"[:#()]")
        self.r_dollar = R(r"\$.*$")
        self.r_amp = R(r"&\s*$")
        self.r_surf = R(rf"(?i)^\s*([*+]?\d+)\s+(?:-?\d+\s+)?({_alt(ref.SURFACE_MNEMONICS)})(?=\s|$)")
        self.r_cellhead = R(r"^\s{0,4}(\d+)\s+(\d+)(?:\s+([-+]?[\d.eE+\-]+))?")
        self.r_datahead = R(r"^\s{0,4}([*+]?[A-Za-z]+[\d]*(?::[A-Za-z#|,/*]+)?)")
        self.r_sdefvar = R(rf"(?i)(?<![\w])({_alt(ref.SDEF_VAR_NAMES)})(?==)")

    def highlightBlock(self, text: str):
        prev = self.previousBlockState()
        if prev < 0:
            sec = MSG if text.strip().lower().startswith("message:") else TITLE
        else:
            psec, pblank = divmod(prev, 2)
            if psec == MSG and pblank:
                sec = TITLE
            elif psec == TITLE:
                sec = CELLS
            elif pblank and psec in (CELLS, SURFS, DATA):
                sec = psec + 1
            else:
                sec = psec
        blank = 1 if (is_blank(text) and sec != TITLE) else 0
        self.setCurrentBlockState(sec * 2 + blank)

        f = self.fmt
        if sec == MSG:
            self.setFormat(0, len(text), f["section"])
            return
        if sec == TITLE:
            self.setFormat(0, len(text), f["title"])
            return
        if sec == END:
            self.setFormat(0, len(text), f["comment"])
            return
        if is_comment(text):
            self.setFormat(0, len(text), f["comment"])
            return

        self.apply(text, self.r_number, "number")
        self.apply(text, self.r_repeat, "operator")
        cont = text.startswith("     ")
        if sec == CELLS:
            self.apply(text, self.r_geomop, "operator")
            self.apply(text, self.r_kw, "option", 1)
            self.apply(text, self.r_like, "card", 1)
            if not cont:
                m = self.r_cellhead.match(text)
                if m.hasMatch():
                    self.setFormat(m.capturedStart(1), m.capturedLength(1), f["name"])
        elif sec == SURFS:
            if not cont:
                m = self.r_surf.match(text)
                if m.hasMatch():
                    self.setFormat(m.capturedStart(1), m.capturedLength(1), f["name"])
                    self.setFormat(m.capturedStart(2), m.capturedLength(2), f["type"])
        elif sec == DATA:
            self.apply(text, self.r_zaid_lib, "nuclide")
            self.apply(text, self.r_sab, "nuclide")
            self.apply(text, self.r_kw, "option", 1)
            if not cont:
                m = self.r_datahead.match(text)
                if m.hasMatch():
                    head = m.captured(1)
                    mm = DATA_MNEM_RE.match(head)
                    mnem = mm.group(1).upper() if mm else ""
                    if mnem.startswith("M") and mnem not in ref.REFERENCE and len(mnem) <= 2:
                        mnem = "M"
                    if mnem in ref.REFERENCE or mnem in ("M",):
                        self.setFormat(m.capturedStart(1), m.capturedLength(1), f["card"])
                        if mnem == "M":
                            self.apply(text, self.r_zaid, "nuclide")
                            self.apply(text, self.r_zaid_lib, "nuclide")
                    if mnem in ("SI", "SP", "SB", "DS"):
                        self._apply_si_option(text, m.capturedEnd(1))

        self.apply(text, self.r_amp, "operator")
        self.apply(text, self.r_dollar, "comment")
        lim = self.column_limit
        if lim and len(text) > lim:
            dollar = text.find("$")
            if dollar < 0 or dollar > lim:
                self.setFormat(lim, len(text) - lim, f["error"])

    def _apply_si_option(self, text, frm):
        m = re.match(r"\s+([HLASDCVWhlasdcvwTtQq])(?=\s)", text[frm:])
        if m:
            self.setFormat(frm + m.start(1), 1, self.fmt["option"])


class MCNP(Language):
    id = "mcnp"
    name = "MCNP"
    extensions = (".i", ".inp", ".mcnp", ".mcn", ".imcnp")
    line_comment = "c "
    word_pattern = re.compile(r"[^\s=()]+")
    highlighter_class = MCNPHighlighter
    rulers = (80,)
    column_limit = 80

    def __init__(self):
        self.reference = load_user_entries(self.id, dict(ref.REFERENCE))
        self.surfaces = ref.SURFACES

    def make_highlighter(self, document, theme):
        h = MCNPHighlighter(document, theme)
        h.column_limit = self.column_limit
        return h

    # ---------------------------------------------------------- detection
    def detect(self, path, text):
        score = super().detect(path, text)
        lines = text[:30000].split("\n")
        if len(lines) > 5:
            nblank = sum(1 for l in lines if is_blank(l))
            ncom = sum(1 for l in lines if is_comment(l))
            data = len(re.findall(r"(?im)^\s{0,4}(kcode|sdef|mode\s|nps\s|m\d+\s|f\d+:|imp:)", text[:30000]))
            if data >= 2 and nblank >= 2:
                score = max(score, 40 + min(data, 20) + min(ncom, 5))
        return score

    # ---------------------------------------------------------- card helpers
    @staticmethod
    def card_start(lines, line):
        """Walk back over continuation lines / comments to the card's first line."""
        i = line
        while i > 0:
            t = lines[i]
            prev = strip_dollar(lines[i - 1]) if i > 0 else ""
            if is_comment(t):
                i -= 1
                continue
            if t.startswith("     ") or prev.rstrip().endswith("&"):
                i -= 1
                while i > 0 and is_comment(lines[i]):
                    i -= 1
                continue
            break
        return i

    def card_tokens(self, lines, start, secs):
        """All (line, Token) of the card starting at `start`."""
        out = []
        i = start
        while i < len(lines):
            t = lines[i]
            if i > start:
                if is_blank(t) or secs[i] != secs[start]:
                    break
                prev = strip_dollar(lines[i - 1])
                if not is_comment(t) and not (t.startswith("     ") or prev.rstrip().endswith("&")):
                    break
            if not is_comment(t):
                body = strip_dollar(t).rstrip()
                if body.endswith("&"):
                    body = body[:-1]
                out.extend((i, tk) for tk in tokens(body))
            i += 1
        return out

    # ---------------------------------------------------------- lookup
    def lookup(self, doc: QTextDocument, line: int, col: int) -> Optional[Lookup]:
        text = doc.toPlainText()
        lines = text.split("\n")
        if line >= len(lines):
            return None
        secs = sections(lines)
        sec = secs[line]
        t = lines[line]
        if sec in (MSG, TITLE, END):
            return Lookup(self.reference["MESSAGE"] if sec == MSG else self.reference["CELL"],
                          context_html=f"This line is part of the <b>{SECTION_NAMES[sec]}</b>.") if sec != TITLE else None
        if is_comment(t) or col >= len(strip_dollar(t)) + 1:
            return None
        tok = token_at(strip_dollar(t), col)
        if not tok:
            return None
        start = self.card_start(lines, line)
        ctoks = self.card_tokens(lines, start, secs)
        idx = next((i for i, (ln, tk) in enumerate(ctoks) if ln == line and tk.start == tok.start), None)
        if sec == CELLS:
            tok = geom_subtoken(tok, col)
        raw = tok.text
        key = raw.split("=")[0] if "=" in raw and col <= tok.start + raw.find("=") else raw

        if sec == CELLS:
            return self._lookup_cell(lines, secs, ctoks, idx, raw, key)
        if sec == SURFS:
            return self._lookup_surface(ctoks, idx, raw)
        if sec == DATA:
            return self._lookup_data(lines, secs, ctoks, idx, raw, key)
        return None

    def _sym_ctx(self, lines, sym: Symbol, label=None):
        src = html.escape(lines[sym.line].strip())
        return f"<b>{html.escape(label or sym.name)}</b> → {sym.kind} {html.escape(sym.name)} (line {sym.line + 1}):<br><code>{src}</code>"

    def _lookup_cell(self, lines, secs, ctoks, idx, raw, key):
        cell = self.reference["CELL"]
        if idx is None:
            return Lookup(cell)
        base = re.sub(r"[:\d].*$", "", key.lstrip("*")).upper() if re.match(r"[*a-zA-Z]", key) else ""
        if base in ref.CELL_PARAM_NAMES:
            return Lookup(self.reference.get(base, cell), option=base,
                          context_html=f"Cell parameter <b>{html.escape(key)}</b>")
        if base in ("LIKE", "BUT"):
            return Lookup(cell)
        heads = [tk.text for _, tk in ctoks[:3]]
        if idx == 0:
            return Lookup(cell, context_html=f"Cell <b>{html.escape(raw)}</b>")
        is_like = len(heads) > 1 and heads[1].lower() == "like"
        if not is_like and idx == 1:
            if raw == "0":
                return Lookup(cell, option="m", context_html="Material <b>0</b> = void (no density follows)")
            s = self._find(lines, raw, "material")
            ctx = self._sym_ctx(lines, s, f"material {raw}") if s else f"Material <b>{html.escape(raw)}</b> (no M{html.escape(raw)} card found!)"
            return Lookup(self.reference["M"], context_html=ctx)
        if not is_like and idx == 2 and heads[1] != "0":
            try:
                d = float(raw)
                unit = "atoms/b·cm" if d > 0 else "g/cm³"
                return Lookup(cell, option="d", context_html=f"Density <b>{abs(d):g}</b> {unit}")
            except ValueError:
                pass
        # geometry entries
        m = re.fullmatch(r"[(:]*([#]?)[-+]?(\d+)[):]*", raw)
        if m:
            num = m.group(2)
            if m.group(1) == "#":
                s = self._find(lines, num, "cell")
                return Lookup(cell, context_html=self._sym_ctx(lines, s, f"#{num} (complement)") if s else f"Complement of cell {num}")
            s = self._find(lines, num, "surface")
            if s:
                mn = s.detail.split()[0].upper() if s.detail else ""
                e = self.surfaces.get(mn, cell)
                side = "inside (negative sense)" if raw.lstrip("(:").startswith("-") else "outside (positive sense)"
                return Lookup(e, context_html=self._sym_ctx(lines, s, f"surface {num}, {side}"))
        return Lookup(cell)

    def _lookup_surface(self, ctoks, idx, raw):
        if not ctoks:
            return None
        texts = [tk.text for _, tk in ctoks]
        mi = 2 if len(texts) > 2 and re.fullmatch(r"-?\d+", texts[1]) and texts[2].upper() in self.surfaces else 1
        if len(texts) <= mi:
            return None
        mn = texts[mi].upper()
        e = self.surfaces.get(mn)
        if e is None:
            return None
        if idx is None or idx == mi:
            return Lookup(e)
        if idx == 0:
            pre = raw[0] if raw[0] in "*+" else ""
            bc = {"*": " (reflecting)", "+": " (white boundary)"}.get(pre, "")
            return Lookup(e, context_html=f"Surface <b>{html.escape(raw)}</b>{bc}")
        if idx == 1 and mi == 2:
            kind = "periodic partner surface" if raw.startswith("-") else "TR transformation"
            return Lookup(e, context_html=f"<b>{html.escape(raw)}</b> = {kind}")
        pnames = e["syntax"].split(mn, 1)[-1].split("|")[0].split()
        k = idx - mi - 1
        if 0 <= k < len(pnames):
            return Lookup(e, context_html=f"<b>{html.escape(raw)}</b> = parameter <b>{html.escape(pnames[k])}</b> of {mn}")
        return Lookup(e)

    def _lookup_data(self, lines, secs, ctoks, idx, raw, key):
        if not ctoks:
            return None
        head = ctoks[0][1].text
        m = DATA_MNEM_RE.match(head)
        if not m:
            return None
        mnem, num, part = m.group(1).upper(), m.group(2), m.group(3)
        e = self.reference.get(mnem)
        if e is None and mnem.startswith("F") and mnem[1:] in ("", ):
            e = self.reference["F"]
        if e is None:
            return None
        if idx == 0 or idx is None:
            ctx = None
            if mnem == "F" and num:
                kind = {"1": "surface current", "2": "surface flux", "4": "cell flux", "5": "point detector",
                        "6": "energy deposition", "7": "fission energy deposition", "8": "pulse height"}.get(num[-1])
                ctx = f"Tally <b>{html.escape(head)}</b>: type {num[-1]} = {kind}" if kind else None
            return Lookup(e, context_html=ctx)
        ukey = key.upper()
        opts = {row[0].upper() for row in e.get("options", [])}
        if ukey in opts:
            return Lookup(e, option=ukey)
        if mnem in ("M",) and re.fullmatch(r"\d{1,6}(\.\d{2,3}[a-zA-Z])?", raw):
            nm = zaid_to_name(raw)
            if nm:
                return Lookup(e, context_html=f"<b>{html.escape(raw)}</b> → {html.escape(nm)}")
        if mnem == "F" and num and re.fullmatch(r"[(]*\d+[)]*", raw):
            n = raw.strip("()")
            kind = "surface" if num[-1] in "12" else "cell"
            s = self._find(lines, n, kind)
            if s:
                return Lookup(e, context_html=self._sym_ctx(lines, s))
        if mnem == "SDEF" and "=" in raw:
            k = raw.split("=")[0].upper()
            v = raw.split("=", 1)[1]
            if k in opts:
                ctx = None
                dm = re.fullmatch(r"[dD](\d+)", v)
                if dm:
                    s = self._find(lines, dm.group(1), "distribution")
                    if s:
                        ctx = self._sym_ctx(lines, s, f"{k}={v}")
                return Lookup(e, option=k, context_html=ctx)
        if mnem == "KCODE" and idx is not None:
            params = e["params"]
            if 1 <= idx <= len(params):
                n, d = params[idx - 1]
                return Lookup(e, option=n, context_html=f"<b>{html.escape(raw)}</b> → <b>{n}</b>: {html.escape(d)}")
        if mnem == "CUT" and idx is not None:
            params = e["params"]
            if 1 <= idx <= len(params):
                n, d = params[idx - 1]
                return Lookup(e, option=n, context_html=f"<b>{html.escape(raw)}</b> → <b>{n}</b>: {html.escape(d)}")
        if mnem == "SP" and raw.startswith("-") and idx == 1:
            return Lookup(e, option=raw)
        if mnem in ("SI", "SP", "SB", "DS") and raw.upper() in opts:
            return Lookup(e, option=raw.upper())
        return Lookup(e)

    # ---------------------------------------------------------- symbols
    @cached_symbols
    def symbols(self, text: str) -> list[Symbol]:
        lines = text.split("\n")
        secs = sections(lines)
        out = []
        seen_u = set()
        for i, t in enumerate(lines):
            sec = secs[i]
            if is_comment(t) or is_blank(t) or t.startswith("     "):
                continue
            body = strip_dollar(t)
            toks = body.split()
            if not toks:
                continue
            if sec == CELLS:
                if re.fullmatch(r"\d+", toks[0]):
                    out.append(Symbol(toks[0], "cell", i, detail=" ".join(toks[1:])[:50] + ("  " + t[t.find("$"):].strip() if "$" in t else "")))
                for mu in re.finditer(r"(?i)(?<![\w*])u\s*=\s*(\d+)", body):
                    if mu.group(1) not in seen_u:
                        seen_u.add(mu.group(1))
                        out.append(Symbol(mu.group(1), "universe", i, detail=f"cell {toks[0]}"))
            elif sec == SURFS:
                if re.fullmatch(r"[*+]?\d+", toks[0]):
                    rest = toks[1:]
                    if rest and re.fullmatch(r"-?\d+", rest[0]) and len(rest) > 1:
                        rest = rest[1:]
                    out.append(Symbol(toks[0].lstrip("*+"), "surface", i, detail=" ".join(rest)[:50] + ("  " + t[t.find("$"):].strip() if "$" in t else "")))
            elif sec == DATA:
                m = DATA_MNEM_RE.match(toks[0])
                if not m:
                    continue
                mn, num = m.group(1).upper(), m.group(2)
                if mn == "M" and num:
                    out.append(Symbol(num, "material", i, detail=" ".join(toks[0:4])))
                elif mn == "F" and num:
                    out.append(Symbol(num, "tally", i, detail=toks[0]))
                elif mn == "TR" and num:
                    out.append(Symbol(num, "transform", i))
                elif mn in ("SI", "SP") and num:
                    if not any(s.kind == "distribution" and s.name == num for s in out):
                        out.append(Symbol(num, "distribution", i, detail=toks[0]))
                elif mn == "FMESH" and num:
                    out.append(Symbol(num, "tally", i, detail=toks[0]))
                elif mn in ("KCODE", "SDEF", "MODE", "NPS"):
                    out.append(Symbol(mn, "control", i, detail=" ".join(toks[1:])[:40]))
        return out

    def _find(self, lines, name, kind):
        for s in self.symbols("\n".join(lines)):
            if s.name == name and s.kind == kind:
                return s
        return None

    def definition(self, doc, line, col):
        text = doc.toPlainText()
        lines = text.split("\n")
        secs = sections(lines)
        t = lines[line]
        if is_comment(t):
            return None
        tok = token_at(strip_dollar(t), col)
        if not tok:
            return None
        start = self.card_start(lines, line)
        ctoks = self.card_tokens(lines, start, secs)
        idx = next((i for i, (ln, tk) in enumerate(ctoks) if ln == line and tk.start == tok.start), None)
        sec = secs[line]
        if sec == CELLS:
            tok = geom_subtoken(tok, col)
        raw = tok.text
        kind, name = None, None
        if sec == CELLS and idx is not None:
            heads = [tk.text.lower() for _, tk in ctoks[:3]]
            kv = re.fullmatch(r"(?i)\*?([a-z]+)(?::[a-z,]+)?=\(?([-\d]+)", raw)
            if kv:
                k = kv.group(1).lower()
                name = kv.group(2)
                kind = {"fill": "universe", "u": "universe", "trcl": "transform", "mat": "material"}.get(k)
            elif len(heads) > 2 and heads[1] == "like" and idx == 2:
                kind, name = "cell", raw
            elif idx == 1:
                kind, name = "material", raw
            elif idx >= 2:
                m = re.fullmatch(r"[(:]*([#]?)[-+]?(\d+)[):]*", raw)
                if m and not (idx == 2 and heads[1] != "0" and "." in raw):
                    kind = "cell" if m.group(1) else "surface"
                    name = m.group(2)
        elif sec == SURFS and idx == 1 and re.fullmatch(r"\d+", raw):
            kind, name = "transform", raw
        elif sec == DATA and ctoks:
            m = DATA_MNEM_RE.match(ctoks[0][1].text)
            if m:
                mn, num = m.group(1).upper(), m.group(2)
                if mn == "F" and idx:
                    kind, name = ("surface" if num[-1:] in "12" else "cell"), raw.strip("()")
                elif mn in ("SDEF",):
                    kv = re.fullmatch(r"(?i)([a-z]+)=([dD]?)(\d+)", raw)
                    if kv:
                        k = kv.group(1).upper()
                        if kv.group(2):
                            kind, name = "distribution", kv.group(3)
                        else:
                            kind = {"CEL": "cell", "SUR": "surface", "TR": "transform"}.get(k)
                            name = kv.group(3)
                elif mn in ("FM",) and idx == 2:
                    kind, name = "material", raw.strip("()")
                elif mn in ("SI", "SP", "SB", "DS") and idx:
                    kind, name = "cell", raw  # e.g. SI L cells
                elif mn in ("FC", "E", "T", "C", "FM", "DE", "DF", "FS", "SD", "FQ", "EM") and idx == 0 and num:
                    kind, name = "tally", num
                elif mn in ("SP", "SB", "DS", "SC") and idx == 0 and num:
                    kind, name = "distribution", num
                elif mn == "MT" and idx == 0 and num:
                    kind, name = "material", num
        if not name:
            return None
        s = self._find(lines, name, kind) if kind else None
        if s and s.line != line:
            return s
        return None

    def complete(self, doc, line, col, path=None):
        from nucedit.languages import mcnp_complete
        return mcnp_complete.complete(self, doc, line, col, path)

    def signature(self, doc, line, col):
        from nucedit.languages import mcnp_complete
        return mcnp_complete.signature(self, doc, line, col)

    def completions(self):
        return sorted(set(ref.DATA_MNEMONICS) | set(ref.SURFACES) | set(ref.CELL_PARAM_NAMES) | set(ref.SDEF_VAR_NAMES)
                      | {"imp:n=", "imp:p=", "fill=", "lat=", "u=", "vol=", "tmp=", "trcl=", "like", "but"})

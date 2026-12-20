"""Serpent 2 input language."""

from __future__ import annotations

import html
import re
from typing import Optional

from PyQt6.QtGui import QTextDocument

from nucedit.languages.base import Language, Lookup, RuleHighlighter, Symbol, Token, token_at, tokens, cached_symbols
from nucedit.reference import load_user_entries
from nucedit.reference import serpent as ref
from nucedit.reference.elements import zaid_to_name

CARDS = set(ref.CARD_NAMES)
_alt = lambda words: "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))

NAME_DEF_CARDS = ("mat", "mix", "surf", "cell", "det", "ene", "therm", "thermstoch", "src", "tme", "phb",
                  "branch", "datamesh", "rep", "mflow")
UNI_DEF_CARDS = ("pin", "lat", "particle", "nest", "pbed", "solid")


class SerpentHighlighter(RuleHighlighter):
    block_comment = ("/*", "*/")
    line_comment_char = "%"

    def build_rules(self):
        cards = _alt(CARDS)
        return [
            (r"(?<![\w.\-])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.])", "number", 0),
            (r"(?<![\w.])\d{4,7}\.\d{2}[a-z](?![\w.+\-])", "nuclide", 0),
            (rf"(?<![\w\-.])(?:{_alt(ref.OPTION_WORDS)})(?![\w\-.])", "option", 0),
            (r"[:#()]", "operator", 0),
            (rf"^\s*({cards})(?=\s|$)", "card", 1),
            (rf"^\s*(?:{_alt(NAME_DEF_CARDS)})\s+(\S+)", "name", 1),
            (rf"^\s*(?:{_alt(UNI_DEF_CARDS)})\s+(\S+)", "name", 1),
            (rf"^\s*surf\s+\S+\s+({_alt(ref.SURFACE_NAMES)})(?=\s|$)", "type", 1),
            (r"^\s*lat\s+\S+\s+(\d+)", "type", 1),
            (r"^\s*set\s+(\w+)", "type", 1),
            (r'"[^"\n]*"', "string", 0),
            (r"%.*$", "comment", 0),
        ]


def strip_comment(text: str) -> str:
    """Remove % comments (outside strings)."""
    in_str = False
    for i, c in enumerate(text):
        if c == '"':
            in_str = not in_str
        elif c == "%" and not in_str:
            return text[:i]
    return text


def clean_lines(text: str) -> list[str]:
    """Lines with % and /* */ comments blanked out (positions preserved)."""
    out = []
    in_block = False
    for line in text.split("\n"):
        res = []
        i = 0
        while i < len(line):
            if in_block:
                e = line.find("*/", i)
                if e == -1:
                    res.append(" " * (len(line) - i))
                    i = len(line)
                else:
                    res.append(" " * (e + 2 - i))
                    i = e + 2
                    in_block = False
            else:
                s = line.find("/*", i)
                seg = line[i:] if s == -1 else line[i:s]
                cut = strip_comment(seg)
                res.append(cut + " " * (len(seg) - len(cut)))
                if len(cut) < len(seg) or s == -1:
                    i = len(line)
                else:
                    i = s
                    in_block = True
        out.append("".join(res))
    return out


class Serpent(Language):
    id = "serpent"
    name = "Serpent 2"
    extensions = (".sss", ".serp", ".serpent", ".srp", ".s2")
    line_comment = "% "
    block_comment = ("/*", "*/")
    word_pattern = re.compile(r"[^\s\"]+")
    highlighter_class = SerpentHighlighter

    def __init__(self):
        self.reference = load_user_entries(self.id, dict(ref.REFERENCE))

    # ---------------------------------------------------------- detection
    def detect(self, path, text):
        score = super().detect(path, text)
        sample = text[:20000]
        hits = len(re.findall(r"(?m)^\s*(set\s+(pop|acelib|declib|bc|nps|power)|surf\s+\S+\s+\w+|cell\s+\S+\s+\S+|mat\s+\S+\s+-?[\d.]|pin\s+\S+|det\s+\S+)", sample))
        if hits >= 3:
            score = max(score, 30 + min(hits, 20))
        return score

    # ---------------------------------------------------------- card context
    def card_context(self, lines: list[str], line: int):
        """Return (card, start_line, [(line, Token), ...]) for the card containing `line`."""
        start = None
        for ln in range(line, -1, -1):
            toks = tokens(lines[ln], self.word_pattern)
            if toks and toks[0].text in CARDS:
                start = ln
                break
        if start is None:
            return None, None, []
        toks_all = []
        for ln in range(start, len(lines)):
            toks = tokens(lines[ln], re.compile(r'"[^"]*"|[^\s"]+'))
            if ln > start and toks and toks[0].text in CARDS:
                break
            toks_all.extend((ln, t) for t in toks)
            if ln > line + 200:
                break
        return tokens(lines[start], self.word_pattern)[0].text, start, toks_all

    # ---------------------------------------------------------- lookup
    def lookup(self, doc: QTextDocument, line: int, col: int) -> Optional[Lookup]:
        lines = clean_lines(doc.toPlainText())
        if line >= len(lines):
            return None
        text = lines[line]
        tok = token_at(text, col, self.word_pattern)
        if not tok:
            return None
        word = tok.text
        cardname, start, ctoks = self.card_context(lines, line)

        # set options
        if cardname == "set":
            idx = self._index_in(ctoks, line, tok)
            name = ctoks[1][1].text if len(ctoks) > 1 else None
            if word == "set" and name:
                e = self.reference.get(f"set {name}")
                return Lookup(e) if e else Lookup(self.reference["set"])
            if name:
                e = self.reference.get(f"set {name}")
                if e:
                    ctx = None
                    if idx is not None and idx >= 2:
                        ctx = self._param_context(e, idx - 2, word)
                        sym = self._find_symbol(doc.toPlainText(), word)
                        if sym and not ctx:
                            ctx = f"<b>{html.escape(word)}</b> is a {sym.kind} defined on line {sym.line + 1}"
                    return Lookup(e, context_html=ctx)
            return Lookup(self.reference["set"])

        if word in CARDS and tok.start == (tokens(text, self.word_pattern)[0].start if tokens(text, self.word_pattern) else -1):
            return Lookup(self.reference[word])

        entry = self.reference.get(cardname) if cardname else None

        # nuclide IDs
        nuc = zaid_to_name(word)
        if nuc and re.fullmatch(r"\d{1,7}(\.\d{2}[a-z])?", word) and cardname in ("mat", "set", "src", "det", None):
            if cardname == "mat" and self._index_in(ctoks, line, tok) not in (None, 2):
                return Lookup(self.reference["mat"], context_html=f"<b>{html.escape(word)}</b> → {html.escape(nuc)}")

        if entry is None:
            return None

        # options inside the card
        opts = {row[0] for row in entry.get("options", [])}
        if word in opts:
            return Lookup(entry, option=word)

        # references to defined names
        sym = self._find_symbol(doc.toPlainText(), word.lstrip("-#():").rstrip("():"))
        if sym and sym.line != line:
            src = html.escape(doc.findBlockByNumber(sym.line).text().strip())
            ctx = f"<b>{html.escape(sym.name)}</b> is a {sym.kind} defined on line {sym.line + 1}:<br><code>{src}</code>"
            return Lookup(entry, context_html=ctx)

        # surface / lattice parameter naming
        idx = self._index_in(ctoks, line, tok)
        if cardname == "surf" and idx is not None and len(ctoks) > 2:
            stype = ctoks[2][1].text
            if idx == 2:
                return Lookup(entry, option=stype)
            for n, p, d in ref.SURFACE_TYPES:
                if n == stype and idx >= 3:
                    names = p.split("|")[0].split()
                    pname = names[idx - 3] if idx - 3 < len(names) else "?"
                    return Lookup(entry, option=stype,
                                  context_html=f"<b>{html.escape(word)}</b> = parameter <b>{html.escape(pname)}</b> of <b>{stype}</b> ({html.escape(d)})")
        if cardname == "lat" and idx == 2:
            return Lookup(entry, option=word)
        return Lookup(entry)

    def _param_context(self, entry, pidx, word):
        params = entry.get("params") or []
        if 0 <= pidx < len(params):
            n, d = params[pidx]
            return f"<b>{html.escape(word)}</b> → <b>{html.escape(n)}</b>: {html.escape(d)}"
        return None

    @staticmethod
    def _index_in(ctoks, line, tok):
        for i, (ln, t) in enumerate(ctoks):
            if ln == line and t.start == tok.start:
                return i
        return None

    # ---------------------------------------------------------- symbols
    @cached_symbols
    def symbols(self, text: str) -> list[Symbol]:
        out: list[Symbol] = []
        seen_uni = set()
        lines = clean_lines(text)
        for i, ln in enumerate(lines):
            toks = ln.split()
            if len(toks) < 2:
                continue
            c = toks[0]
            if c in ("mat", "mix"):
                out.append(Symbol(toks[1], "material", i, detail=" ".join(toks[2:4])))
            elif c == "surf":
                out.append(Symbol(toks[1], "surface", i, detail=" ".join(toks[2:])[:40]))
            elif c == "cell":
                out.append(Symbol(toks[1], "cell", i, detail=" ".join(toks[2:])[:40]))
                if len(toks) > 2 and toks[2] not in seen_uni:
                    seen_uni.add(toks[2])
                    out.append(Symbol(toks[2], "universe", i, detail="(cell universe)"))
            elif c in UNI_DEF_CARDS:
                if toks[1] not in seen_uni:
                    seen_uni.add(toks[1])
                    out.append(Symbol(toks[1], "universe", i, detail=c))
            elif c == "det":
                out.append(Symbol(toks[1], "detector", i))
            elif c == "ene":
                out.append(Symbol(toks[1], "energy grid", i))
            elif c in ("therm", "thermstoch"):
                out.append(Symbol(toks[1], "thermal library", i))
            elif c == "src":
                out.append(Symbol(toks[1], "source", i))
            elif c == "tme":
                out.append(Symbol(toks[1], "time bins", i))
            elif c == "dep":
                out.append(Symbol("dep " + toks[1], "depletion", i))
            elif c == "include":
                out.append(Symbol(toks[1].strip('"'), "include", i))
        return out

    def _find_symbol(self, text, name, kinds=None):
        for s in self.symbols(text):
            if s.name == name and (kinds is None or s.kind in kinds):
                return s
        return None

    # context-aware go-to-definition
    def definition(self, doc, line, col):
        text = doc.toPlainText()
        lines = clean_lines(text)
        tok = token_at(lines[line], col, self.word_pattern)
        if not tok:
            return None
        if tok.text.startswith('"') or tok.text.endswith('"'):
            return None
        name = tok.text.lstrip("-#():").rstrip("():")
        cardname, start, ctoks = self.card_context(lines, line)
        idx = self._index_in(ctoks, line, tok)
        prev = ctoks[idx - 1][1].text if idx else ""
        kinds = None
        if cardname == "cell" and idx is not None:
            if idx == 2:
                kinds = ("universe",)
            elif idx == 3:
                kinds = ("material",)
            elif prev == "fill":
                kinds = ("universe",)
            elif idx >= 4:
                kinds = ("surface",) if not tok.text.startswith("#") else ("cell",)
        elif cardname in ("pin", "particle", "nest") and idx is not None and idx >= 2:
            kinds = ("universe",) if prev == "fill" else ("material",)
        elif cardname == "lat" and idx is not None and idx >= 7:
            kinds = ("universe",)
        elif prev in ("dc", "sc"):
            kinds = ("cell",)
        elif prev in ("dm", "sm", "div") or cardname == "div":
            kinds = ("material",)
        elif prev in ("du", "su", "dl", "fill", "gcu", "root"):
            kinds = ("universe",)
        elif prev in ("ds", "ss"):
            kinds = ("surface",)
        elif prev == "de":
            kinds = ("energy grid",)
        elif prev == "moder":
            kinds = ("thermal library",)
        elif cardname == "trans" and idx == 2 and len(ctoks) > 1:
            kinds = {"s": ("surface",), "u": ("universe",), "f": ("cell",), "l": ("universe",)}.get(ctoks[1][1].text)
        for k in ([kinds] if kinds else []) + [None]:
            s = self._find_symbol(text, name, k)
            if s and s.line != line:
                return s
        return None

    def completions(self):
        return sorted(set(ref.CARD_NAMES) | set(ref.SET_NAMES) | set(ref.SURFACE_NAMES) | set(ref.OPTION_WORDS))

    def complete(self, doc, line, col, path=None):
        from nucedit.languages import serpent_complete
        return serpent_complete.complete(self, doc, line, col, path)

    def signature(self, doc, line, col):
        from nucedit.languages import serpent_complete
        return serpent_complete.signature(self, doc, line, col)

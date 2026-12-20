"""Language plug-in base classes.

A Language bundles: a syntax highlighter, a card/keyword reference, a
context-aware lookup (what card is the cursor on?), a symbol indexer
(for Go to Symbol / Go to Definition), completions and optional inlay
hints.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QSyntaxHighlighter, QTextDocument

from nucedit.themes import Theme


# --------------------------------------------------------------------------
# Data types
# --------------------------------------------------------------------------

@dataclass
class Lookup:
    """Result of a reference lookup at a cursor position."""
    entry: dict                       # reference entry (see reference/__init__.py)
    option: Optional[str] = None      # option inside the card to highlight
    context_html: Optional[str] = None  # extra, position-specific explanation


@dataclass
class Symbol:
    name: str
    kind: str        # e.g. "material", "surface", "cell", "universe", "tally"
    line: int        # 0-based block number
    col: int = 0
    detail: str = ""


@dataclass
class Completion:
    """One completion item.

    insert may be a snippet ("lat ${1:UNI} 1 ${2:0.0}") when snippet=True.
    choices: {field index: [(value, detail), ...]} offered when that field is entered.
    action(editor, ctx) performs custom insertion (e.g. the material dialog) instead.
    on_finish(editor, values, start) runs when the user Tabs/Enters out of the last field.
    """
    label: str
    insert: Optional[str] = None
    detail: str = ""
    kind: str = "word"
    snippet: bool = False
    choices: dict = field(default_factory=dict)
    action: Optional[Callable] = None
    on_finish: Optional[Callable] = None
    sort: int = 50
    filter_text: Optional[str] = None
    retrigger: bool = False          # re-open completion after inserting (e.g. 'set ' -> options)


@dataclass
class CompletionContext:
    items: list
    prefix: str        # text typed so far (used for filtering)
    start: int         # absolute document position where the prefix starts
    auto: bool = False  # show even when prefix is empty (slot expects a choice)
    add_words: bool = True  # also offer words from the document


@dataclass
class Signature:
    head: str                 # fixed part shown before parameters, e.g. "lat UNI 1"
    params: list              # parameter names
    active: int               # index of current parameter (-1 none)
    doc: str = ""             # description of the active parameter


@dataclass
class Token:
    text: str
    start: int
    end: int


_WS = re.compile(r"\S+")


def tokens(text: str, pattern: re.Pattern = _WS) -> list[Token]:
    return [Token(m.group(0), m.start(), m.end()) for m in pattern.finditer(text)]


def token_at(text: str, col: int, pattern: re.Pattern = _WS) -> Optional[Token]:
    for t in tokens(text, pattern):
        if t.start <= col <= t.end:
            return t
    return None


def cached_symbols(fn):
    """Memoise symbols(text) on the last text seen (completion asks for it many times)."""
    def wrapper(self, text):
        last = getattr(self, "_sym_cache", None)
        if last is not None and last[0] == text:
            return last[1]
        res = fn(self, text)
        self._sym_cache = (text, res)
        return res
    return wrapper


# --------------------------------------------------------------------------
# Highlighter
# --------------------------------------------------------------------------

class RuleHighlighter(QSyntaxHighlighter):
    """Regex-rule highlighter with optional multi-line block comments.

    rules: list of (regex, format_key, capture_group)
    Rules are applied in order; later rules override earlier ones.
    Comments and strings are applied last unless a subclass overrides
    `highlight_line`.
    """

    STATE_NORMAL = 0
    STATE_IN_BLOCK = 1

    rules: list = []
    block_comment: Optional[tuple[str, str]] = None

    def __init__(self, document: QTextDocument, theme: Theme):
        super().__init__(document)
        self._compiled = [(QRegularExpression(p), k, g) for (p, k, g) in self.build_rules()]
        self.set_theme(theme, rehighlight=False)

    # subclasses may override to compute rules dynamically
    def build_rules(self) -> list:
        return list(self.rules)

    def set_theme(self, theme: Theme, rehighlight: bool = True):
        self.theme = theme
        self.fmt = {k: theme.char_format(k) for k in theme.formats}
        if rehighlight:
            self.rehighlight()

    def apply(self, text: str, regex: QRegularExpression, key: str, group: int = 0):
        it = regex.globalMatch(text)
        f = self.fmt.get(key)
        if f is None:
            return
        while it.hasNext():
            m = it.next()
            s, ln = m.capturedStart(group), m.capturedLength(group)
            if s >= 0 and ln > 0:
                self.setFormat(s, ln, f)

    def apply_rules(self, text: str):
        for regex, key, group in self._compiled:
            self.apply(text, regex, key, group)

    def highlight_line(self, text: str):
        self.apply_rules(text)

    def highlightBlock(self, text: str):
        self.setCurrentBlockState(self.STATE_NORMAL)
        self.highlight_line(text)
        if self.block_comment:
            self._block_comments(text, *self.block_comment)

    line_comment_char: Optional[str] = None  # stops block-comment search

    def _block_comments(self, text: str, start: str, end: str):
        f = self.fmt["comment"]
        i = 0
        if self.previousBlockState() == self.STATE_IN_BLOCK:
            e = text.find(end)
            if e == -1:
                self.setFormat(0, len(text), f)
                self.setCurrentBlockState(self.STATE_IN_BLOCK)
                return
            self.setFormat(0, e + len(end), f)
            i = e + len(end)
        while True:
            s = self._find_outside_strings(text, start, i)
            if s < 0:
                return
            e = text.find(end, s + len(start))
            if e == -1:
                self.setFormat(s, len(text) - s, f)
                self.setCurrentBlockState(self.STATE_IN_BLOCK)
                return
            self.setFormat(s, e + len(end) - s, f)
            i = e + len(end)

    def _find_outside_strings(self, text: str, needle: str, frm: int) -> int:
        in_str = False
        i = frm
        lc = self.line_comment_char
        while i < len(text):
            c = text[i]
            if c == '"':
                in_str = not in_str
            elif not in_str:
                if lc and text.startswith(lc, i):
                    return -1
                if text.startswith(needle, i):
                    return i
            i += 1
        return -1


# --------------------------------------------------------------------------
# Language
# --------------------------------------------------------------------------

class Language:
    id: str = "plain"
    name: str = "Plain Text"
    extensions: tuple = ()
    filenames: tuple = ()
    line_comment: Optional[str] = None       # e.g. "%" or "c " or "#"
    block_comment: Optional[tuple] = None
    word_pattern: re.Pattern = re.compile(r"[A-Za-z0-9_.\-+:/*#]+")
    reference: dict = {}                     # key -> entry
    highlighter_class = None

    # ---- detection -------------------------------------------------------
    def detect(self, path: str, text: str) -> int:
        """Return a confidence score (0 = no). Extension match = 50."""
        import os
        base = os.path.basename(path).lower()
        if base in self.filenames:
            return 60
        if self.extensions and base.endswith(tuple(self.extensions)):
            return 50
        return 0

    # ---- highlighting ----------------------------------------------------
    def make_highlighter(self, document: QTextDocument, theme: Theme):
        if self.highlighter_class is None:
            return None
        return self.highlighter_class(document, theme)

    # ---- reference -------------------------------------------------------
    def lookup(self, doc: QTextDocument, line: int, col: int) -> Optional[Lookup]:
        block = doc.findBlockByNumber(line)
        tok = token_at(block.text(), col, self.word_pattern)
        if not tok:
            return None
        e = self.reference.get(tok.text) or self.reference.get(tok.text.lower())
        return Lookup(e) if e else None

    def search_reference(self, query: str) -> list[dict]:
        q = query.lower().strip()
        out = []
        for key, e in self.reference.items():
            hay = (key + " " + e.get("title", "") + " " + e.get("summary", "")).lower()
            if not q or q in hay:
                out.append(e)
        out.sort(key=lambda e: (not e["key"].lower().startswith(q), e["key"].lower()))
        return out

    # ---- symbols ---------------------------------------------------------
    def symbols(self, text: str) -> list[Symbol]:
        return []

    def definition(self, doc: QTextDocument, line: int, col: int) -> Optional[Symbol]:
        block = doc.findBlockByNumber(line)
        tok = token_at(block.text(), col, self.word_pattern)
        if not tok:
            return None
        name = tok.text.lstrip("-+#():").rstrip("():")
        for s in self.symbols(doc.toPlainText()):
            if s.name == name and s.line != line:
                return s
        return None

    # ---- completion ------------------------------------------------------
    def completions(self) -> list[str]:
        return sorted({k.split()[-1] for k in self.reference})

    prefix_re = re.compile(r"[A-Za-z_][\w\-.:]*$")

    def word_context(self, doc: QTextDocument, line: int, col: int, extra_words=()) -> Optional[CompletionContext]:
        """Fallback: keyword list + words in the document."""
        block = doc.findBlockByNumber(line)
        before = block.text()[:col]
        m = self.prefix_re.search(before)
        prefix = m.group(0) if m else ""
        start = block.position() + col - len(prefix)
        words = set(self.completions()) | set(extra_words)
        items = [Completion(w, kind="keyword", sort=40) for w in words]
        return CompletionContext(items, prefix, start, auto=False)

    def complete(self, doc: QTextDocument, line: int, col: int, path: Optional[str] = None) -> Optional[CompletionContext]:
        return self.word_context(doc, line, col)

    def signature(self, doc: QTextDocument, line: int, col: int) -> Optional[Signature]:
        return None

    # ---- inlay hints -----------------------------------------------------
    def inlay_hints(self, doc: QTextDocument) -> Optional[dict]:
        return None

    # ---- misc ------------------------------------------------------------
    rulers: tuple = ()
    column_limit: Optional[int] = None


class PlainText(Language):
    pass

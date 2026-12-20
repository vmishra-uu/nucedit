"""Tools Claude can call from the NucEdit assistant.

Every tool is a plain function of (arguments, ToolContext). The context is a snapshot
of the editor (open buffers, project folder) taken on the GUI thread, so the tools can
run in a worker thread. Tools never change the editor themselves: show_plot and
insert_text return an *action* that the assistant panel carries out on the GUI thread.

Before a tool runs, ``access_needed`` says which files or folders it would read; the
panel asks the user for any that are not yet approved in this conversation.
"""

from __future__ import annotations

import fnmatch
import json
import math
import os
import re
import statistics as st
from dataclasses import dataclass, field
from typing import Optional

MAX_READ_LINES = 400
MAX_READ_CHARS = 40_000
MAX_RESULT_CHARS = 60_000
MAX_LIST = 400
MAX_SEARCH = 200
MAX_SUMMARIZE = 80
MAX_FILE_BYTES = 200 * 1024 * 1024
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".build-venv", ".idea", ".vscode"}


# =============================================================================================== context
@dataclass
class Buffer:
    key: str                 # absolute path, or "untitled:<name>"
    name: str                # tab title
    path: Optional[str]
    lang_id: str
    text: str
    active: bool = False
    modified: bool = False
    cursor_line: int = 0     # 1-based
    selection: str = ""


@dataclass
class ToolContext:
    buffers: list = field(default_factory=list)
    root: Optional[str] = None
    approved: set = field(default_factory=set)   # absolute paths of approved files and folders, "untitled:…" keys
    approve_all: bool = False

    def active(self) -> Optional[Buffer]:
        return next((b for b in self.buffers if b.active), None)

    def buffer_for(self, path: str) -> Optional[Buffer]:
        for b in self.buffers:
            if b.key == path or (b.path and os.path.normcase(b.path) == os.path.normcase(path)):
                return b
        return None

    def is_approved(self, key: str) -> bool:
        if self.approve_all or key in self.approved:
            return True
        if key.startswith("untitled:"):
            return False
        k = os.path.normcase(os.path.abspath(key))
        for a in self.approved:
            if a.startswith("untitled:"):
                continue
            a = os.path.normcase(os.path.abspath(a))
            if k == a or k.startswith(a.rstrip(os.sep) + os.sep):
                return True
        return False


@dataclass
class Access:
    kind: str     # file | folder | edit
    key: str      # absolute path / untitled key / "edit"
    label: str    # what the user sees


@dataclass
class Outcome:
    text: str
    is_error: bool = False
    action: Optional[tuple] = None   # ("plot", PlotData, title, headers, rows) | ("insert", text, mode, lang_id)
    status: str = ""                 # one-line description for the chat transcript


class ToolError(Exception):
    pass


# =============================================================================================== schemas
def _obj(props, required=()):
    return {"type": "object", "properties": props, "required": list(required)}


TOOLS = [
    {
        "name": "list_files",
        "description": (
            "List files the user is working with. scope='open' lists the editor tabs (name, path, detected file type, "
            "line count, which tab is active, unsaved changes, cursor line). scope='folder' lists files in the project "
            "folder (or the given folder) with size and detected type. Names only: no file contents are returned."),
        "input_schema": _obj({
            "scope": {"type": "string", "enum": ["open", "folder"]},
            "folder": {"type": "string", "description": "Folder to list (default: the project folder in the sidebar)."},
            "pattern": {"type": "string", "description": "Glob on file names, e.g. '*_res.m' or '*.out'."},
            "recursive": {"type": "boolean", "description": "Include sub-folders (default true)."},
        }, ["scope"]),
    },
    {
        "name": "read_file",
        "description": (
            "Read lines from a file: an open tab (unsaved edits included) or a file on disk. Lines come back numbered "
            "(1-based). At most 400 lines per call; use start_line/end_line to page through long files, and prefer "
            "inspect_output / get_output_data for code output files, which are often very long."),
        "input_schema": _obj({
            "path": {"type": "string", "description": "Absolute path, path relative to the project folder, or tab name."},
            "start_line": {"type": "integer", "minimum": 1},
            "end_line": {"type": "integer", "minimum": 1},
        }, ["path"]),
    },
    {
        "name": "search_files",
        "description": (
            "Search file contents with a regular expression (Python syntax, case-insensitive by default) in the open "
            "tabs or a folder. Returns matching lines as path:line: text."),
        "input_schema": _obj({
            "pattern": {"type": "string"},
            "scope": {"type": "string", "enum": ["open", "folder"], "description": "Default 'folder' if a project folder is open."},
            "folder": {"type": "string"},
            "glob": {"type": "string", "description": "Only files whose name matches, e.g. '*.inp'."},
            "case_sensitive": {"type": "boolean"},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 200},
        }, ["pattern"]),
    },
    {
        "name": "inspect_output",
        "description": (
            "Parse a code output file with NucEdit's parsers (Serpent _res.m/_dep.m/_det.m/_his.m/.bumat, MCNP output, "
            "SOURCES-4C tape6, SCALE output: KENO, TRITON, NEWT, XSDRNPM, ORIGEN). Returns the file type, the key results "
            "summary (with source line numbers), warnings, an outline of what the file contains, and the selectors "
            "('dims') with their options. Call this before get_output_data to learn which selections exist."),
        "input_schema": _obj({"path": {"type": "string"}}, ["path"]),
    },
    {
        "name": "get_output_data",
        "description": (
            "Get numbers from a parsed output file: the data table and/or the plot series for one selection of the "
            "file's dims (as listed by inspect_output). Omitted dims use their defaults. Multi-select dims take a list. "
            "Long series are evenly down-sampled to max_points; long tables are truncated to max_rows."),
        "input_schema": _obj({
            "path": {"type": "string"},
            "selection": {"type": "object", "description": "dim name -> option (string) or list of options",
                          "additionalProperties": True},
            "include": {"type": "string", "enum": ["table", "series", "both"], "description": "Default 'both'."},
            "max_rows": {"type": "integer", "minimum": 1, "maximum": 2000},
            "max_points": {"type": "integer", "minimum": 2, "maximum": 2000},
        }, ["path"]),
    },
    {
        "name": "summarize_outputs",
        "description": (
            "Parse many output files at once and return each file's key-results summary (e.g. final k-eff with "
            "uncertainty, run status, warnings). Use this to compare cases or for meta-analysis across a folder of runs. "
            "Give either explicit paths or a folder with a file-name glob. Up to 80 files per call."),
        "input_schema": _obj({
            "paths": {"type": "array", "items": {"type": "string"}},
            "folder": {"type": "string"},
            "pattern": {"type": "string", "description": "Glob on file names, e.g. '*_res.m'."},
            "recursive": {"type": "boolean"},
        }),
    },
    {
        "name": "statistics",
        "description": (
            "Exact statistics on numbers (use this rather than mental arithmetic). Given values: n, mean, sample std, "
            "standard error, median, min, max. With errors (1-sigma, same length): inverse-variance weighted mean and "
            "its uncertainty, chi-square/dof. With x: least-squares line y = a + b*x (weighted when errors are given) "
            "with uncertainties and R^2. With reference: differences, relative differences in pcm and z-scores."),
        "input_schema": _obj({
            "values": {"type": "array", "items": {"type": "number"}},
            "errors": {"type": "array", "items": {"type": "number"}},
            "x": {"type": "array", "items": {"type": "number"}},
            "reference": {"type": "number"},
            "reference_error": {"type": "number"},
            "labels": {"type": "array", "items": {"type": "string"}},
        }, ["values"]),
    },
    {
        "name": "lookup_card",
        "description": (
            "Look up an input card, keyword or parameter in NucEdit's built-in reference for a code: syntax, parameters, "
            "options, notes and the manual link. language is one of: serpent, mcnp, openmc_py, openmc_xml, sources4c, scale."),
        "input_schema": _obj({
            "language": {"type": "string"},
            "keyword": {"type": "string"},
        }, ["language", "keyword"]),
    },
    {
        "name": "show_plot",
        "description": (
            "Show a plot (and its data table) in NucEdit's Output Inspector panel, e.g. to compare results across files. "
            "Each series has a label, x and y values and optional 1-sigma errors. The user can save it as PNG or CSV."),
        "input_schema": _obj({
            "title": {"type": "string"},
            "xlabel": {"type": "string"},
            "ylabel": {"type": "string"},
            "logx": {"type": "boolean"},
            "logy": {"type": "boolean"},
            "kind": {"type": "string", "enum": ["line", "points", "step", "bar"]},
            "series": {"type": "array", "items": _obj({
                "label": {"type": "string"},
                "x": {"type": "array", "items": {"type": "number"}},
                "y": {"type": "array", "items": {"type": "number"}},
                "errors": {"type": "array", "items": {"type": "number"}},
                "categories": {"type": "array", "items": {"type": "string"},
                               "description": "Bar labels (kind 'bar'); x may then be omitted."},
            }, ["label", "y"])},
        }, ["title", "series"]),
    },
    {
        "name": "insert_text",
        "description": (
            "Propose text for the editor: insert at the cursor of the active tab, replace the selected text, or open "
            "it in a new tab. The user sees the text and must accept it before anything changes."),
        "input_schema": _obj({
            "text": {"type": "string"},
            "mode": {"type": "string", "enum": ["cursor", "replace_selection", "new_tab"]},
            "language": {"type": "string", "description": "Syntax for a new tab (serpent, mcnp, scale, …)."},
            "explanation": {"type": "string", "description": "One line shown to the user with the proposal."},
        }, ["text", "mode"]),
    },
]
TOOL_NAMES = {t["name"] for t in TOOLS}


# =============================================================================================== helpers
def _abs(p: str, ctx: ToolContext) -> str:
    p = os.path.expanduser(p.strip())
    if not os.path.isabs(p) and ctx.root:
        p = os.path.join(ctx.root, p)
    return os.path.abspath(p)


def resolve(path: str, ctx: ToolContext) -> tuple[str, Optional[Buffer]]:
    """Map a path / tab name to (key, buffer or None)."""
    if not path:
        raise ToolError("No path given.")
    b = ctx.buffer_for(path)
    if b:
        return b.key, b
    # tab name
    named = [b for b in ctx.buffers if b.name == path or b.key == f"untitled:{path}"]
    if len(named) == 1:
        return named[0].key, named[0]
    ap = _abs(path, ctx)
    b = ctx.buffer_for(ap)
    if b:
        return b.key, b
    if os.path.isfile(ap):
        return ap, None
    # basename match among open tabs and the project folder
    base = os.path.basename(path)
    cands = [b for b in ctx.buffers if b.name == base]
    if len(cands) == 1:
        return cands[0].key, cands[0]
    raise ToolError(f"File not found: {path}" + (f" (project folder: {ctx.root})" if ctx.root else
                                                  " (no project folder is open; use an absolute path)"))


def _read_disk(path: str) -> str:
    size = os.path.getsize(path)
    if size > MAX_FILE_BYTES:
        raise ToolError(f"{path} is {size / 1e6:.0f} MB, larger than the {MAX_FILE_BYTES // 1_000_000} MB limit.")
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        head = fh.read(8192)
        if "\x00" in head:
            raise ToolError(f"{path} looks like a binary file.")
        return head + fh.read()


def text_of(key: str, buf: Optional[Buffer]) -> str:
    return buf.text if buf is not None else _read_disk(key)


def _lang_for(key: str, buf: Optional[Buffer], text: str):
    from nucedit.languages import BY_ID, detect
    if buf is not None and buf.lang_id in BY_ID:
        return BY_ID[buf.lang_id]
    return detect(key if not key.startswith("untitled:") else "", text[:400_000])


def _detect_quick(path: str):
    from nucedit.icons import sniff_language
    from nucedit.languages import BY_ID, detect
    ext = os.path.splitext(path)[1].lower()
    s = sniff_language(path, ext)
    if s and s in BY_ID:
        return BY_ID[s]
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            head = fh.read(16384)
    except OSError:
        head = ""
    return detect(path, head)


def _walk(folder: str, pattern: Optional[str], recursive: bool, limit: int):
    out, truncated = [], False
    for dp, dn, fn in os.walk(folder):
        dn[:] = sorted(d for d in dn if not d.startswith(".") and d not in SKIP_DIRS)
        for f in sorted(fn):
            if f.startswith("."):
                continue
            if pattern and not fnmatch.fnmatch(f.lower(), pattern.lower()):
                continue
            out.append(os.path.join(dp, f))
            if len(out) >= limit:
                return out, True
        if not recursive:
            break
    return out, truncated


def _folder_arg(args, ctx: ToolContext) -> str:
    f = args.get("folder")
    if f:
        f = _abs(f, ctx)
    else:
        f = ctx.root
    if not f:
        raise ToolError("No project folder is open in NucEdit. Ask the user to open one (File ▸ Open Folder) or give a folder path.")
    if not os.path.isdir(f):
        raise ToolError(f"Not a folder: {f}")
    return f


def _rel(path: str, ctx: ToolContext) -> str:
    if ctx.root and not path.startswith("untitled:"):
        try:
            r = os.path.relpath(path, ctx.root)
            if not r.startswith(".."):
                return r
        except ValueError:
            pass
    return path


def _num(v):
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return float(f"{v:.8g}")
    return v


def _downsample(seq_len: int, n: int) -> list:
    if seq_len <= n:
        return list(range(seq_len))
    step = (seq_len - 1) / (n - 1)
    idx = sorted({round(i * step) for i in range(n)})
    return idx


def _clip(text: str, limit: int = MAX_RESULT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n… [truncated: {len(text) - limit} more characters]"


def _dumps(obj) -> str:
    return _clip(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str))


# =============================================================================================== access
def access_needed(name: str, args: dict, ctx: ToolContext) -> list:
    """Files/folders this call would read, or an edit to confirm. Raises ToolError for bad paths."""
    def file_access(p):
        key, buf = resolve(p, ctx)
        label = buf.name if buf is not None and not buf.path else _rel(key, ctx)
        return Access("file", key, label)

    if name in ("read_file", "inspect_output", "get_output_data"):
        return [file_access(args.get("path", ""))]
    if name == "search_files":
        if args.get("scope") == "open" or (args.get("scope") is None and not ctx.root and not args.get("folder")):
            return [Access("file", b.key, b.name) for b in ctx.buffers]
        f = _folder_arg(args, ctx)
        return [Access("folder", f, f)]
    if name == "summarize_outputs":
        if args.get("paths"):
            return [file_access(p) for p in args["paths"][:MAX_SUMMARIZE]]
        f = _folder_arg(args, ctx)
        return [Access("folder", f, f)]
    if name == "list_files" and args.get("scope") == "folder" and args.get("folder"):
        f = _folder_arg(args, ctx)
        if not _under(f, ctx.root) and not ctx.is_approved(f):
            return [Access("folder", f, f + " (file names only)")]
    if name == "insert_text":
        return [Access("edit", "edit", args.get("explanation") or "Change the editor text")]
    return []


def _under(path, root):
    if not root:
        return False
    p, r = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(root))
    return p == r or p.startswith(r.rstrip(os.sep) + os.sep)


# =============================================================================================== tools
def t_list_files(args, ctx):
    if args.get("scope", "open") == "open":
        rows = []
        for b in ctx.buffers:
            rows.append({"name": b.name, "path": b.path, "type": _lang_name(b.lang_id),
                         "lines": b.text.count("\n") + 1, "active": b.active, "unsaved_changes": b.modified,
                         **({"cursor_line": b.cursor_line} if b.active else {}),
                         **({"has_selection": True} if b.active and b.selection else {})})
        return Outcome(_dumps({"project_folder": ctx.root, "open_tabs": rows}), status=f"Listed {len(rows)} open tabs")
    folder = _folder_arg(args, ctx)
    files, trunc = _walk(folder, args.get("pattern"), args.get("recursive", True), MAX_LIST)
    rows = []
    for f in files:
        try:
            size = os.path.getsize(f)
        except OSError:
            continue
        lang = _detect_quick(f) if size < MAX_FILE_BYTES else None
        rows.append({"path": os.path.relpath(f, folder), "bytes": size,
                     "type": lang.name if lang is not None else "?",
                     **({"output": True} if lang is not None and getattr(lang, "is_output", False) else {})})
    res = {"folder": folder, "files": rows}
    if trunc:
        res["truncated"] = f"only the first {MAX_LIST} files; narrow with pattern"
    return Outcome(_dumps(res), status=f"Listed {len(rows)} files in {os.path.basename(folder) or folder}")


def _lang_name(lang_id):
    from nucedit.languages import BY_ID
    return BY_ID[lang_id].name if lang_id in BY_ID else lang_id


def t_read_file(args, ctx):
    key, buf = resolve(args["path"], ctx)
    text = text_of(key, buf)
    lines = text.split("\n")
    n = len(lines)
    s = max(1, int(args.get("start_line") or 1))
    e = int(args.get("end_line") or (s + MAX_READ_LINES - 1))
    e = min(n, e, s + MAX_READ_LINES - 1)
    if s > n:
        raise ToolError(f"start_line {s} is past the end of the file ({n} lines).")
    out, used = [], 0
    for i in range(s, e + 1):
        ln = lines[i - 1]
        if len(ln) > 2000:
            ln = ln[:2000] + " …[line truncated]"
        piece = f"{i:>6}  {ln}"
        used += len(piece) + 1
        if used > MAX_READ_CHARS:
            e = i - 1
            break
        out.append(piece)
    head = f"{_rel(key, ctx) if buf is None or buf.path else buf.name} — lines {s}-{e} of {n}"
    if buf is not None and buf.modified:
        head += " (open tab with unsaved changes)"
    if e < n:
        head += f"; continue with start_line={e + 1}"
    name = buf.name if buf is not None else os.path.basename(key)
    return Outcome(head + "\n" + "\n".join(out), status=f"Read {name} lines {s}–{e}")


def t_search_files(args, ctx):
    flags = 0 if args.get("case_sensitive") else re.IGNORECASE
    try:
        rx = re.compile(args["pattern"], flags)
    except re.error as exc:
        raise ToolError(f"Bad regular expression: {exc}")
    limit = min(int(args.get("max_results") or 100), MAX_SEARCH)
    glob = args.get("glob")
    hits, nfiles = [], 0
    if args.get("scope") == "open" or (args.get("scope") is None and not ctx.root and not args.get("folder")):
        sources = [(b.name if not b.path else _rel(b.path, ctx), b.text, None) for b in ctx.buffers
                   if not glob or fnmatch.fnmatch(b.name.lower(), glob.lower())]
        where = "open tabs"
    else:
        folder = _folder_arg(args, ctx)
        files, _ = _walk(folder, glob, True, 20000)

        def gen():
            for f in files:
                b = ctx.buffer_for(f)          # an open tab wins: search what the user sees
                yield os.path.relpath(f, folder), (b.text if b else None), f
        sources = gen()
        where = folder
    for label, text, path in sources:
        if len(hits) >= limit:
            break
        if text is None:
            text = _read_small(path)
            if text is None:
                continue
        nfiles += 1
        for i, line in enumerate(text.split("\n"), 1):
            if rx.search(line):
                hits.append(f"{label}:{i}: {line.strip()[:300]}")
                if len(hits) >= limit:
                    break
    res = "\n".join(hits) if hits else "No matches."
    more = f"\n[stopped at {limit} matches]" if len(hits) >= limit else ""
    return Outcome(_clip(f"Searched {nfiles} files in {where}.\n" + res + more),
                   status=f"Searched {nfiles} files for /{args['pattern']}/ — {len(hits)} matches")


def _read_small(path):
    try:
        if os.path.getsize(path) > 50 * 1024 * 1024:
            return None
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            head = fh.read(4096)
            if "\x00" in head:
                return None
            return head + fh.read()
    except OSError:
        return None


# ------------------------------------------------------------------------------------- output parsing
_INSPECT_CACHE: dict = {}


def _inspect(key, buf, ctx):
    text = text_of(key, buf)
    lang = _lang_for(key, buf, text)
    if not getattr(lang, "is_output", False):
        raise ToolError(f"{os.path.basename(key)} is detected as {lang.name}, not an output file NucEdit can parse. "
                        "Use read_file for input files.")
    stamp = (key, len(text), hash(text[:2000]), hash(text[-2000:]))
    if stamp in _INSPECT_CACHE:
        return _INSPECT_CACHE[stamp], lang
    ins = lang.inspect(text, key if not key.startswith("untitled:") else "")
    if ins is None:
        raise ToolError(f"NucEdit could not find results in {os.path.basename(key)}.")
    if len(_INSPECT_CACHE) > 24:
        _INSPECT_CACHE.clear()
    _INSPECT_CACHE[stamp] = ins
    return ins, lang


def _dim_options(dim, sel):
    opts = dim.options(sel) if callable(dim.options) else dim.options
    return list(opts or [])


def _default_selection(ins, given=None):
    """Resolve every dim in order, like the Inspector does: given value if valid, else the default."""
    given = dict(given or {})
    sel = {}
    for d in ins.dims:
        opts = _dim_options(d, sel)
        g = given.get(d.name)
        if d.multi:
            if g is None:
                if isinstance(d.default, list):
                    val = [o for o in d.default if o in opts]
                elif d.default is None:
                    val = opts[:6]
                else:
                    val = [d.default] if d.default in opts else opts[:1]
            else:
                g = g if isinstance(g, list) else [g]
                val = [o for o in g if o in opts]
                bad = [o for o in g if o not in opts]
                if bad:
                    raise ToolError(f"Unknown option(s) {bad} for '{d.name}'. Options: {opts[:60]}")
        else:
            if g is None:
                val = d.default if d.default in opts else (opts[0] if opts else "")
            else:
                if isinstance(g, list):
                    g = g[0] if g else ""
                if str(g) not in opts:
                    raise ToolError(f"Unknown option '{g}' for '{d.name}'. Options: {opts[:60]}")
                val = str(g)
        sel[d.name] = val
    unknown = [k for k in given if k not in sel]
    if unknown:
        raise ToolError(f"This file has no selector(s) {unknown}. Selectors: {[d.name for d in ins.dims]}")
    return sel


def t_inspect_output(args, ctx):
    key, buf = resolve(args["path"], ctx)
    ins, lang = _inspect(key, buf, ctx)
    sel = {}
    dims = []
    for d in ins.dims:
        opts = _dim_options(d, sel)
        default_sel = _default_selection(ins, {k: v for k, v in sel.items()})
        sel[d.name] = default_sel.get(d.name)
        dims.append({"name": d.name, "multi_select": d.multi, "default": sel[d.name],
                     "n_options": len(opts), "options": opts[:80] + ([f"… {len(opts) - 80} more"] if len(opts) > 80 else []),
                     **({"note": "options depend on the selectors above"} if callable(d.options) else {})})
    outline = {g: {"count": len(items), "first": [str(n) for n, _, _ in items[:12]]}
               for g, items in ins.outline.items() if items}
    res = {
        "file": _rel(key, ctx), "type": ins.kind, "parser_language": lang.name,
        "summary": [{"label": l, "value": str(v), **({"line": ln + 1} if isinstance(ln, int) else {})}
                    for l, v, ln in ins.summary],
        "notes": [{"level": lv, "text": t, **({"line": ln + 1} if isinstance(ln, int) else {})} for lv, t, ln in ins.notes[:40]],
        "outline": outline,
        "dims": dims,
        "has_plot": ins.plot is not None, "has_table": ins.table is not None,
    }
    return Outcome(_dumps(res), status=f"Parsed {os.path.basename(key) if buf is None else buf.name} ({ins.kind})")


def t_get_output_data(args, ctx):
    key, buf = resolve(args["path"], ctx)
    ins, _ = _inspect(key, buf, ctx)
    sel = _default_selection(ins, args.get("selection") or {})
    include = args.get("include") or "both"
    max_rows = int(args.get("max_rows") or 300)
    max_pts = int(args.get("max_points") or 200)
    res = {"file": _rel(key, ctx), "selection": sel}
    if include in ("table", "both") and ins.table:
        headers, rows = ins.table(sel)
        res["table"] = {"headers": [str(h) for h in headers], "n_rows": len(rows),
                        "rows": [[_num(v) for v in r] for r in rows[:max_rows]]}
        if len(rows) > max_rows:
            res["table"]["truncated"] = f"first {max_rows} of {len(rows)} rows"
    if include in ("series", "both") and ins.plot:
        pd = ins.plot(sel)
        if pd is not None:
            ser = []
            for s in pd.series:
                idx = _downsample(len(s.ys), max_pts)
                item = {"label": s.label, "n_points": len(s.ys),
                        "y": [_num(s.ys[i]) for i in idx]}
                if s.xs:
                    item["x"] = [_num(s.xs[i]) for i in idx]
                if s.categories:
                    item["categories"] = [s.categories[i] for i in idx]
                if s.errs:
                    item["sigma"] = [_num(s.errs[i]) for i in idx]
                if len(idx) < len(s.ys):
                    item["downsampled_to"] = len(idx)
                ser.append(item)
            res["plot"] = {"title": pd.title, "xlabel": pd.xlabel, "ylabel": pd.ylabel,
                           "logx": pd.logx, "logy": pd.logy, "series": ser}
    if "table" not in res and "plot" not in res:
        res["note"] = "Nothing to show for this selection."
    name = buf.name if buf is not None else os.path.basename(key)
    pretty = ", ".join(f"{k}={v if not isinstance(v, list) else '+'.join(map(str, v[:3])) + ('…' if len(v) > 3 else '')}"
                       for k, v in sel.items())
    return Outcome(_dumps(res), status=f"Got data from {name}" + (f" ({pretty})" if pretty else ""))


def t_summarize_outputs(args, ctx):
    targets = []
    if args.get("paths"):
        for p in args["paths"][:MAX_SUMMARIZE]:
            targets.append(resolve(p, ctx))
        where = f"{len(targets)} files"
    else:
        folder = _folder_arg(args, ctx)
        files, _ = _walk(folder, args.get("pattern"), args.get("recursive", True), 5000)
        for f in files:
            lang = _detect_quick(f)
            if getattr(lang, "is_output", False):
                b = ctx.buffer_for(f)
                targets.append((b.key if b else f, b))
            if len(targets) >= MAX_SUMMARIZE:
                break
        where = folder
    out = []
    for key, buf in targets:
        item = {"file": _rel(key, ctx) if buf is None or buf.path else buf.name}
        try:
            ins, _ = _inspect(key, buf, ctx)
            item["type"] = ins.kind
            item["summary"] = {l: str(v) for l, v, _ in ins.summary}
            warn = [t for lv, t, _ in ins.notes if lv in ("warn", "error")]
            if warn:
                item["warnings"] = warn[:5] + ([f"… {len(warn) - 5} more"] if len(warn) > 5 else [])
        except ToolError as exc:
            item["error"] = str(exc)
        except Exception as exc:
            item["error"] = f"parser error: {exc}"
        out.append(item)
    res = {"source": where, "n_files": len(out), "files": out}
    if len(out) >= MAX_SUMMARIZE:
        res["truncated"] = f"stopped at {MAX_SUMMARIZE} files; narrow with pattern or paths"
    return Outcome(_dumps(res), status=f"Summarized {len(out)} output files")


# ------------------------------------------------------------------------------------- statistics
def t_statistics(args, ctx):
    ys = [float(v) for v in args.get("values") or []]
    n = len(ys)
    if n == 0:
        raise ToolError("values is empty.")
    errs = args.get("errors")
    xs = args.get("x")
    if errs is not None and len(errs) != n:
        raise ToolError("errors must have the same length as values.")
    if xs is not None and len(xs) != n:
        raise ToolError("x must have the same length as values.")
    r = {"n": n, "mean": _num(st.fmean(ys)), "median": _num(st.median(ys)), "min": _num(min(ys)), "max": _num(max(ys))}
    if n > 1:
        sd = st.stdev(ys)
        r["std_sample"] = _num(sd)
        r["std_error_of_mean"] = _num(sd / math.sqrt(n))
    if errs is not None:
        es = [float(e) for e in errs]
        if any(e <= 0 for e in es):
            raise ToolError("errors must all be > 0.")
        w = [1 / e ** 2 for e in es]
        wm = sum(wi * yi for wi, yi in zip(w, ys)) / sum(w)
        r["weighted_mean"] = _num(wm)
        r["weighted_mean_sigma"] = _num(1 / math.sqrt(sum(w)))
        if n > 1:
            chi2 = sum(((yi - wm) / ei) ** 2 for yi, ei in zip(ys, es))
            r["chi2_per_dof"] = _num(chi2 / (n - 1))
    if xs is not None and n >= 2:
        xv = [float(x) for x in xs]
        w = [1 / float(e) ** 2 for e in errs] if errs is not None else [1.0] * n
        S = sum(w)
        Sx = sum(wi * x for wi, x in zip(w, xv))
        Sy = sum(wi * y for wi, y in zip(w, ys))
        Sxx = sum(wi * x * x for wi, x in zip(w, xv))
        Sxy = sum(wi * x * y for wi, x, y in zip(w, xv, ys))
        D = S * Sxx - Sx * Sx
        if D == 0:
            raise ToolError("All x values are equal; cannot fit a line.")
        a = (Sxx * Sy - Sx * Sxy) / D
        b = (S * Sxy - Sx * Sy) / D
        resid = [y - (a + b * x) for x, y in zip(xv, ys)]
        ybar = st.fmean(ys)
        ss_tot = sum((y - ybar) ** 2 for y in ys)
        ss_res = sum(e * e for e in resid)
        fit = {"intercept_a": _num(a), "slope_b": _num(b),
               "r_squared": _num(1 - ss_res / ss_tot) if ss_tot > 0 else None}
        if errs is not None:
            fit["sigma_a"] = _num(math.sqrt(Sxx / D))
            fit["sigma_b"] = _num(math.sqrt(S / D))
            if n > 2:
                fit["chi2_per_dof"] = _num(sum((ri / float(e)) ** 2 for ri, e in zip(resid, errs)) / (n - 2))
        elif n > 2:
            s2 = ss_res / (n - 2)
            fit["sigma_a"] = _num(math.sqrt(s2 * Sxx / D))
            fit["sigma_b"] = _num(math.sqrt(s2 * S / D))
        r["linear_fit"] = fit
    if args.get("reference") is not None:
        ref = float(args["reference"])
        rerr = float(args.get("reference_error") or 0)
        labels = args.get("labels") or [str(i + 1) for i in range(n)]
        rows = []
        for i, y in enumerate(ys):
            row = {"label": labels[i] if i < len(labels) else str(i + 1), "value": _num(y), "diff": _num(y - ref)}
            if ref != 0:
                row["diff_pcm"] = _num((y - ref) / ref * 1e5)
            sig = math.hypot(float(errs[i]) if errs is not None else 0.0, rerr)
            if sig > 0:
                row["z"] = _num((y - ref) / sig)
            rows.append(row)
        r["vs_reference"] = {"reference": _num(ref), **({"reference_error": _num(rerr)} if rerr else {}), "rows": rows}
    return Outcome(_dumps(r), status=f"Computed statistics on {n} values")


# ------------------------------------------------------------------------------------- reference
def _plain(s: str) -> str:
    s = re.sub(r"<br\s*/?>", "\n", s or "")
    s = re.sub(r"<[^>]+>", "", s)
    import html
    return html.unescape(s).strip()


def t_lookup_card(args, ctx):
    from nucedit.languages import BY_ID
    lid = (args.get("language") or "").strip().lower()
    alias = {"openmc": "openmc_py", "python": "openmc_py", "xml": "openmc_xml", "sources-4c": "sources4c",
             "sources4": "sources4c"}
    lid = alias.get(lid, lid)
    if lid not in BY_ID or not BY_ID[lid].reference:
        langs = [l.id for l in BY_ID.values() if l.reference]
        raise ToolError(f"No reference for language '{lid}'. Available: {langs}")
    lang = BY_ID[lid]
    kw = args["keyword"].strip()
    e = lang.reference.get(kw) or lang.reference.get(kw.lower())
    matches = [e] if e else lang.search_reference(kw)[:6]
    if not matches:
        return Outcome(f"No reference entry matches '{kw}' for {lang.name}.", status=f"Looked up '{kw}' ({lang.name}): no match")
    out = []
    for e in matches[:3]:
        part = [f"## {e['key']} — {e.get('title', '')}"]
        if e.get("syntax"):
            part.append("Syntax:\n" + e["syntax"])
        if e.get("summary"):
            part.append(_plain(e["summary"]))
        if e.get("params"):
            part.append("Parameters:\n" + "\n".join(f"  {p[0]}: {_plain(p[1])}" for p in e["params"]))
        if e.get("options"):
            part.append("Options:\n" + "\n".join(f"  {o[0]} {o[1]}: {_plain(o[2])}" for o in e["options"][:60]))
        if e.get("description"):
            part.append(_plain(e["description"]))
        if e.get("notes"):
            part.append("Notes: " + _plain(e["notes"]))
        if e.get("example"):
            part.append("Example:\n" + e["example"])
        if e.get("url"):
            part.append("Manual: " + e["url"])
        out.append("\n".join(part))
    others = [m["key"] for m in matches[3:]]
    if others:
        out.append("Other matches: " + ", ".join(others))
    return Outcome(_clip("\n\n".join(out)), status=f"Looked up '{kw}' in the {lang.name} reference")


# ------------------------------------------------------------------------------------- UI actions
def t_show_plot(args, ctx):
    from nucedit.outputs.model import PlotData, Series
    kind = args.get("kind") or "line"
    series = []
    for s in args.get("series") or []:
        ys = [float(v) for v in s.get("y") or []]
        cats = s.get("categories")
        xs = [float(v) for v in s["x"]] if s.get("x") else list(range(1, len(ys) + 1))
        if len(xs) != len(ys):
            raise ToolError(f"Series '{s.get('label')}': x and y have different lengths ({len(xs)} vs {len(ys)}).")
        errs = [float(v) for v in s["errors"]] if s.get("errors") else None
        if errs is not None and len(errs) != len(ys):
            raise ToolError(f"Series '{s.get('label')}': errors and y have different lengths.")
        series.append(Series(s.get("label", ""), xs, ys, errs, kind=kind, categories=cats))
    if not series:
        raise ToolError("No series given.")
    pd = PlotData(series, args.get("xlabel", ""), args.get("ylabel", ""), bool(args.get("logx")),
                  bool(args.get("logy")), args.get("title", ""))
    # table: one row per x, a column per series (+ sigma)
    headers = [args.get("xlabel") or "x"]
    for s in series:
        headers.append(s.label)
        if s.errs:
            headers.append(f"{s.label} σ")
    xs_all = sorted({x for s in series for x in s.xs})
    rows = []
    for x in xs_all:
        row = [x]
        for s in series:
            try:
                i = s.xs.index(x)
                row.append(s.ys[i])
                if s.errs:
                    row.append(s.errs[i])
            except ValueError:
                row.append("")
                if s.errs:
                    row.append("")
        rows.append(row)
    return Outcome("The plot is now shown in the Output Inspector panel.",
                   action=("plot", pd, args.get("title", "Plot"), headers, rows),
                   status=f"Plotted “{args.get('title', 'plot')}” in the Output Inspector")


def t_insert_text(args, ctx):
    mode = args.get("mode", "cursor")
    if mode != "new_tab" and ctx.active() is None:
        raise ToolError("No editor tab is active.")
    if mode == "replace_selection" and not (ctx.active() and ctx.active().selection):
        raise ToolError("Nothing is selected in the active tab; use mode 'cursor' or 'new_tab'.")
    return Outcome("The user accepted the proposal; the text is now in the editor.",
                   action=("insert", args["text"], mode, args.get("language")),
                   status={"cursor": "Inserted text at the cursor", "replace_selection": "Replaced the selection",
                           "new_tab": "Opened the text in a new tab"}[mode])


IMPL = {
    "list_files": t_list_files, "read_file": t_read_file, "search_files": t_search_files,
    "inspect_output": t_inspect_output, "get_output_data": t_get_output_data,
    "summarize_outputs": t_summarize_outputs, "statistics": t_statistics, "lookup_card": t_lookup_card,
    "show_plot": t_show_plot, "insert_text": t_insert_text,
}


def execute(name: str, args: dict, ctx: ToolContext) -> Outcome:
    fn = IMPL.get(name)
    if fn is None:
        return Outcome(f"Unknown tool {name}.", is_error=True, status=f"Unknown tool {name}")
    try:
        return fn(args or {}, ctx)
    except ToolError as exc:
        return Outcome(str(exc), is_error=True, status=f"{name}: {exc}")
    except Exception as exc:   # a parser bug must not end the conversation
        import traceback
        traceback.print_exc()
        return Outcome(f"{type(exc).__name__}: {exc}", is_error=True, status=f"{name} failed: {exc}")

"""Context-aware completion, snippets and parameter hints for Serpent 2."""

from __future__ import annotations

import os
import re
from typing import Optional

from nucedit.languages.base import Completion, CompletionContext, Signature, tokens
from nucedit.reference import serpent as ref
from nucedit.reference import materials as M

LAT_TYPES = {n: (p, d) for n, p, d in ref.LATTICE_TYPES}
SURF = {n: (p, d) for n, p, d in ref.SURFACE_TYPES}

# value choices for set options: name -> {param index: [(value, detail)]}
SET_VALUES = {
    "bc": {0: [("1", "black / vacuum"), ("2", "reflective"), ("3", "periodic")],
           1: [("1", "black"), ("2", "reflective"), ("3", "periodic")],
           2: [("1", "black"), ("2", "reflective"), ("3", "periodic")]},
    "opti": {0: [("1", "lowest memory (large burnup problems)"), ("2", ""), ("3", ""), ("4", "fastest, most memory (default)")]},
    "bumode": {0: [("2", "CRAM (default)"), ("1", "TTA linear chains")]},
    "pcc": {0: [("leqi", "linear extrapolation / quadratic interpolation"), ("celi", "constant extr. / linear interp."),
                ("le", "linear extrapolation"), ("leli", "linear extr. / linear interp."), ("ce", "constant extrapolation"),
                ("cece", "constant extr. / constant corrector")]},
    "ures": {0: [("1", "use unresolved resonance probability tables"), ("0", "off")]},
    "his": {0: [("1", "write _his.m history file"), ("0", "off")]},
    "ngamma": {0: [("1", "analog prompt gamma production"), ("0", "off")]},
    "repro": {0: [("0", "no reproducibility"), ("1", "OpenMP reproducible"), ("2", "MPI/hybrid reproducible")]},
    "delnu": {0: [("1", "delayed neutrons on"), ("0", "off")]},
    "rfw": {0: [("1", "write restart file"), ("0", "off")]},
    "depout": {0: [("2", "material-wise output"), ("1", "totals only")]},
    "gcu": {0: [("-1", "no group constant generation")]},
    "fissye": {0: [("0", "no interpolation"), ("1", "linear"), ("2", "histogram")]},
    "combing": {0: [("0", "none"), ("1", "weight-based"), ("2", "emission-based")]},
}
# set options whose param N is a material / universe name
SET_REFS = {"power": {1: "material"}, "powdens": {1: "material"}, "flux": {1: "material"}, "fissrate": {1: "material"},
            "absrate": {1: "material"}, "genrate": {1: "material"}, "mvol": {0: "material"}, "gcu": {"*": "universe"},
            "root": {0: "universe"}, "usym": {0: "universe"}, "forcedt": {"*": "material"}, "blockdt": {"*": "material"},
            "samarium": {"*": "material"}, "adf": {0: "universe", 1: "surface"}, "alb": {0: "universe", 1: "surface"},
            "ppw": {0: "universe"}, "mdep": {0: "universe"}}
LIB_FILES = {"acelib": (".xsdata", ".xsdir"), "declib": (".dec", ".endf"), "nfylib": (".nfy", ".endf"),
             "sfylib": (".sfy", ".endf"), "bralib": (".bra",)}

DET_NARGS = {"dr": 2, "dv": 1, "dc": 1, "dm": 1, "du": 1, "dl": 1, "dx": 3, "dy": 3, "dz": 3, "de": 1, "di": 1,
             "ds": 2, "dir": 3, "dt": 2, "dtl": 1, "da": 2, "df": 2, "dhis": 1, "dfl": 2, "dphb": 1, "dmesh": 1}
SRC_NARGS = {"sw": 1, "sc": 1, "sm": 1, "su": 1, "ss": 1, "sp": 3, "sx": 2, "sy": 2, "sz": 2, "srad": 2, "sd": 3,
             "sa": 1, "se": 1, "sr": 2, "st": 2, "sf": 2, "so": 5, "sg": 2}


def _in_arg_slot(before_toks, nargs):
    """True if the cursor is still inside the arguments of the last option keyword."""
    texts = [t.text for _, t in before_toks]
    for k in range(len(texts) - 1, -1, -1):
        if texts[k] in nargs:
            return len(texts) - k - 1 < nargs[texts[k]]
    return False


DET_ARG = {"dc": "cell", "dm": "material", "du": "universe", "dl": "universe", "de": "energy grid", "ds": "surface",
           "dtl": "surface", "di": "time bins", "dphb": "phb", "da": "material"}
SRC_ARG = {"sc": "cell", "sm": "material", "su": "universe", "ss": "surface"}
DR_SPECIAL = [("-1", "total"), ("-2", "capture"), ("-3", "elastic scattering"), ("-6", "fission"),
              ("-7", "nu * fission (neutron production)"), ("-8", "fission energy deposition"),
              ("102", "MT 102 (n,gamma)"), ("103", "MT 103 (n,p)"), ("107", "MT 107 (n,alpha)"), ("16", "MT 16 (n,2n)"),
              ("18", "MT 18 fission")]
DEP_TYPES = [("daytot", "cumulative time (days)"), ("daystep", "time steps (days)"), ("butot", "cumulative burnup (MWd/kgU)"),
             ("bustep", "burnup steps (MWd/kgU)"), ("dectot", "decay only, cumulative"), ("decstep", "decay only, steps"),
             ("acttot", "activation, cumulative"), ("actstep", "activation, steps"), ("pro", "link a reprocessor")]
ENE_TYPES = [("1", "explicit boundaries"), ("2", "N equal-width bins"), ("3", "N log-uniform bins"), ("4", "predefined structure")]
TRANS_TYPES = [("u", "universe"), ("s", "surface"), ("f", "fill (cell)"), ("l", "lattice (needs index)"), ("sr", "source"),
               ("d", "mesh detector"), ("gpl", "geometry plot"), ("mpl", "mesh plot"), ("ww", "weight-window mesh")]
TRANS_ARG = {"u": "universe", "s": "surface", "f": "cell", "l": "universe"}
PLOT_AX = [("3", "xy plane"), ("1", "yz plane"), ("2", "xz plane")]

MAT_OPTS = [r[0] for r in ref.REFERENCE["mat"]["options"]]
DET_OPTS = [r[0] for r in ref.REFERENCE["det"]["options"]]
SRC_OPTS = [r[0] for r in ref.REFERENCE["src"]["options"]]
DIV_OPTS = [r[0] for r in ref.REFERENCE["div"]["options"]]


def _detail(entry_key, kw):
    e = ref.REFERENCE.get(entry_key)
    for row in (e or {}).get("options", []):
        if row[0] == kw:
            return f"{row[1]} — {row[2]}"
    return ""


# --------------------------------------------------------------------------
# lattice grid generation
# --------------------------------------------------------------------------

def lattice_grid(ltype: int, nx: int, ny: int, fill: str) -> str:
    rows = []
    for j in range(ny):
        pad = " " * j if ltype in (2, 3) else ""
        rows.append(pad + " ".join([fill] * nx))
    return "\n".join(rows)


def make_grid_on_finish(lang, ltype):
    def on_finish(editor, vals, start):
        try:
            nx, ny = int(float(vals.get(5, "0"))), int(float(vals.get(6, "0")))
        except ValueError:
            return
        if not (0 < nx <= 200 and 0 < ny <= 200):
            return
        own = vals.get(1, "")
        unis = [s.name for s in lang.symbols(editor.toPlainText()) if s.kind == "universe" and s.name not in (own, "0")]
        fill = unis[0] if unis else "U"
        c = editor.textCursor()
        c.movePosition(c.MoveOperation.EndOfBlock)
        editor.setTextCursor(c)
        grid = lattice_grid(ltype, nx, ny, fill)
        c.insertText("\n" + grid)
        editor.statusChanged.emit()
    return on_finish


def stack_on_finish(lang):
    def on_finish(editor, vals, start):
        try:
            n = int(float(vals.get(4, "0")))
        except ValueError:
            return
        if not 0 < n <= 100:
            return
        unis = [s.name for s in lang.symbols(editor.toPlainText()) if s.kind == "universe" and s.name != vals.get(1)]
        u = unis[0] if unis else "U"
        c = editor.textCursor()
        c.movePosition(c.MoveOperation.EndOfBlock)
        c.insertText("".join(f"\n{z:.1f} {u}" for z in [-100.0 + 200.0 * k / n for k in range(n)]))
        editor.setTextCursor(c)
    return on_finish


# --------------------------------------------------------------------------
# snippets
# --------------------------------------------------------------------------

def card_snippets(lang) -> list[Completion]:
    S = []

    def add(label, body, detail, **kw):
        S.append(Completion(label, insert=body, detail=detail, kind="snippet", snippet=True, sort=10,
                            filter_text=label.split()[0] if label.split() else label, **kw))

    for t, title in (("1", "square"), ("2", "hex, x-type"), ("3", "hex, y-type")):
        add(f"lat {t}  ({title})", f"lat ${{1:lat1}} {t} ${{3:0.0}} ${{4:0.0}} ${{5:17}} ${{6:17}} ${{7:1.26}}",
            f"lattice type {t}: {title} — grid of NX×NY universes is generated", on_finish=make_grid_on_finish(lang, int(t)))
    add("lat 4  (circular cluster)", "lat ${1:clu1} 4 ${2:0.0} ${3:0.0} ${4:2}\n${5:6} ${6:2.0} ${7:0.0} ${8:pin pin pin pin pin pin}\n${9:1} ${10:0.0} ${11:0.0} ${12:pin}",
        "rings: N R θ0 followed by N universes")
    for t, title in (("6", "infinite square"), ("7", "infinite x-hex"), ("8", "infinite y-hex")):
        add(f"lat {t}  ({title})", f"lat ${{1:lat1}} {t} ${{2:0.0}} ${{3:0.0}} ${{4:1.26}} ${{5:UNI}}", f"single universe repeated: {title}")
    add("lat 9  (vertical stack)", "lat ${1:stack1} 9 ${2:0.0} ${3:0.0} ${4:3}", "N levels: Z U pairs are generated",
        on_finish=stack_on_finish(lang))

    add("mat", "mat ${1:name} ${2:-10.4}${3: tmp 900}\n    ${4:92235.09c} ${5:-0.04}\n    $0",
        "material: NAME DENS [options] then ZAID FRAC pairs", retrigger=False)
    S.append(Completion("mat  (from material library…)", detail="UO2, water, Zircaloy-4, SS304, B4C, graphite, …",
                        kind="library", sort=11, filter_text="mat library", action=lambda ed, rng: ed.window().insert_material()))
    add("mix", "mix ${1:name}\n    ${2:mat1} ${3:0.5}\n    ${4:mat2} ${5:0.5}", "mixture of materials (vol frac, or negative = mass)")
    add("therm", "therm ${1:lwtr} ${2:lwj3.11t}", "S(α,β) library, link with 'moder' in mat")
    add("surf", "surf ${1:name} $0", "surface: choose a type next", retrigger=True)
    add("cell", "cell ${1:name} ${2:0} ${3:MAT} ${4:-SURF}", "cell NAME UNI MAT/fill/void/outside SURFS")
    add("cell  (fill)", "cell ${1:name} ${2:0} fill ${3:UNI} ${4:-SURF}", "cell filled with a universe")
    add("cell  (outside)", "cell ${1:outer} ${2:0} outside ${3:SURF}", "region outside the geometry")
    add("pin", "pin ${1:p1}\n${2:fuel}  ${3:0.4096}\n${4:void}  ${5:0.4180}\n${6:clad}  ${7:0.4750}\n${8:water}", "concentric cylinders")
    add("particle", "particle ${1:triso}\n${2:kernel} ${3:0.02125}\n${4:buffer} ${5:0.03125}\n${6:ipyc} ${7:0.03525}\n"
        "${8:sic} ${9:0.03875}\n${10:opyc} ${11:0.04275}\n${12:matrix}", "TRISO-style concentric spheres")
    add("nest", "nest ${1:n1} ${2:cyl}\n${3:mat1} ${4:1.0}\n${5:mat2}", "nested surfaces of one type")
    add("pbed", "pbed ${1:pb1} ${2:BGU} \"${3:particles.inp}\"", "explicit particles from file")
    add("det", "det ${1:name} ${2:n} $0", "detector: choose options next", retrigger=True)
    add("det  (flux spectrum in cell)", "det ${1:flux} n de ${2:EGRID} dc ${3:CELL}", "energy-binned flux in a cell")
    add("det  (xy mesh reaction rate)", "det ${1:mesh} n dr ${2:-6} ${3:void} dx ${4:-10} ${5:10} ${6:50} dy ${7:-10} ${8:10} ${9:50}",
        "Cartesian mesh detector")
    add("ene", "ene ${1:eg} ${2:3} ${3:100} ${4:1e-11} ${5:20.0}", "energy grid (type 3 = log-uniform)")
    add("src", "src ${1:name} ${2:n} sp ${3:0 0 0} se ${4:14.1}", "point source")
    add("dep", "dep ${1:daytot} ${2:1 10 30 60 100}", "depletion steps",
        choices={1: DEP_TYPES})
    add("div", "div ${1:MAT} sep ${2:4} subr ${3:5} ${4:0} ${5:0.41}", "burnable material division")
    add("trans", "trans ${1:u} ${2:NAME} ${3:0.0} ${4:0.0} ${5:0.0}", "translation", choices={1: TRANS_TYPES})
    add("include", "include \"${1:file.inp}\"", "include another input file")
    add("plot", "plot ${1:3} ${2:1000} ${3:1000}", "geometry plot (3 = xy)", choices={1: PLOT_AX})
    add("mesh", "mesh ${1:3} ${2:500} ${3:500}", "mesh plot", choices={1: PLOT_AX})
    add("set", "set $0", "global option: choose next", retrigger=True)
    add("set pop", "set pop ${1:10000} ${2:200} ${3:50}", "criticality run: NPG NGEN NSKIP")
    add("set nps", "set nps ${1:1E6} ${2:100}", "external source run: NP BATCHES")
    add("set bc", "set bc ${1:1}", "boundary condition", choices={1: SET_VALUES["bc"][0]})
    for lib, d in (("acelib", "cross-section directory"), ("declib", "decay data"), ("nfylib", "fission yields")):
        add(f"set {lib}", f"set {lib} \"${{1:path}}\"", d)
    add("set power", "set power ${1:3.0E9}", "fission power (W)")
    add("set powdens", "set powdens ${1:38.6E-3}", "power density (kW/g HM)")
    return S


# --------------------------------------------------------------------------
# context analysis
# --------------------------------------------------------------------------

def _names(lang, text, kind):
    return [s for s in lang.symbols(text) if s.kind == kind]


def _sym_items(lang, text, kind, sort=20, ckind=None):
    return [Completion(s.name, detail=f"{kind} · line {s.line + 1}  {s.detail}", kind=ckind or {
        "material": "material", "surface": "surface", "universe": "universe", "cell": "cell"}.get(kind, "symbol"), sort=sort)
        for s in _names(lang, text, kind)]


def _values(pairs, sort=5):
    return [Completion(v, detail=d, kind="value", sort=sort + i) for i, (v, d) in enumerate(pairs)]


def _lib_material_items(name_hint: Optional[str]):
    items = []
    for m in M.MATERIALS:
        items.append(Completion(m.key, detail=f"library: {m.name}, {m.density:g} g/cm³", kind="library", sort=30,
                                filter_text=f"{m.key} {m.name}",
                                action=(lambda key: (lambda ed, rng: ed.window().insert_material(key, replace_card=True,
                                                                                                name=name_hint)))(m.key)))
    return items


def _files(path_dir, exts, typed):
    out = []
    dirs = []
    env = os.environ.get("SERPENT_DATA")
    if env:
        dirs.append(env)
    if path_dir:
        dirs.append(path_dir)
    base = os.path.dirname(typed) if typed else ""
    for d in dirs:
        full = os.path.join(d, base) if base and not os.path.isabs(base) else (base or d)
        try:
            for fn in sorted(os.listdir(full))[:400]:
                p = os.path.join(full, fn)
                if exts and not fn.endswith(exts) and not os.path.isdir(p):
                    continue
                shown = os.path.join(base, fn) if base else (p if d == env else fn)
                out.append(Completion(shown + ("/" if os.path.isdir(p) else ""), kind="file", sort=30, detail=d))
        except OSError:
            pass
    return out


def complete(lang, doc, line, col, path=None) -> Optional[CompletionContext]:
    from nucedit.languages.serpent import CARDS, clean_lines
    text = doc.toPlainText()
    lines = clean_lines(text)
    block = doc.findBlockByNumber(line)
    raw = block.text()
    if line >= len(lines):
        return None
    cleaned = lines[line]
    # inside a comment?
    if len(raw[:col].rstrip()) and cleaned[:col].strip() != raw[:col].strip():
        return None
    before = raw[:col]
    in_string = before.count('"') % 2 == 1
    m = re.search(r'[^\s"]*$', before)
    prefix = m.group(0)
    start = block.position() + col - len(prefix)
    card, cstart, ctoks = lang.card_context(lines, line)
    # strip geometry operators from the prefix in cell cards (-s, #c, (s, :s)
    lead = re.match(r"[-#(:]*", prefix).group(0) if card == "cell" else ""
    if lead:
        prefix = prefix[len(lead):]
        start += len(lead)
    # card tokens strictly before the prefix
    before_toks = [(ln, t) for ln, t in ctoks if ln < line or (ln == line and t.start < col - len(prefix) - len(lead))]
    idx = len(before_toks)
    line_toks = [t for ln, t in before_toks if ln == line]
    first_on_line = not line_toks
    prev = before_toks[-1][1].text if before_toks else ""

    def ctx(items, auto=True, words=False):
        return CompletionContext(items, prefix, start, auto=auto, add_words=words)

    snippets = card_snippets(lang)

    # ---------------- quoted paths
    if in_string:
        if card == "set" and len(ctoks) > 1 and ctoks[1][1].text in LIB_FILES:
            return ctx(_files(os.path.dirname(path) if path else None, LIB_FILES[ctoks[1][1].text], prefix), auto=True)
        if card in ("include", "pbed") or (card == "set"):
            return ctx(_files(os.path.dirname(path) if path else None, (), prefix), auto=True)
        return None

    # ---------------- start of a line
    if first_on_line:
        body_items = []
        if card in ("pin", "particle", "nest") and cstart != line:
            body_items = _sym_items(lang, text, "material", 5) + _values([("fill", "fill with a universe"), ("void", "empty")], 8)
        elif card == "lat" and cstart != line:
            body_items = _sym_items(lang, text, "universe", 5)
        elif card in ("mat", "mix") and cstart != line and not prefix[:1].isalpha():
            return None  # composition lines: numbers
        if body_items:
            return ctx(body_items + ([s for s in snippets] if prefix[:1].isalpha() else []), auto=False)
        if not prefix[:1].isalpha():
            return None
        return ctx(snippets + [Completion(c, kind="card", sort=20, detail=ref.REFERENCE[c]["title"]) for c in CARDS],
                   auto=False)

    # ---------------- inside cards
    if card == "set":
        if idx == 1:
            return ctx([Completion(n, detail=f"{syn.split(chr(10))[0]} — {summ}", kind="option", sort=10)
                        for n, syn, summ, *_ in ref.SET_OPTIONS], auto=True)
        name = ctoks[1][1].text if len(ctoks) > 1 else ""
        pidx = idx - 2
        vals = SET_VALUES.get(name, {})
        items = _values(vals.get(pidx, [])) if pidx in vals else []
        refs = SET_REFS.get(name, {})
        kind = refs.get(pidx) or refs.get("*")
        if kind:
            items += _sym_items(lang, text, kind, 15)
        return ctx(items, auto=bool(items))

    if card == "surf":
        if idx == 2:
            items = []
            for n, (p, d) in SURF.items():
                params = _required(p)
                body = n + "".join(f" ${{{i + 1}:{x}}}" for i, x in enumerate(params))
                items.append(Completion(n, insert=body, detail=f"{p} — {d}", kind="type", snippet=bool(params), sort=10))
            return ctx(items)
        return None

    if card == "cell":
        if idx == 2:
            return ctx(_values([("0", "root universe")], 1) + _sym_items(lang, text, "universe", 5))
        if idx == 3:
            return ctx(_sym_items(lang, text, "material", 5) +
                       _values([("fill", "fill with a universe"), ("void", "empty region"), ("outside", "outside the geometry")], 1),
                       auto=True)
        if prev == "fill":
            return ctx([c for c in _sym_items(lang, text, "universe", 5) if c.label != "0"])
        if idx >= 4:
            return ctx(_sym_items(lang, text, "surface", 5) + (_sym_items(lang, text, "cell", 30) if lead.startswith("#") else []))

    if card == "lat":
        if idx == 2:
            items = [Completion(n, detail=f"{p} — {d}", kind="type", sort=int(n)) for n, (p, d) in LAT_TYPES.items()]
            return ctx(items)
        ltype = ctoks[2][1].text if len(ctoks) > 2 else ""
        if ltype in ("1", "2", "3") and idx >= 8:
            return ctx(_sym_items(lang, text, "universe", 5))
        if ltype in ("6", "7", "8") and idx == 6:
            return ctx(_sym_items(lang, text, "universe", 5))
        return None

    if card in ("pin", "particle", "nest"):
        if prev == "fill":
            return ctx(_sym_items(lang, text, "universe", 5))
        if idx >= 2 and first_on_line:
            return ctx(_sym_items(lang, text, "material", 5))
        if card == "nest" and idx == 2:
            return ctx([Completion(n, detail=d, kind="type") for n, (p, d) in SURF.items()])
        return None

    if card == "mat":
        if idx == 1:
            return ctx(_lib_material_items(None), auto=False)
        if idx == 2:
            name = ctoks[1][1].text if len(ctoks) > 1 else None
            return ctx(_lib_material_items(name), auto=True)
        if prev == "moder":
            return ctx(_sym_items(lang, text, "thermal library", 5, "symbol"))
        if prev == "burn":
            return ctx(_values([("1", "burnable")]))
        if cstart == line and prefix[:1].isalpha():
            return ctx([Completion(o, detail=_detail("mat", o), kind="option", sort=10) for o in MAT_OPTS], auto=False)
        return None

    if card == "det":
        if prev in DET_ARG:
            k = DET_ARG[prev]
            return ctx(_sym_items(lang, text, k, 5, "symbol"))
        if prev == "dr":
            return ctx(_values(DR_SPECIAL))
        if idx >= 2 and before_toks and len(before_toks) >= 2 and before_toks[-2][1].text == "dr":
            return ctx(_values([("void", "flux only (no material)")]) + _sym_items(lang, text, "material", 5))
        if idx == 2:
            return ctx(_values([("n", "neutron"), ("p", "photon")]) +
                       [Completion(o, detail=_detail("det", o), kind="option", sort=10) for o in DET_OPTS])
        if idx >= 2:
            return ctx([Completion(o, detail=_detail("det", o), kind="option", sort=10) for o in DET_OPTS],
                       auto=not _in_arg_slot(before_toks, DET_NARGS))
    if card == "src":
        if prev in SRC_ARG:
            return ctx(_sym_items(lang, text, SRC_ARG[prev], 5))
        if idx == 2:
            return ctx(_values([("n", "neutron"), ("p", "photon")]) +
                       [Completion(o, detail=_detail("src", o), kind="option", sort=10) for o in SRC_OPTS])
        if idx >= 2:
            return ctx([Completion(o, detail=_detail("src", o), kind="option", sort=10) for o in SRC_OPTS],
                       auto=not _in_arg_slot(before_toks, SRC_NARGS))
    if card == "div":
        if idx == 1:
            return ctx(_sym_items(lang, text, "material", 5))
        return ctx([Completion(o, detail=_detail("div", o), kind="option", sort=10) for o in DIV_OPTS], auto=False)
    if card == "dep" and idx == 1:
        return ctx(_values(DEP_TYPES))
    if card == "ene" and idx == 2:
        return ctx(_values(ENE_TYPES))
    if card == "trans":
        if idx == 1:
            return ctx(_values(TRANS_TYPES))
        if idx == 2 and len(ctoks) > 1:
            k = TRANS_ARG.get(ctoks[1][1].text)
            return ctx(_sym_items(lang, text, k, 5)) if k else None
    if card in ("plot", "mesh") and idx == 1:
        return ctx(_values(PLOT_AX))
    if card in ("mix",) and cstart != line and first_on_line:
        return ctx(_sym_items(lang, text, "material", 5))
    if prefix[:1].isalpha():
        return CompletionContext([], prefix, start, auto=False, add_words=True)
    return None


# --------------------------------------------------------------------------
# parameter hints
# --------------------------------------------------------------------------

def _required(params: str) -> list[str]:
    """'X0 Y0 R [Z0 Z1]' -> ['X0', 'Y0', 'R'] (first alternative, optional groups dropped)."""
    p = params.split("|")[0]
    while re.search(r"\[[^\[\]]*\]", p):
        p = re.sub(r"\[[^\[\]]*\]", "", p)
    return p.split()


def _split_syntax(syn: str) -> list[str]:
    return [p for p in re.findall(r"\[[^\]]*\]|\S+", syn)]


def signature(lang, doc, line, col) -> Optional[Signature]:
    from nucedit.languages.serpent import clean_lines
    lines = clean_lines(doc.toPlainText())
    if line >= len(lines):
        return None
    card, cstart, ctoks = lang.card_context(lines, line)
    if not card or cstart is None:
        return None
    # index of the token under the cursor, or of the next slot
    idx = None
    n_before = 0
    for i, (ln, t) in enumerate(ctoks):
        if ln == line and t.start <= col <= t.end:
            idx = i
            break
        if ln < line or (ln == line and t.end < col):
            n_before = i + 1
    if idx is None:
        idx = n_before
    # typing the first word of a new line under a one-line card: probably a new card
    BODY = ("mat", "mix", "pin", "particle", "nest", "lat", "therm", "dep", "ene", "branch", "coef", "div", "det", "src")
    first_line_tok = next((t for ln, t in ctoks if ln == line), None)
    if line > cstart and card not in BODY and (first_line_tok is None or col <= first_line_tok.end):
        return None
    if card == "set":
        if len(ctoks) < 2 or idx < 1:
            return Signature("set", ["PARAM", "VALUE..."], 0)
        name = ctoks[1][1].text
        e = ref.REFERENCE.get(f"set {name}")
        if not e:
            return None
        parts = _split_syntax(e["syntax"].split("\n")[0])[2:]
        a = idx - 2
        doc_ = ""
        if 0 <= a < len(e["params"]):
            doc_ = e["params"][a][1]
        elif a < 0:
            doc_ = e["summary"]
        return Signature(f"set {name}", parts, a if a < len(parts) else len(parts) - 1, doc_)
    if card == "surf":
        stype = ctoks[2][1].text if len(ctoks) > 2 else None
        if stype in SURF and idx >= 3:
            ps = SURF[stype][0].split("|")[0].split()
            return Signature(f"surf {ctoks[1][1].text} {stype}", ps, idx - 3, SURF[stype][1])
        return Signature("surf", ["NAME", "TYPE", "PARAMS..."], min(idx - 1, 2) if idx else -1)
    if card == "lat":
        lt = ctoks[2][1].text if len(ctoks) > 2 else None
        if lt in LAT_TYPES and idx >= 3 and ctoks[min(idx, len(ctoks) - 1)][0] == cstart:
            ps = LAT_TYPES[lt][0].split()
            if lt in ("1", "2", "3"):
                ps = ["X0", "Y0", "NX", "NY", "PITCH"]
            return Signature(f"lat {ctoks[1][1].text} {lt}", ps, idx - 3, LAT_TYPES[lt][1])
        if idx <= 2 and line == cstart:
            return Signature("lat", ["UNI", "TYPE", "X0", "Y0", "NX", "NY", "PITCH"], max(0, idx - 1),
                             "lattice type: 1 square, 2/3 hex, 4 cluster, 6–8 infinite, 9 stack")
        return None
    if card == "cell" and line == cstart:
        names = ["NAME", "UNI", "MAT | fill UNI | void | outside", "SURF..."]
        return Signature("cell", names, min(max(idx - 1, 0), 3))
    if card == "mat" and line == cstart:
        return Signature("mat", ["NAME", "DENS", "[options]"], min(max(idx - 1, 0), 2),
                         "DENS < 0: g/cm³, > 0: atoms/b·cm" if idx == 2 else "")
    if card == "mat" and line > cstart:
        ln_toks = [t for ln_, t in ctoks if ln_ == line]
        k = sum(1 for t in ln_toks if t.start < col and t.end < col)
        return Signature("", ["ZAID", "FRAC"], k % 2, "FRAC < 0: mass fraction, > 0: atomic")
    if card in ("pin", "particle") and line > cstart:
        return Signature(card, ["MAT | fill UNI", "R (cm)"], 0 if col <= (len(lines[line]) - len(lines[line].lstrip()) +
                                                                         len((lines[line].split() or [''])[0])) else 1)
    e = ref.REFERENCE.get(card)
    if e and line == cstart:
        parts = _split_syntax(e["syntax"].split("\n")[0])[1:]
        return Signature(card, parts, min(max(idx - 1, 0), len(parts) - 1) if parts else -1)
    return None

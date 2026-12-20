"""Context-aware completion, snippets and parameter hints for MCNP."""

from __future__ import annotations

import re
from typing import Optional

from nucedit.languages.base import Completion, CompletionContext, Signature, tokens
from nucedit.reference import materials as M
from nucedit.reference import mcnp as ref

PARTICLES = [("n", "neutron"), ("p", "photon"), ("e", "electron"), ("h", "proton"), ("|", "muon"), ("d", "deuteron"),
             ("a", "alpha")]
SDEF_VALUES = {"PAR": [("n", "neutron"), ("p", "photon"), ("e", "electron"), ("sf", "spontaneous fission (MCNP6)")],
               "NRM": [("1", "positive normal"), ("-1", "negative normal")]}
TALLY_TYPES = [("1", "surface current"), ("2", "surface flux"), ("4", "cell flux"), ("5", "point detector"),
               ("6", "energy deposition"), ("7", "fission energy deposition"), ("8", "pulse height")]
FM_REACTIONS = [("-1", "total"), ("-2", "absorption"), ("-3", "elastic"), ("-4", "heating"), ("-5", "gamma production"),
                ("-6", "total fission"), ("-7", "nu (fission)"), ("-8", "fission Q"), ("16", "(n,2n)"), ("18", "fission"),
                ("102", "(n,gamma)"), ("103", "(n,p)"), ("107", "(n,alpha)")]
SI_OPTS = [("H", "histogram bin boundaries"), ("L", "discrete values"), ("A", "points of a density function"),
           ("S", "distribution numbers")]
SP_OPTS = [("D", "bin probabilities"), ("C", "cumulative"), ("V", "∝ cell volume"), ("W", "intensities"),
           ("-2", "Maxwell fission spectrum: a"), ("-3", "Watt spectrum: a b"), ("-4", "Gaussian fusion"),
           ("-5", "evaporation: a"), ("-21", "power law: a"), ("-31", "exponential: a"), ("-41", "Gaussian: fwhm centroid")]
CELL_PARAM_SNIPPETS = [("imp:n=", "imp:n=${1:1}", "neutron importance"), ("imp:p=", "imp:p=${1:1}", "photon importance"),
                       ("imp:n,p=", "imp:n,p=${1:1}", "n & p importance"), ("u=", "u=${1:1}", "universe"),
                       ("fill=", "fill=${1:1}", "fill with universe"), ("lat=", "lat=${1:1}", "lattice 1 hex-ahedral / 2 hex"),
                       ("vol=", "vol=${1:1.0}", "volume (cm³)"), ("tmp=", "tmp=${1:2.53e-8}", "temperature (MeV)"),
                       ("trcl=", "trcl=${1:1}", "transformation"), ("*trcl=", "*trcl=(${1:0 0 0} ${2:0 90 90 90 0 90 90 90 0})", "transformation, degrees"),
                       ("fill= (lattice array)", "fill=${1:-1}:${2:1} ${3:-1}:${4:1} ${5:0}:${6:0}  ${7:u}", "lattice array fill")]


def _syms(lang, text, kind, sort=10, prefix=""):
    out = []
    for s in lang.symbols(text):
        if s.kind == kind:
            out.append(Completion(prefix + s.name, detail=f"{kind} · line {s.line + 1}  {s.detail}",
                                  kind={"material": "material", "surface": "surface", "cell": "cell", "universe": "universe",
                                        "tally": "tally", "distribution": "distribution"}.get(kind, "symbol"), sort=sort))
    return out


def _values(pairs, sort=5):
    return [Completion(v, detail=d, kind="value", sort=sort + i) for i, (v, d) in enumerate(pairs)]


def _next_num(text, pat):
    nums = [int(n) for n in re.findall(pat, text)]
    return (max(nums) + 1) if nums else 1


def data_snippets(text) -> list[Completion]:
    nm = _next_num(text, r"(?im)^\s{0,4}m(\d+)\s")
    nt = _next_num(text, r"(?im)^\s{0,4}\*?f(\d+)[:\s]") // 10 * 10 + 4
    S = []

    def add(label, body, detail, **kw):
        S.append(Completion(label, insert=body, detail=detail, kind="snippet", snippet=True, sort=10,
                            filter_text=label.split()[0], **kw))

    add("kcode", "kcode ${1:10000} ${2:1.0} ${3:50} ${4:250}", "NSRCK RKK IKZ KCT")
    add("ksrc", "ksrc ${1:0 0 0}", "initial source points")
    add("sdef  (point source)", "sdef pos=${1:0 0 0} erg=${2:14.1} par=${3:n}", "isotropic point source")
    add("sdef  (volume source in cell)", "sdef cel=${1:1} pos=${2:0 0 0} rad=d${3:1} erg=${4:2}\nsi${3} ${5:0} ${6:10}\nsp${3} -21 2",
        "uniform sphere around POS restricted to cell")
    add("sdef  (Watt fission spectrum)", "sdef pos=${1:0 0 0} erg=d${2:1}\nsp${2} -3 ${3:0.988} ${4:2.249}", "Watt spectrum")
    add("m  (new material)", f"m{nm} ${{1:92235.80c}} ${{2:-0.04}}", f"next free number: m{nm}")
    S.append(Completion("m  (from material library…)", detail="UO2, water, Zircaloy-4, SS304, B4C, concrete, …",
                        kind="library", sort=11, filter_text="m library mat",
                        action=lambda ed, rng: ed.window().insert_material()))
    add("mt", f"mt${{1:{max(1, nm - 1)}}} ${{2:h-h2o.40t}}", "S(α,β) table for a material")
    add("mode", "mode ${1:n}", "particles", choices={1: PARTICLES})
    add("nps", "nps ${1:1e6}", "histories")
    add("ctme", "ctme ${1:60}", "time limit (min)")
    add(f"f{nt}  (cell flux tally)", f"f{nt}:${{1:n}} ${{2:CELL}}\ne{nt} ${{3:1e-7 0.625e-6 0.1 1 20}}", "track-length cell flux + energy bins")
    add("f2  (surface flux tally)", "f${1:2}:${2:n} ${3:SURF}", "surface flux")
    add("f6  (energy deposition)", "f${1:6}:${2:n} ${3:CELL}", "MeV/g")
    add("fm  (reaction rate)", "fm${1:4} ${2:-1} ${3:MAT} ${4:-6}", "C m R — e.g. fission rate density")
    add("fmesh  (xyz mesh)", "fmesh${1:14}:${2:n} geom=xyz origin=${3:-50 -50 -50}\n     imesh=${4:50} iints=${5:20} jmesh=${6:50} jints=${7:20}"
        " kmesh=${8:50} kints=${9:20}", "superimposed mesh tally")
    add("e", "e${1:0} ${2:1e-7 0.625e-6 0.1 1 20}", "energy bins (MeV)")
    add("tr", "tr${1:1} ${2:0 0 0}", "transformation")
    add("*tr  (rotation, degrees)", "*tr${1:1} ${2:0 0 0}  ${3:0 90 90}  ${4:90 0 90}  ${5:90 90 0}", "rotation matrix in degrees")
    add("imp", "imp:${1:n} ${2:1 1 0}", "importances per cell")
    add("prdmp", "prdmp ${1:2j} ${2:1}", "write MCTAL")
    add("print", "print", "full output tables")
    add("phys:n", "phys:n ${1:20}", "neutron physics")
    add("cut:n", "cut:n ${1:j} ${2:0.0}", "cutoffs")
    add("burn", "burn time=${1:30 60 90} pfrac=${2:1 1 1} power=${3:1.0} mat=${4:1}", "CINDER90 depletion")
    add("rand", "rand seed=${1:12345}", "random number seed")
    return S


SURF_SNIPPETS = []
for mnem, entry in ref.SURFACES.items():
    _p = entry["syntax"].split(mnem, 1)[-1].split("|")[0]
    while re.search(r"\[[^\[\]]*\]", _p):
        _p = re.sub(r"\[[^\[\]]*\]", "", _p)
    params = [x for x in _p.split() if x != "(vectors)"]
    body = mnem.lower() + "".join(f" ${{{i + 1}:{p}}}" for i, p in enumerate(params))
    SURF_SNIPPETS.append(Completion(mnem.lower(), insert=body, detail=f"{' '.join(params)} — {entry['summary']}",
                                    kind="type", snippet=bool(params), sort=10))


def _material_library_items(number):
    return [Completion(m.key, detail=f"library: {m.name}, {m.density:g} g/cm³", kind="library", sort=30,
                       filter_text=f"{m.key} {m.name}",
                       action=(lambda key: (lambda ed, rng: ed.window().insert_material(key, replace_card=True,
                                                                                       number=number)))(m.key))
            for m in M.MATERIALS]


def complete(lang, doc, line, col, path=None) -> Optional[CompletionContext]:
    from nucedit.languages.mcnp import (CELLS, DATA, DATA_MNEM_RE, SURFS, is_comment, sections, strip_dollar)
    text = doc.toPlainText()
    lines = text.split("\n")
    if line >= len(lines):
        return None
    secs = sections(lines)
    sec = secs[line]
    raw = lines[line]
    if is_comment(raw) or "$" in raw[:col]:
        return None
    block = doc.findBlockByNumber(line)
    before = raw[:col]
    m = re.search(r"[^\s=(),]*$", before)
    prefix = m.group(0)
    lead = re.match(r"[-+#:(*]*", prefix).group(0) if sec == CELLS else ""
    prefix = prefix[len(lead):]
    start = block.position() + col - len(prefix)
    start_card = lang.card_start(lines, line)
    ctoks = lang.card_tokens(lines, start_card, secs)
    cut = col - len(prefix) - len(lead)
    before_toks = [(ln, t) for ln, t in ctoks if ln < line or (ln == line and t.start < cut)]
    idx = len(before_toks)
    prev = before_toks[-1][1].text if before_toks else ""
    heads = [t.text for _, t in ctoks]

    def ctx(items, auto=True, words=False):
        return CompletionContext(items, prefix, start, auto=auto, add_words=words)

    # keyword=value in progress (e.g. 'fill=' or 'erg=')
    kv = re.search(r"([*A-Za-z:,]+)=([^\s=]*)$", before)

    if sec == CELLS:
        if kv:
            key = re.sub(r"[:\d,].*$", "", kv.group(1).lstrip("*")).lower()
            if key in ("fill", "u"):
                return CompletionContext(_syms(lang, text, "universe"), kv.group(2), block.position() + col - len(kv.group(2)), True, False)
            if key in ("trcl",):
                return CompletionContext(_syms(lang, text, "transform"), kv.group(2), block.position() + col - len(kv.group(2)), True, False)
            return None
        if idx == 0:
            return None
        if idx == 1 and not (len(heads) > 1 and heads[1].lower() == "like"):
            return ctx(_values([("0", "void")]) + _syms(lang, text, "material", 5) +
                       [Completion("like", insert="like ${1:CELL} but ${2:mat=1}", snippet=True, kind="snippet",
                                   detail="copy a cell with changes")])
        if len(heads) > 1 and heads[1].lower() == "like" and idx == 2:
            return ctx(_syms(lang, text, "cell"))
        if idx >= 2:
            dens_slot = idx == 2 and len(heads) > 1 and heads[1] != "0" and heads[1].lower() != "like"
            if dens_slot:
                return None
            items = _syms(lang, text, "surface", 5) if not lead.startswith("#") else _syms(lang, text, "cell", 5)
            if not lead:
                items += [Completion(l, insert=b, detail=d, kind="option", snippet=True, sort=20, filter_text=l)
                          for l, b, d in CELL_PARAM_SNIPPETS]
            return ctx(items, auto=True)
        return None

    if sec == SURFS:
        if idx == 1 or (idx == 2 and len(heads) > 1 and re.fullmatch(r"-?\d+", heads[1])):
            return ctx(SURF_SNIPPETS + (_syms(lang, text, "transform", 30) if idx == 1 else []))
        return None

    if sec == DATA:
        if idx == 0 and not raw.startswith("     "):
            if not prefix[:1].isalpha() and prefix[:1] != "*":
                return None
            snips = data_snippets(text)
            have = {re.sub(r"\d+$", "", it.label.split()[0]) for it in snips}
            items = snips + [Completion(k.lower(), detail=ref.REFERENCE[k]["title"], kind="card", sort=20)
                             for k in ref.DATA_MNEMONICS if k.lower() not in have]
            return ctx(items, auto=False)
        hm = DATA_MNEM_RE.match(heads[0]) if heads else None
        if not hm:
            return None
        mn, num, part = hm.group(1).upper(), hm.group(2), hm.group(3)
        if mn == "SDEF":
            if kv:
                k = kv.group(1).upper()
                vals = SDEF_VALUES.get(k, [])
                items = _values(vals)
                if k in ("CEL",):
                    items += _syms(lang, text, "cell")
                if k in ("SUR",):
                    items += _syms(lang, text, "surface")
                if k in ("ERG", "POS", "RAD", "EXT", "CEL", "X", "Y", "Z", "DIR", "AXS", "VEC"):
                    items += [Completion("d" + s.name, detail=f"distribution {s.name}", kind="distribution", sort=20)
                              for s in lang.symbols(text) if s.kind == "distribution"]
                return CompletionContext(items, kv.group(2), block.position() + col - len(kv.group(2)), True, False)
            return ctx([Completion(k.lower() + "=", detail=d, kind="option", sort=10) for k, s_, d in ref.SDEF_VARS])
        if mn == "M" and idx == 1:
            return ctx(_material_library_items(int(num) if num else None), auto=True)
        if mn == "M" and idx >= 2 and prefix[:1].isalpha():
            return ctx([Completion(k.lower() + "=", detail=d, kind="option") for k, s_, d in
                        [(r[0], r[1], r[2]) for r in ref.REFERENCE["M"]["options"]]], auto=False)
        if mn == "MT" and idx == 1:
            return ctx(_values([("h-h2o.40t", "H in H2O (check name)"), ("lwtr.20t", "H in H2O, ENDF/B-VII.0"),
                                ("grph.20t", "graphite, ENDF/B-VII.0"), ("hwtr.20t", "D in D2O, ENDF/B-VII.0"),
                                ("poly.20t", "polyethylene, ENDF/B-VII.0")]))
        if mn == "F" and num:
            kind = "surface" if num[-1:] in "12" else "cell"
            return ctx(_syms(lang, text, kind) + _values([("t", "total bin")], 40))
        if mn == "FM":
            if idx == 2:
                return ctx(_values([("0", "no material")]) + _syms(lang, text, "material"))
            if idx >= 3:
                return ctx(_values(FM_REACTIONS))
            return None
        if mn == "MODE":
            return ctx(_values(PARTICLES))
        if mn == "SI" and idx == 1:
            return ctx(_values(SI_OPTS))
        if mn == "SP" and idx == 1:
            return ctx(_values(SP_OPTS))
        if mn in ("IMP", "VOL", "U", "TMP", "WWN", "PWT", "EXT", "FCL"):
            return None
        if mn in ("FC", "E", "T", "C", "DE", "DF", "FS", "SD"):
            return None
        if mn == "FMESH" or mn == "BURN" or mn == "KOPTS":
            e = ref.REFERENCE.get(mn)
            return ctx([Completion(r[0].lower() + "=", detail=r[2], kind="option") for r in e.get("options", [])], auto=True)
    return None


def signature(lang, doc, line, col) -> Optional[Signature]:
    from nucedit.languages.mcnp import CELLS, DATA, DATA_MNEM_RE, SURFS, is_comment, sections, strip_dollar
    lines = doc.toPlainText().split("\n")
    if line >= len(lines):
        return None
    secs = sections(lines)
    sec = secs[line]
    if is_comment(lines[line]) or sec not in (CELLS, SURFS, DATA):
        return None
    start = lang.card_start(lines, line)
    ctoks = lang.card_tokens(lines, start, secs)
    if not ctoks:
        return None
    idx, n_before = None, 0
    for i, (ln, t) in enumerate(ctoks):
        if ln == line and t.start <= col <= t.end:
            idx = i
            break
        if ln < line or (ln == line and t.end < col):
            n_before = i + 1
    if idx is None:
        idx = n_before
    heads = [t.text for _, t in ctoks]
    if sec == CELLS:
        if len(heads) > 1 and heads[1] == "0":
            return Signature("cell", ["j", "0 (void)", "geometry…", "params…"], min(idx, 2) if idx < 2 else 2)
        names = ["j", "m", "d", "geometry…", "params…"]
        a = min(idx, 3)
        docs = {0: "cell number", 1: "material number (0 = void)", 2: "density: < 0 g/cm³, > 0 atoms/b·cm", 3: ""}
        return Signature("", names, a, docs.get(a, ""))
    if sec == SURFS:
        mi = 2 if len(heads) > 2 and re.fullmatch(r"-?\d+", heads[1]) else 1
        if len(heads) <= mi:
            return Signature("", ["j", "[n]", "MNEMONIC", "params…"], min(idx, 2))
        mn = heads[mi].upper()
        e = ref.SURFACES.get(mn)
        if not e:
            return None
        params = e["syntax"].split(mn, 1)[-1].split("|")[0].split()
        return Signature(f"{heads[0]} {mn}", params, idx - mi - 1, e["summary"])
    hm = DATA_MNEM_RE.match(heads[0])
    if not hm:
        return None
    mn = hm.group(1).upper()
    e = ref.REFERENCE.get(mn)
    if not e:
        return None
    if mn in ("KCODE", "CUT"):
        names = [p[0] for p in e["params"]]
        a = idx - 1
        return Signature(heads[0], names, a, e["params"][a][1] if 0 <= a < len(names) else "")
    if mn == "M":
        k = idx - 1
        return Signature(heads[0], ["ZAID", "fraction"], k % 2 if k >= 0 else -1, "fraction < 0: weight, > 0: atom")
    if mn == "FM":
        return Signature(heads[0], ["C", "m", "R…"], min(idx - 1, 2), {0: "constant (< 0: × atom density)", 1: "material", 2: "reactions"}.get(min(idx - 1, 2), ""))
    syn = e["syntax"].split("\n")[0].split()[1:]
    return Signature(heads[0], syn, min(idx - 1, len(syn) - 1) if syn else -1)

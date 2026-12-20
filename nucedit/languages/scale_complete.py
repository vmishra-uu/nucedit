"""Context-aware completion, snippets and parameter hints for SCALE input."""

from __future__ import annotations

import re
from typing import Optional

from nucedit.languages.base import Completion, CompletionContext, Signature
from nucedit.languages.scale import (READ_RE, SEQ_RE, cached_scan, keno_flavour, nuclide_name, strip_comment)
from nucedit.reference import scale as ref

COMMON_NUCLIDES = ["u-234", "u-235", "u-236", "u-238", "pu-238", "pu-239", "pu-240", "pu-241", "pu-242", "am-241",
                   "np-237", "o-16", "h-1", "h-2", "b-10", "b-11", "c", "c-graphite", "n-14", "zr-90", "fe-56",
                   "cr-52", "ni-58", "he-4", "gd-155", "gd-157", "xe-135", "sm-149", "cs-137", "sr-90"]
TYP_VALUES = [("cuboidal", "square/rectangular array"), ("hexagonal", "hexagonal array"),
              ("shexagonal", "staggered hexagonal"), ("rhexagonal", "rotated hexagonal"), ("dodecahedral", "close-packed spheres")]
BND_VALUES = [("mirror", "reflective"), ("vacuum", "leakage"), ("white", "isotropic return"), ("periodic", "periodic")]
YES_NO = [("yes", ""), ("no", "")]
VALUE_CHOICES = {"solntype": [("keff", "eigenvalue"), ("b1", "B1 critical spectrum"), ("fixed", "fixed source")],
                 "typ": TYP_VALUES, "all": BND_VALUES, "adj": [("forward", ""), ("adjoint", "")],
                 "units": [("gram", ""), ("curie", ""), ("watt", ""), ("atom", ""), ("gatom", "")]}
for _k in ("+xb", "-xb", "+yb", "-yb", "+zb", "-zb", "+fc", "-fc"):
    VALUE_CHOICES[_k] = BND_VALUES


def default_library(ver: Optional[str], ce=False) -> str:
    if ver == ref.V61:
        return "ce_v7_endf" if ce else "v7-238"
    return "ce_v7.1_endf" if ce else "v7.1-252"


# --------------------------------------------------------------------------
# snippets
# --------------------------------------------------------------------------

def _snip(label, body, detail, sort=10, ftext=None, **kw):
    return Completion(label, insert=body, detail=detail, kind="snippet", snippet=True, sort=sort,
                      filter_text=ftext or label.split()[0], **kw)


def deck_snippets(ver):
    lib = default_library(ver)
    S = [
        _snip("=csas5  (KENO V.a deck)", "=csas5\n${1:pin cell}\n${2:" + lib + "}\nread composition\n"
              "  uo2   1 ${3:0.95} 293 92235 ${4:4.5} 92238 ${5:95.5} end\n  zirc4 2 1 293 end\n  h2o   3 1 293 end\n"
              "end composition\nread parameter\n  gen=${6:250} npg=${7:10000} nsk=${8:50} htm=no\nend parameter\n"
              "read geometry\n  cylinder 1 1 0.4096 2p180\n  cylinder 0 1 0.4180 2p180\n  cylinder 2 1 0.4750 2p180\n"
              "  cuboid   3 1 4p0.63 2p180\nend geometry\nread bnds\n  all=mirror\nend bnds\nend data\nend\n",
              "criticality with KENO V.a", ftext="=csas5"),
        _snip("=csas6  (KENO-VI deck)", "=csas6\n${1:bare sphere}\n${2:" + lib + "}\nread composition\n"
              "  uranium 1 den=${3:18.74} 1 293 92235 ${4:93.7} 92238 ${5:6.3} end\nend composition\n"
              "read parameter\n  gen=${6:250} npg=${7:10000} nsk=${8:50}\nend parameter\nread geometry\n"
              "global unit 1\n  sphere 10 ${9:8.741}\n  media 1 1 10\n  boundary 10\nend geometry\nend data\nend\n",
              "criticality with KENO-VI", ftext="=csas6"),
        _snip("=t-depl  (TRITON/NEWT pin depletion)", "=t-depl parm=(centrm)\n${1:PWR pin cell}\n${2:" + lib + "}\n"
              "read alias\n  $fuel 1 end\nend alias\nread composition\n"
              "  uo2   $fuel 0.95 900 92235 ${3:4.5} 92238 ${4:95.5} end\n  zirc4 2 1 600 end\n  h2o   3 den=0.72 1 575 end\n"
              "  he-4  4 0 2.4e-5 600 end\nend composition\nread celldata\n"
              "  latticecell squarepitch pitch=1.26 3 fuelr=0.4096 $fuel gapr=0.418 4 cladr=0.475 2 end\nend celldata\n"
              "read depletion\n  $fuel\nend depletion\nread burndata\n  power=${5:40} burn=${6:300} down=0 nlib=${7:10} end\n"
              "end burndata\nread model\n${8:pin cell}\nread parameter\n  drawit=yes echo=yes solntype=keff\nend parameter\n"
              "read materials\n  mix=1 pn=1 com='fuel' end\n  mix=2 pn=1 com='clad' end\n  mix=3 pn=2 com='water' end\n"
              "  mix=4 pn=0 com='gap' end\nend materials\nread geometry\nglobal unit 1\n"
              "  cylinder 10 0.4096 sides=16\n  cylinder 20 0.418 sides=16\n  cylinder 30 0.475 sides=16\n"
              "  cuboid 40 4p0.63\n  media 1 1 10\n  media 4 1 -10 20\n  media 2 1 -20 30\n  media 3 1 -30 40\n"
              "  boundary 40 4 4\nend geometry\nread bounds\n  all=mirror\nend bounds\nend model\nend\n",
              "2-D depletion: XSProc + NEWT + ORIGEN", ftext="=t-depl"),
    ]
    if ver != ref.V61:
        S += [
            _snip("=origen  (decay case, SCALE 6.2+)", "=origen\ncase(${1:decay}){\n  lib{ file=\"${2:end7dec}\" }\n"
                  "  mat{ iso=[${3:cs-137}=${4:1.0}] units=\"${5:grams}\" }\n  time{ t=[${6:1 10 100}] units=\"${7:days}\" }\n"
                  "  print{ nuc{ units=[\"${8:curies}\"] } }\n}\nend\n", "ORIGEN block input (comments start with %)", ftext="=origen"),
            _snip("=origen  (irradiation, SCALE 6.2+)", "=origen\ncase(${1:irr}){\n  lib{ file=\"${2:pwr.f33}\" pos=1 }\n"
                  "  mat{ iso=[u-235=${3:45} u-238=${4:955}] units=\"grams\" }\n  time=[${5:100 200 300}]\n"
                  "  power=[${6:0.04 0.04 0.04}]\n  save{ file=\"${7:irr.f71}\" }\n}\nend\n", "depletion with an ORIGEN library",
                  ftext="=origen"),
            _snip("=polaris  (pin cell, SCALE 6.2+)", "=polaris\ntitle \"${1:pin cell}\"\nlib \"${2:v7-56}\"\n"
                  "geom ${3:pin} : ASSM 1 ${4:1.26}\ncomp c1 : UOX ${5:4.5}\nmat FUEL.1 : c1 dens=${6:10.26} temp=${7:900}\n"
                  "pin F : ${8:0.4096 0.418 0.475}\n      : FUEL.1 GAP.1 CLAD.1\npinmap\nF\npower ${9:40}\nbu ${10:0 1 5 10 20 30}\nend\n",
                  "Polaris lattice (cards; % comments)", ftext="=polaris"),
        ]
    if ver != ref.V63:
        S.append(_snip("#origens  (ORIGEN-S, SCALE 6.1)", "#origens\n${1:0$$ … t}\nend\n",
                       "ORIGEN-S FIDO array input (see the 6.1 manual for array meanings)", ftext="#origens"))
    return S


def comp_snippets(next_mix):
    m = str(next_mix)
    S = [
        _snip("uo2  (enriched)", f"uo2 ${{1:{m}}} ${{2:0.95}} ${{3:900}} 92235 ${{4:4.5}} 92238 ${{5:95.5}} end",
              "UO2: MIX VF TEMP then isotopic wt% (92235 …)"),
        _snip("h2o", f"h2o ${{1:{m}}} den=${{2:0.72}} 1 ${{3:575}} end", "water (bound H)"),
        _snip("zirc4", f"zirc4 ${{1:{m}}} 1 ${{2:600}} end", "Zircaloy-4"),
        _snip("ss304", f"ss304 ${{1:{m}}} 1 ${{2:293}} end", "stainless steel 304"),
        _snip("nuclide by atom density", f"${{1:u-235}} ${{2:{m}}} 0 ${{3:1.0e-3}} ${{4:900}} end",
              "NUCLIDE MIX 0 N(atoms/b·cm) TEMP end", ftext="nuclide"),
        _snip("wtpt  (arbitrary, wt%)", f"wtpt${{1:mat}} ${{2:{m}}} ${{3:7.9}} ${{4:2}} ${{5:26000}} ${{6:70}} ${{7:24000}} ${{8:30}} 1 ${{9:293}} end",
              "wtptNAME MIX ρ NEL ZA WT% … VF TEMP end", ftext="wtpt"),
        _snip("solution", "solution mix=${1:" + m + "} rho[${2:uo2(no3)2}]=${3:400} temp=${4:293} end solution",
              "fissile solution"),
        Completion("material from library…", detail="UO2, water, Zircaloy-4, SS304, B4C, graphite, … as atom densities",
                   kind="library", sort=11, filter_text="material library",
                   action=lambda ed, rng: ed.window().insert_material()),
    ]
    return S


def geom_snippets(flav):
    S = []
    if flav == "va":
        for name in ("cuboid", "cube", "sphere", "cylinder", "xcylinder", "ycylinder", "hemisphere"):
            params, desc = ref.KENOVA_SHAPES[name]
            fields = params.split()
            body = name + " " + " ".join(f"${{{i + 1}:{p}}}" for i, p in enumerate(fields))
            S.append(_snip(f"{name}  (KENO V.a)", body, desc))
        S.append(_snip("unit", "unit ${1:1}\ncom='${2:comment}'\n$0", "start a unit"))
        S.append(_snip("hole", "hole ${1:UNIT} ${2:0} ${3:0} ${4:0}", "place a unit at X Y Z"))
        S.append(_snip("array", "array ${1:1} ${2:0} ${3:0} ${4:0}", "place an array at X Y Z"))
        S.append(_snip("replicate", "replicate ${1:MIX} 1 ${2:6r2.0} ${3:1}", "repeat the last region outward"))
    else:
        for name in ("cylinder", "cuboid", "sphere", "hexprism", "xcylinder", "ycylinder", "plane", "cone", "ecylinder"):
            params, desc = ref.KENOVI_SHAPES[name]
            fields = params.split()
            body = name + " " + " ".join(f"${{{i + 1}:{p}}}" for i, p in enumerate(fields))
            S.append(_snip(f"{name}  (KENO-VI / NEWT)", body, desc))
        S.append(_snip("media", "media ${1:MIX} ${2:1} ${3:10}", "MIX BIAS ±shape-ids"))
        S.append(_snip("boundary", "boundary ${1:40}", "unit boundary (NEWT: boundary ID NX NY)"))
        S.append(_snip("global unit", "global unit ${1:1}\n$0", "outermost unit", ftext="global"))
        S.append(_snip("unit", "unit ${1:2}\ncom='${2:comment}'\n$0", "start a unit"))
        S.append(_snip("hole", "hole ${1:UNIT} origin x=${2:0} y=${3:0} z=${4:0}", "place a unit"))
        S.append(_snip("array", "array ${1:1} ${2:40} place ${3:1} ${4:1} ${5:1} ${6:0} ${7:0} ${8:0}", "place an array"))
    return S


def block_snippets(info):
    seq = info.seq or ""
    names = ["comp", "parameter", "geometry", "array", "bnds", "start", "plot", "bias", "celldata"]
    if seq.startswith("t") and "depl" in seq or seq.startswith("t-"):
        names = ["alias", "comp", "celldata", "depletion", "burndata", "opus", "keep_output", "timetable", "branch", "model"]
    if "model" in info.blocks:
        names = ["parameter", "materials", "geometry", "array", "bounds", "collapse", "homog", "plot"]
    if seq == "mavric":
        names = ["comp", "geometry", "array", "definitions", "sources", "tallies", "importanceMap", "biasing", "parameters"]
    return [Completion(n, insert=f"{n}\n  $0\nend {n}", snippet=True, kind="keyword", sort=5 + i,
                       detail=ref.BLOCKS.get(ref.BLOCK_SYNONYMS.get(n.lower(), n), ("",))[0], filter_text=n)
            for i, n in enumerate(names)]


ORIGEN_SNIPS = [
    _snip("case", "case(${1:name}){\n  $0\n}", "calculation case"),
    _snip("lib", "lib{ file=\"${1:end7dec}\" }", "ORIGEN library (.f33 or end7dec)"),
    _snip("mat", "mat{ iso=[${1:u-235}=${2:1.0}] units=\"${3:grams}\" }", "initial material"),
    _snip("mat load", "mat{ load{ file=\"${1:case.f71}\" pos=${2:1} } }", "material from an .f71 position", ftext="mat"),
    _snip("time", "time{ t=[${1:1 10 100}] units=\"${2:days}\" }", "time steps"),
    _snip("power", "power=[${1:0.04}]", "power per interval (MW)"),
    _snip("flux", "flux=[${1:1e14}]", "flux per interval"),
    _snip("print", "print{ nuc{ units=[\"${1:grams}\"] sublibs=[\"${2:ac}\"] } }", "print options"),
    _snip("save", "save{ file=\"${1:out.f71}\" steps=all }", "write an .f71 file"),
    _snip("solver", "solver{ type=${1:CRAM} }", "depletion solver"),
]


# --------------------------------------------------------------------------
# context analysis
# --------------------------------------------------------------------------

def _mixtures(lang, text):
    return [s for s in lang.symbols(text) if s.kind == "mixture"]


def _mix_items(lang, text, sort=5):
    return [Completion(s.name, detail=f"mixture · {s.detail} · line {s.line + 1}", kind="material", sort=sort)
            for s in _mixtures(lang, text)]


def _kind_items(lang, text, kind, sort=5):
    return [Completion(s.name, detail=f"{kind} · line {s.line + 1} {s.detail}", kind="universe", sort=sort)
            for s in lang.symbols(text) if s.kind == kind]


def _values(pairs, sort=5):
    return [Completion(v, detail=d, kind="value", sort=sort + i) for i, (v, d) in enumerate(pairs)]


def _lib_items(ver):
    out = []
    for name, (vers, groups, data, note) in ref.LIBRARIES.items():
        ok = ver is None or ver in vers
        tag = "" if ok else f"  (listed for {', '.join(vers)})"
        out.append(Completion(name, detail=f"{data} · {groups} – {note}{tag}", kind="value" if ok else "word",
                              sort=5 if ok else 60))
    return out


def _seq_items(ver):
    out = []
    for name, (fam, vers, title, desc) in ref.SEQUENCES.items():
        ok = ver is None or ver in vers
        out.append(Completion(f"={name}", detail=title + ("" if ok else f"  (SCALE {', '.join(vers)})"),
                              kind="keyword", sort=20 if ok else 70))
    return out


def complete(lang, doc, line, col, path=None) -> Optional[CompletionContext]:
    text = doc.toPlainText()
    sc = cached_scan(text)
    if line >= len(sc.lines):
        return None
    info = sc.lines[line]
    raw = sc.texts[line]
    if info.kind == "comment":
        return None
    before = raw[:col]
    if info.family in ("origen", "polaris") and strip_comment(before, info.family) != before:
        return None
    m = re.search(r"[^\s\[\]{}(),=]*$", before)
    prefix = m.group(0)
    ms = re.match(r"^\s*([=#][^\s]*)$", before)
    if ms:                      # sequence name being typed: keep the leading = / #
        prefix = ms.group(1)
    start = doc.findBlockByNumber(line).position() + col - len(prefix)
    pre_toks = before[:len(before) - len(prefix)].split()
    first = not pre_toks
    ver = lang.effective_version(text)
    inner = info.blocks[-1] if info.blocks else ""

    def ctx(items, auto=True, words=False):
        return CompletionContext(items, prefix, start, auto=auto, add_words=words)

    # value after key=
    mk = re.search(r"([\w+\-]+)=([^\s=]*)$", before)
    if mk:
        key = mk.group(1).lower()
        vstart = doc.findBlockByNumber(line).position() + col - len(mk.group(2))
        vals = None
        if key in VALUE_CHOICES:
            vals = _values(VALUE_CHOICES[key])
        elif key in ("mix", "cellmix"):
            vals = _mix_items(lang, text)
        elif key in ref.KENO_PARAMS and ref.KENO_PARAMS[key].startswith(("compute", "print", "use", "produce", "execute",
                                                                         "plot", "collect", "save", "continuous", "mesh")):
            vals = _values(YES_NO)
        elif key in ("drawit", "echo", "prtflux", "timed", "collapse", "prtmxsec"):
            vals = _values(YES_NO)
        if vals is not None:
            return CompletionContext(vals, mk.group(2), vstart, auto=True, add_words=False)
        return None

    # sequence names: '=' / '#' at line start, or outside any sequence
    if (first and prefix.startswith(("=", "#"))) or (info.family == "none" and first and info.kind != "seq"):
        items = deck_snippets(ver) + _seq_items(ver)
        return ctx(items, auto=prefix.startswith(("=", "#")))
    if info.kind == "seq":
        if re.search(r"(?i)parm\s*=\s*\(?[^)]*$", before):
            return ctx(_values([("centrm", "CENTRM/PMC"), ("bonami", "BONAMI only"), ("2region", "two-region"),
                                ("check", "check input only"), ("addnux=3", "trace nuclides"), ("weight", "cell-weighted")]))
        return ctx(_seq_items(ver), auto=False)
    if info.kind == "library" or (info.kind == "body" and info.family == "classic" and _is_library_slot(sc, line)):
        return ctx(_lib_items(ver))
    if info.kind == "title":
        return None

    fam = info.family
    if fam == "origen":
        items = list(ORIGEN_SNIPS) + [Completion(k + "=", detail="ORIGEN keyword", kind="keyword", sort=30)
                                      for k in ref.ORIGEN_KEYS]
        items += [Completion(n, detail="nuclide", kind="value", sort=40) for n in COMMON_NUCLIDES]
        if first:
            items.append(Completion("end", detail="end of the ORIGEN input", kind="keyword", sort=50))
        return ctx(items, auto=False)
    if fam == "polaris":
        if first:
            items = [Completion(k, detail=d, kind="keyword", sort=10) for k, (al, d) in ref.POLARIS_CARDS.items()]
            items += [Completion(a, detail=f"short for {k}", kind="keyword", sort=12) for a, k in ref.POLARIS_ALIAS.items()]
            return ctx(items, auto=False)
        return None
    if fam != "classic":
        return None

    # read / end NAME
    if pre_toks and pre_toks[-1].lower() == "read":
        return ctx(block_snippets(info))
    if pre_toks and pre_toks[-1].lower() == "end":
        items = [Completion(b, detail="close the open block", kind="keyword", sort=1) for b in reversed(info.blocks)]
        items += [Completion(w, kind="keyword", sort=20) for w in ("data", "fill", "zone", "centrmdata")]
        return ctx(items)
    if first and prefix.lower().startswith(("r", "e")) and len(prefix) <= 4 and inner not in ("comp",):
        pass  # fall through: block keywords are offered below as well

    head = pre_toks[0].lower() if pre_toks else ""
    nxt_mix = 1 + max([int(s.name) for s in _mixtures(lang, text) if s.name.isdigit()] or [0])
    base = [Completion("read", insert="read ", detail="open a data block", kind="keyword", sort=40, retrigger=True),
            Completion("end", insert="end ", detail="close a block", kind="keyword", sort=41, retrigger=True)]
    if inner == "comp":
        if first:
            items = comp_snippets(nxt_mix) + base
            items += [Completion(k, detail=d, kind="material", sort=20) for k, d in ref.STD_COMPS.items()]
            items += [Completion(n, detail=nuclide_name(n) or "", kind="value", sort=30) for n in COMMON_NUCLIDES]
            return ctx(items, auto=False)
        if len(pre_toks) == 1:
            items = [Completion(str(nxt_mix), detail="next free mixture number", kind="value", sort=1)]
            items += _mix_items(lang, text, 5)
            return ctx(items)
        if prefix.lower().startswith("d"):
            return ctx([Completion("den=", detail="density (g/cm³)", kind="keyword", sort=1)], auto=False)
        return ctx([Completion("end", detail="end of this component", kind="keyword", sort=1)], auto=False)
    if inner == "geom":
        flav = "va" if keno_flavour(info.seq) == "va" and "model" not in info.blocks else "vi"
        if first:
            items = geom_snippets(flav) + base
            shapes = ref.KENOVA_SHAPES if flav == "va" else ref.KENOVI_SHAPES
            items += [Completion(k, detail=d, kind="keyword", sort=30) for k, (p, d) in shapes.items()]
            return ctx(items, auto=False)
        if head == "media" and len(pre_toks) == 1:
            return ctx(_mix_items(lang, text))
        if head == "hole" and len(pre_toks) == 1:
            return ctx(_kind_items(lang, text, "unit"))
        if head in ("array", "core") and len(pre_toks) == 1:
            return ctx(_kind_items(lang, text, "array"))
        if flav == "va" and head in ref.KENOVA_SHAPES and len(pre_toks) == 1:
            return ctx(_mix_items(lang, text) + _values([("0", "void")], 9))
        if head == "global":
            return ctx([Completion("unit", detail="", kind="keyword")])
        return None
    if inner == "param":
        keys = dict(ref.NEWT_PARAMS) if "model" in info.blocks else dict(ref.KENO_PARAMS)
        items = [Completion(k + "=", detail=d, kind="keyword", sort=10 if k in ("gen", "npg", "nsk", "htm", "sig", "tme",
                                                                                "drawit", "solntype", "echo") else 30,
                            retrigger=True) for k, d in keys.items()] + base
        return ctx(items, auto=False)
    if inner == "celldata":
        if first:
            items = [
                _snip("latticecell squarepitch", "latticecell squarepitch pitch=${1:1.26} ${2:3} fuelr=${3:0.4096} ${4:1} "
                      "gapr=${5:0.418} ${6:4} cladr=${7:0.475} ${8:2} end", "square-pitch pin lattice", ftext="latticecell"),
                _snip("latticecell triangpitch", "latticecell triangpitch pitch=${1:1.26} ${2:3} fuelr=${3:0.4096} ${4:1} "
                      "cladr=${5:0.475} ${6:2} end", "triangular-pitch pin lattice", ftext="latticecell"),
                _snip("multiregion", "multiregion ${1:cylindrical} right_bdy=${2:white} end\n  ${3:1} ${4:0.5}\n  ${5:2} ${6:1.0}\nend zone",
                      "1-D multiregion cell"),
                _snip("centrmdata", "centrmdata ${1:nmf=6} end centrmdata", "CENTRM options"),
            ] + base
            return ctx(items, auto=False)
        prev = pre_toks[-1].lower()
        if re.match(r"(pitch|fuelr|gapr|cladr|hpitch|fueld|gapd|cladd|imodr|imodd)=", prev):
            return ctx(_mix_items(lang, text))
        if head in ("latticecell",) and len(pre_toks) == 1:
            return ctx([Completion(k, detail=d, kind="value") for k, d in ref.CELLDATA_WORDS.items()
                        if k.endswith(("pitch", "pitchp", "p")) and d])
        return ctx([Completion(k + "=", detail=d, kind="keyword", sort=10, retrigger=True) for k, d in ref.CELL_PARAMS.items()]
                   + [Completion("end", kind="keyword", sort=40)], auto=False)
    if inner == "burndata":
        if first:
            return ctx([_snip("power= burn= down= nlib= end", "power=${1:40} burn=${2:300} down=${3:0} nlib=${4:10} end",
                              "one cycle", ftext="power")] + base, auto=False)
        return ctx([Completion(k + "=", detail=d, kind="keyword", sort=10) for k, d in ref.BURNDATA_KEYS.items()]
                   + [Completion("end", kind="keyword", sort=30)], auto=False)
    if inner == "depletion":
        return ctx(_mix_items(lang, text) + _kind_items(lang, text, "alias") + base +
                   [Completion("flux", detail="normalise to flux", kind="keyword", sort=20),
                    Completion("end", kind="keyword", sort=30)], auto=False)
    if inner == "materials":
        if first:
            return ctx([_snip("mix= pn= com= end", "mix=${1:1} pn=${2:1} com='${3:fuel}' end", "NEWT material", ftext="mix")]
                       + base, auto=False)
        return None
    if inner == "array":
        if first:
            return ctx([_snip("ara= nux= nuy= nuz= fill", "ara=${1:1} nux=${2:3} nuy=${3:3} nuz=${4:1} typ=${5:cuboidal}\n"
                              "fill\n  ${6:1 1 1\n  1 1 1\n  1 1 1}\nend fill", "array definition", ftext="ara")] + base, auto=False)
        return ctx(_kind_items(lang, text, "unit"), auto=False)
    if inner == "bnds":
        return ctx([Completion(k + "=", kind="keyword", sort=5, retrigger=True)
                    for k in ("all", "+xb", "-xb", "+yb", "-yb", "+zb", "-zb", "body")] + base, auto=False)
    if first:
        items = base + [Completion(n, detail="nuclide", kind="value", sort=60) for n in COMMON_NUCLIDES]
        return ctx(items, auto=False)
    return None


def _is_library_slot(sc, line):
    """Line right after the title of a classic sequence (library slot) even when still empty."""
    if line < 2:
        return False
    k = line - 1
    while k >= 0 and sc.lines[k].kind in ("comment", "blank"):
        k -= 1
    return k >= 0 and sc.lines[k].kind == "title" and not sc.texts[line].strip()


# --------------------------------------------------------------------------
# parameter hints
# --------------------------------------------------------------------------

def signature(lang, doc, line, col) -> Optional[Signature]:
    text = doc.toPlainText()
    sc = cached_scan(text)
    if line >= len(sc.lines):
        return None
    info = sc.lines[line]
    if info.family != "classic" or info.kind not in ("body",):
        return None
    raw = strip_comment(sc.texts[line], info.family)
    toks = [t for t in raw.split()]
    if not toks:
        return None
    before = raw[:col]
    n_before = len(before.split()) - (0 if before.endswith(" ") or not before else 1)
    idx = max(n_before, 0)
    inner = info.blocks[-1] if info.blocks else ""
    head = toks[0].lower()
    if inner == "geom":
        flav = "va" if keno_flavour(info.seq) == "va" and "model" not in info.blocks else "vi"
        shapes = ref.KENOVA_SHAPES if flav == "va" else ref.KENOVI_SHAPES
        if head in shapes:
            params, desc = shapes[head]
            ps = params.split()
            return Signature(head, ps, min(idx - 1, len(ps) - 1) if idx >= 1 else -1, desc)
        if head == "media":
            return Signature("media", ["MIX", "BIAS", "±SHAPE…"], min(max(idx - 1, 0), 2) if idx >= 1 else -1,
                             "negative id = outside that shape")
        return None
    if inner == "comp" and head not in ("read", "end"):
        # positional slots ignoring keyword=value tokens
        pos = [t for t in before.split() if "=" not in t]
        k = len(pos) - (0 if before.endswith(" ") else 1)
        if nuclide_name(head) and not head.isdigit() and head not in ref.STD_COMPS:
            ps = ["NUCLIDE", "MIX", "0", "N (atoms/b·cm)", "TEMP", "end"]
            return Signature("", ps, min(max(k, 0), len(ps) - 1), "number-density form")
        ps = ["NAME", "MIX", "[den=]", "VF", "TEMP", "[ZA WT%…]", "end"]
        k2 = k + (1 if k >= 2 else 0)
        return Signature("", ps, min(max(k2, 0), len(ps) - 1), ref.STD_COMPS.get(head, ""))
    if inner == "celldata" and head == "latticecell":
        return Signature("latticecell", ["TYPE", "pitch= P MIX", "fuelr= R MIX", "[gapr= R MIX]", "cladr= R MIX", "end"],
                         -1, "radii with the mixture that fills each zone")
    if inner == "burndata":
        return Signature("", ["power=", "burn=", "down=", "nlib=", "end"], -1, "MW/MTIHM, days, days, library updates")
    return None

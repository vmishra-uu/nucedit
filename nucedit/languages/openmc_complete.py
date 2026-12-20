"""Completion and call-signature hints for OpenMC Python scripts and XML files."""

from __future__ import annotations

import keyword
import re
from typing import Optional

from nucedit.languages.base import Completion, CompletionContext, Signature
from nucedit.reference import materials as M
from nucedit.reference import openmc as ref

ENUMS = {
    "boundary_type": ["transmission", "vacuum", "reflective", "periodic", "white"],
    "run_mode": ["eigenvalue", "fixed source", "plot", "volume", "particle restart"],
    "percent_type": ["ao", "wo"],
    "enrichment_type": ["ao", "wo"],
    "estimator": ["tracklength", "collision", "analog"],
    "basis": ["xy", "xz", "yz"],
    "color_by": ["material", "cell"],
    "orientation": ["y", "x"],
    "timestep_units": ["s", "min", "h", "d", "a", "MWd/kg"],
    "normalization_mode": ["fission-q", "energy-deposition", "source-rate"],
    "particle": ["neutron", "photon"],
    "units": ["g/cm3", "g/cc", "kg/m3", "atom/b-cm", "atom/cm3", "sum", "macro"],
    "axis": ["z", "x", "y"],
    "interpolation": ["linear-linear", "histogram", "log-log", "linear-log", "log-linear"],
    "enrichment_target": ["U235", "B10", "Li7", "Li6"],
}
SCORES = ["flux", "total", "absorption", "fission", "nu-fission", "kappa-fission", "scatter", "nu-scatter", "elastic",
          "heating", "heating-local", "(n,gamma)", "(n,2n)", "(n,3n)", "(n,p)", "(n,a)", "current", "events",
          "inverse-velocity", "prompt-nu-fission", "delayed-nu-fission", "decay-rate", "damage-energy",
          "H1-production", "H3-production", "He4-production", "fission-q-recoverable", "pulse-height"]
SAB_NAMES = ["c_H_in_H2O", "c_D_in_D2O", "c_Graphite", "c_H_in_CH2", "c_Be", "c_Be_in_BeO", "c_O_in_BeO",
             "c_H_in_ZrH", "c_Zr_in_ZrH", "c_O_in_UO2", "c_U_in_UO2"]
ELEMENTS = ["H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar", "K", "Ca",
            "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn", "Zr", "Nb", "Mo", "Ag", "Cd", "In", "Sn", "Gd",
            "Hf", "W", "Pb", "Bi", "Th", "U", "Pu"]
NUCLIDES = ["H1", "H2", "B10", "B11", "C12", "O16", "U234", "U235", "U236", "U238", "Pu238", "Pu239", "Pu240",
            "Pu241", "Pu242", "Am241", "Np237", "Th232", "Xe135", "Sm149", "Gd155", "Gd157"]

ASSIGN_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*(openmc(?:\.\w+)+)\s*\(", re.M)


def _var_types(text):
    out = {}
    for m in ASSIGN_RE.finditer(text):
        out.setdefault(m.group(1), m.group(2))
    return out


def _params_of(syntax: str) -> list[str]:
    """'f(a, b=1, *, c=2)' -> ['a', 'b', 'c']"""
    m = re.search(r"\((.*)\)", syntax.split("\n")[0])
    if not m:
        return []
    out, depth, cur = [], 0, ""
    for ch in m.group(1):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    names = []
    for p in out:
        p = p.strip()
        if not p or p in ("*", "...") or p.startswith("**"):
            continue
        names.append(p.split("=")[0].strip().lstrip("*"))
    return names


def _resolve_callable(name: str, types: dict) -> Optional[tuple]:
    """Return (entry, syntax_line) for 'openmc.ZCylinder' or 'fuel.add_element'."""
    if name in ref.REFERENCE:
        e = ref.REFERENCE[name]
        return e, e["syntax"].split("\n")[0]
    parts = name.split(".")
    if len(parts) >= 2:
        owner, meth = ".".join(parts[:-1]), parts[-1]
        cls = types.get(owner) or (owner if owner in ref.REFERENCE else None)
        if cls and cls in ref.REFERENCE:
            for row in ref.REFERENCE[cls]["options"]:
                if row[0] == meth:
                    return ref.REFERENCE[cls], row[1]
    short = parts[-1]
    if short in ref.ALIASES:
        e = ref.REFERENCE[ref.ALIASES[short]]
        if e["key"].split(".")[-1] == short:
            return e, e["syntax"].split("\n")[0]
        for row in e["options"]:
            if row[0] == short:
                return e, row[1]
    return None


def _call_context(text_before: str):
    """Innermost unclosed call: (callable name, args text so far) or None."""
    depth = 0
    i = len(text_before) - 1
    in_str = None
    while i >= 0:
        ch = text_before[i]
        if in_str:
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch in ")]}":
            depth += 1
        elif ch in "([{":
            if depth == 0:
                if ch != "(":
                    return None
                m = re.search(r"([A-Za-z_][\w.]*)\s*$", text_before[:i])
                return (m.group(1), text_before[i + 1:]) if m else None
            depth -= 1
        i -= 1
    return None


def _arg_index(args: str):
    depth, n, in_str = 0, 0, None
    for ch in args:
        if in_str:
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            n += 1
    last = args.rsplit(",", 1)[-1]
    kw = re.match(r"\s*(\w+)\s*=", last)
    return n, (kw.group(1) if kw else None)


def _material_items():
    return [Completion(f"{m.key}", detail=f"insert openmc.Material: {m.name}", kind="library", sort=60,
                       filter_text=f"{m.key} {m.name}",
                       action=(lambda key: (lambda ed, rng: ed.window().insert_material(key, replace_card=True)))(m.key))
            for m in M.MATERIALS]


def complete_python(lang, doc, line, col, path=None) -> Optional[CompletionContext]:
    block = doc.findBlockByNumber(line)
    raw = block.text()
    before = raw[:col]
    from nucedit.languages.openmc import PythonHighlighter
    cs = PythonHighlighter.comment_start(raw)
    if 0 <= cs < col:
        return None
    text = doc.toPlainText()
    types = _var_types(text)
    # gather some previous lines so calls spanning lines are understood
    prev_text = "\n".join(doc.findBlockByNumber(k).text() for k in range(max(0, line - 15), line))
    full_before = (prev_text + "\n" + before) if prev_text else before

    # ---- inside a string literal?
    quote = None
    q_start = None
    for i, ch in enumerate(before):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote, q_start = ch, i
    if quote:
        sprefix = before[q_start + 1:]
        sstart = block.position() + q_start + 1

        def sctx(vals, details=None):
            return CompletionContext([Completion(v, kind="value", detail=(details or {}).get(v, ""), sort=k)
                                      for k, v in enumerate(vals)], sprefix, sstart, True, False)
        if re.search(r"\.scores\s*=\s*\[[^\]]*$", full_before) or re.search(r"\.scores\s*\.append\(\s*$", before[:q_start]):
            return sctx(SCORES)
        m = re.search(r"\.(run_mode|estimator|basis|color_by|orientation)\s*=\s*$", before[:q_start])
        if m:
            return sctx(ENUMS[m.group(1)])
        call = _call_context(full_before[:len(full_before) - len(sprefix) - 1])
        if call:
            name, args = call
            n, kw = _arg_index(args)
            meth = name.split(".")[-1]
            if kw in ENUMS:
                return sctx(ENUMS[kw])
            if meth == "set_density" and n == 0:
                return sctx(ENUMS["units"])
            if meth == "add_element" and n == 0:
                return sctx(ELEMENTS)
            if meth == "add_nuclide" and n == 0:
                return sctx(NUCLIDES)
            if meth == "add_s_alpha_beta" and n == 0:
                return sctx(SAB_NAMES)
            if meth in ("ParticleFilter",):
                return sctx(ENUMS["particle"])
            if meth == "from_group_structure":
                return sctx(["CASMO-2", "CASMO-4", "CASMO-8", "CASMO-16", "CASMO-25", "CASMO-40", "CASMO-70",
                             "VITAMIN-J-42", "VITAMIN-J-175", "SCALE-44", "SCALE-252", "XMAS-172", "SHEM-361", "CCFE-709"])
        return None

    # ---- attribute access
    m = re.search(r"([A-Za-z_][\w.]*)\.(\w*)$", before)
    if m:
        owner, prefix = m.group(1), m.group(2)
        start = block.position() + col - len(prefix)
        items = []
        if owner.startswith("openmc"):
            depth = owner.count(".") + 1
            for k, e in ref.REFERENCE.items():
                parts = k.split(".")
                if k.startswith(owner + ".") and len(parts) > depth:
                    nxt = parts[depth]
                    is_cls = len(parts) == depth + 1 and nxt[:1].isupper() or (len(parts) == depth + 1 and "(" in e["syntax"])
                    if len(parts) == depth + 1:
                        items.append(Completion(nxt, insert=f"{nxt}(${{0}})" if "(" in e["syntax"].split("\n")[0] else nxt,
                                                snippet="(" in e["syntax"].split("\n")[0], retrigger=True,
                                                detail=e["title"], kind="class" if nxt[:1].isupper() else "method", sort=10))
                    else:
                        items.append(Completion(nxt, detail="module", kind="keyword", sort=5))
            return CompletionContext(items, prefix, start, auto=True, add_words=False)
        cls = types.get(owner)
        if cls in ref.REFERENCE:
            for row in ref.REFERENCE[cls]["options"]:
                nm, syn, d = row[0], row[1], row[2]
                callable_ = f"{nm}(" in syn
                items.append(Completion(nm, insert=f"{nm}(${{0}})" if callable_ else nm, snippet=callable_,
                                        retrigger=callable_, detail=f"{syn} — {d}" if d else syn,
                                        kind="method" if callable_ else "attr", sort=10))
            return CompletionContext(items, prefix, start, auto=True, add_words=False)
        return CompletionContext([], prefix, start, auto=False, add_words=True)

    # ---- keyword arguments inside a call
    mm = re.search(r"[A-Za-z_]\w*$", before)
    prefix = mm.group(0) if mm else ""
    start = block.position() + col - len(prefix)
    call = _call_context(full_before[:len(full_before) - len(prefix)])
    if call:
        name, args = call
        res = _resolve_callable(name, types)
        if res:
            e, syn = res
            n, kw = _arg_index(args)
            given = set(re.findall(r"(\w+)\s*=", args))
            last = args.rsplit(",", 1)[-1]
            if not kw and not re.search(r"=\s*\S", last):
                items = [Completion(p + "=", detail=f"{e['key'].split('.')[-1]} parameter", kind="attr", sort=k)
                         for k, p in enumerate(_params_of(syn)) if p not in given]
                vars_ = [Completion(v, detail=t, kind="symbol", sort=40) for v, t in types.items()]
                return CompletionContext(items + vars_, prefix, start, auto=True, add_words=True)
    if prefix[:1].isalpha():
        items = [Completion(k, kind="keyword", sort=50) for k in keyword.kwlist]
        items += [Completion(v, detail=t, kind="symbol", sort=20) for v, t in types.items()]
        items.append(Completion("openmc", kind="keyword", sort=10, detail="module"))
        if not before[:col - len(prefix)].strip():
            items += _material_items()
        return CompletionContext(items, prefix, start, auto=False, add_words=True)
    return None


def signature_python(lang, doc, line, col) -> Optional[Signature]:
    prev_text = "\n".join(doc.findBlockByNumber(k).text() for k in range(max(0, line - 15), line))
    before = doc.findBlockByNumber(line).text()[:col]
    full = (prev_text + "\n" + before) if prev_text else before
    call = _call_context(full)
    if not call:
        return None
    name, args = call
    res = _resolve_callable(name, _var_types(doc.toPlainText()))
    if not res:
        return None
    e, syn = res
    params = _params_of(syn)
    if not params:
        return None
    n, kw = _arg_index(args)
    active = params.index(kw) if kw in params else min(n, len(params) - 1)
    last = args.rsplit(",", 1)[-1].strip()
    if not kw and re.fullmatch(r"[A-Za-z_]\w*", last or "-"):
        hits = [i for i, p_ in enumerate(params) if p_.startswith(last)]
        if hits:
            active = hits[0]
    head = syn.split("(")[0]
    doc_ = ""
    for p_name, d in e.get("params", []):
        if p_name.split(",")[0].strip() == params[active]:
            doc_ = d
    return Signature(head + "(", [p + ("," if i < len(params) - 1 else ")") for i, p in enumerate(params)], active, doc_)


# --------------------------------------------------------------------------
# XML
# --------------------------------------------------------------------------

XML_ATTRS = {
    "material": ["id", "name", "depletable", "temperature", "volume"],
    "density": ["value", "units"], "nuclide": ["name", "ao", "wo"], "element": ["name", "ao", "wo", "enrichment"],
    "sab": ["name", "fraction"], "surface": ["id", "name", "type", "coeffs", "boundary"],
    "cell": ["id", "name", "material", "fill", "region", "universe", "temperature", "rotation", "translation"],
    "lattice": ["id", "name", "dimension", "lower_left", "pitch", "outer"],
    "hex_lattice": ["id", "name", "n_rings", "n_axial", "center", "pitch", "orientation", "outer"],
    "source": ["strength", "particle", "type", "file"], "space": ["type", "parameters"],
    "angle": ["type", "parameters", "reference_uvw"], "energy": ["type", "parameters"],
    "tally": ["id", "name"], "filter": ["id", "type", "bins"], "mesh": ["id", "type"],
    "plot": ["id", "type", "basis", "color_by", "filename"],
}
XML_VALUES = {
    ("surface", "type"): ["x-plane", "y-plane", "z-plane", "plane", "x-cylinder", "y-cylinder", "z-cylinder", "sphere",
                          "x-cone", "y-cone", "z-cone", "quadric", "x-torus", "y-torus", "z-torus"],
    ("surface", "boundary"): ENUMS["boundary_type"], ("density", "units"): ENUMS["units"],
    ("space", "type"): ["point", "box", "fission", "cartesian", "cylindrical", "spherical", "mesh"],
    ("energy", "type"): ["discrete", "uniform", "maxwell", "watt", "tabular", "normal", "muir"],
    ("angle", "type"): ["isotropic", "monodirectional", "mu-phi"],
    ("filter", "type"): ["cell", "material", "universe", "surface", "mesh", "energy", "energyout", "particle", "polar",
                         "azimuthal", "delayedgroup", "time", "cellborn", "distribcell"],
    ("plot", "type"): ["slice", "voxel"], ("plot", "basis"): ENUMS["basis"], ("plot", "color_by"): ENUMS["color_by"],
    ("source", "particle"): ENUMS["particle"], ("material", "depletable"): ["true", "false"],
    ("hex_lattice", "orientation"): ["y", "x"],
}


def complete_xml(lang, doc, line, col, path=None) -> Optional[CompletionContext]:
    block = doc.findBlockByNumber(line)
    before = block.text()[:col]
    full = doc.toPlainText()[:block.position() + col]
    m = re.search(r"</?([\w\-]*)$", before)
    if m:
        prefix = m.group(1)
        return CompletionContext([Completion(t, detail=ref.XML_REF[f"<{t}>"]["title"], kind="card")
                                  for t in ref.XML_TAGS], prefix, block.position() + col - len(prefix), True, False)
    tag = re.search(r"<([\w\-]+)(?:\s+[^<>]*)?$", full)
    if not tag:
        return None
    t = tag.group(1)
    mv = re.search(r"([\w\-]+)\s*=\s*\"([^\"]*)$", before)
    if mv:
        vals = XML_VALUES.get((t, mv.group(1)), [])
        if not vals:
            return None
        return CompletionContext([Completion(v, kind="value", sort=k) for k, v in enumerate(vals)], mv.group(2),
                                 block.position() + col - len(mv.group(2)), True, False)
    ma = re.search(r"\s([\w\-]*)$", before)
    if ma:
        attrs = XML_ATTRS.get(t, [])
        return CompletionContext([Completion(a, insert=f'{a}="${{1}}"$0', snippet=True, kind="attr") for a in attrs],
                                 ma.group(1), block.position() + col - len(ma.group(1)), True, False)
    return None

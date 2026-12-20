"""Serpent 2 MATLAB-format outputs: _res.m, _dep.m, _det<N>.m, _his<N>.m (and others).

The parser understands the three shapes Serpent writes:

    NAME (idx, [1: N]) = [ v1 err1 v2 err2 ... ] ;   (res.m, repeated per run index idx)
    NAME = value ;  /  NAME = 'text' ;
    NAME = [            (multi-line numeric matrix or column of strings)
      ...
    ];
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field

from nucedit.outputs.model import Dim, Inspection, PlotData, Series, fmt_num, fmt_val, keff_text

NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
STR = re.compile(r"'([^']*)'")
ASSIGN = re.compile(r"^\s*([A-Za-z_]\w*)\s*(\(\s*idx\s*,[^)]*\))?\s*=\s*(.*)$")


@dataclass
class Entry:
    idx: int | None
    line: int
    nums: list | None = None      # flat numbers (single-line) or None
    rows: list | None = None      # matrix rows (multi-line numeric)
    text: str | None = None       # string value
    strings: list | None = None   # column of strings


@dataclass
class MFile:
    vars: dict = field(default_factory=dict)   # name -> [Entry]
    nidx: int = 0

    def last(self, name):
        e = self.vars.get(name)
        return e[-1] if e else None

    def first(self, name):
        e = self.vars.get(name)
        return e[0] if e else None

    def series(self, name):
        return self.vars.get(name, [])


def _strip_comment(s: str) -> str:
    q = False
    for i, c in enumerate(s):
        if c == "'":
            q = not q
        elif c == "%" and not q:
            return s[:i]
    return s


def parse(text: str) -> MFile:
    mf = MFile()
    lines = text.split("\n")
    n = len(lines)
    i = 0
    idx = 0
    while i < n:
        raw = lines[i]
        if "exist('idx'" in raw or 'exist("idx"' in raw:
            idx += 1
            i += 1
            continue
        line = _strip_comment(raw)
        m = ASSIGN.match(line)
        if not m:
            i += 1
            continue
        name, idxpart, rhs = m.group(1), m.group(2), m.group(3).strip()
        if name == "idx":
            i += 1
            continue
        e = Entry(idx if idxpart else None, i)
        if rhs.startswith("["):
            body = rhs[1:]
            if "]" in body:
                body = body[: body.index("]")]
                if "'" in body:
                    e.strings = STR.findall(body)
                else:
                    e.nums = [float(x) for x in NUM.findall(body)]
            else:
                rows, strings = [], []
                first = body.strip()
                if first:
                    (strings.extend(STR.findall(first)) if "'" in first else rows.append([float(x) for x in NUM.findall(first)]))
                i += 1
                while i < n:
                    ln = _strip_comment(lines[i])
                    end = "]" in ln
                    part = ln[: ln.index("]")] if end else ln
                    if part.strip():
                        if "'" in part:
                            strings.extend(STR.findall(part))
                        else:
                            vals = [float(x) for x in NUM.findall(part)]
                            if vals:
                                rows.append(vals)
                    if end:
                        break
                    i += 1
                if strings:
                    e.strings = strings
                else:
                    # a column vector written one value per line is still 'rows'
                    e.rows = rows
        elif rhs.startswith("'"):
            sm = STR.match(rhs)
            e.text = sm.group(1) if sm else rhs.strip("'; ")
        else:
            vals = NUM.findall(rhs)
            e.nums = [float(x) for x in vals]
        mf.vars.setdefault(name, []).append(e)
        i += 1
    mf.nidx = idx
    return mf


# --------------------------------------------------------------------------
# subtype detection
# --------------------------------------------------------------------------

def subtype(path: str, text: str) -> str:
    base = os.path.basename(path or "").lower()
    if base.endswith("_res.m") or "ANA_KEFF" in text[:200000] or "VERSION " in text[:3000]:
        return "res"
    if base.endswith("_dep.m") or re.search(r"\bNNUC\s*=", text[:20000]):
        return "dep"
    if re.search(r"_det\d*\.m$", base) or re.search(r"^\s*DET\w+\s*=\s*\[", text[:20000], re.M):
        return "det"
    if re.search(r"_his\d*\.m$", base):
        return "his"
    return "m"


def _vec(e: Entry):
    if e is None:
        return []
    if e.nums is not None:
        return e.nums
    if e.rows is not None:
        return [r[0] for r in e.rows if r] if all(len(r) == 1 for r in e.rows) else [v for r in e.rows for v in r]
    return []


def _pairs(nums):
    return [(nums[k], nums[k + 1]) for k in range(0, len(nums) - 1, 2)]


# --------------------------------------------------------------------------
# res.m
# --------------------------------------------------------------------------

NOT_PAIRS = {"BURNUP", "MACRO_E", "MICRO_E", "BURN_DAYS"}


def res_section(name: str) -> str:
    if name.startswith(("VERSION", "COMPILE", "DEBUG", "TITLE", "CONFIDENTIAL", "INPUT_FILE", "WORKING", "HOSTNAME",
                        "CPU_", "START_DATE", "COMPLETE_DATE")):
        return "version & run info"
    if "KEFF" in name or "KINF" in name or name.startswith(("SIX_FF", "GEOM_ALBEDO", "SRC_MULT", "MEAN_NGEN")):
        return "criticality"
    if name.startswith(("BURN", "FIMA")):
        return "burnup"
    if name.startswith(("ADJ_", "FWD_", "IMP_EALF", "ANA_DELAYED", "ANA_SLOW", "ANA_THERM")):
        return "kinetics & time constants"
    if name.startswith(("INF_", "B1_", "CMM_", "GC_", "MACRO_", "MICRO_", "DF_", "PPW_", "ALB_", "LEAK_")):
        return "group constants"
    if name.startswith(("TOT_", "INI_", "NORM_", "ACTINIDE", "FISSION_PRODUCT", "SR90", "CS1", "I13", "TE132",
                        "INHALATION", "INGESTION", "PHOTON_DECAY", "NEUTRON_DECAY", "ALPHA_DECAY", "ELECTRON_DECAY")):
        return "rates, power & activities"
    if name.endswith(("_TIME", "_MEMSIZE", "MEM")) or "USAGE" in name:
        return "timing & memory"
    return "run parameters & statistics"


GC_PREFIX = ("INF_", "B1_", "CMM_", "DF_", "PPW_", "ALB_", "LEAK_", "MACRO_", "MICRO_")
KEFF_VARS = ["ANA_KEFF", "IMP_KEFF", "COL_KEFF", "ABS_KEFF", "ABS_KINF"]


def inspect_res(mf: MFile) -> Inspection:
    ins = Inspection("Serpent results (_res.m)")
    def s(name):
        e = mf.first(name)
        return e.text if e and e.text is not None else None

    for label, var in (("Serpent", "VERSION"), ("Title", "TITLE"), ("Input", "INPUT_FILE_NAME"),
                       ("Host", "HOSTNAME"), ("Completed", "COMPLETE_DATE")):
        v = s(var)
        if v:
            ins.summary.append((label, v, mf.first(var).line))
    # universes & runs
    unis = []
    for e in mf.series("GC_UNIVERSE_NAME"):
        if e.text not in unis:
            unis.append(e.text)
    steps = sorted({(_vec(e) or [0])[0] for e in mf.series("BURN_STEP")}) if "BURN_STEP" in mf.vars else []
    ins.summary.append(("Runs (idx)", f"{mf.nidx}" + (f"  ·  {len(steps)} burnup steps" if len(steps) > 1 else "") +
                        (f"  ·  universes: {', '.join(unis)}" if unis else ""), None))
    for var in KEFF_VARS:
        e = mf.last(var)
        if e and e.nums and len(e.nums) >= 2:
            ins.summary.append((var + (" (last step)" if mf.nidx > 1 else ""), keff_text(e.nums[0], e.nums[1]), e.line))
    e = mf.last("ADJ_IFP_IMP_BETA_EFF")
    if e and e.nums and len(e.nums) >= 2:
        ins.summary.append(("β_eff (IFP)", f"{e.nums[0] * 1e5:.0f} pcm ± {e.nums[1] * 100:.2g} %", e.line))
    for label, var, unit in (("Final burnup", "BURNUP", "MWd/kgU"), ("Final time", "BURN_DAYS", "days"),
                             ("Total power", "TOT_POWER", "W"),
                             ("Generation time (IFP)", "ADJ_IFP_GEN_TIME", "s"), ("Running time", "RUNNING_TIME", "min"),
                             ("Lost particles", "LOST_PARTICLES", "")):
        e = mf.last(var)
        if e and e.nums:
            err = e.nums[1] if len(e.nums) > 1 and var not in ("BURNUP", "RUNNING_TIME") else None
            ins.summary.append((label, fmt_val(e.nums[0], err, unit), e.line))

    groups = {}
    for name, entries in mf.vars.items():
        groups.setdefault(res_section(name), []).append((name, _short(entries[-1]), entries[0].line))
    order = ["criticality", "burnup", "kinetics & time constants", "group constants", "rates, power & activities",
             "run parameters & statistics", "timing & memory", "version & run info"]
    ins.outline = {k: groups[k] for k in order if k in groups}

    # plottable variables: numeric, indexed
    numeric = [n for n, es in mf.vars.items() if es and es[0].idx is not None and es[0].nums]
    comps = []
    for n in numeric:
        L = max(len(e.nums) for e in mf.vars[n])
        if n in NOT_PAIRS:
            comps += [n] if L == 1 else [f"{n}[{j + 1}]" for j in range(min(L, 4))]
        elif L <= 2:
            comps.append(n)
        else:
            k = L // 2 if L % 2 == 0 else L
            comps += [f"{n}[{j + 1}]" for j in range(min(k, 12))]

    def _x(sel):
        xa = sel.get("X axis", "Burnup")
        xs = []
        for i in range(1, mf.nidx + 1):
            if xa == "Burnup":
                e = next((e for e in mf.series("BURNUP") if e.idx == i), None)
                xs.append(e.nums[0] if e and e.nums else float(i))
            elif xa == "Days":
                e = next((e for e in mf.series("BURN_DAYS") if e.idx == i), None)
                xs.append(e.nums[0] if e and e.nums else float(i))
            else:
                xs.append(float(i))
        return xs

    def plot(sel):
        names = sel.get("Variables") or []
        uni = sel.get("Universe")
        xs_all = _x(sel)
        uni_of = {e.idx: e.text for e in mf.series("GC_UNIVERSE_NAME")}
        out = []
        for full in names:
            m = re.match(r"(\w+)(?:\[(\d+)\])?", full)
            n, j = m.group(1), int(m.group(2) or 1) - 1
            pts = []
            for e in mf.series(n):
                if e.idx is None or not e.nums:
                    continue
                if uni_of and len(unis) > 1:
                    want = (uni or unis[0]) if n.startswith(GC_PREFIX) else unis[0]
                    if uni_of.get(e.idx) not in (want, None):
                        continue
                L = len(e.nums)
                if L % 2 == 0 and L >= 2 and n not in NOT_PAIRS:
                    pr = _pairs(e.nums)
                    if j < len(pr):
                        v, rel = pr[j]
                        pts.append((xs_all[e.idx - 1], v, abs(rel * v)))
                elif j < L:
                    pts.append((xs_all[e.idx - 1], e.nums[j], None))
            if pts:
                pts.sort()
                errs = [p[2] for p in pts]
                out.append(Series(full, [p[0] for p in pts], [p[1] for p in pts],
                                  errs if all(x is not None for x in errs) else None, "line"))
        if not out:
            return None
        xa = sel.get("X axis", "Burnup")
        return PlotData(out, {"Burnup": "Burnup (MWd/kgU)", "Days": "Time (days)"}.get(xa, "Run index (idx)"),
                        names[0] if len(names) == 1 else "value")

    def table(sel):
        names = sel.get("Variables") or []
        pd = plot(sel)
        if not pd:
            return [], []
        headers = [pd.xlabel] + [f"{s.label}" for s in pd.series] + [f"{s.label} σ" for s in pd.series if s.errs]
        xs = sorted({x for s in pd.series for x in s.xs})
        rows = []
        for x in xs:
            r = [x]
            for s_ in pd.series:
                r.append(s_.ys[s_.xs.index(x)] if x in s_.xs else "")
            for s_ in pd.series:
                if s_.errs:
                    r.append(s_.errs[s_.xs.index(x)] if x in s_.xs else "")
            rows.append(r)
        return headers, rows

    default = [v for v in ("ANA_KEFF", "IMP_KEFF") if v in mf.vars]
    if not default:
        default = [v for v in ("ANA_KEFF[1]", "IMP_KEFF") if v in comps] or comps[:1]
    if "ANA_KEFF[1]" in comps and "ANA_KEFF" not in comps:
        default = ["ANA_KEFF[1]"] + (["IMP_KEFF"] if "IMP_KEFF" in comps else [])
    ins.dims = [Dim("Variables", sorted(comps), default, multi=True),
                Dim("X axis", ["Burnup", "Days", "Run index"], "Burnup" if mf.nidx > 1 else "Run index")]
    if len(unis) > 1:
        ins.dims.append(Dim("Universe", unis, unis[0]))
    ins.plot = plot
    ins.table = table
    for e in mf.series("LOST_PARTICLES"):
        if e.nums and e.nums[0] > 0:
            ins.notes.append(("warn", f"{int(e.nums[0])} lost particles (run index {e.idx})", e.line))
    return ins


def _short(e: Entry) -> str:
    if e.text is not None:
        return f"'{e.text[:30]}'"
    if e.nums is not None:
        if len(e.nums) >= 2 and len(e.nums) % 2 == 0 and all(0 <= e.nums[k] < 1 for k in range(1, len(e.nums), 2)) and len(e.nums) <= 4:
            return f"{fmt_num(e.nums[0])} ± {e.nums[1] * 100:.2g}%"
        return fmt_num(e.nums[0]) + (f" … ({len(e.nums)})" if len(e.nums) > 1 else "")
    if e.rows is not None:
        return f"{len(e.rows)}×{max((len(r) for r in e.rows), default=0)} matrix"
    if e.strings is not None:
        return f"{len(e.strings)} strings"
    return ""


# --------------------------------------------------------------------------
# dep.m
# --------------------------------------------------------------------------

DEP_QTY = {"ADENS": "Atomic density (1/b·cm)", "MDENS": "Mass density (g/cm³)", "A": "Activity (Bq)",
           "H": "Decay heat (W)", "SF": "Spontaneous fission rate (1/s)", "GSRC": "Photon emission rate (1/s)",
           "ING_TOX": "Ingestion toxicity (Sv)", "INH_TOX": "Inhalation toxicity (Sv)"}


def inspect_dep(mf: MFile) -> Inspection:
    ins = Inspection("Serpent depletion (_dep.m)")
    names = [s.strip() for s in (mf.first("NAMES").strings if mf.first("NAMES") else [])]
    zai = [int(v) for v in _vec(mf.first("ZAI"))]
    days = _vec(mf.first("DAYS"))
    bu = _vec(mf.first("BU"))
    mats = []
    for n in mf.vars:
        m = re.match(r"MAT_(.+)_(VOLUME|BURNUP|ADENS|MDENS|A|H|SF|GSRC|ING_TOX|INH_TOX)$", n)
        if m and m.group(1) not in mats:
            mats.append(m.group(1))
    nnuc = mf.first("NNUC")
    ins.summary.append(("Nuclides", f"{int(nnuc.nums[0]) if nnuc and nnuc.nums else len(names)}", nnuc.line if nnuc else None))
    if days:
        ins.summary.append(("Steps", f"{len(days)}  ·  0 → {fmt_num(days[-1])} days", mf.first("DAYS").line))
    if bu:
        ins.summary.append(("Burnup", f"0 → {fmt_num(bu[-1])} MWd/kgU", mf.first("BU").line))
    ins.summary.append(("Materials", ", ".join(mats) or "(only totals)", None))

    def row_of(nuc):
        try:
            return names.index(nuc)
        except ValueError:
            return None

    # summary: top nuclides at end in TOT_ADENS
    tot = mf.first("TOT_ADENS")
    if tot and tot.rows and names:
        last = [(r[-1], k) for k, r in enumerate(tot.rows) if k < len(names) and names[k] not in ("lost data", "total", "lost")]
        top = sorted(last, reverse=True)[:6]
        ins.summary.append(("Top nuclides (end, ADENS)", ", ".join(names[k] for v, k in top if v > 0), tot.line))
        for nuc in ("Xe135", "Sm149", "Pu239", "Cs137"):
            k = row_of(nuc)
            if k is not None and k < len(tot.rows):
                ins.summary.append((f"{nuc} at end", fmt_val(tot.rows[k][-1], None, "1/b·cm"), tot.line))

    groups = {"global": []}
    for n, es in mf.vars.items():
        e = es[0]
        m = re.match(r"MAT_(.+?)_([A-Z_]+)$", n)
        g = f"material {m.group(1)}" if m and m.group(1) in mats else ("totals" if n.startswith("TOT_") else "global")
        if re.fullmatch(r"i\w+", n):
            continue
        groups.setdefault(g, []).append((n, _short(e), e.line))
    ins.outline = groups

    defaults = [n for n in ("U235", "U238", "Pu239", "Pu241", "Xe135", "Cs137") if n in names][:5]
    selectable = [n for n in names if n not in ("lost data", "total")]

    def plot(sel):
        mat = sel.get("Material", "TOT")
        q = sel.get("Quantity", "ADENS")
        var = f"TOT_{q}" if mat == "TOT" else f"MAT_{mat}_{q}"
        e = mf.first(var)
        if not e or not e.rows:
            return None
        xs = days if sel.get("X axis", "Days") == "Days" else bu
        out = []
        for nuc in sel.get("Nuclides") or []:
            k = row_of(nuc)
            if k is None or k >= len(e.rows):
                continue
            ys = e.rows[k]
            xx = xs[:len(ys)] if xs else list(range(len(ys)))
            out.append(Series(nuc, xx, ys, None, "line"))
        if not out:
            return None
        logy = sel.get("Scale", "log") == "log"
        return PlotData(out, "Time (days)" if sel.get("X axis", "Days") == "Days" else "Burnup (MWd/kgU)",
                        DEP_QTY.get(q, q) + ("" if mat == "TOT" else f" — {mat}"), logy=logy)

    def table(sel):
        pd = plot(sel)
        if not pd:
            return [], []
        headers = [pd.xlabel] + [s.label for s in pd.series]
        rows = [[x] + [s.ys[k] if k < len(s.ys) else "" for s in pd.series] for k, x in enumerate(pd.series[0].xs)]
        return headers, rows

    qtys = [q for q in DEP_QTY if any(f"TOT_{q}" == n or n.endswith("_" + q) for n in mf.vars)]
    ins.dims = [Dim("Material", ["TOT"] + mats, "TOT"), Dim("Quantity", qtys or ["ADENS"], "ADENS"),
                Dim("Nuclides", selectable, defaults, multi=True), Dim("X axis", ["Days", "Burnup"], "Days"),
                Dim("Scale", ["log", "linear"], "log")]
    ins.plot = plot
    ins.table = table
    return ins


# --------------------------------------------------------------------------
# det.m
# --------------------------------------------------------------------------

def inspect_det(mf: MFile) -> Inspection:
    ins = Inspection("Serpent detectors (_det.m)")
    dets = [n[3:] for n, es in mf.vars.items() if n.startswith("DET") and es[0].rows and es[0].rows[0] and len(es[0].rows[0]) >= 12]
    for d in dets:
        e = mf.first("DET" + d)
        nb = len(e.rows)
        if nb == 1:
            v, r = e.rows[0][10], e.rows[0][11]
            ins.summary.append((d, fmt_val(v, r), e.line))
        else:
            tot = sum(r[10] for r in e.rows)
            ins.summary.append((d, f"{nb} bins  ·  Σ = {fmt_num(tot)}", e.line))
    ins.outline = {"detectors": [(n, _short(es[0]), es[0].line) for n, es in mf.vars.items() if n.startswith("DET")],
                   "other": [(n, _short(es[0]), es[0].line) for n, es in mf.vars.items() if not n.startswith("DET")]}

    def plot(sel):
        d = sel.get("Detector")
        e = mf.first("DET" + d) if d else None
        if not e or not e.rows:
            return None
        eg = mf.first(f"DET{d}E")
        vals = [r[10] for r in e.rows]
        errs = [abs(r[10] * r[11]) for r in e.rows]
        if eg and eg.rows and len(eg.rows) >= 1 and sel.get("X axis", "Energy") == "Energy":
            # use energy bin of each row (column 2 is energy index)
            emid = {}
            for k, row in enumerate(eg.rows, start=1):
                emid[k] = row[2] if len(row) >= 3 else row[0]
            ebins = [int(r[1]) for r in e.rows]
            if len(set(ebins)) == len(ebins):
                lows = [eg.rows[b - 1][0] for b in ebins]
                highs = [eg.rows[b - 1][1] if len(eg.rows[b - 1]) > 1 else eg.rows[b - 1][0] for b in ebins]
                if sel.get("Per lethargy", "no") == "yes":
                    vals = [v / max(1e-300, math.log(h / l)) if l > 0 else v for v, l, h in zip(vals, lows, highs)]
                    errs = [er / max(1e-300, math.log(h / l)) if l > 0 else er for er, l, h in zip(errs, lows, highs)]
                xs = lows + [highs[-1]]
                return PlotData([Series(d, xs, vals, errs, "step")], "Energy (MeV)",
                                f"DET{d}" + (" per unit lethargy" if sel.get("Per lethargy") == "yes" else ""),
                                logx=True, logy=True)
        return PlotData([Series(d, list(range(1, len(vals) + 1)), vals, errs, "points")], "bin", f"DET{d}")

    def table(sel):
        d = sel.get("Detector")
        e = mf.first("DET" + d) if d else None
        if not e:
            return [], []
        hdr = ["index", "energy", "user", "cell", "material", "lattice", "reaction", "z", "y", "x", "value", "rel. error"]
        return hdr, e.rows

    ins.dims = [Dim("Detector", dets, dets[0] if dets else None), Dim("X axis", ["Energy", "Bin"], "Energy"),
                Dim("Per lethargy", ["no", "yes"], "no")]
    ins.plot = plot
    ins.table = table
    return ins


# --------------------------------------------------------------------------
# his.m and other .m
# --------------------------------------------------------------------------

def inspect_generic(mf: MFile, kind="Serpent output (.m)") -> Inspection:
    ins = Inspection(kind)
    arrays = [n for n, es in mf.vars.items() if es[0].rows and len(es[0].rows) >= 2]
    ins.summary.append(("Variables", str(len(mf.vars)), None))
    ins.summary.append(("Arrays", f"{len(arrays)}", None))
    ins.outline = {"arrays": [(n, _short(mf.vars[n][0]), mf.vars[n][0].line) for n in arrays],
                   "scalars": [(n, _short(es[0]), es[0].line) for n, es in mf.vars.items() if n not in arrays]}

    def plot(sel):
        out = []
        col = int(sel.get("Column", "1")) - 1
        for n in sel.get("Variables") or []:
            e = mf.first(n)
            if not e or not e.rows:
                continue
            ys = [r[col] for r in e.rows if len(r) > col]
            errs = None
            if len(e.rows[0]) > col + 1 and all(0 <= r[col + 1] < 1 for r in e.rows if len(r) > col + 1):
                errs = [abs(r[col] * r[col + 1]) for r in e.rows if len(r) > col + 1]
            out.append(Series(n, list(range(1, len(ys) + 1)), ys, errs if errs and len(errs) == len(ys) else None))
        return PlotData(out, "cycle / row", "value") if out else None

    def table(sel):
        n = (sel.get("Variables") or [None])[0]
        e = mf.first(n) if n else None
        if not e or not e.rows:
            return [], []
        return [f"c{k + 1}" for k in range(max(len(r) for r in e.rows))], e.rows

    pref = [n for n in arrays if "KEFF" in n] or arrays[:1]
    ins.dims = [Dim("Variables", arrays, pref[:2], multi=True), Dim("Column", [str(k) for k in range(1, 7)], "1")]
    ins.plot = plot
    ins.table = table
    return ins


def inspect(text: str, path: str) -> Inspection:
    mf = parse(text)
    st = subtype(path, text)
    if st == "res":
        return inspect_res(mf)
    if st == "dep":
        return inspect_dep(mf)
    if st == "det":
        return inspect_det(mf)
    if st == "his":
        return inspect_generic(mf, "Serpent history (_his.m)")
    return inspect_generic(mf)

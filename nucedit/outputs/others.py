"""Parsers for Serpent .bumat files, SOURCES-4C tape6 and MCNP output listings."""

from __future__ import annotations

import math
import re

from nucedit.outputs.model import Dim, Inspection, PlotData, Series, fmt_num, fmt_val, keff_text
from nucedit.reference.elements import zaid_to_name

FLOAT = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


# ==========================================================================
# Serpent .bumat (material compositions written at each burnup step)
# ==========================================================================

def inspect_bumat(text: str, path: str = "") -> Inspection:
    ins = Inspection("Serpent burnup materials (.bumat)")
    lines = text.split("\n")
    m = re.search(rf"Burnup\s*=\s*({FLOAT})\s*MWd/kgU\s*,\s*time\s*=\s*({FLOAT})\s*days", text[:5000])
    if m:
        ins.summary.append(("Burnup", f"{float(m.group(1)):.6g} MWd/kgU", None))
        ins.summary.append(("Time", f"{float(m.group(2)):.6g} days", None))
    mats = []   # (name, dens, line, [(zaid, frac)], opts)
    cur = None
    for i, ln in enumerate(lines):
        s = ln.split("%")[0].strip()
        if not s:
            continue
        toks = s.split()
        if toks[0] == "mat" and len(toks) >= 3:
            try:
                dens = float(toks[2])
            except ValueError:
                dens = float("nan")
            vol = None
            if "vol" in toks:
                try:
                    vol = float(toks[toks.index("vol") + 1])
                except (ValueError, IndexError):
                    pass
            cur = [toks[1], dens, i, [], vol]
            mats.append(cur)
        elif cur is not None and len(toks) >= 2 and re.fullmatch(r"\d+(\.\d+[a-z])?", toks[0]):
            try:
                cur[3].append((toks[0], float(toks[1])))
            except ValueError:
                pass
    ins.summary.append(("Materials", str(len(mats)), None))
    if mats:
        ins.summary.append(("Nuclides per material", f"{len(mats[0][3])}", None))
    ins.outline = {"materials": [(m_[0], f"{m_[1]:.5g}  ·  {len(m_[3])} nuclides" + (f"  ·  vol {m_[4]:.4g}" if m_[4] else ""), m_[2])
                                 for m_ in mats]}

    def _top(name, n):
        mm = next((x for x in mats if x[0] == name), None)
        if not mm:
            return []
        tot = sum(abs(f) for _, f in mm[3]) or 1.0
        rows = sorted(((abs(f), z) for z, f in mm[3]), reverse=True)[:n]
        return [(zaid_to_name(z.split(".")[0] if "." in z else z) or z, f / tot, f, z) for f, z in rows]

    def plot(sel):
        name = sel.get("Material")
        n = int(sel.get("Top", "20"))
        rows = _top(name, n)
        if not rows:
            return None
        labels = [r[0].split("  (")[0] for r in rows]
        return PlotData([Series(name, list(range(len(rows))), [r[1] for r in rows], None, "bar", labels)],
                        "", "fraction of total density", logy=sel.get("Scale", "log") == "log",
                        title=f"{name}: top {n} nuclides")

    def table(sel):
        rows = _top(sel.get("Material"), 100000)
        return ["nuclide", "ZAID", "density", "fraction"], [[r[0].split("  (")[0], r[3], r[2], r[1]] for r in rows]

    names = [m_[0] for m_ in mats]
    ins.dims = [Dim("Material", names, names[0] if names else None), Dim("Top", ["10", "20", "40"], "20"),
                Dim("Scale", ["log", "linear"], "log")]
    ins.plot = plot
    ins.table = table
    return ins


# ==========================================================================
# SOURCES-4C tape6
# ==========================================================================

NUC_NAME = re.compile(r"\b([a-z]{1,2})\s?(\d{1,3}m?)\b", re.I)


def inspect_tape6(text: str, path: str = "") -> Inspection:
    """Table I: (alpha,n) by target; Table II: spontaneous fission; Table III: delayed neutrons."""
    ins = Inspection("SOURCES-4C output (tape6)")
    lines = text.split("\n")
    title = next((l.split("Title:", 1)[1].strip() for l in lines[:40] if "Title:" in l), None)
    if title:
        ins.summary.append(("Title", title, None))
    section = None
    targets = []          # (label, total, line)
    cur_target = None
    an_total = sf_total = dn_total = None
    sf_rows = []          # (nuclide, rate, line)
    dn_rows = []
    out_tables = {}
    for i, ln in enumerate(lines):
        low = ln.lower()
        mt = re.search(r"\btable\s+(i{1,3})\b", low)
        if mt:
            section = {"i": "an", "ii": "sf", "iii": "dn"}[mt.group(1)]
            out_tables.setdefault(section, i)
            continue
        nums = re.findall(FLOAT, ln.replace("D", "E"))
        if "total (all targets)" in low and nums:
            an_total = (float(nums[-1]), i)
        elif "total (this target)" in low and nums:
            targets.append((cur_target or f"target {len(targets) + 1}", float(nums[-1]), i))
        elif re.match(r"\s*total\s*:", low) and nums:
            if section == "sf":
                sf_total = (float(nums[-1]), i)
            elif section == "dn":
                dn_total = (float(nums[-1]), i)
        elif section == "an":
            # a target line starts with its element symbol and mass, e.g. " o 17  2.5300E-04 ..."
            m = re.match(r"\s*([a-z]{1,2})\s*(\d{1,3})\s+(" + FLOAT + r")\s", ln, re.I)
            if m and "e" in m.group(3).lower():
                cur_target = f"{m.group(1).capitalize()}-{m.group(2)}"
        elif section in ("sf", "dn"):
            m = re.match(r"\s*([a-z]{1,2})\s*(\d{3}m?)\s+(" + FLOAT + r")", ln, re.I)
            if m and len(nums) >= 2:
                (sf_rows if section == "sf" else dn_rows).append((f"{m.group(1).capitalize()}-{m.group(2)}", float(nums[-1]), i))
    total = sum(x[0] for x in (an_total, sf_total, dn_total) if x)
    if an_total:
        ins.summary.append(("(α,n) source", f"{fmt_num(an_total[0])} n/s/cm³", an_total[1]))
    if sf_total:
        ins.summary.append(("Spontaneous fission", f"{fmt_num(sf_total[0])} n/s/cm³", sf_total[1]))
    if dn_total:
        ins.summary.append(("Delayed neutrons", f"{fmt_num(dn_total[0])} n/s/cm³", dn_total[1]))
    if total:
        ins.summary.append(("Total neutron source", f"{fmt_num(total)} n/s/cm³", None))
        if an_total:
            ins.summary.append(("(α,n) share", f"{100 * an_total[0] / total:.1f} %", None))
    ins.outline = {
        "tables": [({"an": "Table I  (α,n) by target", "sf": "Table II  spontaneous fission",
                     "dn": "Table III  delayed neutrons"}[k], "", v) for k, v in out_tables.items()],
        "(α,n) targets": [(t, fmt_num(v), l) for t, v, l in targets],
        "SF sources": [(n, fmt_num(v), l) for n, v, l in sf_rows],
    }
    if dn_rows:
        ins.outline["delayed sources"] = [(n, fmt_num(v), l) for n, v, l in dn_rows]

    def bars(view):
        if view == "Source breakdown":
            items = [(lab, x[0]) for lab, x in (("(α,n)", an_total), ("SF", sf_total), ("delayed", dn_total)) if x]
        elif view == "(α,n) by target":
            items = [(t, v) for t, v, _ in targets]
        else:
            items = [(n, v) for n, v, _ in sf_rows]
        return items

    def plot(sel):
        items = bars(sel.get("View", "Source breakdown"))
        if not items:
            return None
        return PlotData([Series(sel.get("View"), list(range(len(items))), [v for _, v in items], None, "bar",
                                [k for k, _ in items])], "", "neutrons / s / cm³",
                        logy=sel.get("Scale", "linear") == "log", title=sel.get("View"))

    def table(sel):
        return ["item", "n/s/cm³"], [[k, v] for k, v in bars(sel.get("View", "Source breakdown"))]

    ins.dims = [Dim("View", ["Source breakdown", "(α,n) by target", "SF by nuclide"], "Source breakdown"),
                Dim("Scale", ["linear", "log"], "linear")]
    ins.plot = plot
    ins.table = table
    if not (an_total or sf_total):
        ins.notes.append(("info", "No totals found — is this a tape6 from SOURCES-4C?", None))
    return ins


# ==========================================================================
# MCNP output listing (outp)
# ==========================================================================

TALLY_TYPES = {"1": "surface current", "2": "surface flux", "4": "cell flux (track length)", "5": "point detector",
               "6": "energy deposition", "7": "fission energy deposition", "8": "pulse height"}


def parse_mcnp(text: str):
    lines = text.split("\n")
    info = {"warnings": [], "fatal": [], "tables": [], "tallies": [], "tfc": {}, "keff": None}
    tally = None
    seg = None
    pending_tfc = None
    for i, ln in enumerate(lines):
        low = ln.lower()
        if "code name & version" in low:
            info["version"] = (ln.split("=", 1)[-1].strip(), i)
        elif "probid" in low and "probid" not in info:
            m = re.search(r"probid\s*=\s*(.+?)\s*$", ln)
            if m:
                info["probid"] = (m.group(1), i)
        if re.match(r"^\s*\d+-\s{3,}", ln) and "title" not in info:
            info["title"] = (re.sub(r"^\s*\d+-\s+", "", ln).strip(), i)
        if " warning." in low:
            info["warnings"].append((ln.strip(), i))
        if "fatal error" in low or "bad trouble" in low:
            info["fatal"].append((ln.strip(), i))
        mt = re.match(r"^1(\S.*?)\s+print table\s+(\d+)", ln)
        if mt:
            info["tables"].append((mt.group(2), mt.group(1).strip(), i))
        m = re.search(r"final estimated combined collision/absorption/track-length keff\s*=\s*(" + FLOAT +
                      r")\s+with an estimated standard deviation of\s+(" + FLOAT + ")", ln)
        if m:
            info["keff"] = (float(m.group(1)), float(m.group(2)), i)
        m = re.search(r"run terminated when\s+(\d+)\s+(.+?)\s+were done", ln)
        if m:
            info["terminated"] = (f"{m.group(1)} {m.group(2)}", i)
        m = re.search(r"computer time\s*=\s*(" + FLOAT + r")\s*minutes", ln)
        if m:
            info["ctime"] = (float(m.group(1)), i)
        m = re.match(r"^1tally\s+(\d+)\s+nps\s*=\s*(\d+)", ln)
        if m:
            tally = {"num": m.group(1), "nps": int(m.group(2)), "line": i, "type": "", "particle": "", "segments": []}
            info["tallies"].append(tally)
            seg = None
            continue
        if ln.startswith("1") and tally is not None:
            tally = None          # page eject = end of this tally listing
            seg = None
        if tally is not None:
            mm = re.search(r"tally type\s+(\d+)\s+(.*)$", ln)
            if mm:
                tally["type"] = mm.group(1)
                tally["desc"] = re.split(r"\s{2,}units", mm.group(2))[0].strip().rstrip(".")
                continue
            mm = re.search(r"particle\(s\):\s*(.*)$", ln)
            if mm:
                tally["particle"] = mm.group(1).strip()
                continue
            mm = re.match(r"^\s*(cell|surface|detector located at|segment|cells?)\s+(.+?)\s*$", ln, re.I)
            if mm and not re.match(r"^\s*" + FLOAT + r"\s", ln):
                seg = {"label": f"{mm.group(1)} {mm.group(2)}".strip(), "bins": [], "total": None, "value": None, "line": i}
                tally["segments"].append(seg)
                continue
            if seg is not None:
                mb = re.match(r"^\s+(" + FLOAT + r")\s+(" + FLOAT + r")\s+(" + FLOAT + r")\s*$", ln)
                mtot = re.match(r"^\s+total\s+(" + FLOAT + r")\s+(" + FLOAT + r")\s*$", ln)
                mval = re.match(r"^\s+(" + FLOAT + r")\s+(" + FLOAT + r")\s*$", ln)
                if mb:
                    seg["bins"].append((float(mb.group(1)), float(mb.group(2)), float(mb.group(3))))
                elif mtot:
                    seg["total"] = (float(mtot.group(1)), float(mtot.group(2)))
                elif mval and not seg["bins"] and seg["value"] is None:
                    seg["value"] = (float(mval.group(1)), float(mval.group(2)))
        m = re.search(r"results of 10 statistical checks for the estimated answer for the tally fluctuation chart \(tfc\) bin of tally\s+(\d+)", ln)
        if m:
            pending_tfc = m.group(1)
            continue
        if pending_tfc and re.match(r"^\s*passed\?", ln):
            yes = len(re.findall(r"\byes\b", low))
            no = len(re.findall(r"\bno\b", low))
            info["tfc"][pending_tfc] = (yes, yes + no, i)
            pending_tfc = None
    return info


def inspect_mcnp(text: str, path: str = "") -> Inspection:
    info = parse_mcnp(text)
    ins = Inspection("MCNP output")
    for key, label in (("version", "Code"), ("probid", "Run"), ("title", "Title"), ("terminated", "Terminated after")):
        if key in info:
            ins.summary.append((label, info[key][0], info[key][1]))
    if info["keff"]:
        v, sd, ln = info["keff"]
        ins.summary.append(("k-eff (col/abs/trk)", f"{v:.5f} ± {sd * 1e5:.0f} pcm", ln))
    if "ctime" in info:
        ins.summary.append(("Computer time", f"{info['ctime'][0]:.2f} min", info["ctime"][1]))
    ins.summary.append(("Warnings", str(len(info["warnings"])), info["warnings"][0][1] if info["warnings"] else None))
    if info["fatal"]:
        ins.summary.append(("FATAL", f"{len(info['fatal'])} fatal error(s)", info["fatal"][0][1]))
        for t, l in info["fatal"][:10]:
            ins.notes.append(("error", t, l))
    for t in info["tallies"]:
        tot = None
        for sg in t["segments"]:
            tot = sg["total"] or sg["value"] or tot
        tf = info["tfc"].get(t["num"])
        txt = (fmt_val(tot[0], tot[1]) if tot else "—") + (f"  ·  TFC {tf[0]}/{tf[1]} passed" if tf else "")
        ins.summary.append((f"F{t['num']} ({TALLY_TYPES.get(t['type'], t['type'])})", txt, t["line"]))
        if tf and tf[0] < tf[1]:
            ins.notes.append(("warn", f"Tally {t['num']} missed {tf[1] - tf[0]} of {tf[1]} statistical checks", tf[2]))
    ins.outline = {
        "tallies": [(f"F{t['num']}", f"{t.get('desc', '')}  {t['particle']}".strip(), t["line"]) for t in info["tallies"]],
        "print tables": [(f"table {n}", title, l) for n, title, l in info["tables"]],
        "warnings": [(w[:70], "", l) for w, l in info["warnings"][:200]],
    }
    if info["fatal"]:
        ins.outline["fatal errors"] = [(w[:70], "", l) for w, l in info["fatal"]]

    tnames = [f"F{t['num']}" for t in info["tallies"]]

    def _tally(sel):
        name = sel.get("Tally")
        return next((t for t in info["tallies"] if f"F{t['num']}" == name), None)

    def seg_options(sel):
        t = _tally(sel)
        return [s["label"] for s in t["segments"]] if t else []

    def plot(sel):
        t = _tally(sel)
        if not t:
            return None
        seg = next((s for s in t["segments"] if s["label"] == sel.get("Segment")), t["segments"][0] if t["segments"] else None)
        if not seg:
            return None
        if seg["bins"]:
            ebins = [b[0] for b in seg["bins"]]
            vals = [b[1] for b in seg["bins"]]
            errs = [abs(b[1] * b[2]) for b in seg["bins"]]
            low0 = ebins[0] / 10 if ebins[0] > 0 else 1e-11
            xs = [low0] + ebins
            if sel.get("Per lethargy", "no") == "yes":
                vals2, errs2 = [], []
                for k in range(len(vals)):
                    du = math.log(xs[k + 1] / xs[k]) if xs[k] > 0 else 1.0
                    vals2.append(vals[k] / du)
                    errs2.append(errs[k] / du)
                vals, errs = vals2, errs2
            return PlotData([Series(f"F{t['num']} {seg['label']}", xs, vals, errs, "step")], "Energy (MeV)",
                            f"F{t['num']} " + ("per unit lethargy" if sel.get("Per lethargy") == "yes" else "per bin"),
                            logx=True, logy=True, title=t.get("desc", ""))
        # one value per segment -> bar chart over segments
        segs = [s for s in t["segments"] if s["value"] or s["total"]]
        vals = [(s["value"] or s["total"]) for s in segs]
        return PlotData([Series(f"F{t['num']}", list(range(len(segs))), [v[0] for v in vals],
                                [abs(v[0] * v[1]) for v in vals], "bar", [s["label"] for s in segs])],
                        "", f"F{t['num']}", title=t.get("desc", ""))

    def table(sel):
        t = _tally(sel)
        if not t:
            return [], []
        rows = []
        for s in t["segments"]:
            for b in s["bins"]:
                rows.append([s["label"], b[0], b[1], b[2]])
            if s["total"]:
                rows.append([s["label"], "total", s["total"][0], s["total"][1]])
            elif s["value"]:
                rows.append([s["label"], "", s["value"][0], s["value"][1]])
        return ["segment", "E upper (MeV)", "value", "rel. error"], rows

    ins.dims = [Dim("Tally", tnames, tnames[0] if tnames else None), Dim("Segment", seg_options, None),
                Dim("Per lethargy", ["no", "yes"], "no")]
    ins.plot = plot
    ins.table = table
    return ins

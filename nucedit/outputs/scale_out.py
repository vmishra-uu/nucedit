"""Parser for SCALE output listings (.out): KENO, TRITON/NEWT, XSDRNPM, ORIGEN/OPUS tables and messages.

Layouts follow real SCALE 6.2.4 output (KENO final results table, generation table, skipped-generation
table, Shannon-entropy tests, TRITON "Time = … Burnup = … Transport k=" lines, ORIGEN concentration
tables).  SCALE 6.1 and 6.3 print the same KENO tables; the parser keys on wording, not columns.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from nucedit.outputs.model import Dim, Inspection, PlotData, Series, fmt_num

FLOAT = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eEdD][-+]?\d+)?"
F = re.compile(FLOAT)
PM = re.compile(rf"({FLOAT})\s*\+\s*or\s*-\s*({FLOAT})")
TIME_TOK = re.compile(r"(?i)^(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?(?:s|sec|m|min|h|hr|d|day|days|y|yr|a)$")
FINAL_ITEMS = {
    "best estimate system k-eff": "k-eff",
    "energy of average lethargy of fission": "E avg. lethargy of fission (eV)",
    "system nu bar": "system ν̄",
    "system mean free path": "mean free path (cm)",
    "number of warning messages": "warnings (KENO)",
    "number of error messages": "errors (KENO)",
}


def _family(seq):
    from nucedit.reference.scale import SEQUENCES
    return (SEQUENCES.get(seq) or ("classic",))[0]


def _f(s):
    try:
        return float(s.replace("D", "E").replace("d", "e"))
    except (ValueError, AttributeError):
        return None


@dataclass
class Case:
    seq: str
    line: int
    end: int = 0
    title: str = ""
    program: str = ""
    keno: list = field(default_factory=list)       # KENO runs inside the case (dicts)
    triton: list = field(default_factory=list)     # (time_d, burnup_GWd, k, line)
    newt_k: list = field(default_factory=list)     # (k, time_d, line)
    lambdas: list = field(default_factory=list)    # XSDRN (value, line)
    kinf4: list = field(default_factory=list)      # four-factor k-inf (value, line)
    status: str = ""
    status_line: int = -1
    seconds: float = None


def parse(text: str) -> dict:
    lines = text.split("\n")
    out = {"version": None, "cases": [], "programs": [], "warnings": [], "errors": [], "tables": [],
           "finished": None, "ram": None, "input": None}
    head = "\n".join(lines[:60])
    m = re.search(r"\*\s+SCALE\s+(\d+\.\d+(?:\.\d+)?)\s+\*", head) or re.search(r"(?i)\bSCALE\s+(6\.\d(?:\.\d+)?)\b", head)
    if m:
        out["version"] = m.group(1)
    m = re.search(r"Input file name\s*:\s*(\S+)", head)
    if m:
        out["input"] = m.group(1)
    cur = None
    keno = None
    in_gen = False
    gen_cols = []
    in_skip = False
    in_final = False
    pending_msg = None
    gap = 0
    mode_next = None
    for i, ln in enumerate(lines):
        low = ln.lower()
        s = low.strip()
        # ---- sequence boundaries
        m = re.match(r"\s*module\s+(\S+)\s+will be called", low)
        if m:
            cur = Case(m.group(1), i)
            out["cases"].append(cur)
            keno = None
            continue
        m = re.match(r"\s*sequence specification record:\s*[=#]?\s*(\S+)", low)
        if m and cur is not None and not cur.title and _family(cur.seq) == "classic":
            # title: first non-blank line after "Input Data:"
            for k in range(i + 1, min(i + 8, len(lines))):
                if lines[k].strip().lower() == "input data:":
                    for k2 in range(k + 1, min(k + 6, len(lines))):
                        if lines[k2].strip():
                            cur.title = lines[k2].strip()
                            break
                    break
            continue
        m = re.match(r"[\s*]*program:\s+(\S+)", low)
        if m:
            vm = None
            for k in range(i + 1, min(i + 16, len(lines))):
                vm = re.search(r"version:\s+(\S+)", lines[k].lower())
                if vm:
                    break
            out["programs"].append((m.group(1), vm.group(1) if vm else "", i))
            if cur is None:
                cur = Case(m.group(1), i)
                out["cases"].append(cur)
            continue
        if cur is None and (re.search(r"generation\s+k-effective", low) or "transport k=" in low or "best estimate system" in low):
            cur = Case("?", i)
            out["cases"].append(cur)
        # ---- messages
        if pending_msg is not None:
            if s:
                pending_msg[0][pending_msg[1]] = (pending_msg[0][pending_msg[1]][0] + " — " + ln.strip(),
                                                  pending_msg[0][pending_msg[1]][1])
            pending_msg = None
        mw = re.search(r"\*{3,}\s*(warning|error)\s*\*{3,}\s*(.*)", low)
        if mw:
            lst = out["warnings"] if mw.group(1) == "warning" else out["errors"]
            code = re.search(r"message number\s+(\S+)", low)
            lst.append(((code.group(1) if code else mw.group(1)) + "", i))
            pending_msg = (lst, len(lst) - 1)
            continue
        if re.match(r"\s*(error:|.*parse error)", low) or re.search(r"terminated due to errors|fatal error", low):
            out["errors"].append((ln.strip()[:160], i))
        elif re.match(r"\s*\*{0,3}\s*warning[!:]", low):
            out["warnings"].append((ln.strip()[:160], i))
        mm = re.search(r"\badj\s+mode of calculation\s+(forward|adjoint)", low)
        if mm:
            mode_next = mm.group(1)
        # ---- KENO generation table
        if re.search(r"^\s*generation\s+k-effective", low) and i > 0 and "average" in lines[i - 1].lower():
            hdr = lines[i - 1].lower() + " " + low
            gen_cols = ["gen", "k", "avg", "dev"]
            if "entropy" in hdr:
                gen_cols.append("entropy")
            if "minutes" in hdr or "elapsed" in hdr:
                gen_cols.append("minutes")
            if "matrix" in hdr:
                gen_cols += ["mk", "mkdev"]
            keno = {"gens": [], "line": i, "final": {}, "skips": [], "tests": [], "status": "", "params": {},
                    "mode": mode_next}
            if cur is None:
                cur = Case("?", i)
                out["cases"].append(cur)
            cur.keno.append(keno)
            in_gen, gap = True, 0
            continue
        if in_gen:
            toks = s.split()
            if toks and toks[0].isdigit() and len(toks) >= 3:
                vals = [_f(t) for t in toks]
                if None not in vals:
                    row = dict(zip(gen_cols, vals))
                    row["line"] = i
                    keno["gens"].append(row)
                    gap = 0
                    continue
            # KENO messages and page headers can interrupt the table
            gap += 1
            if re.search(r"execution terminated|lifetime\s*=|congratulations", low) or gap > 60:
                in_gen = False
        if keno is None and "final results table" in low:
            keno = {"gens": [], "line": i, "final": {}, "skips": [], "tests": [], "status": "", "params": {}}
            if cur is None:
                cur = Case("?", i)
                out["cases"].append(cur)
            cur.keno.append(keno)
        if keno is not None:
            if "keno message number" in low and ("terminated" in low or "execution" in low):
                keno["status"] = ln.strip()
                keno["status_line"] = i
            m = re.search(rf"lifetime\s*=\s*{PM.pattern}.*generation time\s*=\s*{PM.pattern}", low)
            if m:
                keno["final"]["lifetime (s)"] = (_f(m.group(1)), _f(m.group(2)), i)
                keno["final"]["generation time (s)"] = (_f(m.group(3)), _f(m.group(4)), i)
            m = re.search(rf"average fission group\s*=\s*{PM.pattern}", low)
            if m:
                keno["final"]["average fission group"] = (_f(m.group(1)), _f(m.group(2)), i)
            if re.search(r"generations\s+average", low) or ("skipped" in low and "k-effective" in low and "deviation" in low):
                in_skip = True
                continue
            if in_skip:
                m = re.match(rf"\s*(\d+)\s+({FLOAT})\s+\+\s*or\s*-\s*({FLOAT}).*?(\d+)\s+({FLOAT})?\s*$", ln)
                if m:
                    keno["skips"].append((int(m.group(1)), _f(m.group(2)), _f(m.group(3)), int(m.group(4)), i))
                    continue
                if "shannon" in low or "plot of" in low or "test 1" in low:
                    in_skip = False
            m = re.search(r"test\s+(\d):\s*(.*?)\s*\|\s*test\s+\d:\s*(passed|failed)", low)
            if m:
                keno["tests"].append((int(m.group(1)), ln.split(":", 1)[1].split("|")[0].strip(), m.group(3), i))
            if "final results table" in low:
                in_final = True
                keno["final_line"] = i
                continue
            if in_final:
                body = re.sub(r"^\s*\*{3}\s*|\s*\*{3}\s*$", "", ln).strip()
                bl = body.lower()
                for key, label in FINAL_ITEMS.items():
                    if bl.startswith(key):
                        rest = body[len(key):]
                        pm = PM.search(rest)
                        if pm:
                            keno["final"][label] = (_f(pm.group(1)), _f(pm.group(2)), i)
                        else:
                            nums = F.findall(rest.replace("(eV)", "").replace("(cm)", ""))
                            if nums:
                                keno["final"][label] = (_f(nums[-1]), None, i)
                if "chi**2" in bl:
                    keno["chi2"] = (body, i)
                if "source convergence tests" in bl or "source meshes" in bl:
                    keno.setdefault("scd", []).append((body, i))
                if s and "***" not in ln:
                    in_final = False
            m = re.search(r"congratulations!.*?through\s+(\S+)\s+in\s+(" + FLOAT + r")\s+minutes", low)
            if m:
                keno["minutes"] = _f(m.group(2))
                in_final = False
        # ---- TRITON / NEWT / XSDRN
        m = re.search(rf"time\s*=\s*({FLOAT})\s*days.*?burnup\s*=\s*({FLOAT})\s*gwd/mtihm.*?transport k\s*=\s*({FLOAT})", low)
        if m and cur is not None:
            cur.triton.append((_f(m.group(1)), _f(m.group(2)), _f(m.group(3)), i))
            continue
        m = re.match(rf"\s*k-eff\s*=\s*({FLOAT})\s+time\s*=\s*({FLOAT})d", low)
        if m and cur is not None:
            cur.newt_k.append((_f(m.group(1)), _f(m.group(2)), i))
            continue
        m = re.match(rf"\s*lambda\s+({FLOAT})", low)
        if m and cur is not None:
            cur.lambdas.append((_f(m.group(1)), i))
        m = re.match(rf"\s*infinite neutron multiplication\s+({FLOAT})", low)
        if m and cur is not None:
            cur.kinf4.append((_f(m.group(1)), i))
        # ---- end of a sequence
        m = re.match(r"\s*(\S+)\s+(finished|failed)\.\s+used\s+(" + FLOAT + r")\s+seconds", low)
        if m:
            c = next((c for c in reversed(out["cases"]) if c.seq == m.group(1) and not c.status), cur)
            if c is not None and c.seq == "?":
                c.seq = m.group(1)
            if c is not None:
                c.status, c.status_line, c.seconds = m.group(2), i, _f(m.group(3))
            continue
        m = re.search(r"sequence\s+(\S+)\s+is finished\.\s+completion code\s+(\d+)", low)
        if m and cur is not None and not cur.status:
            cur.status = "finished" if m.group(2) == "0" else f"code {m.group(2)}"
            cur.status_line = i
        if "terminated due to errors" in low and cur is not None and not cur.status:
            cur.status, cur.status_line = "failed", i
        m = re.search(r"scale is finished on (.*)", low)
        if m and "hypothesis" not in low and not ln.lstrip().startswith("'"):
            out["finished"] = (ln.strip(), i)
        m = re.search(rf"(?i)scale driver required a maximum of ({FLOAT})\s*(\S+) of ram", ln)
        if m:
            out["ram"] = (f"{m.group(1)} {m.group(2)}", i)
    for k, c in enumerate(out["cases"]):
        c.end = out["cases"][k + 1].line if k + 1 < len(out["cases"]) else len(lines)
        # "Transport k=" has 4 decimals; use the NEWT k-eff of the same pass when there is one
        if c.triton and c.newt_k:
            precise = {round(t, 4): k_ for k_, t, _l in c.newt_k}
            c.triton = [(t, b, precise.get(round(t, 2) if round(t, 2) in precise else round(t, 4), kk), l)
                        for t, b, kk, l in c.triton]
    out["tables"] = parse_tables(lines)
    return out


# --------------------------------------------------------------------------
# concentration tables (ORIGEN 6.2+, TRITON/OPUS, ORIGEN-S 6.1 style)
# --------------------------------------------------------------------------

def _is_time_header(toks):
    if len(toks) < 1:
        return False
    return all(TIME_TOK.match(t) or t.lower() in ("initial", "charge", "discharge") for t in toks)


def parse_tables(lines):
    """Find tables whose header is a row of times and whose rows are 'name v1 v2 …'."""
    tables = []
    n = len(lines)
    i = 0
    while i < n:
        ln = lines[i]
        clean = ln.replace("|", " ")
        toks = clean.split()
        # header may be prefixed by a unit word ("at/bcm | 0.00e+00d 0.25d") or by nothing
        unit = ""
        cand = toks
        if toks and not _is_time_header(toks) and len(toks) >= 2 and _is_time_header(toks[1:]):
            unit, cand = toks[0], toks[1:]
        if len(cand) >= 1 and _is_time_header(cand) and (len(cand) >= 2 or "|" in ln or unit):
            times = cand
            rows = []
            j = i + 1
            while j < n and (not lines[j].strip() or set(lines[j].strip()) <= set("-+=|")):
                j += 1
                if j - i > 3:
                    break
            while j < n:
                r = lines[j].replace("|", " ").split()
                if len(r) == len(times) + 1 and all(F.fullmatch(t) for t in r[1:]) and not F.fullmatch(r[0]):
                    rows.append((r[0], [_f(t) for t in r[1:]], j))
                    j += 1
                    continue
                if r and set("".join(r)) <= set("-+="):
                    j += 1
                    continue
                break
            if len(rows) >= 2:
                title = _table_title(lines, i)
                if not unit:
                    mu = re.search(r"(?i)\bin\s+(grams|curies|watts|becquerels|gram-atoms|moles|atoms/barn-cm|[\w/-]+)\s+for\b", title)
                    unit = mu.group(1) if mu else ""
                tables.append({"title": title, "unit": unit, "times": times, "rows": rows, "line": i})
                i = j
                continue
        i += 1
    return tables


def _table_title(lines, i):
    for k in range(i - 1, max(i - 8, -1), -1):
        s = lines[k].strip().strip("=|# ").strip()
        if not s or set(s) <= set("-=+*.()") or s.startswith("("):
            continue
        low = s.lower()
        if "concentration" in low or "nuclide" in low or "element" in low or "time:" in low or "in grams" in low:
            # prefer the descriptive line, skip "time: days"
            if low.startswith("time:"):
                continue
            return re.sub(r"\s{2,}", " ", s)[:80]
    return "table"


def time_value(tok: str):
    """'1.000d' -> days; 'initial'/'charge' -> 0."""
    t = tok.lower()
    if t in ("initial", "charge"):
        return 0.0
    m = re.match(r"^((?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)([a-z]+)$", t)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2)
    f = {"s": 1 / 86400, "sec": 1 / 86400, "m": 1 / 1440, "min": 1 / 1440, "h": 1 / 24, "hr": 1 / 24, "d": 1, "day": 1,
         "days": 1, "y": 365.25, "yr": 365.25, "a": 365.25}.get(u, 1)
    return v * f


# --------------------------------------------------------------------------
# inspection
# --------------------------------------------------------------------------

def pcm(v, sd):
    return f"{v:.5f} ± {sd * 1e5:.0f} pcm" if sd is not None else f"{v:.5f}"


def inspect(text: str, path: str = "") -> Inspection:
    info = parse(text)
    ins = Inspection("SCALE output")
    S = ins.summary
    if info["version"]:
        S.append(("SCALE version", info["version"], None))
    seqs = ", ".join(f"{c.seq}" + (f" ({c.status})" if c.status else "") for c in info["cases"]) or "—"
    S.append(("Sequences", seqs, info["cases"][0].line if info["cases"] else None))
    runs = []      # (label, case, keno)
    multi_case = len(info["cases"]) > 1
    for ci, c in enumerate(info["cases"]):
        pre = f"{c.seq} #{ci + 1}" if multi_case else c.seq
        for kj, k in enumerate(c.keno):
            tag = k.get("mode") if k.get("mode") and any(x.get("mode") == "adjoint" for x in c.keno) else None
            lab = pre + (f" {tag}" if tag else (f" run {kj + 1}" if len(c.keno) > 1 else ""))
            runs.append((lab, c, k))
    multi_run = len(runs) > 1
    for ci, c in enumerate(info["cases"]):
        pre = f"{c.seq} #{ci + 1}" if multi_case else c.seq
        if c.title:
            S.append((f"{pre} title" if multi_case else "Title", c.title, c.line))
        mine = [r for r in runs if r[1] is c]
        shown = mine if len(mine) <= 3 else [mine[0], mine[-1]]
        if len(mine) > 3:
            S.append((f"{pre} KENO runs", str(len(mine)), mine[0][2]["line"]))
        for lab, _c, k in shown:
            sfx = f" · {lab}" if multi_run else ""
            fin = k["final"]
            if "k-eff" in fin:
                v, sd, ln = fin["k-eff"]
                S.append((f"k-eff{sfx}", pcm(v, sd), ln))
            elif k["gens"]:
                last = k["gens"][-1]
                if "avg" in last:
                    S.append((f"k-eff{sfx} (last running avg.)", pcm(last["avg"], last.get("dev")), last["line"]))
            for key in ("system ν̄", "E avg. lethargy of fission (eV)", "generation time (s)"):
                if key in fin:
                    v, sd, ln = fin[key]
                    S.append((f"{key}{sfx}", fmt_num(v) + (f" ± {fmt_num(sd)}" if sd else ""), ln))
            if "chi2" in k:
                ok = "satisfies" in k["chi2"][0].lower() and "fails" not in k["chi2"][0].lower()
                S.append((f"χ² normality{sfx}", "passed (95 %)" if ok else k["chi2"][0][:70], k["chi2"][1]))
                if not ok:
                    ins.notes.append(("warn", f"{lab}: {k['chi2'][0]}", k["chi2"][1]))
            if k["tests"]:
                nfail = sum(1 for t in k["tests"] if t[2] == "failed")
                S.append((f"Source convergence{sfx}", f"{len(k['tests']) - nfail}/{len(k['tests'])} tests passed",
                          k["tests"][0][3]))
                for t in k["tests"]:
                    if t[2] == "failed":
                        ins.notes.append(("warn", f"{lab}: Shannon-entropy test {t[0]} failed — {t[1]}", t[3]))
            if k.get("minutes") is not None:
                S.append((f"KENO time{sfx}", f"{k['minutes']:.4g} min", None))
        if c.triton:
            t0, t1 = c.triton[0], c.triton[-1]
            S.append((f"{pre} k (transport)", f"{t0[2]:.5f} → {t1[2]:.5f}", t1[3]))
            S.append((f"{pre} burnup", f"{t1[1]:.4g} GWd/MTIHM at {t1[0]:.4g} days", t1[3]))
        elif c.newt_k:
            S.append((f"{pre} k-eff (NEWT)", f"{c.newt_k[-1][0]:.6f}", c.newt_k[-1][2]))
        if c.lambdas:
            S.append((f"{pre} λ (XSDRNPM)", f"{c.lambdas[-1][0]:.6f}", c.lambdas[-1][1]))
        if c.seconds is not None:
            S.append((f"{pre} run time", f"{c.seconds:.4g} s", c.status_line))
        if c.status == "failed" or c.status.startswith("code"):
            ins.notes.append(("error", f"Sequence {c.seq} {c.status}", c.status_line))
    S.append(("Warnings / errors", f"{len(info['warnings'])} / {len(info['errors'])}",
              (info["errors"] or info["warnings"] or [(None, None)])[0][1]))
    if info["ram"]:
        S.append(("Peak memory", info["ram"][0], info["ram"][1]))
    if info["finished"]:
        S.append(("Finished", info["finished"][0].replace("SCALE is finished on", "").strip(), info["finished"][1]))
    elif info["cases"]:
        ins.notes.append(("warn", "No 'SCALE is finished' line: the run may have stopped early.", None))
    for e, l in info["errors"][:15]:
        ins.notes.append(("error", e[:150], l))

    ins.outline = {
        "sequences": [(c.seq, f"{c.title}  {c.status}".strip(), c.line) for c in info["cases"]],
        "programs": [(p, v, l) for p, v, l in info["programs"]],
    }
    res = []
    for lab, c, k in runs:
        if "final_line" in k:
            res.append(("final results table", lab, k["final_line"]))
        if k["gens"]:
            res.append(("generation table", f"{lab} · {len(k['gens'])} generations", k["line"]))
    for c in info["cases"]:
        for t in c.triton:
            res.append((f"t = {t[0]:g} d", f"Bu {t[1]:g} GWd/t · k = {t[2]:.4f}", t[3]))
    if res:
        ins.outline["results"] = res
    if info["tables"]:
        ins.outline["tables"] = [(t["title"], f"{len(t['rows'])} rows × {len(t['times'])} times", t["line"])
                                 for t in info["tables"]]
    if info["warnings"]:
        ins.outline["warnings"] = [(w[:80], "", l) for w, l in info["warnings"][:300]]
    if info["errors"]:
        ins.outline["errors"] = [(w[:80], "", l) for w, l in info["errors"][:300]]

    # ------------------------------------------------------------- views
    views = []
    if any(k["gens"] for _, _, k in runs):
        views += ["k-eff by generation", "Shannon entropy"]
    if any(k["skips"] for _, _, k in runs):
        views.append("k-eff vs generations skipped")
    tri = [c for c in info["cases"] if len(c.triton) >= 2]
    if tri:
        views += ["k vs burnup", "k vs time"]
    newt = [c for c in info["cases"] if len(c.newt_k) >= 2 and not c.triton]
    if newt:
        views.append("NEWT k-eff by pass")
    tnames = [f"{t['title']} @ line {t['line'] + 1}" for t in info["tables"]]
    if tnames:
        views.append("Concentration table")
    if not views:
        return ins
    run_names = [r[0] for r in runs]
    seq_names = [f"{c.seq} #{i + 1}" if len(info["cases"]) > 1 else c.seq for i, c in enumerate(info["cases"])]

    def _table(sel):
        name = sel.get("Data")
        for t, nm in zip(info["tables"], tnames):
            if nm == name:
                return t
        return info["tables"][0] if info["tables"] else None

    def run_opts(sel):
        v = sel.get("View")
        if v in ("k vs burnup", "k vs time", "NEWT k-eff by pass"):
            return [s for s, c in zip(seq_names, info["cases"]) if c.triton or c.newt_k]
        if v == "Concentration table":
            return tnames
        return run_names

    def item_opts(sel):
        if sel.get("View") != "Concentration table":
            return []
        t = _table(sel)
        if not t:
            return []
        rows = [r for r in t["rows"] if r[0].lower() not in ("total", "subtotal", "totals")]
        rows.sort(key=lambda r: -max(abs(v) for v in r[1]))
        return [r[0] for r in rows]

    def _run(sel):
        name = sel.get("Data")
        for r in runs:
            if r[0] == name:
                return r
        return runs[0] if runs else None

    def _case(sel):
        name = sel.get("Data")
        for s, c in zip(seq_names, info["cases"]):
            if s == name:
                return c
        return (tri or newt or [None])[0]

    def plot(sel):
        v = sel.get("View")
        if v in ("k-eff by generation", "Shannon entropy"):
            r = _run(sel)
            if not r:
                return None
            g = r[2]["gens"]
            if not g:
                return None
            xs = [row["gen"] for row in g]
            if v == "Shannon entropy":
                if "entropy" not in g[0]:
                    return None
                return PlotData([Series("Shannon entropy", xs, [row["entropy"] for row in g])], "generation", "entropy",
                                title=r[0])
            ser = [Series("generation k", xs, [row["k"] for row in g], kind="points")]
            avg = [(row["gen"], row["avg"], row.get("dev")) for row in g if row.get("avg") and row.get("dev")]
            if avg:
                ser.append(Series("running average ± σ", [a[0] for a in avg], [a[1] for a in avg], [a[2] for a in avg]))
            fin = r[2]["final"].get("k-eff")
            if fin:
                ser.append(Series(f"best estimate {fin[0]:.5f}", [xs[0], xs[-1]], [fin[0], fin[0]]))
            return PlotData(ser, "generation", "k-eff", title=r[0])
        if v == "k-eff vs generations skipped":
            r = _run(sel)
            if not r or not r[2]["skips"]:
                return None
            sk = r[2]["skips"]
            return PlotData([Series("average k-eff ± σ", [s[0] for s in sk], [s[1] for s in sk], [s[2] for s in sk],
                                    kind="points")], "generations skipped", "k-eff", title=r[0])
        if v in ("k vs burnup", "k vs time"):
            c = _case(sel)
            if not c:
                return None
            xs = [t[1] for t in c.triton] if v == "k vs burnup" else [t[0] for t in c.triton]
            return PlotData([Series("transport k", xs, [t[2] for t in c.triton])],
                            "burnup (GWd/MTIHM)" if v == "k vs burnup" else "time (days)", "k", title=c.seq)
        if v == "NEWT k-eff by pass":
            c = _case(sel)
            if not c:
                return None
            return PlotData([Series("k-eff", [t[1] for t in c.newt_k], [t[0] for t in c.newt_k])], "time (days)", "k-eff",
                            title=c.seq)
        if v == "Concentration table":
            t = _table(sel)
            if not t:
                return None
            names = sel.get("Items") or item_opts(sel)[:6]
            if isinstance(names, str):
                names = [names]
            xs = [time_value(x) for x in t["times"]]
            idx = list(range(len(xs))) if None in xs else None
            ser = []
            for r in t["rows"]:
                if r[0] in names:
                    ys = r[1]
                    if sel.get("Scale", "log") == "log":
                        # ORIGEN/OPUS print 1e-20 as a "zero" placeholder
                        pts = [(x, y) for x, y in zip(idx or xs, ys) if y > 1.5e-20]
                    else:
                        pts = list(zip(idx or xs, ys))
                    if pts:
                        ser.append(Series(r[0], [p[0] for p in pts], [p[1] for p in pts]))
            if not ser:
                return None
            return PlotData(ser, "step" if idx else "time (days)", t["unit"] or "amount",
                            logy=sel.get("Scale", "log") == "log",
                            title=t["title"])
        return None

    def table(sel):
        v = sel.get("View")
        if v == "Concentration table":
            t = _table(sel)
            if not t:
                return [], []
            return ["nuclide"] + t["times"], [[r[0]] + r[1] for r in t["rows"]]
        if v in ("k vs burnup", "k vs time"):
            c = _case(sel)
            return ["time (d)", "burnup (GWd/MTIHM)", "k"], [[t[0], t[1], t[2]] for t in (c.triton if c else [])]
        if v == "NEWT k-eff by pass":
            c = _case(sel)
            return ["time (d)", "k-eff"], [[t[1], t[0]] for t in (c.newt_k if c else [])]
        r = _run(sel)
        if not r:
            return [], []
        if v == "k-eff vs generations skipped":
            return ["skipped", "avg k-eff", "σ", "histories"], [[s[0], s[1], s[2], s[3]] for s in r[2]["skips"]]
        g = r[2]["gens"]
        cols = [c for c in ("gen", "k", "avg", "dev", "entropy", "minutes", "mk", "mkdev") if g and c in g[0]]
        return cols, [[row.get(c) for c in cols] for row in g]

    default_view = "k vs burnup" if tri else views[0]
    ins.dims = [Dim("View", views, default_view), Dim("Data", run_opts, None), Dim("Items", item_opts, None, multi=True),
                Dim("Scale", lambda sel: ["log", "linear"] if sel.get("View") == "Concentration table" else [], "log")]
    ins.plot = plot
    ins.table = table
    return ins

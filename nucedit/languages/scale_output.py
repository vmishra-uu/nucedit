"""SCALE output listing (.out): highlighting, hover explanations, symbols and the Output Inspector."""

from __future__ import annotations

import html
import re

from nucedit.languages.base import Lookup, RuleHighlighter, Symbol, cached_symbols
from nucedit.languages.outputs import NUMRX, OutputLanguage
from nucedit.outputs import scale_out
from nucedit.outputs.model import fmt_num
from nucedit.reference import build, card

MAN = "https://scale-manual.ornl.gov/"

SCALE_OUT_REF = build([
    card("final results table", "KENO final results table", "best estimate system k-eff   K + or - σ",
         "The k-eff to report: KENO's best estimate over the skipped-generation choices, with 1σ.",
         description="Also lists the energy of the average lethargy causing fission, system ν̄, the system mean free "
                     "path, KENO's warning/error counts and the χ² normality test of the generation k values.",
         url=MAN + "Keno.html"),
    card("generation table", "KENO k-effective by generation",
         "generation  k-effective  average k-effective  avg k-eff deviation  [entropy]  [matrix k]",
         "One row per generation. The running average starts after the skipped generations.",
         url=MAN + "Keno.html"),
    card("skipped table", "k-effective vs generations skipped",
         "skipped  average k  + or - σ  67/95/99 % intervals  histories  deviation of variance",
         "How the average changes when more initial generations are discarded. A drifting average suggests an "
         "unconverged source.", url=MAN + "Keno.html"),
    card("shannon", "Shannon-entropy source convergence tests",
         "Test 1 / Test 2 / Test 3 … | passed or failed",
         "KENO's mesh-based source convergence diagnostics (scd=yes). Failed tests mean the fission source may not "
         "have converged before tallying; consider more skipped generations or more histories per generation.",
         url=MAN + "Keno.html"),
    card("lifetime", "Neutron lifetime and generation time", "lifetime = … + or - …   generation time = … + or - …",
         "Prompt neutron lifetime and generation time (seconds) estimated by KENO."),
    card("message", "SCALE message", "***** warning ***** <module> message number XX-NNN follows:",
         "Warnings and errors carry a module prefix (cs = CSAS, k5/k6 = KENO V.a/VI …) and a number; the text "
         "is on the next line."),
    card("triton", "TRITON depletion step", "Time = T days (Y y), Burnup = B GWd/MTIHM, Transport k= K",
         "Printed for each depletion pass: cumulative time, burnup and the transport eigenvalue.", url=MAN + "TRITON.html"),
    card("newt k", "NEWT eigenvalue", "k-eff = K   Time= Td", "Converged NEWT eigenvalue of this transport pass."),
    card("four factor", "Four-factor estimate of k-infinity", "eta · f · p · epsilon = k-inf",
         "NEWT's four-factor breakdown with the 0.625 eV fast/thermal boundary."),
    card("lambda", "XSDRNPM eigenvalue", "lambda  K", "Converged XSDRNPM eigenvalue (k-eff for a k calculation)."),
    card("concentration table", "Concentration table", "UNIT | t1 t2 …  /  nuclide  v1 v2 …",
         "ORIGEN / OPUS nuclide (or element) amounts at each time. The Output Inspector plots any rows over time.",
         url=MAN + "origen/origen-module.html"),
    card("program", "Program verification information", "program: NAME   version: X",
         "Banner printed when a SCALE module starts; lists the module and its version."),
    card("finished", "End of the run", "NAME finished. used T seconds  /  SCALE is finished on …",
         "Run-time summary from the SCALE driver. 'failed' means the sequence stopped with an error — "
         "the messages file (.msg) may have details."),
])


class ScaleOutHighlighter(RuleHighlighter):
    def build_rules(self):
        return [
            (NUMRX, "number", 0),
            (r"(?i)\+\s*or\s*-", "operator", 0),
            (r"(?i)^\s*module\s+\S+\s+will be called.*$", "card", 0),
            (r"(?i)^[\s*]*program:\s+\S+", "card", 0),
            (r"(?i)^.*\b(version):\s+\S+.*$", "section", 0),
            (r"(?i)^\s*(generation\s+k-effective|generation\s+average|no\. of initial|generations\s+average|skipped\s+k-effective).*$", "option", 0),
            (r"(?i)^.*final results table.*$", "title", 0),
            (r"(?i)^.*best estimate system k-eff.*$", "title", 0),
            (r"(?i)^.*(lifetime\s*=|nu bar\s*=|energy\(ev\) of the average|system mean free path).*$", "type", 0),
            (r"(?i)^.*(time\s*=.*burnup\s*=.*transport k=).*$", "title", 0),
            (r"(?i)^\s*k-eff\s*=.*$", "title", 0),
            (r"(?i)^\s*lambda\s+\S+.*$", "title", 0),
            (r"(?i)^\s*infinite neutron multiplication.*$", "title", 0),
            (r"(?i)\btest\s+\d:.*\|\s*test\s+\d:\s*passed", "type", 0),
            (r"(?i)\btest\s+\d:.*\|\s*test\s+\d:\s*failed", "nuclide", 0),
            (r"(?i)^.*(satisfies the chi\*\*2).*$", "type", 0),
            (r"(?i)^.*(fails the chi\*\*2|source convergence tests failed).*$", "nuclide", 0),
            (r"(?i)^.*(\*{3,}\s*warning\s*\*{3,}|^\s*warning:|\*\*\* warning!).*$", "nuclide", 0),
            (r"(?i)^.*(\*{3,}\s*error\s*\*{3,}|^\s*error:|parse error|terminated due to errors|fatal error).*$", "error", 0),
            (r"(?i)^.*(congratulations!|scale is finished|\bfinished\. used\b|completion code 0).*$", "section", 0),
            (r"(?i)^.*\bfailed\. used\b.*$", "error", 0),
            (r"(?i)^\s*(sequence|xsproc)\b.*$", "comment", 0),
        ]


class ScaleOutput(OutputLanguage):
    id = "scale_out"
    name = "SCALE output"
    extensions = (".out",)
    word_pattern = re.compile(r"\S+")
    highlighter_class = ScaleOutHighlighter
    reference = SCALE_OUT_REF

    def detect(self, path, text):
        head = text[:12000].lower()
        if ("oak ridge national laboratory" in head and "scale" in head) or \
                re.search(r"module\s+\S+\s+will be called", head) or "program verification information" in head:
            return 80
        if re.search(r"(?i)best estimate system k-eff|scale is finished on", text[-20000:]):
            return 70
        return 0

    def lookup(self, doc, line, col):
        R = self.reference
        text = doc.findBlockByNumber(line).text()
        low = text.lower()
        if "best estimate system k-eff" in low:
            m = scale_out.PM.search(low)
            ctx = None
            if m:
                v, sd = float(m.group(1)), float(m.group(2))
                ctx = f"k-eff = <b>{v:.5f} ± {sd * 1e5:.0f} pcm</b> (1σ); 95 % ≈ ±{1.96 * sd * 1e5:.0f} pcm"
            return Lookup(R["final results table"], context_html=ctx)
        if "final results table" in low or "chi**2" in low or "energy of average lethargy" in low:
            return Lookup(R["final results table"])
        if "lifetime" in low or "generation time" in low or "nu bar" in low:
            return Lookup(R["lifetime"])
        if re.search(r"test\s+\d:", low) or "shannon" in low:
            return Lookup(R["shannon"])
        if "message number" in low or re.search(r"\*{3,}\s*(warning|error)", low) or low.strip().startswith(("error:", "warning:")):
            nxt = doc.findBlockByNumber(line + 1).text().strip() if "follows" in low else ""
            return Lookup(R["message"], context_html=html.escape(nxt) if nxt else None)
        m = re.search(r"time\s*=\s*(\S+)\s*days.*?burnup\s*=\s*(\S+)\s*gwd/mtihm.*?transport k\s*=\s*(\S+)", low)
        if m:
            return Lookup(R["triton"], context_html=f"t = <b>{m.group(1)} d</b>, burnup <b>{m.group(2)} GWd/MTIHM</b>, "
                                                     f"k = <b>{m.group(3)}</b>")
        if re.match(r"\s*k-eff\s*=", low):
            return Lookup(R["newt k"])
        if re.match(r"\s*lambda\s+", low):
            return Lookup(R["lambda"])
        if "four-factor" in low or "infinite neutron multiplication" in low:
            return Lookup(R["four factor"])
        if re.search(r"program:\s+\S+", low) or "program verification" in low:
            return Lookup(R["program"])
        if re.search(r"finished\. used|failed\. used|scale is finished", low):
            return Lookup(R["finished"])
        # generation / skipped table rows
        toks = low.split()
        if toks and toks[0].isdigit():
            hdr = self._header_above(doc, line)
            if hdr == "gen" and len(toks) >= 4:
                try:
                    k, avg, dev = float(toks[1]), float(toks[2]), float(toks[3])
                    return Lookup(R["generation table"],
                                  context_html=f"generation <b>{toks[0]}</b>: k = {k:.5f}; running average "
                                               f"<b>{avg:.5f} ± {dev * 1e5:.0f} pcm</b>")
                except ValueError:
                    pass
            if hdr == "skip" and "or" in toks:
                return Lookup(R["skipped table"], context_html=f"skipping <b>{toks[0]}</b> generations: "
                                                                f"k = <b>{toks[1]}</b> ± {toks[4] if len(toks) > 4 else '?'}")
        # concentration table row: name followed by numbers, header of times above
        row = text.replace("|", " ").split()
        if len(row) >= 3 and not re.fullmatch(NUMRX.replace("(?<![\\w.])", "").replace("(?![\\w.])", ""), row[0]):
            times = self._times_above(doc, line)
            if times and len(times) == len(row) - 1:
                col_i = self._col_index(text, col)
                if col_i and 1 <= col_i <= len(times):
                    return Lookup(R["concentration table"],
                                  context_html=f"<b>{html.escape(row[0])}</b> at <b>{html.escape(times[col_i - 1])}</b> = "
                                               f"{html.escape(row[col_i])}")
                return Lookup(R["concentration table"], context_html=f"<b>{html.escape(row[0])}</b>")
        return None

    @staticmethod
    def _col_index(text, col):
        k = -1
        for m in re.finditer(r"[^\s|]+", text):
            k += 1
            if m.start() <= col <= m.end():
                return k
        return None

    def _header_above(self, doc, line):
        for k in range(line - 1, max(-1, line - 400), -1):
            t = doc.findBlockByNumber(k).text().lower()
            if re.search(r"^\s*generation\s+k-effective", t):
                return "gen"
            if "skipped" in t and "k-effective" in t:
                return "skip"
            if t.strip() and not t.strip()[0].isdigit() and not t.strip().startswith("1"):
                return None
        return None

    def _times_above(self, doc, line):
        for k in range(line - 1, max(-1, line - 3000), -1):
            t = doc.findBlockByNumber(k).text()
            toks = t.replace("|", " ").split()
            if not toks or set("".join(toks)) <= set("-+="):
                continue
            cand = toks[1:] if toks and not scale_out._is_time_header(toks) else toks
            if cand and scale_out._is_time_header(cand) and len(cand) >= 1:
                return cand
            if len(toks) >= 2 and re.fullmatch(r"[-+.\deE]+", toks[1]):
                continue          # another data row
            return None
        return None

    @cached_symbols
    def symbols(self, text):
        info = scale_out.parse(text)
        out = []
        for c in info["cases"]:
            out.append(Symbol(c.seq, "sequences", c.line, detail=c.title))
            for k in c.keno:
                if "final_line" in k:
                    out.append(Symbol("final results table", "results", k["final_line"]))
            for t in c.triton:
                out.append(Symbol(f"t={t[0]:g} d  k={t[2]:.4f}", "depletion steps", t[3]))
        for p, v, l in info["programs"]:
            out.append(Symbol(p, "programs", l, detail=v))
        for t in info["tables"]:
            out.append(Symbol(t["title"][:60], "tables", t["line"]))
        for w, l in info["errors"][:200]:
            out.append(Symbol(w[:70], "errors", l))
        for w, l in info["warnings"][:200]:
            out.append(Symbol(w[:70], "warnings", l))
        return out

    def definition(self, doc, line, col):
        return None

    def completions(self):
        return []

    def inspect(self, text, path):
        return scale_out.inspect(text, path)

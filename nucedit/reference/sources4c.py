"""SOURCES-4C tape1 reference and positional parser.

Based on the input description in LA-UR-02-1839 (SOURCES 4C manual,
Section IV). tape1 is positional: the meaning of a line depends on
its position and on earlier values (idd, id, nz, nng, nq, nt ...), so
the parser walks the file and labels every line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from nucedit.reference import build, card

MAN = "https://www.osti.gov/biblio/976142"  # SOURCES 4C (LA-UR-02-1839) record

NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eEdD][-+]?\d+)?")

IDD = {1: "homogeneous mixture", 2: "two-region interface", 3: "alpha beam", 4: "three-region interface"}


@dataclass
class CardLine:
    key: str           # DESCR key
    line: int
    card: str          # e.g. "7.2"
    label: str         # short label for inlay hints
    variables: list    # variable names, positional
    help: str          # explanation
    values: list = field(default_factory=list)


def _vars(*names):
    return list(names)


DESCR = {
    "title": ("Title", ["title"], "Problem title (up to 77 characters)."),
    "idd": ("idd id erg", ["idd", "id", "erg"],
            "idd: problem type (1 homogeneous, 2 interface, 3 beam, 4 three-region). "
            "id: 1 = source magnitudes only, 2 = magnitudes and spectra. "
            "erg: spectrum bin ordering in output (positive ascending, negative descending)."),
    "nz": ("nz isg", ["nz", "isg"],
           "nz: number of elemental constituents for stopping power (0–20). "
           "isg: stopping cross sections, 0 = solid, 1 = gas."),
    "jzm": ("jzm azm", ["jzm", "azm"], "Atomic number Z and atom fraction of an element in the mixture."),
    "nng": ("nng enmax enmin", ["nng", "enmax", "enmin"],
            "Neutron energy groups (only when id = 2). nng > 0: nng linear groups between enmin and enmax (MeV), "
            "max 750. nng < 0: |nng| explicit group boundaries follow, in descending order."),
    "enb": ("energy bounds", ["e"], "Explicit neutron energy group boundaries (MeV), descending; free format over one or more lines."),
    "nq": ("nq", ["nq"], "Number of source (α-emitting / SF) nuclides (1–300)."),
    "jq": ("jq aq", ["jq", "aq"],
           "Source nuclide ZAID (ZZAAAS, e.g. 942390 = Pu-239, 952421 = Am-242m) and its atom density (atoms/cm³). "
           "For interface problems aq is the fraction of source-side atoms."),
    "nt": ("nt nag", ["nt", "nag"], "nt: number of (α,n) target nuclides (1–20). nag: number of α energy groups (1–4000; 4000 recommended)."),
    "idt": ("idt at", ["idt", "at"],
            "Target nuclide ZAID (e.g. 40090 = Be-9, 80170 = O-17, 80180 = O-18, 50100 = B-10) and its atom fraction. "
            "The fraction is relative to all atoms in the mixture (e.g. O-17 in UO2: 0.00038 × 0.667 ≈ 0.000253). "
            "Targets must be listed in increasing ZAID order."),
    # interface
    "nzq": ("nzq isgq eamax eamin", ["nzq", "isgq", "eamax", "eamin"],
            "Source side: number of elements (0–20), stopping type (0 solid, 1 gas), max/min α energy (MeV)."),
    "jzq": ("jzq azq", ["jzq", "azq"], "Source-side element Z and atom fraction."),
    "naq": ("naq", ["naq"], "Number of α energy groups at the interface (1–4000)."),
    "title2": ("Title (target side)", ["title"], "Target-region title (up to 77 characters)."),
    "nzt": ("nzt isgt", ["nzt", "isgt"], "Target side: number of elements (0–20) and stopping type (0 solid, 1 gas)."),
    "jzt": ("jzt azt", ["jzt", "azt"], "Target-side element Z and atom fraction."),
    # beam
    "ebeam": ("ebeam", ["ebeam"], "Energy of the incident α beam (MeV)."),
    # three-region
    "nag4": ("nag eamax eamin", ["nag", "eamax", "eamin"], "α energy groups and max/min α energy (MeV)."),
    "neg": ("neg", ["neg"], "Number of α angular groups (1–4000)."),
    "titleA": ("Title (region A)", ["title"], "Region A (source) title."),
    "nza": ("nza isga", ["nza", "isga"], "Region A elements and stopping type."),
    "jza": ("jza aza", ["jza", "aza"], "Region A element Z and atom fraction."),
    "titleB": ("Title (region B)", ["title"], "Region B (thin intermediate target) title."),
    "nzb": ("nzb isgb anumb t", ["nzb", "isgb", "anumb", "t"],
            "Region B elements, stopping type, atomic number density (atoms/b·cm) and thickness (cm)."),
    "jzb": ("jzb azb", ["jzb", "azb"], "Region B element Z and atom fraction."),
    "ntb": ("ntb", ["ntb"], "Number of target nuclides in region B."),
    "idb": ("idb atb", ["idb", "atb"], "Region B target ZAID and atom fraction."),
    "titleC": ("Title (region C)", ["title"], "Region C (target) title."),
    "nzc": ("nzc isgc", ["nzc", "isgc"], "Region C elements and stopping type."),
    "jzc": ("jzc azc", ["jzc", "azc"], "Region C element Z and atom fraction."),
    "ntc": ("ntc", ["ntc"], "Number of target nuclides in region C."),
    "idc": ("idc atc", ["idc", "atc"], "Region C target ZAID and atom fraction."),
}


def _nums(text: str) -> list[float]:
    out = []
    for m in NUM.finditer(text.replace("d", "e").replace("D", "e")):
        try:
            out.append(float(m.group(0)))
        except ValueError:
            pass
    return out


def parse(lines: list[str]) -> dict[int, CardLine]:
    """Label tape1 lines. Returns {line_index: CardLine}. Best-effort: stops on malformed input."""
    out: dict[int, CardLine] = {}
    i = 0
    n = len(lines)

    def skip_blank():
        nonlocal i
        while i < n and not lines[i].strip():
            i += 1

    def take(key, cardno, extra=""):
        nonlocal i
        skip_blank()
        if i >= n:
            raise StopIteration
        label, vars_, help_ = DESCR[key]
        vals = _nums(lines[i]) if not key.startswith("title") else []
        out[i] = CardLine(key, i, cardno, f"card {cardno}: {label}{extra}", vars_, help_, vals)
        i += 1
        return vals

    def ival(vals, k, default=0):
        try:
            return int(round(vals[k]))
        except IndexError:
            return default

    def take_bounds(count, cardno):
        nonlocal i
        got = 0
        k = 1
        while got < count:
            skip_blank()
            if i >= n:
                raise StopIteration
            vals = _nums(lines[i])
            label, vars_, help_ = DESCR["enb"]
            out[i] = CardLine("enb", i, f"{cardno}.{k}", f"card {cardno}.{k}: energy bounds", vars_, help_, vals)
            got += max(1, len(vals))
            i += 1
            k += 1

    def repeated(key, count, cardno):
        for k in range(1, count + 1):
            take(key, f"{cardno}.{k}", f" ({k}/{count})")

    try:
        take("title", "1")
        v = take("idd", "2")
        idd, idq = ival(v, 0, 1), ival(v, 1, 1)
        if idd in (1, 3):
            v = take("nz", "3")
            repeated("jzm", ival(v, 0), "4")
            if idq == 2:
                v = take("nng", "5")
                nng = ival(v, 0)
                if nng < 0:
                    take_bounds(-nng, "5")
            if idd == 1:
                v = take("nq", "6")
                repeated("jq", ival(v, 0), "7")
                v = take("nt", "8")
                repeated("idt", ival(v, 0), "9")
            else:
                take("ebeam", "6")
                v = take("nt", "7")
                repeated("idt", ival(v, 0), "8")
        elif idd == 2:
            v = take("nzq", "3")
            repeated("jzq", ival(v, 0), "4")
            take("naq", "5")
            v = take("nq", "6")
            repeated("jq", ival(v, 0), "7")
            take("title2", "8")
            v = take("nzt", "9")
            repeated("jzt", ival(v, 0), "10")
            if idq == 2:
                v = take("nng", "11")
                nng = ival(v, 0)
                if nng < 0:
                    take_bounds(-nng, "11")
            v = take("nt", "12")
            repeated("idt", ival(v, 0), "13")
        elif idd == 4:
            take("nag4", "3")
            if idq == 2:
                v = take("nng", "4")
                nng = ival(v, 0)
                if nng < 0:
                    take_bounds(-nng, "4")
            take("neg", "5")
            take("titleA", "6")
            v = take("nza", "7")
            repeated("jza", ival(v, 0), "8")
            v = take("nq", "9")
            repeated("jq", ival(v, 0), "10")
            take("titleB", "11")
            v = take("nzb", "12")
            repeated("jzb", ival(v, 0), "13")
            v = take("ntb", "14")
            repeated("idb", ival(v, 0), "15")
            take("titleC", "16")
            v = take("nzc", "17")
            repeated("jzc", ival(v, 0), "18")
            v = take("ntc", "19")
            repeated("idc", ival(v, 0), "20")
    except StopIteration:
        pass
    return out


def zaid_name(z: int) -> str:
    """942390 -> Pu-239, 952421 -> Am-242m (SOURCES ZZAAAS format)."""
    from nucedit.reference.elements import SYMBOLS
    s = z % 10
    a = (z // 10) % 1000
    zz = z // 10000
    sym = SYMBOLS[zz] if 0 < zz < len(SYMBOLS) else f"Z{zz}"
    return f"{sym}-{a}{'m' if s else ''}"


# Static reference entries (for the reference panel search)
CARDS = [card(f"card {k}", v[0], " ".join(v[1]), v[2], url=MAN) for k, v in DESCR.items()]
CARDS.append(card("tape1", "SOURCES-4C input file (tape1)",
                  "1  title\n2  idd id erg\n3  nz isg\n4.x  jzm azm\n5  nng enmax enmin   (id=2 only)\n"
                  "6  nq\n7.x  jq aq\n8  nt nag\n9.x  idt at",
                  "Positional free-format input. Layout shown is for idd = 1 (homogeneous); "
                  "interface (2), beam (3) and three-region (4) problems differ — the editor labels every line.",
                  description="Each card and subcard starts a new line. ZAIDs use ZZAAAS (Z, A, isomeric state). "
                              "Run with tape1 in the working directory; outputs go to tape6 (summary), "
                              "tape7 (spectra) etc. Hover any line to see its card meaning.",
                  example="""Example: UO2 3 wt% (magnitudes only)
1 1 1
2 0
8 0.6666667
92 0.3333333
2
922350 6.77e+20
922380 2.16e+22
2 4000
80170 0.000253
80180 0.001333""", url=MAN))
REFERENCE = build(CARDS)

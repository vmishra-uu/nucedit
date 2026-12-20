"""Material library and composition generator.

Natural isotopic abundances are IUPAC representative values (atom
fractions). Material compositions come from NIST / PNNL-15870 Rev.1 where
noted; others are nominal (specification mid-points) and are flagged.
Densities are room-temperature values unless stated, so adjust them for
operating conditions.

Isotope masses: exact values for the light/actinide nuclides that matter
for fractions; other isotopes use A (error < 0.1 % on fractions).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from nucedit.reference.elements import SYMBOLS

Z_OF = {s: z for z, s in enumerate(SYMBOLS)}

# Z -> [(A, atom fraction)]
ABUNDANCE = {
    1: [(1, 0.999885), (2, 0.000115)],
    2: [(3, 1.34e-6), (4, 0.99999866)],
    3: [(6, 0.0759), (7, 0.9241)],
    4: [(9, 1.0)],
    5: [(10, 0.199), (11, 0.801)],
    6: [(12, 0.9893), (13, 0.0107)],
    7: [(14, 0.99636), (15, 0.00364)],
    8: [(16, 0.99757), (17, 0.00038), (18, 0.00205)],
    9: [(19, 1.0)],
    11: [(23, 1.0)],
    12: [(24, 0.7899), (25, 0.1000), (26, 0.1101)],
    13: [(27, 1.0)],
    14: [(28, 0.92223), (29, 0.04685), (30, 0.03092)],
    15: [(31, 1.0)],
    16: [(32, 0.9499), (33, 0.0075), (34, 0.0425), (36, 0.0001)],
    18: [(36, 0.003336), (38, 0.000629), (40, 0.996035)],
    19: [(39, 0.932581), (40, 0.000117), (41, 0.067302)],
    20: [(40, 0.96941), (42, 0.00647), (43, 0.00135), (44, 0.02086), (46, 0.00004), (48, 0.00187)],
    24: [(50, 0.04345), (52, 0.83789), (53, 0.09501), (54, 0.02365)],
    25: [(55, 1.0)],
    26: [(54, 0.05845), (56, 0.91754), (57, 0.02119), (58, 0.00282)],
    28: [(58, 0.680769), (60, 0.262231), (61, 0.011399), (62, 0.036345), (64, 0.009256)],
    29: [(63, 0.6915), (65, 0.3085)],
    40: [(90, 0.5145), (91, 0.1122), (92, 0.1715), (94, 0.1738), (96, 0.0280)],
    42: [(92, 0.1453), (94, 0.0915), (95, 0.1584), (96, 0.1667), (97, 0.0960), (98, 0.2439), (100, 0.0982)],
    47: [(107, 0.51839), (109, 0.48161)],
    48: [(106, 0.0125), (108, 0.0089), (110, 0.1249), (111, 0.1280), (112, 0.2413), (113, 0.1222),
         (114, 0.2873), (116, 0.0749)],
    49: [(113, 0.0429), (115, 0.9571)],
    50: [(112, 0.0097), (114, 0.0066), (115, 0.0034), (116, 0.1454), (117, 0.0768), (118, 0.2422),
         (119, 0.0859), (120, 0.3258), (122, 0.0463), (124, 0.0579)],
    74: [(180, 0.0012), (182, 0.2650), (183, 0.1431), (184, 0.3064), (186, 0.2843)],
    82: [(204, 0.014), (206, 0.241), (207, 0.221), (208, 0.524)],
    83: [(209, 1.0)],
    92: [(234, 0.000054), (235, 0.007204), (238, 0.992742)],
}

EXACT_MASS = {
    (1, 1): 1.007825, (1, 2): 2.014102, (2, 3): 3.016029, (2, 4): 4.002603, (3, 6): 6.015123,
    (3, 7): 7.016003, (4, 9): 9.012183, (5, 10): 10.012937, (5, 11): 11.009305, (6, 12): 12.0,
    (6, 13): 13.003355, (7, 14): 14.003074, (7, 15): 15.000109, (8, 16): 15.994915,
    (8, 17): 16.999132, (8, 18): 17.999160, (9, 19): 18.998403,
    (92, 234): 234.040952, (92, 235): 235.043930, (92, 236): 236.045568, (92, 238): 238.050788,
}


def iso_mass(z: int, a: int) -> float:
    return EXACT_MASS.get((z, a), float(a))


@dataclass
class MaterialDef:
    key: str                     # short id used as default name
    name: str                    # display name
    density: float               # g/cm3
    formula: dict = field(default_factory=dict)   # element -> atoms per formula unit
    mass_fractions: dict = field(default_factory=dict)  # element -> mass fraction
    enrich: Optional[tuple] = None  # (element, label, default, kind) kind: "U235wt" | "B10at" | "Li7at"
    sab: Optional[str] = None       # thermal scattering family: water, heavywater, graphite, poly, be, beo
    sab_element: str = "H"
    source: str = ""
    category: str = ""


MATERIALS = [
    # --- fuels
    MaterialDef("uo2", "UO2 fuel", 10.40, formula={"U": 1, "O": 2},
                enrich=("U", "U-235 enrichment (wt%)", 4.5, "U235wt"),
                source="stoichiometric; 10.40 g/cm³ ≈ 95 % TD (TD 10.96)", category="fuel"),
    MaterialDef("un", "UN fuel", 13.6, formula={"U": 1, "N": 1},
                enrich=("U", "U-235 enrichment (wt%)", 19.75, "U235wt"),
                source="stoichiometric; ≈ 95 % of TD 14.3 g/cm³; N-15 enrichment not applied", category="fuel"),
    MaterialDef("uco", "UCO kernel (TRISO)", 11.0, formula={"U": 1, "C": 0.5, "O": 1.5},
                enrich=("U", "U-235 enrichment (wt%)", 15.5, "U235wt"),
                source="UC0.5O1.5 nominal kernel; density typical of AGR kernels (~11 g/cm³)", category="fuel"),
    MaterialDef("umetal", "Uranium metal", 19.05, formula={"U": 1},
                enrich=("U", "U-235 enrichment (wt%)", 0.711, "U235wt"), category="fuel"),
    MaterialDef("uzr", "U-10Zr metallic fuel", 15.8, mass_fractions={"U": 0.90, "Zr": 0.10},
                enrich=("U", "U-235 enrichment (wt%)", 19.75, "U235wt"),
                source="nominal 10 wt% Zr; as-fabricated density ~15.8 g/cm³", category="fuel"),
    # --- TRISO layers / graphite
    MaterialDef("buffer", "TRISO buffer carbon", 1.05, formula={"C": 1}, sab="graphite",
                sab_element="C", category="TRISO"),
    MaterialDef("pyc", "Pyrolytic carbon (IPyC/OPyC)", 1.90, formula={"C": 1}, sab="graphite",
                sab_element="C", category="TRISO"),
    MaterialDef("sic", "Silicon carbide", 3.18, formula={"Si": 1, "C": 1}, category="TRISO"),
    MaterialDef("graphite", "Nuclear graphite", 1.75, formula={"C": 1}, sab="graphite", sab_element="C",
                source="typical reactor-grade bulk density 1.7–1.8 g/cm³", category="moderator"),
    # --- moderators / coolants
    MaterialDef("water", "Light water", 0.998, formula={"H": 2, "O": 1}, sab="water",
                source="20 °C; use ~0.70–0.74 g/cm³ for PWR conditions", category="moderator"),
    MaterialDef("d2o", "Heavy water", 1.105, formula={"H2": 2, "O": 1}, sab="heavywater", sab_element="H2",
                source="pure D2O at 20 °C", category="moderator"),
    MaterialDef("poly", "Polyethylene (CH2)n", 0.94, formula={"C": 1, "H": 2}, sab="poly", category="shielding"),
    MaterialDef("be", "Beryllium metal", 1.848, formula={"Be": 1}, sab="be", sab_element="Be", category="moderator"),
    MaterialDef("beo", "Beryllium oxide", 3.01, formula={"Be": 1, "O": 1}, sab="beo", sab_element="Be",
                category="moderator"),
    MaterialDef("na", "Sodium (liquid, ~400 °C)", 0.857, formula={"Na": 1},
                source="density at ~400 °C — adjust to temperature", category="coolant"),
    MaterialDef("lbe", "Lead-bismuth eutectic", 10.5, mass_fractions={"Pb": 0.445, "Bi": 0.555},
                source="44.5/55.5 wt%; density ~10.5 g/cm³ near 400 °C — adjust", category="coolant"),
    MaterialDef("pb", "Lead", 11.34, formula={"Pb": 1}, category="coolant"),
    MaterialDef("flibe", "FLiBe (2LiF-BeF2)", 1.94, formula={"Li": 2, "Be": 1, "F": 4},
                enrich=("Li", "Li-7 enrichment (at%)", 99.995, "Li7at"),
                source="density ~1.94 g/cm³ at ~700 °C — adjust", category="coolant"),
    MaterialDef("he", "Helium gas (STP)", 1.786e-4, formula={"He": 1},
                source="0 °C, 1 atm — scale for pressure/temperature", category="coolant"),
    # --- structural
    MaterialDef("zirc4", "Zircaloy-4", 6.56,
                mass_fractions={"Zr": 0.9812, "Sn": 0.0145, "Fe": 0.0021, "Cr": 0.0010, "O": 0.0012},
                source="nominal (ASTM B350 mid-range: Sn 1.45, Fe 0.21, Cr 0.10, O 0.12 wt%)", category="structural"),
    MaterialDef("zr", "Zirconium metal", 6.52, formula={"Zr": 1}, category="structural"),
    MaterialDef("ss304", "Stainless steel 304", 8.00,
                mass_fractions={"C": 0.0004, "Si": 0.005, "P": 0.00023, "S": 0.00015, "Cr": 0.19,
                                "Mn": 0.01, "Fe": 0.70173, "Ni": 0.0925},
                source="PNNL-15870 Rev.1", category="structural"),
    MaterialDef("ss316", "Stainless steel 316", 8.00,
                mass_fractions={"C": 0.0008, "Si": 0.0075, "Mn": 0.02, "Cr": 0.17, "Ni": 0.12, "Mo": 0.025,
                                "Fe": 0.6567},
                source="nominal (ASTM A240 mid/max values; P, S omitted)", category="structural"),
    MaterialDef("al", "Aluminium", 2.699, formula={"Al": 1}, category="structural"),
    MaterialDef("fe", "Iron", 7.874, formula={"Fe": 1}, category="structural"),
    MaterialDef("cu", "Copper", 8.96, formula={"Cu": 1}, category="structural"),
    MaterialDef("w", "Tungsten", 19.3, formula={"W": 1}, category="shielding"),
    # --- absorbers / shielding
    MaterialDef("b4c", "Boron carbide", 2.52, formula={"B": 4, "C": 1},
                enrich=("B", "B-10 enrichment (at%)", 19.9, "B10at"), category="absorber"),
    MaterialDef("aic", "Ag-In-Cd (80/15/5)", 10.17, mass_fractions={"Ag": 0.80, "In": 0.15, "Cd": 0.05},
                category="absorber"),
    MaterialDef("concrete", "Concrete, Portland", 2.30,
                mass_fractions={"H": 0.010, "C": 0.001, "O": 0.529107, "Na": 0.016, "Mg": 0.002,
                                "Al": 0.033872, "Si": 0.337021, "K": 0.013, "Ca": 0.044, "Fe": 0.014},
                source="NIST / PNNL-15870 'Concrete, Portland'", category="shielding"),
    MaterialDef("air", "Air (dry, sea level)", 0.001205,
                mass_fractions={"C": 0.000124, "N": 0.755268, "O": 0.231781, "Ar": 0.012827},
                source="NIST", category="other"),
]
BY_KEY = {m.key: m for m in MATERIALS}

SAB = {  # family -> (serpent therm library placeholder, MCNP VII name, MCNP VIII name, OpenMC name)
    "water": ("lwj3.11t", "lwtr.20t", "h-h2o.40t", "c_H_in_H2O"),
    "heavywater": ("hwj3.11t", "hwtr.20t", "d-d2o.40t", "c_D_in_D2O"),
    "graphite": ("grj3.18t", "grph.20t", "grph30.40t", "c_Graphite"),
    "poly": ("poj3.11t", "poly.20t", "h-poly.40t", "c_H_in_CH2"),
    "be": ("bej3.11t", "be.20t", "be-met.40t", "c_Be"),
    "beo": ("beoj3.11t", "beo.20t", "be-beo.40t", "c_Be_in_BeO"),
}


def _element_isotopes(sym: str, enrich: Optional[tuple], value: Optional[float]):
    """[(Z, A, atom fraction within element)] for an element symbol (H2 = deuterium)."""
    if sym == "H2":
        return [(1, 2, 1.0)]
    z = Z_OF[sym]
    if enrich and enrich[0] == sym and value is not None:
        kind = enrich[3]
        if kind == "U235wt":
            e = value / 100.0
            w234 = 0.0089 * e  # common U-234 rule of thumb
            wts = {234: w234, 235: e, 238: max(0.0, 1.0 - e - w234)}
            at = {a: w / iso_mass(92, a) for a, w in wts.items()}
            s = sum(at.values())
            return [(92, a, v / s) for a, v in sorted(at.items()) if v > 0]
        if kind == "B10at":
            f = value / 100.0
            return [(5, 10, f), (5, 11, 1 - f)]
        if kind == "Li7at":
            f = value / 100.0
            return [(3, 6, 1 - f), (3, 7, f)]
    return [(z, a, f) for a, f in ABUNDANCE[z]]


def element_mass(isos) -> float:
    return sum(f * iso_mass(z, a) for z, a, f in isos)


def composition(m: MaterialDef, enrichment: Optional[float] = None):
    """Return (isotopes, kind) where isotopes = [(Z, A, mass_frac, atom_frac)]."""
    value = enrichment if enrichment is not None else (m.enrich[2] if m.enrich else None)
    rows = {}
    if m.formula:
        atoms = {}
        for el, n in m.formula.items():
            for z, a, f in _element_isotopes(el, m.enrich, value):
                atoms[(z, a)] = atoms.get((z, a), 0.0) + n * f
        tot_mass = sum(n * iso_mass(z, a) for (z, a), n in atoms.items())
        tot_at = sum(atoms.values())
        for (z, a), n in atoms.items():
            rows[(z, a)] = (n * iso_mass(z, a) / tot_mass, n / tot_at)
    else:
        moles = {}
        for el, w in m.mass_fractions.items():
            isos = _element_isotopes(el, m.enrich, value)
            M = element_mass(isos)
            for z, a, f in isos:
                wi = w * f * iso_mass(z, a) / M
                moles[(z, a)] = moles.get((z, a), 0.0) + wi / iso_mass(z, a)
        tot_w = sum(n * iso_mass(z, a) for (z, a), n in moles.items())
        tot_n = sum(moles.values())
        for (z, a), n in moles.items():
            rows[(z, a)] = (n * iso_mass(z, a) / tot_w, n / tot_n)
    out = [(z, a, w, x) for (z, a), (w, x) in rows.items()]
    out.sort(key=lambda r: (r[0], r[1]))
    return out


def adapt_to_library(isos, endf8: bool):
    """Fold isotopes that older (ENDF/B-VII) ACE libraries lack: O-18 -> O-16, C -> C-nat."""
    if endf8:
        return [(z, a, w, x) for z, a, w, x in isos]
    out = {}
    for z, a, w, x in isos:
        key = (z, a)
        if z == 8 and a == 18:
            key = (8, 16)
        if z == 6:
            key = (6, 0)
        pw, px = out.get(key, (0.0, 0.0))
        out[key] = (pw + w, px + x)
    return sorted([(z, a, w, x) for (z, a), (w, x) in out.items()], key=lambda r: (r[0], r[1]))


def guess_endf8(lib: str) -> bool:
    return lib.lower().strip(".") in ("00c", "01c", "02c", "10c", "11c")


def zaid(z, a, lib):
    return f"{z * 1000 + a}" + (f".{lib.strip('.')}" if lib else "")


_ASCII = {"°": " deg", "–": "-", "—": "-", "³": "3", "≈": "~", "α": "a", "β": "b", "·": "*"}


def ascii_only(text: str) -> str:
    """MCNP (and some Serpent builds) reject non-ASCII characters even in comments."""
    for k, v in _ASCII.items():
        text = text.replace(k, v)
    return text.encode("ascii", "replace").decode("ascii")


def _fmt(v):
    return f"{v:.6e}" if v < 1e-3 else f"{v:.7f}"


# --------------------------------------------------------------------------
# Renderers
# --------------------------------------------------------------------------

def render_serpent(m: MaterialDef, name: str, density: float, lib: str, enrichment=None,
                   endf8=False, use_mass=True, tmp: Optional[float] = None, burn=False) -> str:
    isos = adapt_to_library(composition(m, enrichment), endf8)
    opts = []
    if tmp:
        opts.append(f"tmp {tmp:g}")
    if burn:
        opts.append("burn 1")
    th = None
    if m.sab:
        th = f"{m.key}_th"
        za = {"H": 1001, "H2": 1002, "Be": 4009, "C": 6012 if endf8 else 6000}.get(m.sab_element, 1001)
        opts.append(f"moder {th} {za}")
    enr = f", {m.enrich[1].split('(')[0].strip()} {enrichment if enrichment is not None else m.enrich[2]:g}" if m.enrich else ""
    head = f"% {m.name}{enr} — {m.source or 'composition from NucEdit library'}"
    lines = [head, f"mat {name} {-density:.6g} {' '.join(opts)}".rstrip()]
    for z, a, w, x in isos:
        frac = -w if use_mass else x
        lines.append(f"  {zaid(z, a, lib):<12} {frac: .7e}")
    if th:
        lines.append(f"therm {th} {SAB[m.sab][0]}   % check S(a,b) library name in your xsdata")
    return ascii_only("\n".join(lines))


def render_mcnp(m: MaterialDef, number: int, density: float, lib: str, enrichment=None,
                endf8=False, use_mass=True) -> str:
    isos = adapt_to_library(composition(m, enrichment), endf8)
    enr = f", {m.enrich[1].split('(')[0].strip()} {enrichment if enrichment is not None else m.enrich[2]:g}" if m.enrich else ""
    lines = [f"c {m.name}{enr}, density {density:g} g/cm3 (cell card: -{density:g})"]
    if m.source:
        lines.append(ascii_only(f"c   {m.source}")[:80])
    cur = f"m{number}"
    for z, a, w, x in isos:
        frac = -w if use_mass else x
        item = f"{zaid(z, a, lib)} {frac:.6e}"
        if len(cur) + 2 + len(item) > 78:
            lines.append(cur)
            cur = "     " + item
        else:
            cur += "  " + item
    lines.append(cur)
    if m.sab:
        name = SAB[m.sab][2] if endf8 else SAB[m.sab][1]
        lines.append(f"mt{number} {name}   $ check S(a,b) table name for your library")
    return ascii_only("\n".join(lines))


def render_openmc(m: MaterialDef, var: str, density: float, enrichment=None, use_mass=False) -> str:
    value = enrichment if enrichment is not None else (m.enrich[2] if m.enrich else None)
    lines = [f"{var} = openmc.Material(name=\"{m.name}\")"]
    if m.formula:
        for el, n in m.formula.items():
            if el == "H2":
                lines.append(f"{var}.add_nuclide(\"H2\", {n})")
                continue
            extra = ""
            if m.enrich and m.enrich[0] == el:
                kind = m.enrich[3]
                if kind == "U235wt":
                    extra = f", enrichment={value:g}"
                elif kind == "B10at":
                    extra = f", enrichment={value:g}, enrichment_target=\"B10\", enrichment_type=\"ao\""
                elif kind == "Li7at":
                    extra = f", enrichment={value:g}, enrichment_target=\"Li7\", enrichment_type=\"ao\""
            lines.append(f"{var}.add_element(\"{el}\", {n}{extra})")
    else:
        for el, w in m.mass_fractions.items():
            extra = f", enrichment={value:g}" if (m.enrich and m.enrich[0] == el and m.enrich[3] == "U235wt") else ""
            lines.append(f"{var}.add_element(\"{el}\", {w}, percent_type=\"wo\"{extra})")
    lines.append(f"{var}.set_density(\"g/cm3\", {density:g})")
    if m.sab:
        lines.append(f"{var}.add_s_alpha_beta(\"{SAB[m.sab][3]}\")")
    return "\n".join(lines)


# SCALE names for nuclides with bound thermal-scattering data (SCALE 6.3 library tables); the rest use
# the plain nuclide name.  Water hydrogen is written as the standard composition 'h2o' instead.
SCALE_BOUND = {("graphite", 6): "c-graphite", ("poly", 1): "h-poly", ("beo", 4): "be-beo", ("beo", 8): "o16-beo",
               ("be", 4): "bebound"}
AVOGADRO_B = 0.602214076   # atoms·cm²/(mol·b) · 1e-24


def render_scale(m: MaterialDef, mix: int, density: float, temp: float = 293.0, enrichment=None,
                 endf8=False) -> str:
    """SCALE read comp lines: one 'NUCLIDE MIX 0 N TEMP end' line per nuclide (atoms/b·cm)."""
    isos = adapt_to_library(composition(m, enrichment), endf8)
    enr = f", {m.enrich[1].split('(')[0].strip()} {enrichment if enrichment is not None else m.enrich[2]:g}" if m.enrich else ""
    lines = [f"' {m.name}{enr}, {density:g} g/cm3, {temp:g} K" + (f" - {m.source}" if m.source else "")]
    if m.sab == "water" and set(m.formula or {}) <= {"H", "O"} and m.formula:
        lines.append(f"h2o {mix} den={density:.6g} 1 {temp:g} end")
        return ascii_only("\n".join(lines))
    tot_mass = sum(w for _, _, w, _ in isos) or 1.0
    for z, a, w, x in isos:
        name = SCALE_BOUND.get((m.sab, z)) if m.sab else None
        if not name:
            sym = SYMBOLS[z].lower() if z < len(SYMBOLS) else str(z)
            name = sym if a == 0 else f"{sym}-{a}"
        mass = iso_mass(z, a) if a else (12.011 if z == 6 else float(z) * 2)
        n = density * (w / tot_mass) / mass * AVOGADRO_B
        lines.append(f"{name:<11} {mix} 0 {n:.6e} {temp:g} end")
    if m.sab and m.sab not in ("graphite", "poly", "beo", "be"):
        lines.append(f"' check the thermal-scattering treatment for {m.sab} in your SCALE library")
    return ascii_only("\n".join(lines))

"""SCALE (6.1 and 6.3) input reference: sequences, libraries, data blocks, keywords.

Sources: SCALE 6.3 manual (scale-manual.ornl.gov), SCALE 6 / 6.1 manual (ORNL/TM-2005/39),
KENO-VI / KENO V.a shape tables, ORIGEN input command table, Polaris card table.
Version flags mark what the editor checks; entries without a flag are shared.
"""

from __future__ import annotations

from nucedit.reference import build, card

MANUAL = "https://scale-manual.ornl.gov/"
V61, V63 = "6.1", "6.3"
BOTH = (V61, V63)

# --------------------------------------------------------------------------
# Sequences / modules:  name -> (family, versions, title, description)
# family: classic (read ... end blocks, ' comments), origen (DDL, % comments),
#         polaris (card input, % comments), fido (ORIGEN-S $$/** arrays), shell
# --------------------------------------------------------------------------
SEQUENCES = {
    "csas5": ("classic", BOTH, "CSAS5 – criticality with KENO V.a",
              "XSProc cross-section processing followed by KENO V.a (MG or CE)."),
    "csas6": ("classic", BOTH, "CSAS6 – criticality with KENO-VI",
              "XSProc cross-section processing followed by KENO-VI (MG or CE)."),
    "csas1": ("classic", BOTH, "CSAS1 – 1-D criticality with XSDRNPM",
              "Cross-section processing and a 1-D XSDRNPM eigenvalue calculation."),
    "csas25": ("classic", (V61,), "CSAS25 (old name of CSAS5)",
               "SCALE 5 name of the KENO V.a sequence; use =csas5."),
    "csas26": ("classic", (V61,), "CSAS26 (old name of CSAS6)",
               "SCALE 5 name of the KENO-VI sequence; use =csas6."),
    "csas5-shift": ("classic", (V63,), "CSAS5-Shift – KENO V.a geometry, Shift solver",
                    "KENO V.a input solved with the Shift Monte Carlo code (SCALE 6.3)."),
    "csas6-shift": ("classic", (V63,), "CSAS6-Shift – KENO-VI geometry, Shift solver",
                    "KENO-VI input solved with the Shift Monte Carlo code (SCALE 6.3)."),
    "t-xsdrn": ("classic", BOTH, "TRITON T-XSDRN – 1-D transport", "TRITON 1-D XSDRNPM transport (no depletion)."),
    "t-newt": ("classic", BOTH, "TRITON T-NEWT – 2-D transport", "TRITON 2-D NEWT transport (no depletion)."),
    "t-depl": ("classic", BOTH, "TRITON T-DEPL – 2-D depletion",
               "XSProc + NEWT + ORIGEN (+ OPUS) depletion. Output: .out, .f71, .f33, .t16."),
    "t-depl-1d": ("classic", BOTH, "TRITON T-DEPL-1D – 1-D depletion", "XSDRNPM transport coupled with ORIGEN."),
    "t5-depl": ("classic", BOTH, "TRITON T5-DEPL – 3-D depletion with KENO V.a", "KENO V.a transport coupled with ORIGEN."),
    "t6-depl": ("classic", BOTH, "TRITON T6-DEPL – 3-D depletion with KENO-VI", "KENO-VI transport coupled with ORIGEN."),
    "t5-depl-shift": ("classic", (V63,), "TRITON T5-DEPL-SHIFT", "Shift (KENO V.a geometry) coupled with ORIGEN, CE mode."),
    "t6-depl-shift": ("classic", (V63,), "TRITON T6-DEPL-SHIFT", "Shift (KENO-VI geometry) coupled with ORIGEN, CE mode."),
    "polaris": ("polaris", (V63,), "Polaris – 2-D LWR lattice physics",
                "Card-based lattice input (introduced in SCALE 6.2). Comments start with %."),
    "polaris_6.2": ("polaris", (V63,), "Polaris (SCALE 6.2 input format)",
                    "In SCALE 6.3, =polaris_6.2 selects the old 6.2 card format."),
    "polaris_6.3": ("polaris", (V63,), "Polaris (6.3 cards in SCALE 6.2.x)",
                    "Activated the new cards in SCALE 6.2.2/6.2.3; in 6.3 they are the default."),
    "origen": ("origen", (V63,), "ORIGEN – depletion / decay (block input)",
               "SCALE 6.2+ ORIGEN input: case(){ lib{} mat{} time{} power=[] print{} save{} } blocks, % comments. "
               "In SCALE 6.1, ORIGEN-S used FIDO array input (#origens / =origens)."),
    "origami": ("origen", (V63,), "ORIGAMI – assembly isotopics with ORIGEN", "Block input, % comments (SCALE 6.2+)."),
    "origens": ("fido", (V61,), "ORIGEN-S (SCALE 6.1)",
                "FIDO-style array input: n$$ integer arrays, n** real arrays, each block ended with t."),
    "arp": ("fido", (V61,), "ARP – ORIGEN-ARP cross-section interpolation (SCALE 6.1)",
            "Interpolates ORIGEN-S libraries for enrichment/burnup/moderator density; followed by #origens input."),
    "opus": ("fido", BOTH, "OPUS – ORIGEN output post-processor", "Tables and plot files from ORIGEN results."),
    "couple": ("fido", BOTH, "COUPLE – ORIGEN library update", "Updates ORIGEN libraries with problem-dependent cross sections."),
    "mavric": ("classic", BOTH, "MAVRIC – shielding with CADIS (Monaco)",
               "Denovo adjoint + importance map + Monaco fixed-source Monte Carlo."),
    "monaco": ("classic", BOTH, "Monaco – fixed-source Monte Carlo shielding", ""),
    "tsunami-1d": ("classic", BOTH, "TSUNAMI-1D – 1-D sensitivity/uncertainty", ""),
    "tsunami-3d-k5": ("classic", BOTH, "TSUNAMI-3D-K5 – sensitivities with KENO V.a", ""),
    "tsunami-3d-k6": ("classic", BOTH, "TSUNAMI-3D-K6 – sensitivities with KENO-VI", ""),
    "tsunami-2d": ("classic", (V63,), "TSUNAMI-2D – sensitivities with NEWT", ""),
    "tsunami-ip": ("classic", BOTH, "TSUNAMI-IP – similarity indices", ""),
    "tsurfer": ("classic", BOTH, "TSURFER – data adjustment / bias estimation", ""),
    "tsar": ("classic", BOTH, "TSAR – reactivity sensitivities", ""),
    "sampler": ("classic", (V63,), "Sampler – stochastic uncertainty quantification",
                "Runs perturbed copies of embedded SCALE cases (SCALE 6.2+)."),
    "xsdrnpm": ("classic", BOTH, "XSDRNPM (stand-alone)", ""),
    "newt": ("classic", BOTH, "NEWT (stand-alone)", ""),
    "kenova": ("classic", BOTH, "KENO V.a (stand-alone)", ""),
    "kenovi": ("classic", BOTH, "KENO-VI (stand-alone)", ""),
    "shell": ("shell", BOTH, "Shell commands", "Commands run by the SCALE driver until 'end'."),
}

# --------------------------------------------------------------------------
# Cross-section libraries: name -> (versions, groups, data, note)
# 6.3 entries: SCALE 6.3 manual Table 10.1.5.  6.1 entries: SCALE 6 / 6.1 manual and primers.
# --------------------------------------------------------------------------
LIBRARIES = {
    # SCALE 6.3
    "v7.1-252": ((V63,), "252 n", "ENDF/B-VII.1", "fine-group reactor/criticality library"),
    "v7.1-252n": ((V63,), "252 n", "ENDF/B-VII.1", "alias of v7.1-252"),
    "v8.0-252": ((V63,), "252 n", "ENDF/B-VIII.0", "fine-group reactor/criticality library"),
    "v7-56": ((V63,), "56 n", "ENDF/B-VII.1", "broad-group library (Polaris default family)"),
    "v7-56n": ((V63,), "56 n", "ENDF/B-VII.1", "alias of v7-56"),
    "v7.1-56n": ((V63,), "56 n", "ENDF/B-VII.1", "alias of v7-56"),
    "test-8grp": ((V63,), "8 n", "ENDF/B-VII.1", "code-testing library only"),
    "v7.1-200n47g": ((V63,), "200 n / 47 γ", "ENDF/B-VII.1", "coupled shielding library (MAVRIC)"),
    "v8.0-200n47g": ((V63,), "200 n / 47 γ", "ENDF/B-VIII.0", "coupled shielding library (MAVRIC)"),
    "v7.1-28n19g": ((V63,), "28 n / 19 γ", "ENDF/B-VII.1", "broad coupled library (MAVRIC adjoint)"),
    "v8.0-28n19g": ((V63,), "28 n / 19 γ", "ENDF/B-VIII.0", "broad coupled library (MAVRIC adjoint)"),
    "ce_v7.1_endf": ((V63,), "CE", "ENDF/B-VII.1", "continuous energy (n and γ)"),
    "ce_v7.1": ((V63,), "CE", "ENDF/B-VII.1", "short alias of ce_v7.1_endf"),
    "ce_v8.0_endf": ((V63,), "CE", "ENDF/B-VIII.0", "continuous energy (n and γ)"),
    "ce_v8.0": ((V63,), "CE", "ENDF/B-VIII.0", "alias of ce_v8.0_endf"),
    "xn302": ((V63,), "302 n", "ENDF/B-VII.1", "fine fast-spectrum library"),
    "fine_fast_e7.1": ((V63,), "302 n", "ENDF/B-VII.1", "alias of xn302"),
    "fine_fast_e8.0": ((V63,), "302 n", "ENDF/B-VIII.0", "fine fast-spectrum library"),
    "v7.1-1597": ((V63,), "1597 n", "ENDF/B-VII.1", "very fine group library"),
    "vfine_e7.1": ((V63,), "1597 n", "ENDF/B-VII.1", "alias of v7.1-1597"),
    "v8.0-1597": ((V63,), "1597 n", "ENDF/B-VIII.0", "very fine group library"),
    "vfine_e8.0": ((V63,), "1597 n", "ENDF/B-VIII.0", "alias of v8.0-1597"),
    # SCALE 6.2 names (neither 6.1 nor the 6.3 table)
    "v7-252": (("6.2",), "252 n", "ENDF/B-VII.1", "SCALE 6.2 name; SCALE 6.3 lists v7.1-252"),
    # SCALE 6.1
    "v7-238": ((V61,), "238 n", "ENDF/B-VII.0", "the usual 6.1 criticality / lattice library; not in the 6.3 table"),
    "v6-238": ((V61,), "238 n", "ENDF/B-VI.8", "not in the 6.3 table"),
    "v5-238": ((V61,), "238 n", "ENDF/B-V", "also called 238groupndf5"),
    "238groupndf5": ((V61,), "238 n", "ENDF/B-V", "same as v5-238"),
    "v5-44": ((V61,), "44 n", "ENDF/B-V", "broad-group LWR library, also called 44groupndf5"),
    "44groupndf5": ((V61,), "44 n", "ENDF/B-V", "same as v5-44"),
    "v7-200n47g": ((V61,), "200 n / 47 γ", "ENDF/B-VII.0", "coupled shielding library (MAVRIC)"),
    "v7-27n19g": ((V61,), "27 n / 19 γ", "ENDF/B-VII.0", "broad coupled library (MAVRIC adjoint)"),
    "v6-200n47g": ((V61,), "200 n / 47 γ", "ENDF/B-VI.8", "coupled shielding library"),
    "ce_v7_endf": ((V61,), "CE", "ENDF/B-VII.0", "continuous-energy KENO library; still accepted as an alias in 6.2"),
}

# --------------------------------------------------------------------------
# Data blocks (read NAME ... end NAME); synonyms map to a canonical key
# --------------------------------------------------------------------------
BLOCK_SYNONYMS = {
    "comp": "comp", "composition": "comp",
    "celldata": "celldata", "cell": "celldata",
    "param": "param", "parm": "param", "parameter": "param", "parameters": "param",
    "geom": "geom", "geometry": "geom",
    "array": "array", "arra": "array",
    "bnds": "bnds", "bounds": "bnds",
    "bias": "bias", "start": "start", "strt": "start",
    "plot": "plot", "plt": "plot", "pict": "plot",
    "energy": "energy", "ener": "energy", "volume": "volume", "grid": "grid", "mixt": "mixt",
    "reaction": "reaction", "reflector": "reflector",
    "alias": "alias", "depletion": "depletion", "burndata": "burndata", "opus": "opus",
    "timetable": "timetable", "branch": "branch", "keep_output": "keep", "keep": "keep",
    "model": "model", "materials": "materials", "collapse": "collapse", "homog": "homog",
    "definitions": "definitions", "sources": "sources", "tallies": "tallies",
    "importancemap": "importancemap", "biasing": "biasing", "gridgeometry": "gridgeometry",
    "sams": "sams", "case": "case", "response": "response", "variable": "variable",
}

BLOCKS = {
    "comp": ("Composition (standard composition) data",
             "Mixtures built from standard composition names, nuclides or arbitrary materials. Each component ends with 'end'.",
             "read comp\n  NAME MIX [den=RHO] VF TEMP [ZA WT%...] end\nend comp",
             "uo2   1 0.95 900 92235 4.5 92238 95.5 end\nzirc4 2 1 600 end\nh2o   3 den=0.7 1 575 end"),
    "celldata": ("Cell data (resonance self-shielding)",
                 "Unit-cell descriptions used by XSProc (BONAMI/CENTRM/PMC) to self-shield the multigroup cross sections.",
                 "read celldata\n  latticecell TYPE pitch=P MIX fuelr=R MIX [gapr=R MIX] cladr=R MIX end\nend celldata",
                 "latticecell squarepitch pitch=1.26 3 fuelr=0.4096 1 gapr=0.418 4 cladr=0.475 2 end"),
    "param": ("Parameter data",
              "KENO (or NEWT/XSDRN in TRITON model blocks) run parameters as keyword=value.",
              "read parameter\n  gen=… npg=… nsk=… [htm=yes] …\nend parameter", "gen=250 npg=10000 nsk=50 htm=no"),
    "geom": ("Geometry data",
             "Units built from shapes. KENO V.a: 'SHAPE MIX BIAS dims'. KENO-VI/NEWT: shapes are defined, then 'media MIX BIAS regions', then 'boundary'.",
             "read geometry\n  [global] unit N\n  …\nend geometry",
             "KENO-VI:\nglobal unit 1\n  sphere 10 8.741\n  media 1 1 10\n  boundary 10"),
    "array": ("Array data", "Lattices of units.",
              "read array\n  ara=N [typ=cuboidal] nux=I nuy=J nuz=K fill … end fill\nend array",
              "ara=1 nux=3 nuy=3 nuz=1 fill 1 1 1 1 2 1 1 1 1 end fill"),
    "bnds": ("Boundary (albedo) data", "Boundary conditions on the faces of the global unit.",
             "read bnds\n  all=mirror | +xb=vacuum -xb=mirror …\nend bnds", "all=mirror"),
    "bias": ("Biasing data", "Weighting for regions (KENO), e.g. id=500 for water.", "read bias id=ID I1 I2 end bias", ""),
    "start": ("Start data", "Initial fission source distribution (nst=type and its parameters).",
              "read start\n  nst=0 | 1 xsm= xsp= … | 6 …\nend start", "nst=1 xsm=-10 xsp=10 ysm=-10 ysp=10 zsm=-10 zsp=10"),
    "plot": ("Plot data", "2-D slices of the geometry (KENO, NEWT drawit).",
             "read plot\n  ttl='…' xul= yul= zul= xlr= ylr= zlr= uax= vdn= nax= end\nend plot", ""),
    "energy": ("Energy group boundary data", "Group boundaries for flux tallies.", "read energy … end energy", ""),
    "volume": ("Volume data", "Region volumes (type=… options).", "read volume … end volume", ""),
    "grid": ("Grid geometry data", "Mesh definitions for mesh tallies / source convergence.", "read grid … end grid", ""),
    "mixt": ("Mixing table data", "Mixture definitions for stand-alone KENO.", "read mixt … end mixt", ""),
    "reaction": ("Reaction data", "Reaction-rate tallies in KENO.", "read reaction … end reaction", ""),
    "reflector": ("Reflector data", "KENO V.a reflector regions.", "", ""),
    "alias": ("Alias block (TRITON)", "Names like $fuel stand for a list of mixtures.",
              "read alias\n  $NAME MIX1 [MIX2 …] end\nend alias", "$fuel 1 11 21 end"),
    "depletion": ("Depletion block (TRITON)", "Mixtures to deplete; optional 'flux' / 'power' normalisation groups.",
                  "read depletion\n  MIX … [flux MIX …] end\nend depletion", "1 2 3 end"),
    "burndata": ("Burn data (TRITON)", "Power history: one line per cycle.",
                 "read burndata\n  power=P burn=DAYS down=DAYS nlib=N end\nend burndata",
                 "power=40 burn=300 down=0 nlib=10 end\npower=40 burn=300 down=30 nlib=10 end"),
    "opus": ("OPUS block (TRITON)", "Output tables of nuclides/elements after depletion.",
             "read opus\n  units=gram symnuc=… end\n  matl=… end\nend opus", "units=gram symnuc=u-235 pu-239 end"),
    "timetable": ("Timetable block (TRITON)", "Time-dependent densities / temperatures.", "", ""),
    "branch": ("Branch block (TRITON)", "Branch calculations for lattice data (fuel temperature, density, boron…).", "", ""),
    "keep": ("Keep output block (TRITON)", "Keep output from listed modules (e.g. newt) for every step.",
             "read keep_output\n  newt\nend keep_output", ""),
    "model": ("Model block (TRITON)", "Transport model: NEWT, XSDRN or KENO input nested inside.",
              "read model\n  TITLE\n  read parameter … end parameter\n  read materials … end materials\n  read geom … end geom\nend model", ""),
    "materials": ("Materials block (NEWT)", "Mixtures used in the NEWT model with Pn order and comments.",
                  "read materials\n  mix=N pn=L com='…' end\nend materials", "mix=1 pn=1 com='fuel' end"),
    "collapse": ("Collapse block (NEWT)", "Few-group structure for homogenised cross sections.", "", ""),
    "homog": ("Homog block (NEWT)", "Homogenisation regions for few-group constants.", "", ""),
    "definitions": ("Definitions block (MAVRIC)", "Locations, response functions, grid geometries, distributions.", "", ""),
    "sources": ("Sources block (MAVRIC)", "Fixed sources.", "", ""),
    "tallies": ("Tallies block (MAVRIC)", "Point detector, region and mesh tallies.", "", ""),
    "importancemap": ("Importance map block (MAVRIC)", "CADIS / FW-CADIS settings for the Denovo adjoint.", "", ""),
    "biasing": ("Biasing block (MAVRIC)", "Weight windows / source biasing read from files.", "", ""),
    "gridgeometry": ("Grid geometry (MAVRIC)", "Mesh for Denovo and mesh tallies.", "", ""),
    "sams": ("SAMS block (TSUNAMI)", "Sensitivity analysis options.", "", ""),
    "case": ("Case block (Sampler)", "An embedded SCALE input that Sampler perturbs.", "", ""),
    "response": ("Response block (Sampler)", "Quantities extracted from each perturbed run.", "", ""),
    "variable": ("Variable block (Sampler)", "Parameters sampled from distributions.", "", ""),
}

# KENO V.a shapes: name -> (params, description)
KENOVA_SHAPES = {
    "cube": ("MIX BIAS +X -X", "cube: +X=+Y=+Z, -X=-Y=-Z"),
    "cuboid": ("MIX BIAS +X -X +Y -Y +Z -Z", "rectangular parallelepiped"),
    "sphere": ("MIX BIAS R", "sphere about the origin"),
    "cylinder": ("MIX BIAS R +Z -Z", "cylinder along Z"),
    "zcylinder": ("MIX BIAS R +Z -Z", "cylinder along Z"),
    "xcylinder": ("MIX BIAS R +X -X", "cylinder along X"),
    "ycylinder": ("MIX BIAS R +Y -Y", "cylinder along Y"),
    "hemisphere": ("MIX BIAS R", "hemisphere in +Z (same as hemisphe+z)"),
}
for _ax in ("+x", "-x", "+y", "-y", "+z", "-z"):
    KENOVA_SHAPES[f"hemisphe{_ax}"] = ("MIX BIAS R [CHORD ρ]", f"hemisphere existing in the {_ax.upper()} direction")
for _ax, _others in (("x", "yz"), ("y", "xz"), ("z", "xy")):
    for _o in _others:
        for _s in "+-":
            KENOVA_SHAPES[f"{_ax}hemicyl{_s}{_o}"] = (
                f"MIX BIAS R +{_ax.upper()} -{_ax.upper()} [CHORD ρ]",
                f"half cylinder along {_ax.upper()}, existing on the {_s}{_o.upper()} side")
KENOVA_UNIT_WORDS = {
    "unit": "UNIT N – start a new unit", "global": "GLOBAL UNIT N – the outermost unit",
    "hole": "HOLE U X Y Z – place unit U at an offset", "array": "ARRAY A X Y Z – place array A",
    "replicate": "REPLICATE MIX BIAS T(+x -x +y -y +z -z) N – repeat the last region outward",
    "reflector": "REFLECTOR MIX BIAS T(…) N – like replicate, with weighting", "core": "CORE A X Y Z – place the core array",
    "origin": "ORIGIN X Y Z – region origin offset", "chord": "CHORD ρ – cut a hemi-shape at ρ",
    "com": "COM='comment' – unit comment",
}

# KENO-VI (and NEWT) shapes: name -> (params, description)
KENOVI_SHAPES = {
    "cone": ("ID R_top Z_top R_bot Z_bot", "right circular cone (frustum)"),
    "cuboid": ("ID +X -X +Y -Y +Z -Z", "rectangular parallelepiped"),
    "cylinder": ("ID R +Z -Z", "right circular cylinder along Z (NEWT: ID R [sides=N])"),
    "dodecahedron": ("ID R_inner", "rhombic dodecahedron (dodecahedral arrays)"),
    "ecylinder": ("ID Rx Ry +Z -Z", "cylinder with elliptical cross section"),
    "ellipsoid": ("ID Rx Ry Rz", "ellipsoid"),
    "hexprism": ("ID R_inner +Z -Z", "hexagonal prism, flats perpendicular to Y"),
    "rhexprism": ("ID R_inner +Z -Z", "hexagonal prism rotated 90°"),
    "hopper": ("ID HxTop HyTop HxBot HyBot +Z -Z", "frustum of a rectangular pyramid"),
    "parallelepiped": ("ID A B C θ φ ψ", "parallelepiped (also ppiped)"),
    "ppiped": ("ID A B C θ φ ψ", "parallelepiped"),
    "pentagon": ("ID …", "pentagonal prism"),
    "plane": ("ID xpl= ypl= zpl= con=", "plane aX+bY+cZ+d=0"),
    "quadratic": ("ID aqu= bqu= … jqu=", "general quadratic surface"),
    "rhomboid": ("ID …", "rhomboid"),
    "sphere": ("ID R", "sphere"),
    "wedge": ("ID …", "wedge (triangular prism)"),
    "xcylinder": ("ID R +X -X", "cylinder along X"),
    "ycylinder": ("ID R +Y -Y", "cylinder along Y"),
    "zcylinder": ("ID R +Z -Z", "cylinder along Z"),
    "xpplane": ("ID +X -X", "pair of planes perpendicular to X"),
    "ypplane": ("ID +Y -Y", "pair of planes perpendicular to Y"),
    "zpplane": ("ID +Z -Z", "pair of planes perpendicular to Z"),
    "polygon": ("ID … (NEWT)", "NEWT polygon"),
}
KENOVI_WORDS = {
    "media": "MEDIA MIX BIAS ±ID… – material region bounded by the listed shapes (−ID = outside)",
    "boundary": "BOUNDARY ID… [NX NY] – unit boundary (NEWT: with grid divisions)",
    "unit": "UNIT N", "global": "GLOBAL UNIT N", "hole": "HOLE U [origin …] [rotate …]",
    "array": "ARRAY A ±ID… place=I J K X Y Z", "origin": "ORIGIN x= y= z=", "rotate": "ROTATE a1= a2= a3=",
    "com": "COM='comment'", "chord": "CHORD ±x= / ±y= … – NEWT chords", "sides": "SIDES=N – NEWT polygon approximation",
    "place": "PLACE I J K X Y Z – which array element sits at (X,Y,Z)",
}

# KENO parameters (names and descriptions as KENO itself lists them in the output; KENO 6.2.4)
KENO_PARAMS = {
    "tme": "maximum problem time (min)", "tba": "time per generation (min)", "gen": "number of generations",
    "npg": "number per generation", "nsk": "number of generations to be skipped", "beg": "beginning generation number",
    "res": "generations between checkpoints", "x1d": "number of extra 1-d cross sections", "nbk": "neutron bank size",
    "xnb": "extra positions in neutron bank", "nfb": "fission bank size", "xfb": "extra positions in fission bank",
    "sig": "cut-off standard deviation (stop when σ < sig)", "wta": "default value of weight average",
    "wth": "weight high for splitting", "wtl": "weight low for Russian roulette", "rnd": "starting random number",
    "nb8": "number of d.a. blocks on unit 8", "nl8": "length of d.a. blocks on unit 8",
    "nqd": "quadrature order for angular fluxes", "pnm": "highest order of flux moments",
    "msh": "mesh size for mesh flux tally", "adj": "mode of calculation (forward / adjoint)",
    "tps": "sampling sites per track length", "cgs": "number of secondary groups to sample",
    "cas": "number of secondary angles to sample", "wtc": "Woodcock tracking cut-off value",
    "ttl": "temperature tolerance for CE cross sections", "dbl": "low-energy cut-off (eV) for DBRC",
    "dbh": "high-energy cut-off (eV) for DBRC", "cet": "CE-TSUNAMI sensitivity method",
    "cfp": "number of latent generations in CE-TSUNAMI", "dbr": "DBRC isotope selection", "dbx": "Doppler broadening method",
    "run": "execute problem after checking data", "plt": "plot picture map(s)",
    "smu": "compute average unit self-multiplication", "nub": "compute nu-bar & average fission group",
    "mku": "compute matrix k-eff by unit number", "mkp": "compute matrix k-eff by unit location",
    "cku": "compute cofactor k-eff by unit number", "ckp": "compute cofactor k-eff by unit location",
    "fmu": "print fission production matrix by unit number", "fmp": "print fission production matrix by unit location",
    "mkh": "compute matrix k-eff by hole number", "mka": "compute matrix k-eff by array number",
    "ckh": "compute cofactor k-eff by hole number", "cka": "compute cofactor k-eff by array number",
    "fmh": "print fission production matrix by hole number", "fma": "print fission production matrix by array number",
    "hhl": "collect matrix by highest hole level", "hal": "collect matrix by highest array level",
    "amx": "print all mixed cross sections", "far": "print fissions and absorptions by region",
    "xs1": "print 1-d mixture cross sections", "gas": "print fissions/absorptions by group",
    "xs2": "print 2-d mixture cross sections", "pax": "print cross-section–albedo correlation tables",
    "xsl": "print 2-d mixture Pl arrays", "pwt": "print weight average array", "xap": "print mixture angles & probabilities",
    "pgm": "print input geometry", "pki": "print fission spectrum", "bug": "print debug information",
    "p1d": "print extra 1-d cross sections", "trk": "print tracking information", "tfm": "coordinate transform for fluxes",
    "pmf": "print angular fluxes and flux moments", "mfx": "compute mesh fluxes", "pms": "print mesh fluxes",
    "mfp": "compute region mean free paths", "pmm": "print mesh flux moments", "sen": "compute derivative sensitivities",
    "pmv": "print mesh volumes", "cep": "continuous-energy calculation", "ptb": "use probability tables",
    "fre": "use analytic free-gas kernel", "pnu": "use prompt neutron spectrum only", "udi": "use double indexing",
    "cbt": "compute contributons", "pct": "print contributons", "cds": "collect CADIS fissions",
    "cfe": "use collision flux estimator", "wdk": "use Woodcock tracking", "scx": "save CE cross sections in restart",
    "uum": "use unionized mixture cross sections", "htm": "produce HTML output",
    "scd": "mesh-based source convergence diagnostics", "cgd": "use F*(r) mesh", "m2u": "use unionized nuclide cross sections",
    "gfx": "grid flux, averaged over voxel volume", "fst": "print F*(r) mesh values", "flx": "compute fluxes",
    "fdn": "compute fission densities", "lib": "AMPX working library unit", "xs": "cross-section library type",
}
KENO_PARAM_NOTE = ("Names and descriptions as KENO 6.2.4 prints them. Options for continuous energy, CE-TSUNAMI, DBRC and "
                   "Woodcock tracking postdate SCALE 6.1; gen/npg/nsk/tme/sig/htm/plt/flx/fdn/nub/smu are long-standing.")

# TRITON / NEWT keywords
BURNDATA_KEYS = {"power": "specific power for the cycle (MW/MTIHM)", "burn": "length of the burn period (days)",
                 "down": "decay time after the burn period (days)", "nlib": "number of cross-section updates in the cycle",
                 "bfrac": "burnup fraction (alternative to burn)"}
NEWT_PARAMS = {"drawit": "draw the NEWT grid/geometry (yes/no)", "echo": "echo input (yes/no)",
               "solntype": "solution type: keff, b1, fixed…", "epsinner": "inner-iteration convergence",
               "epsouter": "outer-iteration convergence", "epseigen": "eigenvalue convergence",
               "inners": "max inner iterations", "outers": "max outer iterations", "prtflux": "print fluxes (yes/no)",
               "prtmxsec": "print mixture cross sections", "collapse": "collapse cross sections (yes/no)",
               "timed": "print timings (yes/no)", "sn": "SN quadrature order", "converg": "convergence type (mix/cell)"}
CELLDATA_WORDS = {
    "latticecell": "LATTICECELL TYPE pitch= MIX fuelr= MIX [gapr= MIX] cladr= MIX [hpitch=] end – infinite lattice of pins",
    "multiregion": "MULTIREGION cylindrical|spherical|slab|buckledcyl… left_bdy= right_bdy= end  MIX R … end zone",
    "doublehet": "DOUBLEHET – doubly heterogeneous (TRISO) cell", "centrmdata": "CENTRMDATA … end centrmdata – CENTRM options",
    "squarepitch": "square lattice, fuel inside", "triangpitch": "triangular lattice", "asquarepitch": "annular square lattice",
    "atriangpitch": "annular triangular lattice", "sphsquarep": "spheres in a square lattice",
    "sphtriangp": "spheres in a triangular lattice", "symmslabcell": "symmetric slab cell", "cylindrical": "", "spherical": "",
    "slab": "", "end zone": "",
}
CELL_PARAMS = {"pitch": "cell pitch (cm)", "hpitch": "half pitch (cm)", "fuelr": "fuel radius (cm)",
               "fueld": "fuel diameter (cm)", "gapr": "gap outer radius (cm)", "gapd": "gap outer diameter",
               "cladr": "clad outer radius (cm)", "cladd": "clad outer diameter", "imodr": "inner moderator radius",
               "imodd": "inner moderator diameter", "cellmix": "mixture number for the cell-weighted mixture",
               "left_bdy": "left boundary condition", "right_bdy": "right boundary condition",
               "iup": "CENTRM: upscatter iterations", "demin": "CENTRM: lower energy limit", "npxs": "CENTRM option",
               "nmf": "CENTRM option", "dan2pitch": "Dancoff factor override"}

# standard composition names that are not nuclides (SCALE standard composition library; common ones)
STD_COMPS = {
    "uo2": "uranium dioxide (10.96 g/cm³ theoretical)", "puo2": "plutonium dioxide", "u": "uranium metal",
    "pu": "plutonium metal", "h2o": "water (bound H kernel)", "d2o": "heavy water", "zirc2": "Zircaloy-2",
    "zirc4": "Zircaloy-4", "zircalloy": "Zircaloy", "ss304": "stainless steel 304", "ss316": "stainless steel 316",
    "carbonsteel": "carbon steel", "inconel": "Inconel", "b4c": "boron carbide", "graphite": "graphite",
    "polyethylene": "polyethylene", "paraffin": "paraffin", "dryair": "dry air", "regconcrete": "regular concrete",
    "uranium": "uranium metal", "al": "aluminium", "fe": "iron", "c-graphite": "carbon bound in graphite (S(α,β))",
    "h-poly": "hydrogen in polyethylene (S(α,β))", "h-zrh2": "hydrogen in ZrH2 (S(α,β))", "be-beo": "beryllium in BeO",
    "o16-beo": "oxygen in BeO", "bebound": "beryllium metal (bound)", "hfreegas": "hydrogen, free gas kernel",
}

# ORIGEN (6.2+) block-input command names
ORIGEN_BLOCKS = {
    "case": "case(NAME){ … } – a calculation case", "build_lib": "build_lib{ … } – build an ORIGEN library",
    "bounds": "bounds{ neutron=[] gamma=[] alpha=[] beta=[] } – emission group bounds",
    "solver": "solver{ type= opt{…} } – depletion solver", "options": "options{ print_xs= digits= fixed_fission_energy= }",
    "title": "title='…'", "time": "time{ t=[…] units= start= } or time=[…]", "lib": "lib{ file= pos= } – ORIGEN library (.f33)",
    "flux": "flux=[…] per interval (n/cm²·s)", "power": "power=[…] per interval (MW)",
    "print": "print{ cutoffs=[] rel_cutoff= kinf= fisrate= nuc{} ele{} … }", "nuc": "nuc{ sublibs=[] total= units=[] }",
    "ele": "ele{ sublibs=[] total= units=[] }", "neutron": "neutron{…} – neutron emission options",
    "gamma": "gamma{…} – gamma emission options", "alpha": "alpha{…}", "beta": "beta{…}",
    "mat": "mat{ iso=[…] units= | load{file= pos=} | previous= }", "load": "load{ file= pos= } – read a composition from .f71",
    "save": "save{ file= steps=[] }", "decay": "decay{…} (build_lib)", "nuclide": "nuclide{…} (build_lib)",
    "opt": "opt{ terms= maxp= abstol= reltol= … } (solver)",
}
ORIGEN_KEYS = ["file", "pos", "iso", "feed", "units", "previous", "volume", "blend", "t", "start", "steps",
               "time_offset", "time_units", "cutoff_step", "absfrac_step", "absfrac_sublib", "rel_cutoff", "cutoffs",
               "fisrate", "kinf", "sublibs", "total", "summary", "spectra", "detailed", "type", "custom_name",
               "custom_length", "print_xs", "digits", "fixed_fission_energy"]

# Polaris cards: keyword -> (alias list, description). From the SCALE 6.3 Polaris card table.
POLARIS_CARDS = {
    "title": ((), "problem title"), "lib": ((), "cross-section library (e.g. \"v7-56\")"),
    "system": (("sys",), "reactor system: PWR, BWR, …"), "geometry": (("geom",), "geom NAME : ASSM npins= ppitch= [sym=]"),
    "composition": (("comp",), "comp NAME : TYPE … – fuel, water, alloys…"), "property": (("prop",), "material property"),
    "material": (("mat",), "mat NAME : COMP [dens=] [temp=]"), "burnup": (("bu", "dbu"), "cumulative (bu) or incremental (dbu) burnups"),
    "power": (("pow",), "specific power (W/gIHM)"), "options": (("opt",), "calculation / print options"),
    "time": (("t", "dt"), "cumulative (t) or incremental (dt) times"), "state": ((), "state properties"),
    "branch": ((), "branch calculations"), "pin": ((), "pin ID : radii : materials"), "pinmap": ((), "assembly pin layout"),
    "channel": ((), "assembly channel"), "hgap": ((), "assembly half gap"), "box": ((), "channel box (BWR)"),
    "shield": ((), "shield"), "deplete": ((), "depletion materials"), "slab": ((), "slab geometry component"),
    "basis": ((), "power basis materials"), "insert": ((), "insert map"), "control": ((), "control map"),
    "cross": ((), "cruciform control blade"), "dxmap": ((), "detector map"), "dymap": ((), "detector map"),
    "mesh": ((), "mesh"), "detector": (("det",), "detector edit"), "history": ((), "operating histories"),
    "bui": (("ti",), "restart cumulative burnups (times)"),
}
POLARIS_ALIAS = {a: k for k, (al, _) in POLARIS_CARDS.items() for a in al}

# FIDO array input (ORIGEN-S, ARP, OPUS in SCALE 6.1)
FIDO_DOC = ("FIDO array input. 'n$$' starts integer array n, 'n**' real array n; 't' ends a data block. "
            "Operators: nR v (repeat v n times), nZ (n zeros), An (go to position n), Fv (fill rest with v), "
            "E (end of array). Array meanings are in the ORIGEN-S chapter of the SCALE 6.1 manual.")


# --------------------------------------------------------------------------
# Reference entries
# --------------------------------------------------------------------------

def _vers(vs) -> str:
    vs = tuple(vs)
    if vs == BOTH:
        return "SCALE 6.1 and 6.3"
    return "SCALE " + " and ".join(vs) + (" only" if len(vs) == 1 else "")


def _entries():
    E = []
    for name, (fam, vers, title, desc) in SEQUENCES.items():
        E.append(card(f"={name}", title, f"={name} [parm=(…)]\n…\nend",
                      desc or title, description=f"Available in: <b>{_vers(vers)}</b>. Input style: {fam}.",
                      url=MANUAL))
    E.append(card("parm", "Sequence parameters", "=SEQ parm=(OPT,OPT=V…)",
                  "Options after the sequence name, e.g. parm=centrm, parm=(bonami,addnux=3), parm=check.",
                  options=[("centrm", "", "CENTRM/PMC self-shielding (default for many sequences)"),
                           ("bonami", "", "BONAMI (Bondarenko) self-shielding only"),
                           ("2region", "", "two-region CENTRM approximation"), ("check", "", "check input only"),
                           ("addnux", "addnux=0…4", "add trace nuclides for depletion (TRITON)"),
                           ("weight", "", "cell-weighted cross sections (TRITON)")], url=MANUAL))
    for name, (vers, groups, data, note) in LIBRARIES.items():
        E.append(card(name, f"Cross-section library: {groups}, {data}", name,
                      f"{groups} {data} library – {note}.", description=f"Listed for: <b>{_vers(vers)}</b>.",
                      url=MANUAL + "XSLib.html" if V63 in vers else ""))
    for key, (title, summary, syntax, example) in BLOCKS.items():
        names = sorted({k for k, v in BLOCK_SYNONYMS.items() if v == key})
        opts = []
        if key == "param":
            opts = [(k, f"{k}=…", d) for k, d in KENO_PARAMS.items()] + [(k, f"{k}=…", d) for k, d in NEWT_PARAMS.items()]
        elif key == "burndata":
            opts = [(k, f"{k}=…", d) for k, d in BURNDATA_KEYS.items()]
        elif key == "celldata":
            opts = [(k, "", d) for k, d in CELLDATA_WORDS.items() if d] + [(k, f"{k}=…", d) for k, d in CELL_PARAMS.items()]
        elif key == "geom":
            opts = [(k, p, f"KENO V.a: {d}") for k, (p, d) in KENOVA_SHAPES.items() if "hemi" not in k]
            opts += [(k, p, f"KENO-VI/NEWT: {d}") for k, (p, d) in KENOVI_SHAPES.items()]
            opts += [(k, "", d) for k, d in {**KENOVA_UNIT_WORDS, **KENOVI_WORDS}.items()]
        E.append(card(f"read {key}", title, syntax, summary, options=opts,
                      description="Accepted block names: " + ", ".join(names),
                      notes=KENO_PARAM_NOTE if key == "param" else "", example=example, url=MANUAL))
    for k, (p, d) in KENOVA_SHAPES.items():
        E.append(card(k, f"KENO V.a shape: {d}", f"{k} {p}", d, url=MANUAL + "KenoA.html"))
    for k, (p, d) in KENOVI_SHAPES.items():
        key = k if k not in KENOVA_SHAPES else f"{k} (KENO-VI)"
        E.append(card(key, f"KENO-VI / NEWT shape: {d}", f"{k} {p}", d, url=MANUAL + "KenoB.html"))
    for k, d in {**KENOVA_UNIT_WORDS, **KENOVI_WORDS}.items():
        E.append(card(k, d.split("–")[0].strip() if "–" in d else k, d.split(" – ")[0], d))
    for k, d in KENO_PARAMS.items():
        E.append(card(f"{k}=", f"KENO parameter: {d}", f"{k}=VALUE", d, notes=KENO_PARAM_NOTE))
    for k, d in NEWT_PARAMS.items():
        E.append(card(f"{k}=", f"NEWT parameter: {d}", f"{k}=VALUE", d))
    for k, d in BURNDATA_KEYS.items():
        E.append(card(f"{k}=", f"Burn data: {d}", f"{k}=VALUE", d, see_also=["read burndata"]))
    for k, d in CELL_PARAMS.items():
        E.append(card(f"{k}=", f"Cell data: {d}", f"{k}=VALUE", d, see_also=["read celldata"]))
    for k, d in CELLDATA_WORDS.items():
        if d:
            E.append(card(k, d.split(" – ")[-1] if " – " in d else d, d.split(" – ")[0], d, see_also=["read celldata"]))
    for k, d in STD_COMPS.items():
        E.append(card(k, f"Standard composition: {d}", f"{k} MIX [den=ρ] VF TEMP [ZA WT%…] end", d,
                      params=[("MIX", "mixture number"), ("den=", "density override (g/cm³)"),
                              ("VF", "volume fraction (or density multiplier)"), ("TEMP", "temperature (K)")],
                      see_also=["read comp"]))
    E.append(card("nuclide composition", "Composition by number density",
                  "NUCLIDE MIX 0 N TEMP end",
                  "A nuclide (e.g. u-235) given directly by its atom density (atoms/b·cm).",
                  params=[("NUCLIDE", "e.g. u-235, o-16, h-1"), ("MIX", "mixture number"),
                          ("0", "roth=0 → the next number is an atom density"), ("N", "atoms/b·cm"), ("TEMP", "K")],
                  example="u-235 1 0 1.0e-3 900 end", see_also=["read comp"]))
    for pre, what in (("atom", "atom-ratio"), ("wtpt", "weight-percent"), ("arbm", "arbitrary")):
        E.append(card(pre, f"Arbitrary material ({what})", f"{pre}NAME MIX RHO NEL ZA FRAC … VF TEMP end",
                      f"User-defined material named {pre}… given by {what} composition.", see_also=["read comp"]))
    E.append(card("solution", "Solution composition", "solution mix=N rho[SALT]=… temp=… end solution",
                  "Fissile solutions (uranyl nitrate, plutonium nitrate…)."))
    for k, d in ORIGEN_BLOCKS.items():
        E.append(card(f"origen:{k}", f"ORIGEN: {k}", d.split(" – ")[0], d, url=MANUAL + "origen/origen-module.html",
                      notes="ORIGEN block input is SCALE 6.2+. Comments start with %."))
    for k, (al, d) in POLARIS_CARDS.items():
        E.append(card(f"polaris:{k}", f"Polaris card: {k}", f"{k} …", d,
                      description=("Short forms: " + ", ".join(al)) if al else "",
                      notes="Polaris is SCALE 6.2+. Comments start with %.", url=MANUAL + "Polaris.html"))
    E.append(card("$$", "FIDO integer array", "n$$ values … t", FIDO_DOC))
    E.append(card("**", "FIDO real array", "n** values … t", FIDO_DOC))
    E.append(card("end", "end", "end [BLOCK]", "Ends a component, a data block (end comp…), 'end data' or the sequence."))
    E.append(card("com", "Comment string", "com='text' (or \"text\", !text!)", "Comment attached to a unit/material."))
    return E


REFERENCE = build(_entries())


def library_versions(name: str):
    e = LIBRARIES.get(name.lower())
    return e[0] if e else None


def sequence_info(name: str):
    return SEQUENCES.get(name.lower().lstrip("=#"))

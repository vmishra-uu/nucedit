"""Serpent 2 card reference.

Syntax follows the Serpent 2 input syntax manual
(https://serpent.vtt.fi/docs/syntax/index.html). Where the manual
defers to sub-pages (full surface/lattice tables) the entries here are
condensed; always confirm against your Serpent version.
"""

from nucedit.reference import build, card

DOCS = "https://serpent.vtt.fi/docs/syntax/index.html"


def U(anchor):
    return f"{DOCS}#{anchor}"


SURFACE_TYPES = [
    ("inf", "", "All space (no parameters). Useful for filling a universe completely."),
    ("px", "X0", "Plane perpendicular to x-axis at x = X0."),
    ("py", "Y0", "Plane perpendicular to y-axis at y = Y0."),
    ("pz", "Z0", "Plane perpendicular to z-axis at z = Z0."),
    ("plane", "A B C D  |  X1 Y1 Z1 X2 Y2 Z2 X3 Y3 Z3", "General plane Ax + By + Cz − D = 0, or plane through three points."),
    ("sph", "X0 Y0 Z0 R", "Sphere centred at (X0,Y0,Z0) with radius R."),
    ("cyl", "X0 Y0 R [Z0 Z1]", "Cylinder parallel to z-axis (same as cylz); optional axial truncation."),
    ("cylz", "X0 Y0 R [Z0 Z1]", "Cylinder parallel to z-axis; optional truncation planes Z0, Z1."),
    ("cylx", "Y0 Z0 R [X0 X1]", "Cylinder parallel to x-axis; optional truncation planes X0, X1."),
    ("cyly", "X0 Z0 R [Y0 Y1]", "Cylinder parallel to y-axis; optional truncation planes Y0, Y1."),
    ("sqc", "X0 Y0 R [R0]", "Infinite square prism (half-width R) parallel to z; optional corner rounding radius R0."),
    ("rect", "X0 X1 Y0 Y1", "Infinite rectangular prism parallel to z bounded by x ∈ [X0,X1], y ∈ [Y0,Y1]."),
    ("cube", "X0 Y0 Z0 R", "Cube centred at (X0,Y0,Z0) with half-width R."),
    ("cuboid", "X0 X1 Y0 Y1 Z0 Z1", "Rectangular box bounded by the given planes."),
    ("hexxc", "X0 Y0 R [R0]", "Infinite hexagonal prism, x-type (flat sides parallel to x), half-width R (flat-to-flat/2)."),
    ("hexyc", "X0 Y0 R [R0]", "Infinite hexagonal prism, y-type (flat sides parallel to y), half-width R."),
    ("hexxprism", "X0 Y0 R Z0 Z1", "Truncated x-type hexagonal prism between Z0 and Z1."),
    ("hexyprism", "X0 Y0 R Z0 Z1", "Truncated y-type hexagonal prism between Z0 and Z1."),
    ("octa", "X0 Y0 R1 R2", "Infinite octagonal prism; R1, R2 half-widths of the two square orientations."),
    ("dode", "X0 Y0 R1 R2", "Infinite dodecagonal prism; R1, R2 half-widths."),
    ("pad", "X0 Y0 R1 R2 θ1 θ2", "Cylindrical pad: annular sector between radii R1–R2 and angles θ1–θ2 (degrees)."),
    ("cross", "X0 Y0 R D", "Infinite cruciform prism, half-length R and half-thickness D."),
    ("cone", "X0 Y0 Z0 R H", "Cone with base centre (X0,Y0,Z0), base radius R and height H (along z)."),
    ("torx", "X0 Y0 Z0 R R1 R2", "Elliptical torus about x-axis: major radius R, minor semi-axes R1, R2."),
    ("tory", "X0 Y0 Z0 R R1 R2", "Elliptical torus about y-axis."),
    ("torz", "X0 Y0 Z0 R R1 R2", "Elliptical torus about z-axis."),
    ("quadratic", "A B C D E F G H I J", "General quadric Ax²+By²+Cz²+Dxy+Eyz+Fzx+Gx+Hy+Iz+J = 0."),
]

LATTICE_TYPES = [
    ("1", "X0 Y0 NX NY P", "Square lattice; NX×NY universes follow, row by row (top row first in the input as displayed)."),
    ("2", "X0 Y0 NX NY P", "Hexagonal lattice, x-type."),
    ("3", "X0 Y0 NX NY P", "Hexagonal lattice, y-type."),
    ("4", "X0 Y0 NR  then per ring: N R θ0 U1 ... UN", "Circular cluster array (e.g. CANDU/RBMK pin clusters)."),
    ("6", "X0 Y0 P U", "Infinite square lattice of a single universe U."),
    ("7", "X0 Y0 P U", "Infinite x-type hexagonal lattice of a single universe."),
    ("8", "X0 Y0 P U", "Infinite y-type hexagonal lattice of a single universe."),
    ("9", "X0 Y0 N  Z1 U1  Z2 U2 ...", "Vertical stack: universe Ui fills from level Zi upward until the next level."),
    ("11", "X0 Y0 Z0 NX NY NZ PX PY PZ", "3D cuboidal lattice (check manual for exact parameter order)."),
    ("12", "X0 Y0 Z0 NX NY NZ P PZ", "3D x-type hexagonal prism lattice (check manual)."),
    ("13", "X0 Y0 Z0 NX NY NZ P PZ", "3D y-type hexagonal prism lattice (check manual)."),
    ("14", "X0 Y0 NX NY P", "Triangular lattice (check manual)."),
]

CARDS = [
    card("mat", "Material definition",
         "mat NAME DENS [options] ZAID1 FRAC1 ZAID2 FRAC2 ...",
         "Defines a material by density and nuclide (or element) composition.",
         params=[
             ("NAME", "Material name, referenced from cell/pin/nest/particle cards."),
             ("DENS", "Density. Positive = atomic density (1/b·cm); negative = mass density (g/cm³). "
                      "'sum' computes it from the fractions."),
             ("ZAID", "Nuclide ID with library suffix, e.g. 92235.09c, or ZA without suffix if a default lib is used."),
             ("FRAC", "Fraction. Positive = atomic fraction/density; negative = mass fraction/density. Don't mix signs."),
         ],
         options=[
             ("tmp", "tmp T", "Material temperature (K) for on-the-fly Doppler broadening; K/C/F suffix allowed in 2.2.4+."),
             ("tms", "tms T", "Temperature for target motion sampling (TMS) treatment."),
             ("tft", "tft TMIN TMAX", "Temperature limits for TMS (for multi-physics temperature fields)."),
             ("moder", "moder THNAME ZA", "Attach thermal scattering data THNAME (from 'therm') to nuclide ZA (e.g. 1001)."),
             ("burn", "burn 1", "Mark material as burnable (depletion). Value must be 1."),
             ("vol", "vol V", "Material volume (cm³), needed for depletion/normalisation. 'set mvol' preferred."),
             ("mass", "mass M", "Material mass (g); requires a mass density."),
             ("rgb", "rgb R G B", "Colour in geometry plots (0–255)."),
             ("fix", "fix ID T", "Legacy: library ID and temperature for decay-only nuclides (disabled by default)."),
         ],
         description="Compositions end at the next card. Element-wise compositions (e.g. 6000.09c) are "
                     "expanded only if the library contains natural elements. Use 'div' to split burnable "
                     "materials into depletion zones.",
         example="""
mat fuel -10.45 tmp 900 burn 1 rgb 230 70 70
  92235.09c  -0.0311
  92238.09c  -0.8504
   8016.09c  -0.1185

mat water -0.7 moder lwtr 1001
   1001.06c   2.0
   8016.06c   1.0
therm lwtr lwj3.11t""",
         url=U("mat"), see_also=["mix", "therm", "div", "set mvol"]),

    card("mix", "Material mixture",
         "mix NAME [vol V] [mass M] [rgb R G B] MAT1 FRAC1 MAT2 FRAC2 ...",
         "Creates a homogenised mixture of previously defined (non-burnable) materials.",
         params=[("NAME", "Mixture name."), ("MATi", "Component material name."),
                 ("FRACi", "Positive = volume fraction; negative = mass fraction.")],
         options=[("vol", "vol V", "Volume (cm³)."), ("mass", "mass M", "Mass (g)."),
                  ("rgb", "rgb R G B", "Plot colour.")],
         description="Burnable materials cannot be mixed. The command-line option -mix writes the decomposed composition.",
         url=U("mix"), see_also=["mat"]),

    card("therm", "Thermal scattering library",
         "therm THNAME LIB\ntherm THNAME T LIB1 LIB2\ntherm THNAME 0 LIB1 LIB2 ...",
         "Defines S(α,β) thermal scattering data, linked to nuclides with 'mat ... moder THNAME ZA'.",
         params=[("THNAME", "Name used in the mat 'moder' option."),
                 ("LIB", "S(α,β) library ID from the xsdir/xsdata, e.g. lwj3.11t."),
                 ("T", "Temperature (K) for interpolation between LIB1 and LIB2; 0 = use material temperature.")],
         example="therm lwtr 574 lwj3.13t lwj3.14t   % interpolate to 574 K",
         url=U("therm"), see_also=["thermstoch", "mat"]),

    card("thermstoch", "Stochastic S(α,β) mixing",
         "thermstoch THNAME T LIB1 LIB2",
         "Like 'therm', but temperature mixing is stochastic (for continuous secondary distributions).",
         url=U("therm"), see_also=["therm"]),

    card("surf", "Surface definition",
         "surf NAME TYPE [PARAM1 PARAM2 ...]",
         "Defines a named surface of a given type. Cells are built from surface half-spaces.",
         params=[("NAME", "Surface name (referenced in cell cards with optional '-' for inside)."),
                 ("TYPE", "Surface type mnemonic — see the list below."),
                 ("PARAM", "Type-specific parameters (lengths in cm).")],
         options=[(n, p, d) for n, p, d in SURFACE_TYPES],
         description="Negative half-space (inside) is written with a minus sign in the cell card: "
                     "<code>cell c1 0 fuel -s1</code>. Operators: intersection (space), union ':', "
                     "complement '#', grouping '( )'. Use 'trans s' to move/rotate surfaces.",
         example="""
surf fuel_r  cyl   0.0 0.0 0.4096
surf clad_r  cyl   0.0 0.0 0.4750
surf cell_b  sqc   0.0 0.0 0.63
surf core    hexyprism 0 0 80.0 -100 100""",
         url=U("surf"), see_also=["cell", "trans"]),

    card("cell", "Cell definition",
         "cell NAME UNI0 MAT [SURF1 SURF2 ...]\ncell NAME UNI0 fill UNI1 [SURF1 SURF2 ...]\ncell NAME UNI0 outside [SURF1 ...]\ncell NAME UNI0 void [SURF1 ...]",
         "Defines a region of universe UNI0 bounded by surfaces, filled with a material, a universe, void, or outside.",
         params=[("NAME", "Cell name."), ("UNI0", "Universe the cell belongs to ('0' = root universe)."),
                 ("MAT", "Material name, or keyword fill/void/outside."),
                 ("SURF", "Surface half-spaces: 'S' outside, '-S' inside; ':' union, '#' complement, ( ) grouping.")],
         options=[("fill", "fill UNI1", "Fill the cell with universe UNI1 (pin, lattice, nested universe)."),
                  ("void", "void", "Empty region (no material)."),
                  ("outside", "outside", "Region outside the geometry — particles are subject to 'set bc' boundary conditions.")],
         description="Every point of each universe must belong to exactly one cell. The root universe "
                     "must be bounded by 'outside' cells.",
         example="""
cell  c_in   0 fill lat1  -core
cell  c_out  0 outside     core""",
         url=U("cell"), see_also=["surf", "pin", "lat", "set bc", "set root"]),

    card("pin", "Pin (concentric cylinders)",
         "pin UNI0\nMAT1 R1\nMAT2 R2\n...\nMATN",
         "Shorthand for a universe of concentric z-cylinders centred at the origin; the last entry has no radius (fills the rest).",
         params=[("UNI0", "Universe name of the pin."), ("MATi Ri", "Material (or 'fill UNI', 'void') inside outer radius Ri (cm).")],
         example="""
pin p1
fuel   0.4096
void   0.4180
zirc   0.4750
water""",
         url=U("pin"), see_also=["nest", "particle", "lat"]),

    card("particle", "Particle (concentric spheres)",
         "particle UNI0\nMAT1 R1\n...\nMATN",
         "Concentric spherical layers centred at the origin — used for TRISO particles in 'pbed' or implicit models.",
         params=[("UNI0", "Universe name."), ("MATi Ri", "Material (or fill UNI) inside radius Ri (cm).")],
         example="""
particle trisoU
kernel  0.02125
buffer  0.03125
iPyC    0.03525
SiC     0.03875
oPyC    0.04275
matrix""",
         url=U("particle"), see_also=["pbed", "pin"]),

    card("nest", "Nested surfaces",
         "nest UNI0 TYPE\nMAT1 R1\n...\nMATN\n\nnest UNI0\nMAT1 TYPE1 PARAMS1\n...\nMATN",
         "Layered regions bounded by nested surfaces of one type (first form) or mixed types (second form).",
         params=[("UNI0", "Universe name."), ("TYPE", "Surface type (cyl, sqc, hexyc, sph ...) centred at origin.")],
         url=U("nest"), see_also=["pin", "particle"]),

    card("lat", "Lattice definition",
         "lat UNI0 TYPE X0 Y0 NX NY P\nU11 U12 ...\n...",
         "Defines a regular lattice universe. Square and hex lattices list NX×NY universes after the header.",
         params=[("UNI0", "Lattice universe name."), ("TYPE", "Lattice type number — see list below."),
                 ("X0 Y0", "Lattice centre coordinates."), ("NX NY", "Number of positions in x and y."),
                 ("P", "Lattice pitch (cm).")],
         options=[(n, p, d) for n, p, d in LATTICE_TYPES],
         description="The lattice is infinite in extent and must be cut by the surrounding cell. "
                     "Universe rows are listed top-to-bottom as they would appear in an xy-plot.",
         example="""
lat lat1 1 0.0 0.0 3 3 1.26
 p1 p1 p1
 p1 gt p1
 p1 p1 p1""",
         url=U("lat"), see_also=["pin", "cell"]),

    card("pbed", "Explicit particle / pebble-bed geometry",
         "pbed UNI0 BGU \"FILE\" [pow]",
         "Universe of spherical particles/pebbles read from FILE, embedded in background universe BGU.",
         params=[("UNI0", "Universe name."), ("BGU", "Background universe filling space between particles."),
                 ("FILE", "Text file with one line per particle: X Y Z R UNI."),
                 ("pow", "Optional: write a per-pebble power distribution file.")],
         description="Use the -disperse command-line utility to generate random particle distributions.",
         url=U("pbed"), see_also=["particle"]),

    card("trans", "Transformation",
         "trans TYPE UNIT [IDX] X Y Z [θx θy θz] [ORD]\ntrans TYPE UNIT X Y Z α1 ... α9 [ORD]\ntrans TYPE UNIT X Y Z rot X0 Y0 Z0 I J K β",
         "Translates/rotates a surface, universe, fill, lattice, source, detector mesh or plot.",
         params=[("TYPE", "s = surface, u = universe, f = fill, l = lattice (needs IDX), sr = source, "
                          "d = mesh detector, gpl/mpl = geometry/mesh plot, ww = weight-window mesh."),
                 ("UNIT", "Name of the transformed object."),
                 ("X Y Z", "Translation (cm)."),
                 ("θ / α / rot", "Rotation as angles about axes (deg), 3×3 matrix, or axis + angle β."),
                 ("ORD", "1 = rotation first, 2 = translation first.")],
         description="Multiple transformations are applied in input order. 'transb' gives burnup-dependent transformations.",
         notes="utrans/strans/ftrans/dtrans are obsolete aliases of trans u/s/f/d.",
         url=U("trans"), see_also=["utrans", "strans"]),

    card("utrans", "Universe transformation (obsolete)", "utrans UNI X Y Z [θx θy θz]",
         "Obsolete: use 'trans u'.", url=U("trans"), see_also=["trans"]),
    card("strans", "Surface transformation (obsolete)", "strans SURF X Y Z [θx θy θz]",
         "Obsolete: use 'trans s'.", url=U("trans"), see_also=["trans"]),
    card("ftrans", "Fill transformation (obsolete)", "ftrans CELL X Y Z ...",
         "Obsolete: use 'trans f'.", url=U("trans"), see_also=["trans"]),

    card("src", "External / user source",
         "src NAME [PART] [options ...]",
         "Defines an external source (used with 'set nps') or a decay/fixed source.",
         params=[("NAME", "Source name."), ("PART", "n or p (required in coupled neutron–photon runs).")],
         options=[
             ("sw", "sw WGT", "Relative weight between multiple sources."),
             ("sc", "sc CELL", "Restrict source to a cell (rejection sampling)."),
             ("sm", "sm MAT", "Restrict source to a material."),
             ("su", "su UNI", "Restrict source to a universe."),
             ("ss", "ss SURF", "Surface source on SURF."),
             ("sp", "sp X Y Z", "Point source location."),
             ("sx", "sx XMIN XMAX", "Uniform x-range."),
             ("sy", "sy YMIN YMAX", "Uniform y-range."),
             ("sz", "sz ZMIN ZMAX", "Uniform z-range."),
             ("srad", "srad RMIN RMAX", "Radial sampling range."),
             ("sd", "sd U V W", "Direction vector of a mono-directional beam (default isotropic)."),
             ("sa", "sa PHI", "Aperture angle around 'sd' direction (deg)."),
             ("se", "se E", "Fixed energy (MeV)."),
             ("sb", "sb NE INTT E1 F1 E2 F2 ...", "Tabulated energy spectrum with interpolation INTT."),
             ("sr", "sr ZAID MT", "Reaction-based energy distribution, e.g. sr 92235.09c 18 for a fission spectrum."),
             ("st", "st TMIN TMAX", "Source time range (s)."),
             ("sf", "sf \"FILE\" TYPE", "Read source points from a file."),
             ("so", "so OP OD OE OW OT", "Override flags (0/1) for position, direction, energy, weight, time."),
             ("si", "si NA ARG1 ARG2 ...", "Arguments to a user-defined source subroutine."),
             ("sg", "sg DMAT MODE", "Radioactive decay source from material DMAT (requires decay data)."),
         ],
         example="""
set nps 1000000 100
src pt n sp 0 0 0 se 14.1
src fis n sm fuel sr 92235.09c 18""",
         url=U("src"), see_also=["set nps", "set srcrate"]),

    card("det", "Detector (tally)",
         "det NAME [PART] [options ...]",
         "Defines a detector: integrates flux or a reaction-rate response over a domain, mesh, energy/time bins.",
         params=[("NAME", "Detector name (results in _det0.m as DETNAME)."), ("PART", "n or p (optional in single-particle runs).")],
         options=[
             ("dr", "dr MT MAT", "Response: MT number (e.g. -6 fission, -2 capture... negative = special) with material MAT or 'void' for flux."),
             ("dv", "dv VOL", "Volume (divisor) — gives result per unit volume."),
             ("dc", "dc CELL", "Integrate over a cell."),
             ("dm", "dm MAT", "Integrate over a material."),
             ("du", "du UNI", "Integrate over a universe."),
             ("dl", "dl LAT", "Bin by lattice positions."),
             ("dx", "dx XMIN XMAX NX", "Cartesian mesh in x."),
             ("dy", "dy YMIN YMAX NY", "Cartesian mesh in y."),
             ("dz", "dz ZMIN ZMAX NZ", "Cartesian mesh in z."),
             ("dn", "dn TYPE ...", "Curvilinear / unevenly spaced mesh (cylindrical, spherical...)."),
             ("dh", "dh TYPE X0 Y0 PITCH N1 N2 ZMIN ZMAX NZ", "Hexagonal mesh."),
             ("dmesh", "dmesh MESH", "Use a datamesh."),
             ("dumsh", "dumsh ...", "Unstructured-mesh based bins."),
             ("ds", "ds SURF DIR", "Surface current/flux; DIR = -1 inward, 1 outward, 0 net."),
             ("dir", "dir COSX COSY COSZ", "Direction vector for surface detectors."),
             ("de", "de EGRID", "Energy bins from an 'ene' grid."),
             ("di", "di TBIN", "Time bins from a 'tme' card."),
             ("dt", "dt TYPE PARAM", "Detector type modifier (special detector modes) — see manual for TYPE values."),
             ("dtl", "dtl SURF", "Track-length estimated surface detector."),
             ("da", "da MAT FLX", "Activation detector: material MAT irradiated by flux detector FLX."),
             ("df", "df FILE FRAC", "Write events to a file."),
             ("dhis", "dhis OPT", "Batch-wise history output for statistical tests."),
             ("dfl", "dfl FLAG OPT", "Flagging."),
             ("dfet", "dfet TYPE PARAMS", "Functional expansion tally."),
             ("dphb", "dphb PHB", "Pulse-height detector with broadening defined by 'phb'."),
         ],
         description="Common MT/special responses: -1 total, -2 capture (absorption − fission), -3 elastic, "
                     "-6 fission, -7 ν·fission, -8 fission energy deposition (verify other special values in the manual), "
                     "positive values = ENDF MT numbers (102 n,γ; 103 n,p; 107 n,α ...). "
                     "Use 'void' as material to tally flux only.",
         example="""
ene eg 3 100 1e-11 20         % 100 log-spaced groups
det flux_core n de eg dc c_in
det fiss n dr -6 void dx -10 10 20 dy -10 10 20""",
         url=U("det"), see_also=["ene", "tme", "phb"]),

    card("ene", "Energy grid",
         "ene NAME 1 E1 E2 ...\nene NAME 2 N EMIN EMAX\nene NAME 3 N EMIN EMAX\nene NAME 4 LIB",
         "Defines an energy grid (MeV) for detectors and group constants.",
         params=[("NAME", "Grid name."), ("TYPE", "1 = explicit boundaries, 2 = N equal-width bins, "
                                                "3 = N log-uniform bins, 4 = predefined structure (e.g. wims69, scale238).")],
         example="ene g2 1 1e-11 0.625e-6 20.0",
         url=U("ene"), see_also=["det", "set nfg"]),

    card("tme", "Time bin structure",
         "tme NAME TYPE T1 T2 ...\ntme NAME TYPE N TMIN TMAX",
         "Time bins (s) for detectors (di option) — type numbering as for 'ene'.",
         url=U("tme"), see_also=["det"]),

    card("dep", "Depletion history",
         "dep TYPE STP1 STP2 ...\ndep pro RNAME TYPE STP1 ...",
         "Defines burnup/decay steps.",
         params=[("TYPE", "bustep/butot = burnup steps (MWd/kgHM) incremental/cumulative; "
                          "daystep/daytot = time (days) incremental/cumulative; "
                          "decstep/dectot = decay-only steps (no transport); actstep/acttot = activation steps."),
                 ("STP", "Step values."), ("pro RNAME", "Link a reprocessing definition ('rep' card).")],
         example="""
set power 30e3
dep daytot 1 5 10 30 60 90 180 360""",
         url=U("dep"), see_also=["set power", "set pcc", "set bumode", "div", "set inventory"]),

    card("div", "Burnable material division",
         "div MAT [sep LVL] [subx NX XMIN XMAX] [suby ...] [subz ...] [subr NR RMIN RMAX] [subs NS S0] [lims OPT]",
         "Splits a burnable material into depletion zones (per pin, per ring, axial segments ...).",
         options=[("sep", "sep LVL", "Separate each occurrence at geometry level LVL (e.g. each pin)."),
                  ("subx", "subx NX XMIN XMAX", "Divide in x; negative NX gives explicit boundaries."),
                  ("suby", "suby NY YMIN YMAX", "Divide in y."),
                  ("subz", "subz NZ ZMIN ZMAX", "Divide axially."),
                  ("subr", "subr NR RMIN RMAX", "Equal-volume radial rings."),
                  ("subs", "subs NS S0", "Angular sectors starting at angle S0."),
                  ("peb", "peb PBU NU U1 ...", "Pebble-bed division."),
                  ("lims", "lims OPT", "1 = uncovered space is a fatal error (default: extra zone).")],
         example="div fuel sep 4 subr 5 0 0.4096",
         url=U("div"), see_also=["mat", "dep"]),

    card("include", "Include file",
         "include \"FILE\"",
         "Reads another input file at this point; it must contain complete cards.",
         example='include "materials.inp"', url=U("include")),

    card("plot", "Geometry plot (legacy)",
         "plot AX NX NY [POS MIN1 MAX1 MIN2 MAX2]",
         "Writes a PNG cross-section of the geometry.",
         params=[("AX", "1 = yz, 2 = xz, 3 = xy plane."), ("NX NY", "Image size in pixels."),
                 ("POS", "Position of the plane on the perpendicular axis."),
                 ("MIN/MAX", "Plot limits.")],
         example="plot 3 800 800 0.0", url=U("plot"), see_also=["gplot", "mesh"]),

    card("gplot", "Geometry plot (extended)",
         "gplot [name N] [file F] [pix NX NY] [ax AX] [pos P] [box ...] [bou ...] [hl ...] [trk ...]",
         "Richer geometry plot with highlighting, importance/density display and track lines.",
         url=U("gplot"), see_also=["plot"]),

    card("mesh", "Mesh plot (legacy)",
         "mesh AX NX NY [SYM MINX MAXX MINY MAXY MINZ MAXZ]",
         "Writes a PNG of flux / fission-rate distribution.",
         params=[("AX", "1 = yz, 2 = xz, 3 = xy."), ("SYM", "Symmetry 0/2/4/8.")],
         url=U("mesh"), see_also=["mplot"]),

    card("mplot", "Mesh plot (extended)", "mplot [file F] [ax AX] [pix ...] [dsc DET CMAP] ...",
         "Extended mesh plot; can plot detector results with colour maps.", url=U("mplot")),

    card("ifc", "Multi-physics interface",
         "ifc FILE [setinmat NMAT MAT1 ...] [setoutmat NMAT MAT1 ...]",
         "Links a multi-physics interface file (temperature/density fields, power output).",
         url=U("ifc")),

    card("phb", "Pulse-height broadening",
         "phb NAME TYPE ...",
         "Gaussian energy broadening for pulse-height detectors. Types: 1 resolution table, 2 FWHM table, "
         "3 R = a·E^b, 4 FWHM fit (a b c).", url=U("phb"), see_also=["det"]),

    card("branch", "Branch definition",
         "branch NAME [repm ...] [stp ...] [tmp ...] [xenon OPT] [samarium OPT] ...",
         "Defines a state variation (fuel temperature, boron, density ...) for automated branch calculations.",
         url=U("branch"), see_also=["coef"]),

    card("coef", "Coefficient matrix",
         "coef NBU BU1 BU2 ...\n NBR1 BR11 BR12 ...",
         "Defines the burnup points and branch combinations for group-constant coefficient generation.",
         url=U("coef"), see_also=["branch"]),

    card("rep", "Reprocessor", "rep NAME ...",
         "Defines continuous/batchwise reprocessing (material flows) used with 'dep pro'.",
         url=U("rep"), see_also=["dep", "mflow"]),

    card("mflow", "Material flow", "mflow NAME [TYPE] ZA1 RATE1 ...",
         "Defines nuclide flow rates for continuous reprocessing.", url=U("mflow"), see_also=["rep"]),

    card("solid", "Unstructured mesh / CAD geometry", "solid TYPE UNI0 BGUNI ...",
         "Embeds an unstructured-mesh (OpenFOAM) or STL-based solid geometry.", url=U("solid")),

    card("datamesh", "Data mesh", "datamesh NAME TYPE ...",
         "Defines a mesh used by detectors (dmesh) and other features.", url=U("datamesh")),

    card("wwgen", "Weight-window generation", "wwgen NAME ...",
         "Response-matrix based weight-window / importance generation.", url=U("wwgen"), see_also=["wwin"]),

    card("wwin", "Weight-window input", "wwin ...",
         "Reads weight windows / importances for variance reduction.", url=U("wwin"), see_also=["wwgen"]),

    card("set", "Set option",
         "set PARAM VALUE(S)",
         "Sets a global calculation parameter. Hover or press F1 on the parameter name for details.",
         description="Common: set pop / nps, set acelib / declib / nfylib / sfylib, set bc, set power, "
                     "set gcu, set ures, set opti, set seed.",
         url=U("set-pop")),
]

SET_OPTIONS = [
    # --- run mode / population
    ("pop", "set pop NPG NGEN NSKIP [K0 BTCH NCRIT]",
     "Criticality source simulation: NPG neutrons per generation, NGEN active generations, NSKIP inactive generations.",
     [("NPG", "Neutrons per generation."), ("NGEN", "Number of active generations."),
      ("NSKIP", "Inactive generations skipped before tallying."), ("K0", "Initial k-eff guess (default 1.0)."),
      ("BTCH", "Batching interval."), ("NCRIT", "Number of simultaneous independent runs.")],
     "set pop 10000 200 50"),
    ("nps", "set nps NP [BTCH TBI]",
     "External source simulation with NP total histories in BTCH batches (default 200).",
     [("NP", "Total number of source particles."), ("BTCH", "Number of batches."),
      ("TBI", "Time-bin structure for dynamic simulation.")], "set nps 1E7 100"),
    ("srcrate", "set srcrate SRC", "Normalise results to total source rate SRC (particles/s).", [], ""),
    ("keff", "set keff KEFF", "Scale fission source by 1/KEFF in external-source (subcritical) runs.", [], ""),
    ("gcut", "set gcut GMAX", "Generation cut-off for neutron external-source runs.", [], ""),
    # --- normalisation
    ("power", "set power POW [MAT]", "Normalise to total fission power POW (W), optionally in material MAT.", [], "set power 3.0E9"),
    ("powdens", "set powdens PDE [MAT]", "Normalise to power density PDE (kW/g heavy metal).", [], "set powdens 38.6E-3"),
    ("flux", "set flux FLX [MAT]", "Normalise to total (geometry-integrated) flux.", [], ""),
    ("fissrate", "set fissrate FISS [MAT]", "Normalise to total fission rate (1/s).", [], ""),
    ("absrate", "set absrate ABS [MAT]", "Normalise to total absorption rate (1/s).", [], ""),
    ("genrate", "set genrate FNG [MAT]", "Normalise to fission neutron generation rate.", [], ""),
    ("lossrate", "set lossrate L", "Normalise to total particle loss rate.", [], ""),
    ("acti", "set acti ZAI A", "Normalise to activity A (Bq) of nuclide ZAI.", [], ""),
    ("U235H", "set U235H H", "Override U-235 fission heating value (default 202.27 MeV).", [], ""),
    ("fissh", "set fissh ZAI1 H1 ...", "Override fission heating values (MeV/fission) per nuclide.", [], ""),
    ("dhpow", "set dhpow OPT", "Include actinide decay heat in power normalisation.", [], ""),
    # --- data
    ("acelib", "set acelib \"LIB1\" [\"LIB2\" ...]", "Cross-section directory file(s) (xsdata).", [],
     'set acelib "/xs/sss_endfb71.xsdata"'),
    ("declib", "set declib \"LIB1\" ...", "Radioactive decay data library (ENDF format).", [],
     'set declib "/xs/sss_endfb71.dec"'),
    ("nfylib", "set nfylib \"LIB1\" ...", "Neutron-induced fission yield library.", [], 'set nfylib "/xs/sss_endfb71.nfy"'),
    ("sfylib", "set sfylib \"LIB1\" ...", "Spontaneous fission yield library.", [], ""),
    ("bralib", "set bralib \"LIB1\" ... [OPT ZAI ...]", "Isomeric branching ratio data.", [], ""),
    ("pdatadir", "set pdatadir \"DIR\"", "Directory of auxiliary photon physics data.", [], ""),
    ("ures", "set ures USE [dilu D] [bala OPT] [otf MOD] [int LAW] [ZAID ...]",
     "Unresolved resonance probability tables (USE = 1 on).", [], "set ures 1"),
    ("dbrc", "set dbrc EMIN EMAX NUC1 ...", "Doppler-broadening rejection correction for listed nuclides.", [], ""),
    ("fg", "set fg EMAX", "Free-gas model energy threshold.", [], ""),
    ("egrid", "set egrid TOL [EMIN EMAX]", "Unionised energy grid reconstruction tolerance and limits (MeV).", [], "set egrid 5E-5 1E-10 20"),
    ("nphys", "set nphys FISS [CAPT SCATT]", "Switch fission, capture, scattering on/off.", [], ""),
    # --- boundary / geometry
    ("bc", "set bc MODE [ALB]\nset bc MODEX MODEY MODEZ [ALB]",
     "Boundary conditions on the outer boundary: 1 = black (vacuum), 2 = reflective, 3 = periodic; ALB albedo.",
     [("MODE", "1 black, 2 reflective, 3 periodic (single value applies to all directions)."),
      ("ALB", "Albedo multiplier.")], "set bc 2   % infinite lattice"),
    ("root", "set root UNI", "Set root universe (default '0').", [], ""),
    ("usym", "set usym UNI AX BC X0 Y0 θ0 θw [OPT]", "Rotational symmetry sector for a universe.", [], ""),
    ("mvol", "set mvol MAT ZIDX VOL ...", "Material volumes (cm³) for depletion/normalisation; ZIDX = division zone index.", [], "set mvol fuel 0 0.527"),
    ("mcvol", "set mcvol NP [DENS]", "Monte Carlo volume estimation with NP points.", [], ""),
    ("densf", "set densf F", "Global density multiplier.", [], ""),
    ("nosep", "set nosep LVL ...", "Exclude geometry levels from zone indexing.", [], ""),
    # --- burnup
    ("bumode", "set bumode SOLV [ORD ...]", "Depletion solver: 1 = TTA (linear chains), 2 = CRAM (default); ORD = CRAM order.", [], "set bumode 2 16"),
    ("pcc", "set pcc MODE [SSP SSC]\nset pcc MODE PRED CORR [SSP SSC]",
     "Burnup time-integration: predictor/corrector method (CE, CELI, LE, LELI, LEQI, CECE ...); SSP/SSC substeps.",
     [], "set pcc leqi 10 10"),
    ("inventory", "set inventory [ID ...] [top N PARA]", "Nuclides included in depletion output (ZAI list or keywords).", [], "set inventory 922350 942390 551370 541350"),
    ("depout", "set depout OPTM [OPTS]", "Which materials/steps are written to the _dep.m output.", [], "set depout 2"),
    ("deppara", "set deppara PARAM ...", "Burnup output parameters.", [], ""),
    ("cpop", "set cpop NPG NGEN NSKIP", "Neutron population for corrector steps.", [], ""),
    ("endburn", "set endburn KMIN KMAX", "Stop burnup when k-eff leaves [KMIN, KMAX].", [], ""),
    ("deccut", "set deccut LIM", "Decay half-life cut-off.", [], ""),
    ("fpcut", "set fpcut LIM", "Fission product yield cut-off.", [], ""),
    ("fissye", "set fissye INTT", "Fission yield energy interpolation: 0 none, 1 linear, 2 histogram.", [], ""),
    ("ttacut", "set ttacut F", "Cut-off for linearised transmutation chains (default 1E-28).", [], ""),
    ("bunorm", "set bunorm OPT", "Materials used for burnup normalisation.", [], ""),
    ("ba", "set ba ZAI1 ZAI2 ...", "Burnable absorber isotopes treated separately.", [], ""),
    ("samarium", "set samarium OPT [MAT ...]", "Equilibrium samarium calculation.", [], ""),
    ("poi", "set poi OPT VOL [XE135M]", "Fission product poison constants.", [], ""),
    ("rfw", "set rfw OPT [\"FILE\"]", "Write binary restart file.", [], "set rfw 1"),
    ("rfr", "set rfr STEP FILE [NFILE]\nset rfr idx I FILE [NFILE]", "Read compositions from a restart file.", [], ""),
    ("printm", "set printm OPT [FLIM]", "Write burnable material compositions (outdated).", [], ""),
    ("sie", "set sie IMAX", "Stochastic implicit Euler burnup scheme.", [], ""),
    ("transmurea", "set transmurea ZAI MT ...", "Override automatic transmutation reaction list.", [], ""),
    ("radiotox", "set radiotox ZAI ING INH ...", "Ingestion/inhalation dose coefficients.", [], ""),
    ("rnddec", "set rnddec DEC [FY DH]", "Random sampling of decay/yield data.", [], ""),
    ("depmtx", "set depmtx OPT", "Write depletion matrices to file (debug).", [], ""),
    ("dd", "set dd MODE [X0 Y0 ANG]", "Domain decomposition for burnup (MPI).", [], ""),
    ("dataout", "set dataout OPT1 [OPT2 ...]", "Sections printed in nuclide/material output.", [], ""),
    # --- source convergence / RNG
    ("seed", "set seed X0 [NB]", "Random number seed.", [], "set seed 12345"),
    ("repro", "set repro MODE", "Reproducibility: 0 none, 1 OpenMP, 2 MPI/hybrid.", [], ""),
    ("rng", "set rng STRD", "RNG stride exponent (default 32), -1 strideless.", [], ""),
    ("ufs", "set ufs MODE ORD ...", "Uniform fission source method (mesh options).", [], ""),
    ("sca", "set sca NI NB MSH ...", "Response-matrix source convergence acceleration.", [], ""),
    ("entr", "set entr NX NY NZ [...]", "Fission source entropy mesh.", [], ""),
    ("fsp", "set fsp OPT NSKIP", "Fission source passing between burnup/coupled steps.", [], ""),
    ("csw", "set csw \"FILE\" [P]", "Write criticality source points to file.", [], ""),
    ("gsw", "set gsw \"FILE\" [OPT P]", "Write secondary photons from neutron reactions.", [], ""),
    ("iter", "set iter nuc NCYC KEFF N ZAI ...\nset iter buc [KEFF]\nset iter alb [NCYC KEFF FX FY FZ]",
     "Iterate nuclide densities (e.g. boron), critical buckling, or albedo to reach a target k-eff.", [], ""),
    # --- group constants
    ("gcu", "set gcu UNI1 [UNI2 ...]", "Universes for homogenised group constant generation (-1 = off).", [], "set gcu -1"),
    ("nfg", "set nfg ERG\nset nfg N E1 ...", "Few-group structure for group constants.", [], "set nfg 2 0.625E-6"),
    ("micro", "set micro ERG [BTCH]", "Micro-group structure for group constants.", [], ""),
    ("adf", "set adf UNI SURF SYM [DFS]", "Assembly discontinuity factors.", [], ""),
    ("alb", "set alb UNI SURF DIR", "Albedos / partial albedos.", [], ""),
    ("ppw", "set ppw UNI LAT", "Pin-power form factors.", [], ""),
    ("cmm", "set cmm OPT", "Cumulative migration method diffusion coefficients.", [], ""),
    ("fum", "set fum ERG [BTCH MODE ...]", "Leakage-corrected (B1/P1) critical spectrum.", [], ""),
    ("mdep", "set mdep UNI VOL NMAT MAT ... ZAI MT ...", "Homogenised microscopic depletion cross sections.", [], ""),
    ("multilevelgcu", "set multilevelgcu OPT", "Allow overlapping gcu universes.", [], ""),
    ("cpd", "set cpd D [NZ ZMIN ZMAX LVL1 LVL2]", "Core power distribution output (lattice levels).", [], ""),
    ("ifp", "set ifp GEN", "Iterated fission probability chain length (default 15) for kinetic parameters.", [], ""),
    ("fmtx", "set fmtx MODE ...", "Fission matrix calculation.", [], ""),
    # --- physics / tracking
    ("opti", "set opti MODE", "Memory/performance optimisation 1–4 (4 default, fastest; 1 for large burnup problems).", [], "set opti 1"),
    ("dt", "set dt NTRSH [PTRSH]", "Delta-tracking threshold (default 0.9).", [], ""),
    ("forcedt", "set forcedt MAT ...", "Force delta-tracking in materials.", [], ""),
    ("blockdt", "set blockdt MAT ...", "Block delta-tracking in materials.", [], ""),
    ("ecut", "set ecut EMINN [EMINP]", "Minimum energy cut-off for neutrons [photons].", [], ""),
    ("delnu", "set delnu OPT", "Delayed neutron emission on/off.", [], ""),
    ("impl", "set impl IC [INXN INU]", "Implicit capture, (n,xn) and fission.", [], ""),
    ("imp", "set imp TYPE CELL1 I1 ...", "Cell/energy importances.", [], ""),
    ("ngamma", "set ngamma MODE [WMIN NMAX]", "Coupled neutron-photon transport (prompt gammas).", [], "set ngamma 1"),
    ("edepmode", "set edepmode MODE [E_CAPT]", "Energy deposition mode 0–3 (default 0).", [], ""),
    ("cfe", "set cfe LN [TN LP TP]", "Collision flux estimator limits.", [], ""),
    ("arr", "set arr MODEN [MODEG]", "Analog reaction rate output.", [], ""),
    ("branchless", "set branchless OPT [WGT_LOW WGT_HIGH]", "Branchless collision method.", [], ""),
    ("combing", "set combing MODE", "Population combing: 0 none, 1 weight-based, 2 emission-based.", [], ""),
    ("maxsplit", "set maxsplit NMAX PMIN", "Splitting / roulette limits.", [], ""),
    ("roulette", "set roulette W0 P", "Russian roulette parameters.", [], ""),
    ("tcut", "set tcut TMAX", "Time cut-off.", [], ""),
    # --- run control / output
    ("title", "set title \"NAME\"", "Calculation title.", [], 'set title "PWR pin cell"'),
    ("outp", "set outp NB", "Output printing interval (cycles).", [], ""),
    ("his", "set his OPT", "Write generation/batch-wise history (_his.m).", [], "set his 1"),
    ("gct", "set gct OPT", "Statistical tests on group constants.", [], ""),
    ("nbuf", "set nbuf F [BNK]", "Neutron buffer size factor and event bank.", [], ""),
    ("gbuf", "set gbuf F [BNK]", "Photon buffer size factor.", [], ""),
    ("shbuf", "set shbuf OPT1 OPT2 N", "Shared or private OpenMP buffers.", [], ""),
    ("mbtch", "set mbtch N", "MPI batch size (default 1E4).", [], ""),
    ("memfrac", "set memfrac F", "Fraction of system memory allowed (default 0.8).", [], ""),
    ("runtme", "set runtme TMAX", "Max wall-clock time (minutes).", [], ""),
    ("lost", "set lost LIM", "Number of lost particles before fatal error (-1 disables).", [], ""),
    ("wrnout", "set wrnout OPT [NMAX]", "Warning message output.", [], ""),
    ("ccmaxiter", "set ccmaxiter NITER", "Max coupled-calculation iterations (default 1).", [], ""),
    ("comfile", "set comfile INFILE OUTFILE", "Communication files for file-based coupling.", [], ""),
    ("trkline", "set trkline WDTH [R G B OPC]", "Track line appearance in plots.", [], ""),
    ("wwb", "set wwb LB UB [F]", "Weight-window boundary factors.", [], ""),
]

for name, syntax, summary, params, example in SET_OPTIONS:
    CARDS.append(card(f"set {name}", f"set {name}", syntax, summary, params=params,
                      example=example, url=U(f"set-{name.lower()}"), see_also=["set"]))

REFERENCE = build(CARDS)
CARD_NAMES = [c["key"] for c in CARDS if not c["key"].startswith("set ")]
SET_NAMES = [n for n, *_ in SET_OPTIONS]
SURFACE_NAMES = [n for n, *_ in SURFACE_TYPES]

# option keywords that may appear inside cards (for highlighting)
OPTION_WORDS = sorted({
    "tmp", "tms", "tft", "moder", "burn", "vol", "mass", "rgb", "fix",
    "fill", "outside", "void",
    "sw", "sc", "sm", "su", "ss", "sp", "sx", "sy", "sz", "srad", "sd", "sa", "se", "sb",
    "sr", "st", "sf", "so", "si", "sg",
    "dr", "dv", "dc", "dm", "du", "dl", "dx", "dy", "dz", "dn", "dh", "dmesh", "dumsh",
    "ds", "dir", "de", "di", "dt", "dtl", "da", "df", "dhis", "dfl", "dfet", "dphb",
    "sep", "subx", "suby", "subz", "subr", "subs", "peb", "lims", "pro",
    "bustep", "butot", "daystep", "daytot", "decstep", "dectot", "actstep", "acttot",
    "setinmat", "setoutmat", "rot", "pow",
})

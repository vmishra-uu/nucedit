"""Starter decks for File ▸ New from Template. Library IDs / paths are placeholders."""

TEMPLATES = {
    "Serpent – PWR pin cell (depletion)": ("serpent", """\
set title "PWR pin cell, 4.5 wt% UO2"

% ---------------------------------------------------------------- materials
% Adjust library suffixes (.09c/.06c) and thermal tables to your xsdata.
mat fuel -10.4 burn 1 rgb 220 60 60
 92235.09c  -0.03967
 92238.09c  -0.84181
  8016.09c  -0.11852

mat zirc -6.55 rgb 150 150 150
 40090.06c   0.5145
 40091.06c   0.1122
 40092.06c   0.1715
 40094.06c   0.1738
 40096.06c   0.0280

mat water -0.72 moder lwtr 1001 rgb 120 160 240
  1001.06c   2.0
  8016.06c   1.0

therm lwtr lwj3.11t

% ---------------------------------------------------------------- geometry
pin p1
fuel   0.4096
void   0.4180
zirc   0.4750
water

surf cellb sqc 0.0 0.0 0.63

cell c_in  0 fill p1  -cellb
cell c_out 0 outside   cellb

set bc 2

% ---------------------------------------------------------------- run
set pop 10000 150 50
set acelib "/path/to/sss_endfb7u.xsdata"
set declib "/path/to/sss_endfb7.dec"
set nfylib "/path/to/sss_endfb7.nfy"
set mvol fuel 0 0.52707
set powdens 38.0E-3
set gcu -1
set inventory 922350 922380 942390 942410 551370 541350

dep daytot 1 5 10 30 60 120 240 360

% ---------------------------------------------------------------- detectors
ene eg 3 100 1E-11 20.0
det flux n de eg dc c_in
"""),
    "MCNP – PWR pin cell (KCODE)": ("mcnp", """\
PWR pin cell - 4.5 wt% UO2, reflective boundaries
c ---------------------------------------------------------------- cells
1   1  -10.4    -1               imp:n=1   $ fuel
2   0            1  -2           imp:n=1   $ gap
3   2  -6.55     2  -3           imp:n=1   $ clad
4   3  -0.72     3   4 -5  6 -7  imp:n=1   $ water
99  0           -4:5:-6:7        imp:n=0   $ outside

c ---------------------------------------------------------------- surfaces
1   cz   0.4096
2   cz   0.4180
3   cz   0.4750
*4  px  -0.63
*5  px   0.63
*6  py  -0.63
*7  py   0.63

c ---------------------------------------------------------------- data
mode n
m1   92235.80c -0.03967  92238.80c -0.84181   8016.80c -0.11852
m2   40090.80c  0.5145   40091.80c  0.1122   40092.80c  0.1715
     40094.80c  0.1738   40096.80c  0.0280
m3    1001.80c  2.0       8016.80c  1.0
mt3  h-h2o.40t                         $ adjust to your data library
kcode 10000 1.0 50 200
ksrc  0 0 0
f4:n  1
e4    0.625e-6 0.1 20
fm14  -1 1 -6                           $ fission rate density in fuel
f14:n 1
prdmp 2j 1
"""),
    "OpenMC – PWR pin cell (Python)": ("openmc_py", """\
import openmc

# ------------------------------------------------------------------ materials
fuel = openmc.Material(name="UO2 4.5%")
fuel.add_element("U", 1.0, enrichment=4.5)
fuel.add_element("O", 2.0)
fuel.set_density("g/cm3", 10.4)

zirc = openmc.Material(name="Zircaloy")
zirc.add_element("Zr", 1.0)
zirc.set_density("g/cm3", 6.55)

water = openmc.Material(name="Water")
water.add_element("H", 2.0)
water.add_element("O", 1.0)
water.set_density("g/cm3", 0.72)
water.add_s_alpha_beta("c_H_in_H2O")

materials = openmc.Materials([fuel, zirc, water])

# ------------------------------------------------------------------ geometry
fuel_or = openmc.ZCylinder(r=0.4096)
clad_ir = openmc.ZCylinder(r=0.4180)
clad_or = openmc.ZCylinder(r=0.4750)
box = openmc.model.RectangularPrism(1.26, 1.26, boundary_type="reflective")

fuel_cell = openmc.Cell(fill=fuel, region=-fuel_or)
gap_cell = openmc.Cell(fill=None, region=+fuel_or & -clad_ir)
clad_cell = openmc.Cell(fill=zirc, region=+clad_ir & -clad_or)
water_cell = openmc.Cell(fill=water, region=+clad_or & -box)

geometry = openmc.Geometry([fuel_cell, gap_cell, clad_cell, water_cell])

# ------------------------------------------------------------------ settings
settings = openmc.Settings()
settings.batches = 150
settings.inactive = 50
settings.particles = 10000
settings.source = openmc.IndependentSource(space=openmc.stats.Point())

# ------------------------------------------------------------------ tallies
tally = openmc.Tally(name="fuel rates")
tally.filters = [openmc.CellFilter([fuel_cell]), openmc.EnergyFilter([0.0, 0.625, 20.0e6])]
tally.scores = ["flux", "fission", "absorption"]
tallies = openmc.Tallies([tally])

model = openmc.model.Model(geometry, materials, settings, tallies)
sp_path = model.run()
"""),
    "SOURCES-4C – homogeneous PuO2 (spectra)": ("sources4c", """\
PuO2 homogeneous mixture - illustrative densities
1 2 1
2 0
8 0.6666667
94 0.3333333
50 10.0 0.0
3
942380 4.9e+19
942390 1.6e+22
942400 6.4e+21
2 4000
80170 0.000253
80180 0.001333
"""),
    "Slurm – Serpent job": ("shell", """\
#!/bin/bash
#SBATCH -J serpent_job
#SBATCH -N 1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=32
#SBATCH -t 24:00:00
#SBATCH -o %x_%j.out

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
sss2 -omp $SLURM_CPUS_PER_TASK input
"""),
}


def _scale_templates():
    """SCALE starter decks, built from the same snippets the editor offers (fields filled with defaults)."""
    from nucedit.completion import parse_snippet
    from nucedit.languages.scale_complete import deck_snippets
    names = {
        ("6.3", "=csas6  (KENO-VI deck)"): "SCALE 6.3 – CSAS6 bare sphere (KENO-VI)",
        ("6.3", "=t-depl  (TRITON/NEWT pin depletion)"): "SCALE 6.3 – T-DEPL pin-cell depletion (TRITON/NEWT)",
        ("6.3", "=origen  (decay case, SCALE 6.2+)"): "SCALE 6.3 – ORIGEN decay case",
        ("6.3", "=polaris  (pin cell, SCALE 6.2+)"): "SCALE 6.3 – Polaris pin cell (check cards vs manual)",
        ("6.1", "=csas5  (KENO V.a deck)"): "SCALE 6.1 – CSAS5 pin cell (KENO V.a, v7-238)",
        ("6.1", "=t-depl  (TRITON/NEWT pin depletion)"): "SCALE 6.1 – T-DEPL pin-cell depletion (v7-238)",
    }
    out = {}
    for (ver, label), title in names.items():
        for c in deck_snippets(ver):
            if c.label == label:
                text, _ = parse_snippet(c.insert)
                if "polaris" in label:
                    text = text.replace("=polaris\n", "=polaris\n% Starter deck: check card syntax against the Polaris chapter\n"
                                                      "system PWR\n", 1)
                out[title] = ("scale", "' " + title.replace("–", "-") + "\n" + text)
    return out


TEMPLATES.update(_scale_templates())

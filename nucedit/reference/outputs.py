"""Hover reference for output files: Serpent .m variables, MCNP output items, SOURCES-4C tape6."""

from nucedit.reference import build, card

SERPENT_OUT = "https://serpent.vtt.fi/mediawiki/index.php/Output_parameters"

# name -> (title, description).  Statistical quantities are written as value / relative-error pairs.
SERPENT_VARS = {
    "VERSION": ("Code version", "Serpent version string."),
    "TITLE": ("Title", "Calculation title (set title)."),
    "INPUT_FILE_NAME": ("Input file", "Name of the main input file."),
    "WORKING_DIRECTORY": ("Working directory", "Directory the run was started from."),
    "HOSTNAME": ("Host", "Machine the calculation ran on."),
    "COMPLETE_DATE": ("Completion date", "Wall-clock time when the run finished."),
    "POP": ("Population", "Neutrons per generation (set pop NPG)."),
    "CYCLES": ("Active cycles", "Number of active generations/batches."),
    "SKIP": ("Inactive cycles", "Number of skipped (inactive) generations."),
    "SEED": ("Random seed", "Seed of the random number sequence."),
    "OMP_THREADS": ("OpenMP threads", "Number of threads used."),
    "MPI_TASKS": ("MPI tasks", "Number of MPI tasks used."),
    "XS_DATA_FILE_PATH": ("Cross-section library", "Path of the xsdata file (set acelib)."),
    "DECAY_DATA_FILE_PATH": ("Decay library", "Path of the decay data file (set declib)."),
    "NFY_DATA_FILE_PATH": ("Fission yield library", "Path of the neutron-induced fission yield file (set nfylib)."),
    "RUNNING_TIME": ("Running time", "Total wall-clock running time (minutes)."),
    "TRANSPORT_CYCLE_TIME": ("Transport time", "Time spent in transport cycles (minutes)."),
    "BURNUP_CYCLE_TIME": ("Burnup time", "Time spent in depletion calculations (minutes)."),
    "CPU_USAGE": ("CPU usage", "Ratio of CPU time to wall-clock time."),
    "MEMSIZE": ("Memory", "Total memory allocated (MB)."),
    "LOST_PARTICLES": ("Lost particles", "Number of particles lost in tracking — non-zero usually means a geometry error."),
    "DT_EFF": ("Delta-tracking efficiency", "Fraction of delta-tracking collisions that were real (efficiency)."),
    "TOT_COL_EFF": ("Collision efficiency", "Fraction of real collisions among all sampled collisions."),
    "NORM_COEF": ("Normalisation coefficient", "Factor converting per-source-neutron results to the chosen normalisation."),
    "TOT_POWER": ("Total power", "Total fission power (W); value / rel. error."),
    "TOT_POWDENS": ("Power density", "Total power density (kW/g HM)."),
    "TOT_GENRATE": ("Neutron generation rate", "Total fission neutron production rate."),
    "TOT_FISSRATE": ("Fission rate", "Total fission rate."),
    "TOT_CAPTRATE": ("Capture rate", "Total capture rate."),
    "TOT_ABSRATE": ("Absorption rate", "Total absorption rate."),
    "TOT_LEAKRATE": ("Leakage rate", "Total neutron leakage rate."),
    "TOT_FLUX": ("Total flux", "Geometry-integrated flux."),
    "TOT_ACTIVITY": ("Activity", "Total activity of burnable materials (Bq)."),
    "TOT_DECAY_HEAT": ("Decay heat", "Total decay heat of burnable materials (W)."),
    "TOT_SF_RATE": ("SF rate", "Total spontaneous fission rate (1/s)."),
    "INI_FMASS": ("Initial fissile mass", "Initial mass of fissile/heavy metal (kg)."),
    "TOT_FMASS": ("Fissile mass", "Current heavy-metal mass (kg)."),
    "BURN_MATERIALS": ("Burnable materials", "Number of burnable material zones."),
    "BURN_MODE": ("Burnup solver", "1 = TTA, 2 = CRAM."),
    "BURN_STEP": ("Burnup step", "Index of the depletion step (0 = initial)."),
    "BURNUP": ("Burnup", "Burnup (MWd/kgU): cumulative value from the depletion history, and the cumulative value realised in the calculation."),
    "BURN_DAYS": ("Irradiation time", "Cumulative irradiation time (days)."),
    "FIMA": ("FIMA", "Fissions per initial metal atom."),
    "ANA_KEFF": ("Analog k-eff", "Analog estimate of k-eff. Pairs of value / relative error: total, prompt, delayed contributions."),
    "IMP_KEFF": ("Implicit k-eff", "Implicit (combined) estimate of k-eff — usually the one to report."),
    "COL_KEFF": ("Collision k-eff", "Collision estimator of k-eff."),
    "ABS_KEFF": ("Absorption k-eff", "Absorption estimator of k-eff."),
    "ABS_KINF": ("Absorption k-inf", "Infinite multiplication factor (leakage removed)."),
    "GEOM_ALBEDO": ("Geometrical albedo", "Albedo of the outer boundary (x, y, z)."),
    "SIX_FF_ETA": ("Six-factor η", "Six-factor formula: reproduction factor η."),
    "SIX_FF_F": ("Six-factor f", "Thermal utilisation factor."),
    "SIX_FF_P": ("Six-factor p", "Resonance escape probability."),
    "SIX_FF_EPSILON": ("Six-factor ε", "Fast fission factor."),
    "SIX_FF_LF": ("Six-factor L_f", "Fast non-leakage probability."),
    "SIX_FF_LT": ("Six-factor L_t", "Thermal non-leakage probability."),
    "SIX_FF_KINF": ("Six-factor k-inf", "k-inf from the four-factor formula."),
    "SIX_FF_KEFF": ("Six-factor k-eff", "k-eff from the six-factor formula."),
    "ADJ_IFP_IMP_BETA_EFF": ("β_eff (IFP)", "Effective delayed neutron fraction from iterated fission probability (total, then per group)."),
    "ADJ_IFP_GEN_TIME": ("Generation time (IFP)", "Mean neutron generation time Λ (s), IFP method."),
    "ADJ_IFP_LIFETIME": ("Prompt lifetime (IFP)", "Prompt neutron lifetime (s), IFP method."),
    "ADJ_IFP_ROSSI_ALPHA": ("Rossi-α (IFP)", "Prompt neutron decay constant (1/s)."),
    "ADJ_NAUCHI_BETA_EFF": ("β_eff (Nauchi)", "Effective delayed neutron fraction, Nauchi method."),
    "ADJ_NAUCHI_GEN_TIME": ("Generation time (Nauchi)", "Generation time (s), Nauchi method."),
    "ADJ_PERT_BETA_EFF": ("β_eff (perturbation)", "Effective delayed neutron fraction, perturbation method."),
    "FWD_ANA_BETA_ZERO": ("β₀ (analog)", "Physical delayed neutron fraction (analog)."),
    "FWD_ANA_LAMBDA": ("λ (analog)", "Delayed neutron precursor decay constants."),
    "GC_UNIVERSE_NAME": ("Group-constant universe", "Universe these homogenised constants belong to (set gcu)."),
    "MACRO_NG": ("Few-group count", "Number of energy groups in group constants."),
    "MACRO_E": ("Few-group boundaries", "Energy group boundaries (MeV)."),
    "INF_FLX": ("Infinite-spectrum flux", "Group-wise flux (value / rel. err per group)."),
    "INF_KINF": ("k-inf from group constants", "Infinite multiplication factor from homogenised constants."),
    "INF_TOT": ("Σ_tot", "Total macroscopic cross section per group (1/cm)."),
    "INF_ABS": ("Σ_a", "Absorption cross section per group."),
    "INF_CAPT": ("Σ_c", "Capture cross section per group."),
    "INF_FISS": ("Σ_f", "Fission cross section per group."),
    "INF_NSF": ("νΣ_f", "Fission neutron production cross section per group."),
    "INF_KAPPA": ("κ", "Energy released per fission (MeV)."),
    "INF_INVV": ("1/v", "Inverse neutron speed per group (s/cm)."),
    "INF_DIFFCOEF": ("Diffusion coefficient", "Group diffusion coefficient (cm), infinite spectrum."),
    "INF_TRANSPXS": ("Σ_tr", "Transport cross section per group."),
    "INF_REMXS": ("Σ_r", "Removal cross section per group."),
    "INF_CHIT": ("χ_total", "Total fission spectrum per group."),
    "INF_CHIP": ("χ_prompt", "Prompt fission spectrum per group."),
    "INF_CHID": ("χ_delayed", "Delayed fission spectrum per group."),
    "B1_KINF": ("k-inf (B1)", "k-inf after B1 leakage correction."),
    "B1_BUCKLING": ("Critical buckling", "Critical buckling from B1 calculation."),
    "B1_DIFFCOEF": ("Diffusion coefficient (B1)", "Leakage-corrected diffusion coefficient."),
    "CMM_DIFFCOEF": ("Diffusion coefficient (CMM)", "Cumulative migration method diffusion coefficient."),
    # dep.m
    "NNUC": ("Number of nuclides", "Rows of each composition matrix (plus 'lost data' and 'total')."),
    "BU": ("Burnup points", "Burnup at each step (MWd/kgU)."),
    "DAYS": ("Time points", "Irradiation time at each step (days)."),
    "ZAI": ("Nuclide ZAIs", "ZAI of each matrix row (666 = lost, 0 = total)."),
    "NAMES": ("Nuclide names", "Name of each matrix row."),
}

PREFIX_RULES = [
    ("INF_", "Infinite-spectrum group constant", "Homogenised few-group constant (no leakage correction). Pairs: value, rel. error for each group."),
    ("B1_", "B1 leakage-corrected group constant", "Few-group constant from the B1 fundamental-mode calculation."),
    ("CMM_", "CMM group constant", "Cumulative migration method constant."),
    ("DF_", "Discontinuity factor", "Assembly discontinuity factor data (set adf)."),
    ("PPW_", "Pin-power form factor", "Pin-power reconstruction data (set ppw)."),
    ("ALB_", "Albedo", "Partial albedos (set alb)."),
    ("ADJ_", "Adjoint-weighted kinetic parameter", "Kinetic parameter from adjoint-weighted estimators."),
    ("FWD_", "Forward kinetic parameter", "Kinetic parameter from forward (analog) estimators."),
    ("SIX_FF_", "Six-factor formula", "Factor of the six-factor formula."),
    ("TOT_", "Total over burnable materials", "Summed quantity (dep.m: matrix rows = nuclides, columns = steps)."),
    ("MAT_", "Material-wise quantity", "dep.m data for one burnable material: rows = nuclides, columns = steps."),
    ("DET", "Detector", "Detector results: 12 columns — bin indices (energy, universe, cell, material, lattice, reaction, z, y, x), value, relative error."),
    ("HIS_", "History data", "Cycle-wise values (set his 1)."),
    ("ANA_", "Analog estimate", "Analog estimator."),
    ("IMP_", "Implicit estimate", "Implicit estimator."),
]

DEP_SUFFIX = {"ADENS": "atomic density (1/b·cm)", "MDENS": "mass density (g/cm³)", "A": "activity (Bq)",
              "H": "decay heat (W)", "SF": "spontaneous fission rate (1/s)", "GSRC": "photon emission rate (1/s)",
              "ING_TOX": "ingestion toxicity (Sv)", "INH_TOX": "inhalation toxicity (Sv)", "VOLUME": "volume (cm³)",
              "BURNUP": "burnup (MWd/kgU)"}


def serpent_var_entry(name: str):
    if name in SERPENT_VARS:
        t, d = SERPENT_VARS[name]
        return card(name, t, f"{name} (idx, [1: N]) = [ value  rel.err ... ];", d, url=SERPENT_OUT)
    import re
    m = re.match(r"(MAT_(.+)|TOT)_(ADENS|MDENS|A|H|SF|GSRC|ING_TOX|INH_TOX|VOLUME|BURNUP)$", name)
    if m:
        who = f"material '{m.group(2)}'" if m.group(2) else "all burnable materials"
        return card(name, f"{DEP_SUFFIX[m.group(3)].capitalize()} — {who}", f"{name} = [ rows: nuclides (see NAMES) × columns: steps (see DAYS) ];",
                    f"Depletion output: {DEP_SUFFIX[m.group(3)]} of each nuclide at each step for {who}. "
                    "Last two rows are 'lost data' and 'total'.", url=SERPENT_OUT)
    if name.startswith("DET") and name.endswith("E") and len(name) > 4:
        return card(name, "Detector energy grid", f"{name} = [ E_low  E_high  E_mid ];",
                    "Energy bin boundaries (MeV) of the detector's energy grid.", url=SERPENT_OUT)
    for pre, t, d in PREFIX_RULES:
        if name.startswith(pre):
            return card(name, t, f"{name} = …", d, url=SERPENT_OUT)
    return None


MCNP_TABLES = {
    "10": "source coefficients and distribution", "30": "tally description", "40": "material composition",
    "50": "cell volumes and masses", "60": "cell importances", "72": "cell temperatures",
    "100": "cross-section tables", "110": "first 50 starting histories", "126": "particle activity in each cell",
    "128": "universe map", "140": "nuclide activity in each cell", "160": "TFC bin tally analysis",
    "161": "f(x) unnormalised tally density", "162": "cumulative tally density",
    "170": "source distribution frequency", "175": "estimated keff results by cycle",
    "178": "estimated keff results by batch size",
}

MCNP_OUT_REF = build([
    card("keff", "Final k-eff estimate",
         "the final estimated combined collision/absorption/track-length keff = K with an estimated standard deviation of S",
         "Combined estimator of k-eff over active cycles — the value normally reported.", url="https://mcnp.lanl.gov/manual.html"),
    card("tfc", "Tally fluctuation chart checks",
         "results of 10 statistical checks for the estimated answer for the tally fluctuation chart (tfc) bin of tally N",
         "Ten checks on the TFC bin: mean behaviour, relative error R < 0.1 (0.05 for point detectors) and decreasing ∝ 1/√N, "
         "variance of the variance VOV < 0.1 and decreasing, figure of merit constant, and the slope of the history-score "
         "PDF tail > 3. Results that miss checks should be treated with caution.", url="https://mcnp.lanl.gov/manual.html"),
    card("tally", "Tally listing",
         "1tally  N  nps = …\n tally type T …\n cell C\n   energy   value   rel.err\n   total    value   rel.err",
         "Each bin: upper energy bound (MeV), mean per source particle, relative error (1σ/mean).",
         url="https://mcnp.lanl.gov/manual.html"),
    card("warning", "Warning", "warning.  …", "Non-fatal message — read it; many indicate input mistakes.",
         url="https://mcnp.lanl.gov/manual.html"),
    card("fatal", "Fatal error", "fatal error.  …", "The run stopped (or will stop) because of this error.",
         url="https://mcnp.lanl.gov/manual.html"),
    card("print table", "Print table", "1<title>   print table NN", "Standard output table; controlled with the PRINT card.",
         url="https://mcnp.lanl.gov/manual.html"),
])

TAPE6_REF = build([
    card("Table I", "(α,n) neutron production by target",
         "target  frac  source  E_alpha  alpha rate  p(E)  neutron rate",
         "One block per target and source nuclide; 'Total (this target)' after each target and 'Total (all targets)' at the end. "
         "Rates in neutrons/s/cm³.", url="https://www.osti.gov/biblio/976142"),
    card("Table II", "Spontaneous fission neutron production",
         "source  atom density  decay const  SF branching  neutron rate",
         "One row per source nuclide; final 'Total:' line is the SF neutron source (n/s/cm³).",
         url="https://www.osti.gov/biblio/976142"),
    card("Table III", "Delayed neutron production", "source  …  neutron rate",
         "Present only when delayed neutrons apply; final 'Total:' line.", url="https://www.osti.gov/biblio/976142"),
    card("Total (all targets)", "Total (α,n) source", "Total (all targets):  R",
         "Sum of (α,n) neutron production over all targets and source nuclides (n/s/cm³).",
         url="https://www.osti.gov/biblio/976142"),
    card("Total (this target)", "(α,n) source of one target", "Total (this target):  R",
         "(α,n) neutrons produced on this target nuclide (n/s/cm³).", url="https://www.osti.gov/biblio/976142"),
])

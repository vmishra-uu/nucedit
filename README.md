# NucEdit

A Sublime Text–style editor for Monte Carlo transport inputs, with syntax
highlighting and a built-in card reference for **Serpent 2**, **MCNP**,
**OpenMC** (Python API and XML), **SCALE 6.1 / 6.3** and **SOURCES-4C**. It also
handles Slurm job scripts and reads the output files of these codes.

![NucEdit with a Serpent deck, the symbol outline and the card reference](docs/images/overview.png)

- Hover any card or value for an explanation; F1 opens the full reference entry.
- Context-aware completion and snippets (e.g. a whole lattice grid from NX × NY).
- An **Output Inspector** that plots and tabulates Serpent, MCNP, SCALE and SOURCES-4C results.
- **Run Serpent, MCNP, SCALE, OpenMC and SOURCES-4C** on this computer or on SSH servers (directly or through Slurm), follow the output live and get the results back.
- An optional **Claude assistant** that answers questions about your inputs and outputs, compares runs and plots results (uses your own Claude API key).
- A material library, 18 themes, and installers for macOS and Windows.

The full user manual is [`docs/NucEdit_User_Manual.pdf`](docs/NucEdit_User_Manual.pdf).

## Install and run

**As an app (no Python needed).** Install the macOS `.dmg` or the Windows setup `.exe`
(built as described in [Building the installers](#building-the-installers)):

- **macOS**: open `NucEdit-<version>-macos-<arm64|x86_64>.dmg` and drag NucEdit to Applications.
- **Windows**: run `NucEdit-<version>-windows-x64-setup.exe`. No administrator rights needed. It adds a
  Start-menu entry, an uninstaller and optionally "Open with" entries. There is also a portable `.zip`.

Double-clicking a file, or "Open With ▸ NucEdit", opens it in the running window rather than
starting a second copy.

**From source (for development).**

```bash
cd nucedit
python3 -m pip install -e .        # installs PyQt6, anthropic, keyring, paramiko and the `nucedit` command
nucedit                            # or: python3 -m nucedit  [files or folder]
nucedit --new-instance             # a separate window instead of reusing the running one
nucedit --selftest                 # check every language and parser (exit code 0 = OK)
```

The editor reopens your last session (open files, folder, theme, window layout).
Try it on `examples/`, which has a deck for each language, or use File ▸ New from Template.

## What it does

| | Serpent 2 | MCNP | OpenMC | SOURCES-4C |
|---|---|---|---|---|
| Syntax highlighting | cards, `set` options, surface types, ZAIDs, `%` and `/* */` comments | aware of the message/title/cell/surface/data blocks; ZAIDs, S(α,β), `$` comments, `&` continuations; flags text past the column limit | Python + `openmc.*`; XML tags and attributes | colours each value by the variable it stands for; flags extra or short lines |
| Hover + F1 reference | every card plus 115 `set` options; surface parameters named | data cards, all surface mnemonics and macrobodies, cell parameters, SDEF variables, KCODE/CUT fields | classes, methods, attributes (it works out each variable's type) and XML elements | the meaning of every line and value (parsed from card 2 onwards) |
| Inline hints | — | — | — | card labels and nuclide names at the end of each line |
| Go to definition (F12 / ⌘-click) | materials, surfaces, cells, universes, detectors, energy grids, thermal libraries (uses context) | materials, surfaces, cells, universes, TR, source distributions | variables; XML ids | — |
| Go to symbol (⌘R) + outline | ✓ | ✓ | ✓ | nuclides, titles |

## SCALE (6.1 and 6.3)

One `.inp` file can hold several sequences, each with its own input style, and
NucEdit follows them line by line:

- **Classic sequences** (`=csas5/6`, `=t-depl`, `=t-newt`, `=t5/t6-depl`, `=mavric`, `=tsunami-*`, …).
  - Highlighting covers the title and library lines, `read …`/`end …` blocks, standard compositions, mixture numbers, KENO V.a and KENO-VI/NEWT shapes, `key=value` parameters, FIDO repeats (`2p50`, `9r1`), `$alias` names and `'` comments.
  - Hover explains sequences, libraries, blocks, every KENO parameter, shapes (naming each dimension: `0.4096` = **R** of cylinder), cell-data keywords and burn-data keys. On a mixture number it shows that mixture's composition, including mixtures reached through a TRITON `$alias`.
  - Go to definition works for mixtures, units, arrays and aliases.
- **ORIGEN block input** (`=origen`, SCALE 6.2+): `case(){ lib{} mat{} time{} … }`, `%` comments, nuclide names. Hover shows which block a keyword sits in.
- **Polaris** (`=polaris`, SCALE 6.2+): cards, `MAT.n` names, `:` separators, `%` comments.
- **ORIGEN-S / ARP / OPUS FIDO arrays** (`#origens`, SCALE 6.1): `n$$` and `n**` arrays, `t` terminators.

![A SCALE 6.1 CSAS5 deck with the library hint and the parameter hint of a KENO V.a cylinder](docs/images/scale_input.png)

**Version checks.** View ▸ **SCALE Version** is Auto, 6.1 or 6.3. On Auto, the version is detected from the library names and sequences in the file; the status bar shows the version in use.
- An inline hint after the library line gives its evaluation and group structure, e.g. `ENDF/B-VII.1 · 252 n`.
- The hint warns when a library or sequence is not listed for the chosen version, e.g. `v7-238` in 6.3, or `=polaris` in 6.1.
- Library completion shows that version's libraries first.

Library lists come from the SCALE 6.3 manual table and the SCALE 6/6.1 manual. The KENO parameter list is the one KENO prints itself.

**Completion and snippets.**
- Whole decks after `=` (CSAS5, CSAS6, T-DEPL, ORIGEN, Polaris).
- Block names after `read `, and the open block after `end `.
- Composition lines with the next free mixture number, shape lines with their dimensions as fields, and `latticecell` lines.
- Defined mixtures after `media`, `mix=` and cell-data radii; units after `hole`.
- Values for `typ=`, boundary conditions and yes/no parameters.
- Parameter hints show the current slot (`cylinder MIX BIAS [R] +Z -Z`).

The material library writes SCALE `read comp` lines as atom densities (`u-235 4 0 1.0569e-03 600 end`) with the next free mixture number. File ▸ New from Template has SCALE 6.1 and 6.3 starter decks.

## Output files

![Output Inspector: nuclide densities from a Serpent _dep.m file](docs/images/inspector_serpent_dep.png)

NucEdit recognises output files by name or content. It highlights them, explains
what you hover over, and parses them into the **Output Inspector**
(⌘⇧I, docked on the right). The inspector has three parts:

- a summary of key results (click a value to jump to its line)
- interactive plots: hover a point for its value, export as CSV or PNG
- a table and an outline

| File | Highlighting & hover | Inspector |
|---|---|---|
| Serpent `_res.m` | Relative errors are dimmed, and errors above 5 % are flagged red. Hovering a variable explains it and decodes the values: `ANA_KEFF` shows total/prompt/delayed in pcm, `BURNUP` shows history vs realised. Inline hints next to k-eff lines show `1.30254 ± 69 pcm`. | k-eff estimators, burnup, β_eff, Λ, running time, lost particles. Plots any variable or group-constant component vs burnup, days or run index, with 1σ error bars. Picks a universe when several `gcu` are used. |
| Serpent `_dep.m` | Hovering a number in a composition matrix tells you which nuclide and step it is, e.g. *Pu239 at step 4 (360 days)*. | Nuclide count, steps, materials, top nuclides. Plots densities, activities or decay heat of chosen nuclides vs time or burnup (log/linear) for any material or totals. |
| Serpent `_det.m` | Hovering a column gives its meaning (energy bin, … value, rel. error) and the absolute 1σ. | Detector totals. Plots energy spectra as histograms, optionally per unit lethargy. Shows the full 12-column table. |
| Serpent `_his.m`, other `.m` | Generic | Plots any array column vs cycle. |
| Serpent `.bumat` | Serpent highlighting and card hover | Burnup and time of the step. Top-N nuclides per material (bar chart) and full composition table. |
| SOURCES-4C `tape6` | Tables, totals, nuclides | (α,n), spontaneous fission and delayed totals and the (α,n) share. Bar charts by target and by SF nuclide. |
| SCALE output (`*.out`) | Banners, `module … will be called`, warnings/errors (`***** warning *****`, `Parse Error`), final results table, TRITON steps. Hover a generation row for the running average ± pcm, a final k-eff for its 95 % interval, or a concentration-table cell for its nuclide and time. | Per sequence in the file: title, status, run time. **KENO**: best-estimate k-eff in pcm, ν̄, energy of the average lethargy of fission, generation time, χ² test, Shannon-entropy convergence tests (failures flagged), forward/adjoint runs for TSUNAMI. Plots of k-eff by generation with the running average, Shannon entropy, and k vs generations skipped. **TRITON**: k vs burnup and k vs time. **XSDRNPM**: λ. **ORIGEN/OPUS**: concentration tables plotted over time for any nuclides. Warnings/errors outline, peak memory, and a note if the run never reached "SCALE is finished". |
| MCNP output (`outp`, `*.o`) | Warnings, fatal errors, tallies, print tables, k-eff. Hover a tally bin for value ± σ with its tally and cell. | Code version, final k-eff, run length, CPU time, warnings. Per-tally total with TFC checks passed (missed checks are flagged). Tally spectra per segment (optionally per lethargy). Outline of tallies, print tables and warnings. |

Files above 150,000 lines open without syntax colouring to stay responsive.
Parsing runs in the background. Example outputs are in `examples/outputs/` and `examples/scale/` (the SCALE `.out` files there are synthetic, in the layout of real listings).

## Running codes

![A Serpent job running on a server, with its live output in the Jobs panel](docs/images/jobs.png)

**Run ▸ Run Current File…** (⌘B) runs the open input with its code, on this computer or on a server you
reach over SSH. **Run ▸ Run Again** (⌘⇧B) repeats the last run of that file without the dialog.

| Code | Default command (editable per server) |
|---|---|
| Serpent 2 | `sss2 -omp {threads} {input}` (MPI: `mpirun -np N sss2 …`) |
| MCNP | `mcnp6 i={input} o={stem}.o r={stem}.r tasks {threads}` |
| SCALE | `scalerte {input}` (SCALE 6.1: set the executable to `batch6.1`) |
| OpenMC | `openmc -s {threads}` in the input's folder, or `python3 script.py` for Python models |
| SOURCES-4C | `sources4c`, with the input copied to `tape1` |

- **This computer**: the code runs in the input's folder, and its output streams into the **Jobs** panel
  (⌘⇧J). On macOS NucEdit uses your login shell's environment, so `PATH`, `SERPENT_DATA`, `DATAPATH` and
  similar settings from `~/.zshrc` apply.
- **A server**: NucEdit copies the input, plus the files it refers to (Serpent `include` files and other
  quoted file names, MCNP `read file=`, SCALE `${INPDIR}` files, OpenMC XML), into a new folder under the
  server's run folder. It then starts the job **directly** (a background process that keeps running when you
  close NucEdit) or **through Slurm** (`sbatch`, with partition, time limit, nodes, account and extra `#SBATCH`
  lines). It follows the log, and when the job ends it copies the new files back next to your input (or into
  a sub-folder) and opens the main output in the Output Inspector. Restart files (`runtp*`, `*.r`) and very
  large files are skipped by default.
- **Jobs** shows each run's status, run time and live output, with **Cancel** (`kill`/`scancel`),
  **Download**, **Open Output** and **Copy Path**. Server jobs are checked again when NucEdit starts.

**Setting up a server.** Open **Run ▸ Servers…**, click **Add Server** and enter the host (or a `Host` alias
from `~/.ssh/config`), user and run folder. Under **Codes and environment**, add the lines your jobs need,
e.g. `export SERPENT_DATA=…`, `export DATAPATH=…` or `module load …`, and the executables if they are not
on the `PATH`. **Test Connection** logs in and reports which codes and `sbatch` it can find.

**Logging in.** NucEdit uses your SSH agent and keys (`~/.ssh/id_*` or a key file you choose), and asks for
a password or key passphrase when needed. It can remember them in the system keychain. Jump hosts
(`ProxyJump`) are supported. The first time you connect to a server, NucEdit shows its key fingerprint and
asks you to trust it; trusted keys go to `~/.nucedit/known_hosts`. For password-free logins, create a key
with `ssh-keygen` and copy it to the server with `ssh-copy-id user@server`.

## Claude assistant

![The Claude assistant comparing k-eff over burn-up and plotting it in the Output Inspector](docs/images/assistant.png)

View ▸ **Toggle Claude Assistant** (⌘⇧L) opens a chat panel where you can ask Claude about the
files you have open or in the project folder, for example:

- "Summarize the results in this output" or "Did the KENO run converge?"
- "Compare the final k-eff of all `_res.m` files in this folder against the reference case"
- "Plot Pu-239 against burn-up for these three cases"
- "Why would this lattice card fail?" (select the lines and use **Ask Claude about Selection** from the
  right-click menu)

Claude works through NucEdit's own tools instead of reading raw files: it lists files, reads line
ranges, searches, parses outputs with the same parsers as the Output Inspector, runs exact statistics
(weighted means, fits, differences in pcm, z-scores), looks up cards in the reference, draws plots in
the Output Inspector and proposes edits.

**Your files stay under your control.** NucEdit asks before Claude reads any file or folder
(*Allow*, *Allow all this chat*, *Deny*), and every edit Claude proposes is shown first and needs your
OK. Approved file data is sent to Anthropic's Claude API. Check your organisation's rules before
sharing export-controlled or confidential input decks. In settings you can instead let Claude read the
open tabs and project folder without asking. Set the environment variable `NUCEDIT_DISABLE_AI=1` to
remove the feature on a computer.

**API key.** The assistant uses the Claude API with your own key, billed to your Claude Console
account (a Claude.ai Pro/Max subscription does not cover it). Create a key at
[platform.claude.com/settings/keys](https://platform.claude.com/settings/keys) and paste it in Help ▸
**Claude Assistant Settings…**. NucEdit stores it in the macOS Keychain or Windows Credential Manager;
the `ANTHROPIC_API_KEY` environment variable takes priority if set. Settings also choose the model
(Claude Sonnet 5.5 by default) and extended thinking. The panel footer shows the tokens used in the
conversation.

Claude can make mistakes. Its answers name the file (and line, when known) each number comes from,
so check important numbers against the files.

## Themes and looks

![The six NucEdit original themes](docs/images/themes_originals.png)

There are 18 themes. Open **View ▸ Select Theme…** (⌘K ⌘T) and use ↑/↓ to
preview them live:

- **Dark:** Tokyo Night (default), Catppuccin Mocha, Dracula, One Dark, Nord, Gruvbox Dark, Monokai, Mariana
- **Light:** GitHub Light, Solarized Light, Catppuccin Latte, Breakers
- **NucEdit originals:**
  - Sedona Dusk: red rock and juniper at sundown
  - Nordic Glow: aurora over a polar night
  - Miami Sunset: neon palms and synthwave
  - Cherenkov Glow: the blue glow of a reactor pool
  - Sakura Dawn (light): cherry blossom, first light
  - Alpine Snow (light): crisp air above the tree line

To add your own, copy any `Theme(...)` block in `nucedit/themes.py`, change
the colours, and add it to `THEMES`.

Each theme colours the editor, panels, menus, status bar and the generated
icons (chevrons, close buttons, checkboxes).

Under the **View** menu you'll also find:

- **Minimap**: a syntax-coloured overview. Click or drag it to scroll.
- **Indent guides**: dotted lines at each indentation level, continuing through blank lines.
- **Animated caret**: the cursor fades in and out smoothly, in the theme's caret colour.
- **Change markers**: the gutter marks lines you've added (green), modified (amber) or deleted (red) since the last save.
- **Line spacing**: compact, comfortable or relaxed.
- **Font…**: pick any monospaced font. JetBrains Mono or SF Mono is used automatically if installed.
- **Distraction-free mode** (⌃⌘⇧F, Shift+F11 elsewhere): full screen, centred ~100-column text, no chrome.

Other touches:

- Tabs, the sidebar and the status bar show a coloured badge for each language. The status-bar badge also lets you switch syntax.
- The command palette and the Go to … panels are rounded, with drop shadows.
- Empty tabs show a start screen with the main shortcuts.
- The app has an atom icon.

## Context-aware completion

<img src="docs/images/completion.png" width="49%"> <img src="docs/images/completion_grid.png" width="49%">

Completions depend on where the cursor is in the card. Accepting a snippet
puts you in its fields: **Tab / Shift+Tab** moves between them, **Esc**
leaves. A hint above the line shows which parameter you're on.

- **Serpent**
  - Typing `lat` lists every lattice type. For types 1–3, filling in NX and NY and tabbing out generates the NX×NY universe grid from your defined pins. Type 9 generates the Z/U lines.
  - `surf NAME ␣` lists surface types; each one expands to its parameters (`cyl X0 Y0 R`).
  - In `cell`, each position offers the right thing: universes, then materials or fill/void/outside, then universes after `fill`, then surfaces (including after `-`, `#`, `:`).
  - `set ␣` lists all options with their syntax. Values are offered where there's a fixed choice (`set bc` → 1/2/3, `pcc`, `opti`, `bumode` …). Material and universe names are offered where a set option expects one. Library paths come from `$SERPENT_DATA` and the file's folder.
  - In `det`/`src`, options are offered, and after `dc`/`dm`/`du`/`de`/`ds` (or `sc`/`sm`/`su`/`ss`) the matching defined names. While you type an option's numeric arguments, nothing pops up.
  - `mat NAME ␣` offers the material library.
- **MCNP**
  - Data cards are snippets: `kcode`, `sdef` variants, `m` (next free number), `f4` + `e4`, `fmesh`, `fm`, `*tr` …
  - Cell cards offer materials, surfaces, complements and parameters (`imp:n=`, `fill=`, `u=` …).
  - Surface cards offer mnemonics and macrobodies, expanded to their parameters.
  - Tally cards offer cells or surfaces; `sdef var=` offers cells, surfaces, distributions and values; `fm` offers reactions.
- **OpenMC**
  - `obj.` lists the methods and attributes of the object's class; `openmc.` lists classes.
  - Inside a call you get its keyword arguments, with the active one marked in the signature hint.
  - Inside strings you get valid values: `boundary_type`, `set_density` units, scores, S(α,β) names, elements, group structures.
- **SOURCES-4C**: the hint tells you which card belongs on the current line, even an empty one. Nuclide lines suggest ZAIDs; Z lines suggest elements; `idd`, `id` and `isg` suggest their values.
- **OpenMC XML**: tags, attributes per element, and attribute values (surface types, boundary, units …).

## Material library

Edit ▸ **Insert Material from Library…** (⌘⌥M), or pick one from the
completion list after `mat NAME` / `mN` or in a SCALE `read comp` block. The library has 31 materials:
UO2, UN, UCO, U-metal, U-10Zr, TRISO layers, graphite, water, D2O, poly,
Be/BeO, Na, Pb, LBE, FLiBe, He, Zircaloy-4, SS304/316, B4C, Ag-In-Cd,
concrete, air … In the dialog you choose density, enrichment (U-235 wt%,
B-10 at%, Li-7 at%), library suffix (read from the suffixes already in your
file), and mass or atom fractions. For Serpent you can also set `tmp` and
`burn 1`; for SCALE the mixture number and temperature. It writes isotopic compositions from natural abundances:

- a Serpent `mat` (+ `moder`/`therm`)
- an MCNP `m`/`mt` card wrapped at 80 columns
- OpenMC `add_element` calls
- SCALE `read comp` lines as atom densities (`u-235 4 0 1.0569e-03 600 end`), water as `h2o`

For ENDF/B-VII–style suffixes it folds O-18 into O-16 and writes natural
carbon. Densities are room-temperature or typical values, so check them for
your conditions. S(α,β) table names are written with a "check" comment
because they depend on your data library.

## Hover lookup

Hovering a reference to something defined elsewhere shows where it's
defined. For example, hovering `-4` in an MCNP cell card shows
`*4 px -0.63 (reflecting)`, and hovering `fuel` in a Serpent `pin` card
shows its `mat` line.

## Shortcuts (⌘ on macOS, Ctrl elsewhere)

| | |
|---|---|
| Command palette | ⌘⇧P |
| Go to Anything (files, `:line`, `@symbol`, `?card`) | ⌘P |
| Go to symbol / definition / line | ⌘R / F12 or ⌘-click / ⌃G (Ctrl+G elsewhere) |
| Card reference at cursor / search the reference | F1 / ⌘⌥R (Ctrl+Shift+F1 elsewhere) |
| Find / replace / find in files | ⌘F / ⌘⌥F (Ctrl+H) / ⌘⇧F |
| Toggle comment (language-aware: `%`, `c `, `'`, `#`, `<!-- -->`) | ⌘/ |
| Duplicate / delete / move line | ⌘⇧D / ⌘⇧K / ⌃⌘↑↓ or ⌥↑↓ |
| Select next occurrence / select line / join lines | ⌘D / ⌘L / ⌘J |
| Completion | type 2+ letters or a space in a slot; ⌥/ to force (also Ctrl+Space on Windows/Linux) |
| Snippet fields | Tab / Shift+Tab, Enter to finish, Esc to leave |
| Insert material from library | ⌘⌥M |
| Toggle sidebar / reference panel / Output Inspector | ⌘K ⌘B / ⌘⇧R / ⌘⇧I |
| Toggle Claude assistant | ⌘⇧L |
| Run current file / run again / Jobs panel | ⌘B / ⌘⇧B / ⌘⇧J |
| Word wrap / zoom | ⌥Z / ⌘= ⌘- ⌘0 |

View ▸ **MCNP Line Limit** switches between 80 columns (MCNP5/X) and 128 columns (MCNP6.2+).
View ▸ **SCALE Version** sets which SCALE release (6.1 / 6.3 / auto) library and sequence checks follow.

## Language detection

By extension: `.sss .serp .serpent` (Serpent), `.i .inp .mcnp` (MCNP; `.inp`
files that start a SCALE sequence such as `=csas6` are SCALE), `.scale .scl` (SCALE),
`.py` (OpenMC if it imports openmc), `.xml` (OpenMC XML), `tape1 .s4c`
(SOURCES-4C), `.sh .slurm .sbatch` (shell). Output files: Serpent `_res.m`, `_dep.m`,
`_det*.m`, `.bumat`; MCNP `outp`/`.o`; SCALE `.out` (from its banner); SOURCES-4C `tape6`. Files without an extension,
which is common for Serpent and MCNP decks, are detected from their
content. You can override the language from the status-bar button or with
View ▸ Syntax.

## Adding your own card definitions

Help ▸ **Open User Reference Folder** creates `~/.nucedit/reference/`. Put a
JSON file per language there: `serpent.json`, `mcnp.json`, `openmc_py.json`,
`openmc_xml.json`, `scale.json` or `sources4c.json`. Each file holds a list of entries.
An entry with the same key as a built-in one replaces it.

```json
[{"key": "set mycard", "title": "My option", "syntax": "set mycard X",
  "summary": "What it does.", "params": [["X", "meaning"]],
  "options": [["kw", "kw VALUE", "meaning"]], "example": "set mycard 1",
  "url": "https://..."}]
```

Serpent `set` options use the key `set <name>`. MCNP keys are upper-case
mnemonics without numbers (`F`, `FM`, `SDEF`). After editing, use
Help ▸ Reload User Reference Files.

## Accuracy note

The reference text is condensed from the Serpent 2 syntax manual, the MCNP6
manual, the OpenMC documentation, the SCALE 6.3 manual (scale-manual.ornl.gov),
the SCALE 6 / 6.1 manual (ORNL/TM-2005/39) and the SOURCES 4C manual (LA-UR-02-1839).
The SCALE output parser was checked against real SCALE 6.2 output listings
(KENO V.a, TSUNAMI-3D, T-XSDRN, T-DEPL, ORIGEN) from public test suites; SCALE
6.1 and 6.3 print the same KENO tables. Polaris output is not parsed yet.
Field layouts differ between code versions (e.g. MCNP `PHYS`, Serpent lattice
types 11–14). Entries link to the official manual, and you should treat
that manual as authoritative.

## Acknowledgement of AI assistance

NucEdit was conceived, specified and directed by Vaibhav Mishra and developed with
substantial help from Claude, an AI assistant made by Anthropic. Claude wrote most of the
source code, the card-reference text, the documentation and the user manual, following
Vaibhav's requirements and feedback. As with any software, check results against the
official code manuals; see the accuracy note above.

## License

NucEdit is released under the [MIT License](LICENSE). It is built on PyQt6 (GPL v3) and Qt 6
(LGPL v3). The installers bundle them, so the installers as a whole are distributed under the GPL v3.
Details are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Building the installers

The builds use PyInstaller, which bundles Python, PyQt6 and NucEdit into one application.
It cannot cross-compile: build the Mac version on a Mac and the Windows version on Windows,
or let GitHub Actions build both (see below).

**macOS** (Python 3.10+ from python.org or Homebrew):

```bash
./packaging/build_macos.sh
# → dist/NucEdit.app and dist/NucEdit-0.3.0-macos-arm64.dmg (x86_64 on an Intel Mac)
```

**Windows** (Python 3.10+ from python.org; for the installer also Inno Setup 6:
`winget install JRSoftware.InnoSetup`):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# → dist\NucEdit-0.3.0-windows-x64-setup.exe and dist\NucEdit-0.3.0-windows-x64-portable.zip
```

Both scripts create a private build environment (`.build-venv`), run PyInstaller with
`packaging/nucedit.spec`, run the bundled app's self-test (`NucEdit --selftest`) and package the result.

**GitHub Actions.** `.github/workflows/build.yml` builds the Apple Silicon and Intel `.dmg` files and the
Windows installer and zip. Start it from the Actions tab (the files appear as artifacts), or push a
tag such as `v0.3.0` to also attach them to a GitHub Release. macOS minutes count extra against
the free allowance of private repositories; public repositories build for free.

**Unsigned builds.** Apps you build on your own computer open normally. Apps downloaded from the internet
without a code signature trigger a warning the first time:
- macOS: open it once, then allow it in System Settings ▸ Privacy & Security ▸ "Open Anyway". Alternatively,
  run `xattr -dr com.apple.quarantine /Applications/NucEdit.app`.
- Windows SmartScreen: "More info" ▸ "Run anyway".

To remove the warnings, sign the builds. On macOS that needs an Apple Developer ID; set
`NUCEDIT_CODESIGN_IDENTITY` and `NUCEDIT_NOTARY_PROFILE` before running `build_macos.sh`. On Windows it
needs a code-signing certificate.

**Homebrew.** `packaging/homebrew/nucedit.rb` is a cask template for your own tap
(`brew install --cask YOUR-USERNAME/tap/nucedit`) once the `.dmg` files are on a GitHub Release.

**Linux.** `pyinstaller packaging/nucedit.spec` gives `dist/NucEdit/NucEdit`. For a menu entry, copy
`packaging/nucedit.desktop` to `~/.local/share/applications/` and `nucedit/resources/icon.png` to
`~/.local/share/icons/nucedit.png`.

**App icon.** The icon (a Cherenkov-blue atom with a strip of code) is drawn by `nucedit/icons.py`.
Ready-made `icon.png`, `icon.icns` and `icon.ico` are in `nucedit/resources/`; after changing the
design run `python tools/make_icons.py`.

**Environment variables on macOS.** Apps started from the Finder or Dock don't see variables set in
`~/.zshrc`. NucEdit reads `SERPENT_DATA`, `SERPENT_ACELIB`, `OPENMC_CROSS_SECTIONS` and `DATAPATH` from
your login shell at startup, so Serpent library-path completion still works.

## Layout

```
nucedit/
  app.py              main window, menus, palettes, session
  editor.py           code editor widget (gutter, rulers, inlays, hover, line ops)
  themes.py           18 themes + stylesheet + theme-tinted SVG icons
  completion.py       completion popup, snippet sessions, parameter hints
  minimap.py          minimap widget
  icons.py            app icon, language badges, file-tree icons (drawn with QPainter)
  templates.py        starter decks (File ▸ New from Template)
  languages/          highlighter + lookup + symbols per language
  reference/          card reference data (serpent.py, mcnp.py, openmc.py, scale.py, sources4c.py)
                      + materials.py (material library, abundances, card generators)
  outputs/            output parsers (serpent_m.py, others.py, scale_out.py) + data model
  ai/                 Claude assistant: tools Claude can call (tools.py), conversation + API (session.py)
  run/                running codes: codes.py (commands, input files), profiles.py (servers),
                      ssh.py (paramiko connections), jobs.py (local, direct and Slurm jobs)
  widgets/            palette, find bar, panels, output inspector, plot widget, assistant panel,
                      runpanel.py (Run dialog, Jobs panel, Servers dialog)
  resources/          icon.png / icon.icns / icon.ico + UI svgs
tools/make_icons.py   regenerates the icon files
packaging/            nucedit.spec (PyInstaller), build_macos.sh, build_windows.ps1,
                      windows/nucedit.iss (installer), homebrew/nucedit.rb, Linux .desktop entry
.github/workflows/    build.yml: builds the .dmg / installer on GitHub Actions
docs/                 NucEdit_User_Manual.pdf, images/ (README screenshots)
LICENSE, THIRD-PARTY-NOTICES.md
```

# Third-party software

NucEdit's own source code is released under the MIT License (see `LICENSE`).
It uses the following software, which keeps its own licence:

| Component | Used for | Licence | Source |
|---|---|---|---|
| PyQt6 (Riverbank Computing) | Python bindings for Qt | GPL v3 (or commercial) | https://www.riverbankcomputing.com/software/pyqt/ · https://pypi.org/project/PyQt6/ |
| Qt 6 (The Qt Company) | GUI toolkit, shipped inside the PyQt6 wheels | LGPL v3 (some modules GPL) | https://download.qt.io/official_releases/qt/ |
| CPython | Python runtime bundled in the installers | PSF License | https://www.python.org/downloads/source/ |
| PyInstaller | builds the installers (not part of the source) | GPL v2 with a bootloader exception | https://pyinstaller.org |

**Installers (.dmg, setup .exe, portable .zip).** These bundle PyQt6, Qt and Python.
Because PyQt6 is licensed under the GPL v3, the installers as a whole are distributed
under the terms of the GPL v3. Their complete corresponding source is this repository
(at the matching release tag) plus the upstream sources listed above, at the versions
listed in the `*-build-info.txt` file published next to each installer.

**Reference text.** The card reference summarises the public manuals of Serpent 2, MCNP,
OpenMC, SCALE and SOURCES-4C in NucEdit's own words and links to them. Those manuals and
the codes themselves are not part of NucEdit and are not distributed with it.

This file is not legal advice.

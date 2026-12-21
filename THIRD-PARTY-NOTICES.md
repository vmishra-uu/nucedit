# Third-party software

NucEdit's own source code is released under the MIT License (see `LICENSE`).
It uses the following software, which keeps its own licence:

| Component | Used for | Licence | Source |
|---|---|---|---|
| PyQt6 (Riverbank Computing) | Python bindings for Qt | GPL v3 (or commercial) | https://www.riverbankcomputing.com/software/pyqt/ · https://pypi.org/project/PyQt6/ |
| Qt 6 (The Qt Company) | GUI toolkit, shipped inside the PyQt6 wheels | LGPL v3 (some modules GPL) | https://download.qt.io/official_releases/qt/ |
| CPython | Python runtime bundled in the installers | PSF License | https://www.python.org/downloads/source/ |
| PyInstaller | builds the installers (not part of the source) | GPL v2 with a bootloader exception | https://pyinstaller.org |
| Anthropic Python SDK (`anthropic`) | Claude assistant: talks to the Claude API | Apache 2.0 | https://github.com/anthropics/anthropic-sdk-python |
| httpx2, httpcore2, h11, anyio, sniffio, idna, truststore | HTTP client used by the SDK | BSD-3-Clause / MIT | https://pypi.org |
| pydantic, pydantic-core, annotated-types, typing-inspection, jiter, docstring-parser, typing-extensions | data models and JSON used by the SDK | MIT / PSF | https://pypi.org |
| opentelemetry-api | tracing hooks used by the SDK | Apache 2.0 | https://github.com/open-telemetry/opentelemetry-python |
| paramiko | SSH connections and file transfer for running codes on servers | LGPL 2.1 | https://github.com/paramiko/paramiko |
| cryptography, bcrypt, PyNaCl (bundles libsodium), invoke, cffi, pycparser | used by paramiko | Apache 2.0 or BSD-3-Clause / Apache 2.0 / Apache 2.0 (libsodium: ISC) / BSD-2-Clause / MIT / BSD-3-Clause | https://pypi.org |
| keyring (+ jaraco.*, more-itertools; pywin32-ctypes on Windows; SecretStorage, jeepney, cryptography on Linux) | stores the API key (and SSH passwords you choose to remember) in the system keychain | MIT / BSD-3-Clause / Apache 2.0 | https://github.com/jaraco/keyring |

The full licence text of each bundled package is included in the installers, in the
`licenses/` folder next to the program.

**Installers (.dmg, setup .exe, portable .zip).** These bundle PyQt6, Qt, Python and the packages above.
Because PyQt6 is licensed under the GPL v3, the installers as a whole are distributed
under the terms of the GPL v3. Their complete corresponding source is this repository
(at the matching release tag) plus the upstream sources listed above, at the versions
listed in the `*-build-info.txt` file published next to each installer.

**Claude assistant.** The optional Claude assistant sends your messages, and the file data
you approve, to Anthropic's Claude API using your own API key; that use is governed by your
agreement with Anthropic, not by NucEdit's licence. No Anthropic software other than the
open-source SDK above is included.

**Reference text.** The card reference summarises the public manuals of Serpent 2, MCNP,
OpenMC, SCALE and SOURCES-4C in NucEdit's own words and links to them. Those manuals and
the codes themselves are not part of NucEdit and are not distributed with it.

This file is not legal advice.

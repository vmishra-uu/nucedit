# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe for NucEdit.

    pyinstaller --noconfirm --clean packaging/nucedit.spec

macOS   -> dist/NucEdit.app      (wrap in a .dmg with packaging/build_macos.sh)
Windows -> dist/NucEdit/NucEdit.exe (wrap in an installer with packaging/build_windows.ps1)
Linux   -> dist/NucEdit/NucEdit

Optional environment variables:
    NUCEDIT_BUNDLE_ID          macOS bundle identifier (default org.nucedit.NucEdit)
"""
import os
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "nucedit" / "__init__.py").read_text()).group(1)
RES = ROOT / "nucedit" / "resources"

# Qt modules NucEdit never uses: keeps the bundle small
QT_EXCLUDES = [f"PyQt6.{m}" for m in (
    "QtWebEngineCore", "QtWebEngineWidgets", "QtWebEngineQuick", "QtWebChannel", "QtWebSockets", "QtQml",
    "QtQuick", "QtQuick3D", "QtQuickWidgets", "Qt3DCore", "Qt3DRender", "QtMultimedia", "QtMultimediaWidgets",
    "QtBluetooth", "QtNfc", "QtPositioning", "QtSensors", "QtSerialPort", "QtSql", "QtTest", "QtPdf",
    "QtPdfWidgets", "QtDesigner", "QtHelp", "QtOpenGL", "QtOpenGLWidgets", "QtRemoteObjects", "QtSpatialAudio",
    "QtTextToSpeech", "QtCharts", "QtDataVisualization", "QtGraphs")]


def _license_files(roots=("PyQt6", "anthropic", "keyring", "paramiko")):
    """License texts of the bundled third-party packages (Apache-2.0 and others ask for them to be included)."""
    from importlib.metadata import PackageNotFoundError, distribution
    seen, out, todo = set(), [], list(roots)
    while todo:
        name = todo.pop()
        key = re.sub(r"[-_.]+", "-", name).lower()
        if key in seen:
            continue
        seen.add(key)
        try:
            dist = distribution(name)
        except PackageNotFoundError:
            continue        # optional / other-platform dependency
        for f in dist.files or []:
            if re.search(r"(LICEN[CS]E|COPYING|NOTICE)", f.name, re.I) and ".dist-info" in str(f):
                out.append((str(f.locate()), f"licenses/{dist.metadata['Name']}"))
        for req in dist.requires or []:
            if "extra ==" in req:
                continue
            todo.append(re.split(r"[ ;<>=!~\[(]", req)[0])
    return out


a = Analysis(
    [str(ROOT / "nucedit" / "__main__.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(RES), "nucedit/resources"), (str(ROOT / "LICENSE"), "."),
           (str(ROOT / "THIRD-PARTY-NOTICES.md"), ".")] + _license_files(),
    hiddenimports=collect_submodules("nucedit") + collect_submodules("keyring.backends")
                  + ["PyQt6.QtNetwork", "PyQt6.QtSvg"],
    excludes=["tkinter", "unittest", "pydoc_data", "test"] + QT_EXCLUDES,
    noarchive=False,
)
pyz = PYZ(a.pure)

if sys.platform == "win32":
    icon = str(RES / "icon.ico")
elif sys.platform == "darwin":
    icon = str(RES / "icon.icns")
else:
    icon = str(RES / "icon.png")

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="NucEdit",
    console=False,               # no terminal window
    icon=icon,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="NucEdit", upx=False)

if sys.platform == "darwin":
    # Extensions NucEdit offers to open. Rank "Alternate": NucEdit appears in "Open With" without
    # taking over files that already have a default app (.py, .xml, .m …).
    exts = ["sss", "serp", "serpent", "srp", "s2", "inp", "i", "mcnp", "imcnp", "o", "out", "outp", "m",
            "bumat", "scale", "scl", "s4c", "src4c", "tape1", "tape6", "slurm", "sbatch", "job", "pbs", "xml",
            "py", "txt", "log"]
    app = BUNDLE(
        coll,
        name="NucEdit.app",
        icon=icon,
        bundle_identifier=os.environ.get("NUCEDIT_BUNDLE_ID", "org.nucedit.NucEdit"),
        version=VERSION,
        info_plist={
            "CFBundleName": "NucEdit",
            "CFBundleDisplayName": "NucEdit",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,      # follow light/dark mode
            "NSHumanReadableCopyright": "NucEdit",
            "LSApplicationCategoryType": "public.app-category.developer-tools",
            "CFBundleDocumentTypes": [
                {"CFBundleTypeName": "Transport code input / output",
                 "CFBundleTypeRole": "Editor",
                 "LSHandlerRank": "Alternate",
                 "CFBundleTypeExtensions": exts},
                {"CFBundleTypeName": "Plain text",
                 "CFBundleTypeRole": "Editor",
                 "LSHandlerRank": "Alternate",
                 "LSItemContentTypes": ["public.plain-text", "public.text"]},
            ],
        },
    )

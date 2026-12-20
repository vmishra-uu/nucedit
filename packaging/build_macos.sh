#!/usr/bin/env bash
# Build NucEdit.app and a drag-to-Applications .dmg on macOS.
#
#   ./packaging/build_macos.sh
#
# Output: dist/NucEdit.app and dist/NucEdit-<version>-macos-<arm64|x86_64>.dmg
# The app is built for the architecture of the Mac you run this on (Apple Silicon -> arm64).
#
# Optional signing / notarisation (needs a paid Apple Developer account):
#   export NUCEDIT_CODESIGN_IDENTITY="Developer ID Application: Your Name (TEAMID)"
#   export NUCEDIT_NOTARY_PROFILE="nucedit-notary"   # created once with: xcrun notarytool store-credentials
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="${PYTHON:-python3}"

echo "==> Python: $($PY --version)  ($(command -v $PY))"
$PY - <<'PYCHECK'
import sys
if sys.version_info < (3, 10):
    sys.exit("Python 3.10 or newer is needed (install it from python.org or with Homebrew)")
PYCHECK

echo "==> Creating build environment (.build-venv)"
$PY -m venv .build-venv
source .build-venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet . "pyinstaller>=6.10"

VERSION="$(python -c 'import nucedit; print(nucedit.__version__)')"
ARCH="$(uname -m)"
echo "==> Building NucEdit $VERSION for $ARCH"
rm -rf build dist
pyinstaller --noconfirm --clean packaging/nucedit.spec

APP="dist/NucEdit.app"
echo "==> Self-test of the bundled app"
"$APP/Contents/MacOS/NucEdit" --selftest | tail -n 1

if [[ -n "${NUCEDIT_CODESIGN_IDENTITY:-}" ]]; then
    echo "==> Signing with: $NUCEDIT_CODESIGN_IDENTITY"
    codesign --force --deep --options runtime --timestamp \
        --entitlements packaging/macos/entitlements.plist \
        --sign "$NUCEDIT_CODESIGN_IDENTITY" "$APP"
    codesign --verify --deep --strict --verbose=2 "$APP"
else
    echo "==> No signing identity set: the app keeps PyInstaller's ad-hoc signature (fine on this Mac)"
fi

echo "==> Recording component versions"
python -c "import sys, nucedit, PyQt6.QtCore as c, PyInstaller; print(f'NucEdit {nucedit.__version__}'); print(f'Python {sys.version.split()[0]}'); print(f'PyQt6 {c.PYQT_VERSION_STR}'); print(f'Qt {c.QT_VERSION_STR}'); print(f'PyInstaller {PyInstaller.__version__}')" > "dist/NucEdit-$VERSION-macos-$ARCH-build-info.txt"

echo "==> Making the disk image"
DMG="dist/NucEdit-$VERSION-macos-$ARCH.dmg"
STAGE="build/dmg"
rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "NucEdit $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null

if [[ -n "${NUCEDIT_CODESIGN_IDENTITY:-}" ]]; then
    codesign --force --timestamp --sign "$NUCEDIT_CODESIGN_IDENTITY" "$DMG"
    if [[ -n "${NUCEDIT_NOTARY_PROFILE:-}" ]]; then
        echo "==> Notarising (this can take a few minutes)"
        xcrun notarytool submit "$DMG" --keychain-profile "$NUCEDIT_NOTARY_PROFILE" --wait
        xcrun stapler staple "$DMG"
    fi
fi

deactivate
echo
echo "Done:"
echo "  $ROOT/$APP"
echo "  $ROOT/$DMG  ($(du -h "$DMG" | cut -f1))"
echo "Install: open the .dmg and drag NucEdit to Applications."

# Build NucEdit for Windows: a folder app, a portable .zip and (with Inno Setup) an installer .exe.
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
#
# Needs: Python 3.10+ (python.org, tick "Add python.exe to PATH") and, for the installer,
#        Inno Setup 6 (https://jrsoftware.org/isdl.php  or  winget install JRSoftware.InnoSetup).
# Output in dist\:
#   NucEdit\NucEdit.exe                       the app folder
#   NucEdit-<version>-windows-x64-portable.zip  unzip anywhere and run NucEdit.exe
#   NucEdit-<version>-windows-x64-setup.exe     installer (Start-menu entry, uninstaller, "Open with")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

# ---- Python
if ($env:PYTHON) { $py = @($env:PYTHON) }
elseif (Get-Command py -ErrorAction SilentlyContinue) { $py = @("py", "-3") }
else { $py = @("python") }
$pyExe = $py[0]; $pyArgs = @($py | Select-Object -Skip 1)
Write-Host "==> Python: $(& $pyExe @pyArgs --version)"
& $pyExe @pyArgs -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 'Python 3.10 or newer is needed')"
if ($LASTEXITCODE -ne 0) { throw "Python 3.10 or newer is needed" }

Write-Host "==> Creating build environment (.build-venv)"
& $pyExe @pyArgs -m venv .build-venv
$vpy = ".build-venv\Scripts\python.exe"
& $vpy -m pip install --quiet --upgrade pip
& $vpy -m pip install --quiet . "pyinstaller>=6.10"
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

$version = (& $vpy -c "import nucedit; print(nucedit.__version__)").Trim()
Write-Host "==> Building NucEdit $version"
Remove-Item build, dist -Recurse -Force -ErrorAction SilentlyContinue
& $vpy -m PyInstaller --noconfirm --clean packaging\nucedit.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

Write-Host "==> Self-test of the bundled app"
$p = Start-Process -FilePath "dist\NucEdit\NucEdit.exe" -ArgumentList "--selftest" -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "Self-test failed (exit code $($p.ExitCode))" }
Write-Host "    passed"

Write-Host "==> Recording component versions"
& $vpy -c "import sys, nucedit, PyQt6.QtCore as c, PyInstaller; print(f'NucEdit {nucedit.__version__}'); print(f'Python {sys.version.split()[0]}'); print(f'PyQt6 {c.PYQT_VERSION_STR}'); print(f'Qt {c.QT_VERSION_STR}'); print(f'PyInstaller {PyInstaller.__version__}')" | Out-File -Encoding utf8 "dist\NucEdit-$version-windows-x64-build-info.txt"

Write-Host "==> Portable zip"
$zip = "dist\NucEdit-$version-windows-x64-portable.zip"
Compress-Archive -Path "dist\NucEdit" -DestinationPath $zip -Force

Write-Host "==> Installer"
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $candidates = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
                    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe")
    $iscc = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if ($iscc) {
    & $iscc "/DAppVersion=$version" "packaging\windows\nucedit.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
} else {
    Write-Warning "Inno Setup not found: skipped the installer. Install it (winget install JRSoftware.InnoSetup) and re-run."
}

Write-Host ""
Write-Host "Done. Files in dist\:"
Get-ChildItem dist -File | ForEach-Object { "  {0}  ({1:N0} MB)" -f $_.Name, ($_.Length / 1MB) }

; Inno Setup script for NucEdit (https://jrsoftware.org/isinfo.php)
; Built by packaging\build_windows.ps1, which passes /DAppVersion=x.y.z
; Installs per user by default (no administrator rights needed); the first page lets you choose all users.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "NucEdit"
#define AppExe "NucEdit.exe"

[Setup]
AppId={{A969706D-606C-4212-B98B-75D86BF58F5E}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=NucEdit
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=NucEdit-{#AppVersion}-windows-x64-setup
SetupIconFile=..\..\nucedit\resources\icon.ico
LicenseFile=..\..\LICENSE
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
Name: "openwith"; Description: "Add NucEdit to ""Open with"" for Serpent, MCNP, SCALE and SOURCES-4C files"; GroupDescription: "Explorer integration:"
Name: "contextmenu"; Description: "Add ""Open with NucEdit"" to the right-click menu of all files"; GroupDescription: "Explorer integration:"; Flags: unchecked

[Files]
Source: "..\..\dist\NucEdit\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

Source: "..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\THIRD-PARTY-NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; ProgID used by "Open with"; existing default programs are left alone
Root: HKA; Subkey: "Software\Classes\NucEdit.Document"; ValueType: string; ValueName: ""; ValueData: "Transport code input/output"; Flags: uninsdeletekey; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\NucEdit.Document\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExe},0"; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\NucEdit.Document\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\{#AppExe}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\.sss\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.serp\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.serpent\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.inp\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.i\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.mcnp\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.o\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.out\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.outp\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.m\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.bumat\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.scale\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.s4c\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.tape1\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.tape6\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.slurm\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.sbatch\OpenWithProgids"; ValueType: string; ValueName: "NucEdit.Document"; ValueData: ""; Flags: uninsdeletevalue; Tasks: openwith
; right-click "Open with NucEdit" for every file
Root: HKA; Subkey: "Software\Classes\*\shell\NucEdit"; ValueType: string; ValueName: ""; ValueData: "Open with NucEdit"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\NucEdit"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#AppExe},0"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\NucEdit\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: contextmenu

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start NucEdit"; Flags: nowait postinstall skipifsilent

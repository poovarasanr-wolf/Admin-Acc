; Inno Setup script for Admin-Acc
; Build with: ISCC.exe packaging\Admin-Acc.iss

#define MyAppName "Admin-Acc"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "POOVARASAN R - SMARTS LAB (VIT Chennai)"
#define MyAppExeName "Admin-Acc.exe"
#define MyAppIconName "admin-acc.ico"
#define MyAppURL "https://example.invalid/admin-acc"

[Setup]
AppId={{A9F3D7C2-4E8B-4D1A-9C6F-2026ADMINACC}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\src\admin_acc\resources\images\{#MyAppIconName}
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=..\Output
OutputBaseFilename=Admin-Acc_{#MyAppVersion}_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\src\admin_acc\resources\images\{#MyAppIconName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\config\admin-acc.json"; DestDir: "{app}\config"; Flags: ignoreversion onlyifdoesntexist
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIconName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIconName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

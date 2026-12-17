; Inno Setup script for Admin-Acc
#define MyAppName "Admin-Acc"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "POOVARASAN R - SMARTS LAB (VIT Chennai)"
#define MyAppExeName "Admin-Acc.exe"
#define MyAppIconName "admin-acc.ico"

[Setup]
AppId={{2026AdminACC}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://example.invalid/admin-acc
AppSupportURL=https://example.invalid/admin-acc
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
PrivilegesRequired=admin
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
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\src\admin_acc\resources\images\{#MyAppIconName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\config\admin-acc.json"; DestDir: "{app}\config"; Flags: ignoreversion onlyifdoesntexist

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIconName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIconName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

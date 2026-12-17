# Admin-Acc

Admin-Acc is a standalone lab management and classroom control console for
Windows administrator machines. It combines live screen monitoring, remote
control, demonstration, messaging, power control, file distribution and
routine lab maintenance in one application.

## User manual

For a complete step-by-step guide — system requirements, installation and build,
first-time setup, connecting to and managing client systems, every feature and
button, configuration options, troubleshooting and known limitations — see
[HOW_TO_USE.md](HOW_TO_USE.md).

- Version: 1.0.0
- License: MIT
- Copyright (c) 2026 POOVARASAN R - SMARTS LAB (VIT Chennai)
- Build by - POOVARASAN R | SMARTS LAB (VIT Chennai)

## Requirements

- Windows 10/11
- Python 3.11+ (only when running from source)
- VNC servers on target computers (default port 5900)
- WinRM visibility and administrator credentials for management tasks

RFB/VNC connections use Security Type 1 (None) when no password is
configured, which matches labs running open VNC servers. A password can be
set in Settings for deployments that require VNC authentication.

## Features

- Live Monitor: real-time thumbnails of all 70 computers, adjustable grid
  (4x4, 6x6, 8x8, 10x7), auto-reconnect, throttled frame requests, and
  double-click full-screen remote control with a view-only mode.
- Twelve administrative tabs: Deploy, Cleaner, Blocker, Delete, Control,
  Exam, Disk, Power, Scanner, Grid, Scheduler and infrastructure settings.
- WinRM multi-threaded actions with UAC elevation, administrator login
  verification, audit-log export and a persistently configured computer list.
- Demo broadcast of the administrator screen and an Attention Mode that
  displays a notice then locks the selected computers.

## Running from source

```bat
python -m pip install -r requirements.txt
python src\admin_acc\__main__.py
```

Or with the package on the path:

```bat
set PYTHONPATH=%CD%\src
python -m admin_acc
```

## Building

Run `build_all.bat`. It verifies branding, installs dependencies, produces
`dist\Admin-Acc.exe`, and builds `Output\Admin-Acc_1.0.0_Setup.exe` when
Inno Setup is available.

## Configuration

`config\admin-acc.json` holds network ranges, host lists, grid presets,
feature defaults and compatibility toggles. No password is stored in this
file; credentials live in a DPAPI-protected vault under the user data
directory.

See `docs\ARCHITECTURE.md` for the module layout and implementation phases.

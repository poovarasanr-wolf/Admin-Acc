# Admin-Acc — How to Use

Admin-Acc v1.0.0 is a Windows lab-management and classroom-control console. It lets one administrator machine monitor student desktops, run administrative tasks on many computers at once, and control lab sessions from a single window.

This manual describes only the controls, buttons, commands and configuration keys that actually exist in this codebase. Where a config key exists but is not used by the application, that is called out explicitly.

- [1. System requirements](#1-system-requirements)
- [2. Installation, build and first-time setup](#2-installation-build-and-first-time-setup)
- [3. Connecting to and managing client systems](#3-connecting-to-and-managing-client-systems)
- [4. Using each feature](#4-using-each-feature)
- [5. Configuration reference](#5-configuration-reference)
- [6. Troubleshooting](#6-troubleshooting)
- [7. Known limitations](#7-known-limitations)

---

## 1. System requirements

### Administrator machine
- **Windows 10 or Windows 11.**
- **Python 3.11+** — only needed when running from source or building.
- Python packages from `requirements.txt`: `customtkinter>=6.0`, `Pillow>=10.0`, `requests>=2.31`, and `pywin32>=306` on Windows.
- **PyInstaller** on `PATH` — needed only for `build_all.bat`; it is *not* listed in `requirements.txt`.
- **Inno Setup 6 or 7** — optional; only needed to produce the setup installer.
- Administrator rights. The packaged EXE requests elevation at launch (UAC prompt). When running from source, use an elevated terminal if a task requires elevation.

### Client (student) computers
- A **VNC server listening on port 5900** (default) for live monitoring and remote control. Admin-Acc uses its own built-in RFB client; no extra Python VNC package is required.
- **WinRM HTTP on port 5985** enabled and reachable for administrative tasks.
- An **administrator account** whose username/password you supply in Admin-Acc.
- The **administrative C$ share** (`\\PC\c$`) must be available for file deployment/collection, popup messages, script staging, kiosk mode and screenshots (these use SMB).
- Clients should be on the same workgroup/domain as the administrator machine.

### VNC authentication
- With an empty VNC password, Admin-Acc negotiates **RFB Security Type 1 (None)**.
- If you set a VNC password in Settings, it uses **Security Type 2 (VNC DES)**.
- The built-in client decodes **Raw (encoding 0)** and **Hextile (encoding 5)** framebuffer updates. Other encodings are not supported.

---

## 2. Installation, build and first-time setup

All commands below are run from the Admin-Acc project folder.

### 2.1 Run from source

```bat
python -m pip install -r requirements.txt
python src\admin_acc\__main__.py
```

Or with the package on the path:

```bat
set PYTHONPATH=%CD%\src
python -m admin_acc
```

### 2.2 Build the standalone EXE and optional installer

```bat
build_all.bat
```

`build_all.bat`:

1. Installs `requirements.txt`.
2. Runs `tools\check_zero_trace.py` — a brand check that aborts the build if legacy product names appear in the source.
3. Clears `build\`, `dist\` and `Output\`.
4. Runs PyInstaller to produce **`dist\Admin-Acc.exe`** (one-file, windowed, administrator manifest, version info from `packaging\version_info.txt`, both config files and the resources bundled).
5. If `ISCC.exe` is found under Inno Setup 6/7, compiles `packaging\Admin-Acc.iss` into **`Output\Admin-Acc_1.0.0_Setup.exe`**; otherwise prints that the installer step was skipped.

Manual alternative build definitions exist at `Admin-Acc.spec` (root) and `packaging\Admin-Acc.spec`, but `build_all.bat` does not use them — it passes the options to PyInstaller directly.

### 2.3 Install with the setup EXE

Run `Output\Admin-Acc_1.0.0_Setup.exe`. Inno Setup installs to `%Program Files%\Admin-Acc` (or the x86 equivalent), places:

- `Admin-Acc.exe`
- `admin-acc.ico`
- `config\admin-acc.json`

It creates Start Menu and optional desktop shortcuts, and launches the app after installation. On upgrade, the existing `config\admin-acc.json` is **preserved** (`onlyifdoesntexist`).

### 2.4 First launch and login

The window opens as **Admin-Acc v1.0.0** at 1440×900 (minimum 1180×720). A modal login dialog appears automatically: **Admin-Acc - Administrator Login**.

- **Administrator username** — pre-filled from config if previously saved.
- **Password** — masked.
- **Remember this credential** — saves the username/password into a DPAPI-protected vault (`credentials.dat`) under the user data folder.
- **Login** (or press **Enter**) — applies the credentials to the session. The header status changes from **"Not authenticated"** to **"Administrator session active"**.
- **Offline / Configure Only** — continues without credentials; you can browse views and configure settings, but administrative actions will not authenticate.
- **Exit** — closes the application.

The dialog also shows whether the current process is already elevated ("Elevated administrator session" or "Standard session - some actions need elevation").

### 2.5 Configure your lab targets

**Quick setup — Dashboard tab → "Lab Setup (Easy)":**

| Field | Meaning |
|---|---|
| **Common IP** | Subnet prefix, e.g. `172.16.9.` |
| **Start** / **End** | First and last IP octet, e.g. `2` and `71` (70 PCs). |
| **Admin User** | Administrator account name, e.g. `.\Administrator`. |
| **Password** | Administrator password (never pre-filled). |

Click **Save Setup**. The status line confirms `Saved: <subnet><start>-<end> (<n> PCs)` or shows `Start/End must be numbers`. Saving also writes the credential to the vault and applies it to the current session.

**Fine tuning — Settings tab** (see [section 5](#5-configuration-reference)). To use a text file of computer names instead of an IP range, set `network.target_mode` to `"hosts_file"` and `network.hosts_file` to your file (one host per line; lines starting with `#` are ignored) in the user config file. There is no UI toggle for this mode.

**Where the writable config lives:**
- Packaged app: `%APPDATA%\Admin-Acc\admin-acc.json`
- Running from source: `<project root>\Admin-Acc\admin-acc.json`

The application uses the user config if present, otherwise the bundled template `config\admin-acc.json`.

### 2.6 Prepare the clients

- Install/enable a VNC server on each client and note its port (default 5900).
- Enable WinRM on each client and open HTTP port 5985.
- Make sure the supplied account is an administrator on the clients and that administrative shares (`C$`, `ADMIN$`) are available.
- On the **administrator machine**, open **Infrastructure → Setup Local WinRM** once. This UAC-elevated action starts the local WinRM service, sets it to Automatic and sets `TrustedHosts = "*"` so workgroup clients are trusted. If you are not elevated, it requests UAC elevation via `runas`; run the button again afterwards. This setup never runs automatically at startup.

---

## 3. Connecting to and managing client systems

### 3.1 Discover computers

There are four scan buttons; all run the same ping/ARP sweep and update the shared host list:

- **Dashboard → Scan PCs Status**
- **Live Monitor → Scan PCs Status** (label briefly becomes **"Scanning..."**)
- **Grid → Scan Now**
- **Scanner → Scan Lab**

The sweep pings each target, marks it Online/Offline, and resolves MAC addresses (using the saved `mac_cache` when ARP cannot provide one). After a scan the Activity Log reports `Scan complete: <n>/<total> computers online`, the Scanner console lists each host with its state and MAC, and the Live Monitor/Grid streams are restarted for online hosts.

### 3.2 Choose which computers an action runs on

- By default an action runs on **all configured targets**.
- In the **Grid** tab, **Select All** selects every computer and **Clear** clears the selection. Clicking a grid tile selects that computer for per-computer actions. Selected hosts take priority over the configured list.
- If **Settings → "Apply actions only to scanned online PCs"** (`features.online_only_actions`) is enabled, actions are filtered to hosts marked Online by the last scan. If no scan has produced online hosts, the full configured list is used and a warning is logged.

### 3.3 Per-computer actions (Grid tab)

**Single-click** a Grid tile to open the **"<computer> - Actions"** window (400×620). It contains a **Process name** field (default `chrome.exe`) and a **MAC address** field (pre-filled from the scan), plus these buttons:

| Button | Effect |
|---|---|
| **VNC LIVE CONTROL** | Opens the remote control window in interactive mode. |
| **VNC VIEW ONLY** | Opens the remote control window in view-only mode. |
| **RDP SESSION** | Launches `mstsc /v:<address>`. |
| **CAPTURE SCREENSHOT** | Saves a JPEG to the app data `Screenshots` folder. |
| **OPEN ADMIN SHARE** | Opens `\\<address>\c$` in Explorer. |
| **PING SCAN** | Shows a message box with online/offline status. |
| **WAKE ON LAN** | Sends a magic packet to the MAC in the field. |
| **KILL PROCESS** | Force-stops the named process. |
| **LOCK SCREEN** | Locks the workstation. |
| **FORCE LOGOFF** | Forces the logged-on user off. |
| **REBOOT** | Restarts the computer. |
| **SHUTDOWN** | Shuts the computer down. |

**Double-click** a Grid tile to open the remote control window in view-only mode.

### 3.4 Remote control window

Opened by clicking a Live Monitor tile, double-clicking a Grid tile, or using the Grid VNC buttons.

- Opens at 1280×800 and goes **full screen** automatically; press **Esc** to leave full screen.
- Title is **"<host> - Control"** (interactive) or **"<host> - View"** (view-only).
- Toolbar buttons:
  - **View Only / Control** — toggles whether mouse and keyboard input is sent.
  - **Fullscreen** — re-enters full screen.
  - **External VNC** — launches an installed VNC viewer (UltraVNC, RealVNC or TightVNC paths are searched) for `<host>:<port>`.
  - **Close** — stops the stream and closes the window.
- In **Control** mode, mouse press/release/drag and key presses are forwarded to the remote desktop. In **View Only** mode they are ignored.
- The canvas first shows **"Connecting..."**, then stages, then the live frame; errors are shown there.
- Opening a remote window pauses that host's thumbnail stream; closing it resumes the stream.

### 3.5 Live thumbnails

Live Monitor and Grid show one tile per host. A live frame is labelled **"<address>  [VNC ACTIVE]"**; offline/unknown states show the state text, and failures show **"VNC ERROR"**. Frames are letterboxed into a small canvas and only refreshed when the image changes, so idle desktops stay quiet.

---

## 4. Using each feature

The left sidebar has 15 entries: **Dashboard, Live Monitor, Deploy, Cleaner, Blocker, Delete, Control, Exam, Disk, Power, Scanner, Grid, Scheduler, Infrastructure, Settings**. There is no menu bar.

The header contains **LAB CONTROL CONSOLE**, the authentication status, an **About** button, and a **Save Log** button. At the bottom is the **ACTIVITY LOG** panel with a **Cancel** button (stops a running batch), a progress bar and a read-only terminal. The footer shows the app/version/build credit and a **Ready / Working n/m** status.

Destructive actions show a **"Confirm action"** dialog — `Run <ACTION> on <n> computer(s)?` — before running. This applies to: kill, delete, logoff, reboot, shutdown, timed shutdown, cleanup, internet block, USB disable, abort shutdown and close kiosk.

### Dashboard
- Statistic cards: **TOTAL CLIENTS**, **ONLINE**, **OFFLINE**, **SELECTED**.
- **Quick Actions:** **Scan PCs Status**, **Open Live Monitor**, **Open Computer Grid**.
- **Lab Setup (Easy)** — described in [2.5](#25-configure-your-lab-targets).
- **Lab Information** — shows application, publisher, target count, VNC port, footer credit and the last 8 Activity Log lines under **Recent Activity**.

### Live Monitor
- Toolbar: **Scan PCs Status**, **Start Streams / Stop Streams**, **View Only / Interactive**, and a **Columns** dropdown with **4x4, 6x6, 8x8, 10x7**.
- **Start Streams** begins VNC thumbnails for all hosts; **Stop Streams** pauses them. The **View Only** button sets the mode used when you open a remote window (the label shows the mode you will switch *to*).
- Click or double-click any tile to open the remote control window.

### Deploy — "File Deployment"
- **Local file or folder** + **Browse**.
- **Destination on client** (default `Users\student\Desktop`).
- **START DEPLOYMENT** — copies the local file/folder to the path relative to `C:\` on each target over SMB.
- **COLLECT FROM CLIENTS** — copies the remote path back into a local directory (uses the two fields above).

### Cleaner — "Profile Cleaner"
- **User profile** dropdown: **student, Exam, Admin**.
- **Protected files (comma separated)** — file names to keep.
- Checkboxes: **Empty Desktop, Empty Documents, Empty Downloads, Empty Pictures, Empty Music, Empty Videos, Clean profile root, Clean user TEMP, Clean Windows Temp, Empty Recycle Bin**.
- **RUN CLEANUP** — deletes the contents (not the folders themselves) of the selected profile folders, optionally the profile root, user TEMP, `C:\Windows\Temp` and the Recycle Bin. Protected names are excluded.
- **QUICK TEMP CLEAR** — clears only `C:\Users\<profile>\AppData\Local\Temp` and `C:\Windows\Temp`.

### Blocker — "Site Blocker"
- **Hosts rules** textbox — paste custom hosts-file lines.
- **APPLY RULES** — backs up the target's hosts file to `hosts.accbak`, replaces it with your text and flushes DNS.
- **BLOCK ALL CATEGORIES** — replaces the hosts file with a built-in large blocklist (games, social media, VPN/proxy, file sharing, AI/chat and more).
- **UNBLOCK ALL** — replaces the hosts file with just the two localhost lines. This is a replacement, not a restore of your previous file.

### Delete — "Remote File Delete"
- **Path relative to C:** (default `Users\student\Downloads\unwanted.exe`).
- **DELETE PATH** — runs `Remove-Item -Recurse -Force` on `C:\<path>`. Confirmation dialog applies.

### Control — "Remote Control"
This is one of the action tabs (not the full-screen VNC window).
- **Message** (default `The session is ending soon. Please save your work.`), **Popup title** (default `Administrator Notice`), **Process name** (default `chrome.exe`).
- **SEND MESSAGE** — shows a full-screen, top-most notice with an **"I Understand – Acknowledge"** button in the active user session.
- **KILL PROCESS** — force-stops the process named above (`.exe` suffix is stripped). Confirmation applies.
- **LOCK SCREEN** — locks the workstation.
- **ATTENTION MODE** — sends the message as an "Attention Required" popup and then locks the screen.
- **FORCE LOGOFF** — forced logoff of the current user.
- **POLICY UPDATE** — runs `gpupdate /force`.
- **FLUSH DNS** — runs `ipconfig /flushdns`.

### Exam — "Exam Mode"
- **Script or installer** + **Browse**, **Install switches** (default `/S`), **Executable** (default chrome.exe), **Arguments**, **Kiosk URL**, **Browser** dropdown (**Chrome / Edge**).
- **DISABLE USB / ENABLE USB** — sets the `USBSTOR` service start value to 4 (disabled) or 3 (enabled).
- **RUN SCRIPT** — stages the file via SMB and runs it: MSI via `msiexec /i`, PowerShell via `&`, BAT/CMD via `cmd /c`, certificates (`.crt/.cer/.der`) imported into `LocalMachine\Root`, otherwise `Start-Process -Wait`.
- **LAUNCH APP** — starts the named executable with the given arguments in the user session.
- **START KIOSK** — launches Edge (`--kiosk`) or Chrome (`--app`) full screen on the URL.
- **CLOSE KIOSK** — kills the browser process (uses the **Process name** field).
- **BLOCK INTERNET / UNBLOCK INTERNET** — adds/removes an outbound Block firewall rule named `AdminAccInternetControl` for all profiles.

### Disk — "Disk Audit"
- **CHECK DISK SPACE** — queries free and total GB on `C:`.
- **EXPORT INVENTORY** — returns JSON with host, user, CPU, RAM, OS and disk free/total values.

### Power — "Power Management"
- **Shutdown delay (seconds)** (default `60`), **MAC address for wake**, **Shutdown warning**.
- **WAKE ON LAN** — sends a UDP magic packet to the supplied MAC on the derived subnet broadcast address.
- **REBOOT** — `Restart-Computer -Force`.
- **SHUTDOWN** — `Stop-Computer -Force`.
- **TIMED SHUTDOWN** — `shutdown.exe /s /t <delay> /f /c "<message>"`, followed by a warning popup. Non-numeric delay defaults to 60.
- **ABORT SHUTDOWN** — `shutdown.exe /a` (cancels a pending timed shutdown).

### Scanner — "Network Scanner"
- **Scan Lab** and a console listing `<address> <state> <mac>` for every target, plus an `<online>/<total> online` summary. Starts as **"Not scanned"**.

### Grid — "Computer Grid"
- **Columns** dropdown (4x4, 6x6, 8x8, 10x7), **Scan Now**, **Select All**, **Clear**.
- Tiles are colour-coded by status. Single-click opens the per-computer Actions window; double-click opens remote control in view-only mode.

### Scheduler — "Task Scheduler"
Ten rows, each with:
- a **task** dropdown: **Disabled, Wake-on-LAN, Profile Cleanup, Screen Lock, Force Logoff, Remote Shutdown, Popup Message**;
- **hour** (01–12), **minute** (00–59), **AM/PM**, an **Enabled** checkbox and a **Message** field.

Click **Save Schedules** to persist them. A background daemon checks every 15 seconds and fires a matching row at most once per minute. Working tasks: **Profile Cleanup** (temp-only clean), **Screen Lock**, **Force Logoff**, **Remote Shutdown**, **Popup Message**. Destructive scheduled actions still show the confirmation dialog. **Wake-on-LAN** is selectable but currently has no dispatch mapping, so it will log but do nothing.

### Infrastructure
- **Local WinRM** → **Setup Local WinRM** — manual UAC-elevated local setup (see [2.6](#26-prepare-the-clients)). Shows **"Elevated session"** or **"Standard session - elevation required"**.
- **Session Credentials** — **Administrator username** / **Password** fields and **Apply Credentials**. Applies credentials to the current session and saves the username; it does not verify them against clients and does not store the password in the vault.
- **VNC Diagnostics** → **Test VNC Connection** — prompts for **Computer IP:** and logs the RFB handshake stages.
- **Audit Log** → **Save Audit Log** — writes the activity log to an `Audit_<timestamp>.txt` file in the user data folder.

### Settings
- **Appearance** dropdown: **dark / light** (restart to apply).
- Numeric/text fields: **VNC port, VNC password (optional), Grid preset, Thumbnail refresh (ms), Connection timeout (s), WinRM port, Command timeout (s), Per-host action timeout (s), Administrator username**.
- Checkboxes: **Apply actions only to scanned online PCs**, **LAN compatibility: TrustedHosts**, **LAN compatibility: skip certificate checks**.
- **Save Settings** — converts numeric-looking values, saves the config and logs **"Settings saved"**.

Note: the two LAN compatibility checkboxes are stored in config; only "skip certificate checks" is consumed by the WinRM transport at runtime.

### Saving and cancelling work
- **Save Log** (header) and **Save Audit Log** (Infrastructure) both save the full in-memory activity log — logs are not written to disk automatically.
- **Cancel** in the Activity Log panel requests cancellation of the currently running action batch.

---

## 5. Configuration reference

The active, writable file is `admin-acc.json` in the user data directory (`%APPDATA%\Admin-Acc\` when packaged, `<project root>\Admin-Acc\` when running from source). The bundled template is `config\admin-acc.json`. `config\config.json` is a second bundled copy that is not read by `AppConfig`; it differs only in the `vnc` block (`frame_interval_ms` 800 vs 350, `grid_preset` "8x10" vs "10x7", and no `read_timeout`).

Keys that affect runtime behaviour:

| Key | Meaning |
|---|---|
| `credentials.username`, `credentials.remember`, `credentials.profile` | Login pre-fill, DPAPI vault opt-in, vault profile name. |
| `network.target_mode` | `"ip_range"` (default) or `"hosts_file"`. |
| `network.subnet`, `network.start_ip`, `network.end_ip` | Generated IP range (default `172.16.9.2`–`71`); subnet also drives WoL broadcast. |
| `network.hosts_file` | Host list file used when `target_mode` is `hosts_file`. |
| `network.scan_threads`, `network.action_threads` | Worker counts for scanning and actions (20 / 15). |
| `vnc.port` | RFB port (5900), used by monitor, remote control, diagnostics and external viewer. |
| `vnc.password` | Optional VNC DES password; empty means Security Type None. Stored in plain text in this file — protect the file. |
| `vnc.connect_timeout`, `vnc.read_timeout`, `vnc.frame_interval_ms` | Socket timeouts (3.0 s / 15.0 s) and delay between thumbnail frame requests (350 ms). |
| `vnc.grid_preset` | "4x4", "6x6", "8x8" or "10x7". Only the column count affects layout. |
| `winrm.port`, `winrm.action_timeout` | WinRM HTTP port (5985) and per-command timeout (20 s). |
| `winrm.compat_skip_cert_checks` | Adds `-SkipCACheck -SkipCNCheck -SkipRevocationCheck` to WinRM session options. |
| `monitoring.thumbnail_width`, `monitoring.thumbnail_height` | Maximum thumbnail size (320×200). |
| `features.online_only_actions` | Filter actions to scanned-online hosts. |
| `schedules` | Ten `{task, hour, minute, ampm, message, enabled}` entries. |
| `mac_cache` | Discovered IP → MAC map used for WoL and offline hosts. |

**Keys present in the file but not used by the application** — changing them has no effect: `app.color_theme`, `app.language`, `network.only_online`, `winrm.timeout`, `winrm.compat_trusted_hosts`, `monitoring.refresh_seconds`, `monitoring.show_offline`, `monitoring.slideshow_interval`, `vnc.password_profile`, `vnc.profiles`, `vnc.quality`, and the `features.deploy/cleanup/blocker/delete/messaging/exam/power` default blocks (the UI uses its own hard-coded defaults instead).

---

## 6. Troubleshooting

**Login / authentication**
- Header still says **"Not authenticated"** — use **Login** with a username (or **Apply Credentials** in Infrastructure). **Offline / Configure Only** does not authenticate.
- Actions fail with authentication errors — verify the account is an administrator on the target PCs, the password is current, and WinRM allows Negotiate authentication from your machine.
- Credentials were not remembered — the **Remember this credential** checkbox must be checked *before* clicking Login; the password is then stored in `credentials.dat` via DPAPI.

**Scanning / target discovery**
- All hosts show Offline — check IP range/prefix in Lab Setup, client firewalls (ICMP), and that `network.target_mode` points to the right source. Run **Scan Lab** and check the Scanner console.
- MAC addresses missing — ARP may not resolve remote subnets; Admin-Acc falls back to `mac_cache`, which is populated after a successful scan.
- Using a hostname list — set `network.target_mode` to `"hosts_file"` and `network.hosts_file` in the user config file; relative paths are resolved against the application folder.

**VNC / Live Monitor / Remote Control**
- **"VNC ERROR"** or `Connecting...` never completes — confirm the VNC server runs on the client and the port matches `vnc.port` (5900); check firewalls; run **Infrastructure → Test VNC Connection** with that IP.
- Password-protected VNC fails — set the same password in **Settings → VNC password (optional)**; the client supports VNC DES (Security Type 2).
- Black/garbled frames — the RFB client only decodes Raw and Hextile encodings; switch the client's VNC server to one of those.
- Streams stopped after visiting another tab — they pause when leaving Live Monitor/Grid and resume when returning; use **Start Streams** if needed.
- Input does nothing in a remote window — click **View Only / Control** to switch to interactive mode.

**WinRM / administrative actions**
- "No reachable computers selected" — scan first, select hosts in the Grid, or disable **Apply actions only to scanned online PCs** in Settings.
- Command timeouts — increase **Per-host action timeout (s)** in Settings; the default is 20 seconds.
- Workgroup access failures — run **Infrastructure → Setup Local WinRM** on the administrator machine (UAC elevated), and make sure client WinRM HTTP (5985) is enabled.
- Certificate errors — enable **LAN compatibility: skip certificate checks** in Settings.
- File deployment/popups/screenshots fail — these need the administrative C$ share and SMB port 445; verify the account is an administrator and that admin shares are enabled on the client.

**Build / startup**
- `build_all.bat` stops at `[ERROR] Brand verification failed` — a legacy product name exists in a text source file; `tools\check_zero_trace.py` lists the exact file and line. It must be removed before the build can continue.
- PyInstaller not found — install it (`python -m pip install pyinstaller`) and ensure it is on `PATH`.
- No installer produced — Inno Setup was not found; run the setup script manually or install Inno Setup 6/7.
- Appearance change not applied — restart the app; the theme is applied at startup only.
- Audit log missing — logs are only saved when you press **Save Log** or **Save Audit Log**.

---

## 7. Known limitations

- **Demo broadcast** is implemented in `features\demo.py` and can be started programmatically via `AdminApp.start_demo()` / `stop_demo()`, but **no UI button calls it**; it is not reachable from the current interface.
- There is **no slideshow** for Live Monitor. The `monitoring.slideshow_interval` config key exists but is not read by any code.
- Grid presets change the **column count only**; tile size is fixed. The dropdown offers 4x4, 6x6, 8x8 and 10x7 (the numbers in the older README/ARCHITECTURE docs are stale).
- **Wake-on-LAN** is selectable in the Scheduler but has no dispatch mapping, so a scheduled WoL entry will log and do nothing. Use the Power tab's **WAKE ON LAN** button instead.
- **UNBLOCK ALL** and **BLOCK ALL CATEGORIES** overwrite the hosts file; only the previous file's backup (`hosts.accbak`) may be available to restore it manually.
- The Login dialog hint says "Credentials are stored for this session only" even when **Remember this credential** is checked.
- The installer preserves an existing `config\admin-acc.json` on upgrade; delete it if you want to reset to shipped defaults.
- VNC passwords are stored as plain text in `vnc.password`; restrict access to the config file.

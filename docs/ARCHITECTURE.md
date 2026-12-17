# Admin-Acc architecture

## Layout

```
src/admin_acc/
  core/        configuration, credential vault, logging, models, worker pool
  transport/   RFB/VNC client, WinRM adapter, SMB share helper, discovery
  features/    feature implementations (added in Phase 3)
  ui/          theme, icons, main window, views and dialogs
  resources/   SVG masters and application icon
```

## Design notes

- Every user-visible string comes from `version.py` or the theme module, so
  branding is changed in one place only.
- The RFB client in `transport/vnc.py` is self-contained. It negotiates
  Security Type 1 (None) by default and Security Type 2 when a password is
  supplied. DES is implemented in `transport/rfb_des.py` with no external
  dependency.
- Framebuffers are decoded to RGB bytes and can be rendered as thumbnails in
  the Live Monitoring grid. Grid presets are configurable (4x4, 6x6, 8x10,
  10x12).
- Administrative actions use WinRM with short-lived interactive tasks where
  a desktop session is required; file distribution uses SMB admin shares.
- Compatibility toggles for LAN environments (trusted hosts, certificate
  check skipping) are exposed in configuration and default to off.

## Phase status

| Phase | Scope | Status |
|---|---|---|
| 1 | Analysis and architecture | Complete |
| 2 | Scaffolding, metadata, clean build, zero-trace gate | Complete |
| 3 | Feature modules and merge | Complete |
| 4 | Full UI/graphics pass | Pending |

## Phase 3 modules

- `features/winrm_actions.py` — all 12 lab operations: deployment and collection,
  profile cleanup, hosts blocking, targeted delete, messaging, process control,
  exam lockdown, script/certificate installation, kiosk mode, disk audit,
  power control, timed shutdown, inventory and screenshots.
- `features/live_monitor.py` / `transport/vnc.py` — 70 simultaneous RFB
  connections with no-authentication security type, auto-reconnect, throttled
  thumbnails and full-screen interactive/view-only control windows.
- `features/demo.py` — administrator screen broadcast to selected computers.
- `features/scheduler.py` — ten persisted timed tasks.
- `ui/views/` — Live Monitor, Computer Grid, Scanner, Scheduler, Settings and
  declarative action tabs for each administrative workflow.

## Verification

Run `python tools\check_zero_trace.py` before every build. It fails if any
legacy product, site or author token appears in source files.

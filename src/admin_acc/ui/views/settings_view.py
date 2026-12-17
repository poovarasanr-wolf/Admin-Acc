"""Settings for VNC, WinRM compatibility and credentials."""

from __future__ import annotations

import customtkinter as ctk

from ..theme import PALETTE


class SettingsView(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        frame = ctk.CTkScrollableFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        frame.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(frame, text="Settings", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", pady=(6, 14))
        self.widgets: dict[str, object] = {}
        appearance = ctk.CTkOptionMenu(frame, values=["dark", "light"], width=200)
        appearance.set(str(app.config.get("app.appearance", "dark")))
        appearance.pack(anchor="w", padx=12, pady=(0, 8))
        self.widgets["app.appearance"] = appearance
        ctk.CTkLabel(frame, text="Appearance (restart to apply)", text_color=PALETTE["text_muted"]).pack(anchor="w", padx=12)
        rows = [
            ("VNC port", "vnc.port", "text"),
            ("VNC password (optional)", "vnc.password", "password"),
            ("Grid preset", "vnc.grid_preset", "text"),
            ("Thumbnail refresh (ms)", "vnc.frame_interval_ms", "text"),
            ("Connection timeout (s)", "vnc.connect_timeout", "text"),
            ("WinRM port", "winrm.port", "text"),
            ("Command timeout (s)", "winrm.timeout", "text"),
            ("Per-host action timeout (s)", "winrm.action_timeout", "text"),
            ("Administrator username", "credentials.username", "text"),
            ("Apply actions only to scanned online PCs", "features.online_only_actions", "check"),
            ("LAN compatibility: TrustedHosts", "winrm.compat_trusted_hosts", "check"),
            ("LAN compatibility: skip certificate checks", "winrm.compat_skip_cert_checks", "check"),
        ]
        for index, (label, key, kind) in enumerate(rows):
            if kind == "check":
                variable = ctk.BooleanVar(value=bool(app.config.get(key, False)))
                ctk.CTkCheckBox(frame, text=label, variable=variable).pack(anchor="w", padx=12, pady=6)
                self.widgets[key] = variable
            else:
                ctk.CTkLabel(frame, text=label).pack(anchor="w", padx=12, pady=(8, 0))
                widget = ctk.CTkEntry(frame, width=380, show="*" if kind == "password" else None)
                widget.insert(0, str(app.config.get(key, "")))
                widget.pack(anchor="w", padx=12, pady=(0, 4))
                self.widgets[key] = widget
        ctk.CTkButton(frame, text="Save Settings", width=180, command=self.save).pack(anchor="w", padx=12, pady=20)

    def save(self) -> None:
        for key, widget in self.widgets.items():
            if isinstance(widget, ctk.BooleanVar):
                value = widget.get()
            else:
                raw = widget.get()
                try:
                    value = float(raw) if "." in raw else int(raw)
                except (ValueError, TypeError):
                    value = raw
            self.app.config.set(key, value)
        self.app.config.save()
        self.app.event_log.info("Settings saved")

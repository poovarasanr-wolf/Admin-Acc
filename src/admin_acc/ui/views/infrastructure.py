"""Infrastructure tab: manual WinRM setup, session credentials and audit log."""

from __future__ import annotations

import customtkinter as ctk

from ...core.elevation import configure_local_winrm, is_admin
from ..theme import PALETTE


class InfrastructureView(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        frame = ctk.CTkScrollableFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        frame.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(frame, text="Infrastructure", font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="w", pady=(6, 14))

        winrm = ctk.CTkFrame(frame, fg_color=PALETTE["surface_alt"], corner_radius=10)
        winrm.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(winrm, text="Local WinRM", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=14, pady=(12, 4))
        ctk.CTkLabel(winrm, text="Manual, UAC-elevated setup for workgroup access.",
                     text_color=PALETTE["text_muted"]).pack(anchor="w", padx=14)
        self.winrm_result = ctk.CTkLabel(winrm, text="", text_color=PALETTE["text_muted"])
        self.winrm_result.pack(anchor="w", padx=14, pady=(6, 0))
        ctk.CTkButton(winrm, text="Setup Local WinRM", width=180, command=self.setup_winrm).pack(anchor="w", padx=14, pady=12)
        ctk.CTkLabel(winrm, text="Elevated session" if is_admin() else "Standard session - elevation required",
                     text_color=PALETTE["accent"] if is_admin() else PALETTE["warning"]).pack(anchor="w", padx=14, pady=(0, 12))

        credentials = ctk.CTkFrame(frame, fg_color=PALETTE["surface_alt"], corner_radius=10)
        credentials.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(credentials, text="Session Credentials", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=14, pady=(12, 4))
        ctk.CTkLabel(credentials, text="Applied locally to administrative actions; no login verification.",
                     text_color=PALETTE["text_muted"]).pack(anchor="w", padx=14)
        self.username = ctk.CTkEntry(credentials, width=320, placeholder_text="Administrator username")
        self.username.insert(0, str(app.config.get("credentials.username", "")))
        self.username.pack(anchor="w", padx=14, pady=(8, 4))
        self.password = ctk.CTkEntry(credentials, width=320, placeholder_text="Password", show="*")
        self.password.pack(anchor="w", padx=14, pady=4)
        ctk.CTkButton(credentials, text="Apply Credentials", width=180, command=self.apply_credentials).pack(anchor="w", padx=14, pady=12)

        diagnostics = ctk.CTkFrame(frame, fg_color=PALETTE["surface_alt"], corner_radius=10)
        diagnostics.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(diagnostics, text="VNC Diagnostics", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=14, pady=(12, 4))
        ctk.CTkLabel(diagnostics, text="Connect to one computer and report the RFB handshake stage.",
                     text_color=PALETTE["text_muted"]).pack(anchor="w", padx=14)
        ctk.CTkButton(diagnostics, text="Test VNC Connection", width=180,
                      command=self.test_vnc).pack(anchor="w", padx=14, pady=12)

        audit = ctk.CTkFrame(frame, fg_color=PALETTE["surface_alt"], corner_radius=10)
        audit.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(audit, text="Audit Log", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=14, pady=(12, 4))
        ctk.CTkButton(audit, text="Save Audit Log", width=180, command=self.save_log).pack(anchor="w", padx=14, pady=12)

    def setup_winrm(self) -> None:
        ok, message = configure_local_winrm()
        self.winrm_result.configure(text=message, text_color=PALETTE["success"] if ok else PALETTE["warning"])
        level = self.app.event_log.info if ok else self.app.event_log.warn
        level(f"Setup Local WinRM: {message}")

    def apply_credentials(self) -> None:
        username = self.username.get().strip()
        password = self.password.get()
        self.app.actions.set_credentials(username, password)
        self.app.config.set("credentials.username", username)
        self.app.config.save()
        self.app.event_log.info(f"Session credentials applied for {username}")
        if self.app.window is not None:
            self.app.window.set_ready()

    def save_log(self) -> None:
        path = self.app.event_log.save()
        self.app.event_log.info(f"Activity log saved to {path}")

    def test_vnc(self) -> None:
        """Manually test one VNC endpoint with full handshake diagnostics."""
        import threading
        from tkinter import simpledialog

        from ...transport.vnc import VNCClient

        address = simpledialog.askstring("VNC Diagnostics", "Computer IP:", parent=self.winfo_toplevel())
        if not address:
            return

        def worker() -> None:
            def report(message: str) -> None:
                self.app.event_log.info(f"VNC TEST {address}: {message}")

            try:
                client = VNCClient(
                    address.strip(),
                    port=int(self.app.config.get("vnc.port", 5900)),
                    password=str(self.app.config.get("vnc.password", "") or ""),
                    timeout=float(self.app.config.get("vnc.connect_timeout", 3.0)),
                    read_timeout=float(self.app.config.get("vnc.read_timeout", 15.0)),
                    logger=report,
                )
                client.connect()
                import time as _time

                frame = None
                deadline = _time.monotonic() + float(self.app.config.get("vnc.read_timeout", 15.0))
                while frame is None and _time.monotonic() < deadline:
                    frame = client.read_update()
                    if frame is None:
                        _time.sleep(0.1)
                if frame is None:
                    report("OK - handshake completed, no framebuffer yet")
                else:
                    report(f"OK - framebuffer {frame.width}x{frame.height}")
                client.close()
            except Exception as exc:
                self.app.event_log.error(f"VNC TEST {address}: FAILED - {exc}")

        threading.Thread(target=worker, daemon=True).start()

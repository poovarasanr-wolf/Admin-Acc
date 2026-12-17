"""Dashboard overview with lab statistics and quick actions."""

from __future__ import annotations

import customtkinter as ctk

from ...core.models import Host, HostState
from ...version import APP_FOOTER, APP_NAME, APP_VERSION
from ..icons import icon
from ..theme import PALETTE


class DashboardView(ctk.CTkFrame):
    def __init__(self, master, app, navigate) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.navigate = navigate

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=18, pady=(16, 10))
        ctk.CTkLabel(header, text="Lab Control Dashboard",
                     font=ctk.CTkFont(size=24, weight="bold")).pack(side="left")
        ctk.CTkLabel(header, text="SMARTS LAB (VIT Chennai) · Administrator console",
                     font=ctk.CTkFont(size=12),
                     text_color=PALETTE["text_muted"]).pack(side="left", padx=14, pady=(8, 0))

        # Statistic cards.
        stats = ctk.CTkFrame(self, fg_color="transparent")
        stats.pack(fill="x", padx=18)
        self.cards: dict[str, ctk.CTkLabel] = {}
        for index, key in enumerate(("total", "online", "offline", "selected")):
            card = ctk.CTkFrame(stats, fg_color=PALETTE["surface"], corner_radius=12, height=92)
            card.grid(row=0, column=index, padx=(0 if index == 0 else 10), pady=4, sticky="ew")
            card.grid_propagate(False)
            stats.grid_columnconfigure(index, weight=1)
            title = {"total": "TOTAL CLIENTS", "online": "ONLINE",
                     "offline": "OFFLINE", "selected": "SELECTED"}[key]
            color = {"total": PALETTE["info"], "online": PALETTE["success"],
                     "offline": PALETTE["text_muted"], "selected": PALETTE["accent"]}[key]
            ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=color).pack(anchor="w", padx=16, pady=(14, 2))
            label = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=26, weight="bold"),
                                 text_color=PALETTE["text"])
            label.pack(anchor="w", padx=16)
            self.cards[key] = label

        # Quick actions + lab information.
        panels = ctk.CTkFrame(self, fg_color="transparent")
        panels.pack(fill="both", expand=True, padx=18, pady=14)
        actions = ctk.CTkFrame(panels, fg_color=PALETTE["surface"], corner_radius=12)
        actions.pack(side="left", fill="both", expand=True, padx=(0, 8))
        ctk.CTkLabel(actions, text="Quick Actions", font=ctk.CTkFont(size=15, weight="bold"),
                     text_color=PALETTE["accent"]).pack(anchor="w", padx=16, pady=(14, 10))

        def button(text: str, command, color: str | None = None, glyph: str | None = None) -> None:
            ctk.CTkButton(
                actions, text=text, height=38, command=command,
                fg_color=color or PALETTE["surface_alt"],
                hover_color=PALETTE["surface_hover"],
                image=icon(glyph, 16) if glyph else None,
                compound="left" if glyph else None,
                anchor="w" if glyph else "center",
            ).pack(fill="x", padx=16, pady=4)

        self.scan_button = ctk.CTkButton(
            actions, text="Scan PCs Status", height=38, command=self._scan,
            fg_color=PALETTE["accent"], hover_color=PALETTE["surface_hover"],
            image=icon("refresh", 16), compound="left", anchor="w",
        )
        self.scan_button.pack(fill="x", padx=16, pady=4)
        button("Open Live Monitor", lambda: self.navigate("monitoring"), None, "monitor")
        button("Open Computer Grid", lambda: self.navigate("grid"), None, "monitor")

        # Lab setup (easy re-use in another lab).
        setup = ctk.CTkFrame(actions, fg_color=PALETTE["surface_alt"], corner_radius=10)
        setup.pack(fill="x", padx=16, pady=(14, 14))
        ctk.CTkLabel(setup, text="Lab Setup (Easy)", font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=PALETTE["accent"]).pack(anchor="w", padx=12, pady=(10, 6))

        row1 = ctk.CTkFrame(setup, fg_color="transparent")
        row1.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(row1, text="Common IP", width=90, anchor="w",
                     text_color=PALETTE["text_muted"]).pack(side="left")
        self.ip_prefix = ctk.CTkEntry(row1, width=140, placeholder_text="172.16.9.")
        self.ip_prefix.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(row1, text="Start", width=40, anchor="w",
                     text_color=PALETTE["text_muted"]).pack(side="left")
        self.ip_start = ctk.CTkEntry(row1, width=60)
        self.ip_start.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(row1, text="End", width=35, anchor="w",
                     text_color=PALETTE["text_muted"]).pack(side="left")
        self.ip_end = ctk.CTkEntry(row1, width=60)
        self.ip_end.pack(side="left")

        row2 = ctk.CTkFrame(setup, fg_color="transparent")
        row2.pack(fill="x", padx=10, pady=(6, 2))
        ctk.CTkLabel(row2, text="Admin User", width=90, anchor="w",
                     text_color=PALETTE["text_muted"]).pack(side="left")
        self.admin_user = ctk.CTkEntry(row2, width=140, placeholder_text=r".\Administrator")
        self.admin_user.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(row2, text="Password", width=60, anchor="w",
                     text_color=PALETTE["text_muted"]).pack(side="left")
        self.admin_pass = ctk.CTkEntry(row2, width=140, show="*")
        self.admin_pass.pack(side="left")

        row3 = ctk.CTkFrame(setup, fg_color="transparent")
        row3.pack(fill="x", padx=10, pady=(8, 10))
        ctk.CTkButton(row3, text="Save Setup", width=120, fg_color=PALETTE["accent"],
                      hover_color=PALETTE["accent_hover"], command=self._save_setup).pack(side="left")
        self.setup_status = ctk.CTkLabel(row3, text="", text_color=PALETTE["text_muted"],
                                         font=ctk.CTkFont(size=11))
        self.setup_status.pack(side="left", padx=10)
        self._load_setup_fields()

        info = ctk.CTkFrame(panels, fg_color=PALETTE["surface"], corner_radius=12, width=350)
        info.pack(side="right", fill="both", padx=(8, 0))
        info.pack_propagate(False)
        ctk.CTkLabel(info, text="Lab Information", font=ctk.CTkFont(size=15, weight="bold"),
                     text_color=PALETTE["accent"]).pack(anchor="w", padx=16, pady=(14, 10))
        lines = [
            f"Application: {APP_NAME} v{APP_VERSION}",
            "Publisher: POOVARASAN R - SMARTS LAB (VIT Chennai)",
        ]
        for line in lines:
            ctk.CTkLabel(info, text=line, font=ctk.CTkFont(size=11),
                         text_color=PALETTE["text_muted"],
                         wraplength=310, justify="left").pack(anchor="w", padx=16, pady=3)
        self.targets_label = ctk.CTkLabel(
            info, text=f"Targets: {len(self.app.config.targets())} lab computers",
            font=ctk.CTkFont(size=11), text_color=PALETTE["text_muted"],
            wraplength=310, justify="left",
        )
        self.targets_label.pack(anchor="w", padx=16, pady=3)
        ctk.CTkLabel(
            info, text=f"VNC port: {self.app.config.get('vnc.port', 5900)}",
            font=ctk.CTkFont(size=11), text_color=PALETTE["text_muted"],
            wraplength=310, justify="left",
        ).pack(anchor="w", padx=16, pady=3)
        ctk.CTkLabel(
            info, text=f"Footer: {APP_FOOTER}",
            font=ctk.CTkFont(size=11), text_color=PALETTE["text_muted"],
            wraplength=310, justify="left",
        ).pack(anchor="w", padx=16, pady=3)
        ctk.CTkLabel(info, text="Recent Activity", font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=PALETTE["accent"]).pack(anchor="w", padx=16, pady=(16, 6))
        self.recent = ctk.CTkTextbox(info, height=120, font=ctk.CTkFont(family="Consolas", size=10),
                                     fg_color=PALETTE["terminal_bg"], text_color=PALETTE["terminal_fg"])
        self.recent.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self.recent.configure(state="disabled")

    def _scan(self) -> None:
        """Scan client PCs (online/offline) and update status across all menus."""
        import threading

        if getattr(self, "_scanning", False):
            return
        self._scanning = True
        self.scan_button.configure(text="Scanning...", state="disabled")

        def worker() -> None:
            try:
                self.app.scan_hosts()
            except Exception as exc:
                self.app.event_log.error(f"Dashboard scan failed: {exc}")
            finally:
                self.after(0, self._scan_done)

        threading.Thread(target=worker, daemon=True, name="dashboard-scan").start()

    def _scan_done(self) -> None:
        self._scanning = False
        self.scan_button.configure(text="Scan PCs Status", state="normal")
        self.refresh()

    def _load_setup_fields(self) -> None:
        network = self.app.config.get("network", {})
        self.ip_prefix.delete(0, "end")
        self.ip_prefix.insert(0, str(network.get("subnet", "172.16.9.")))
        self.ip_start.delete(0, "end")
        self.ip_start.insert(0, str(network.get("start_ip", 2)))
        self.ip_end.delete(0, "end")
        self.ip_end.insert(0, str(network.get("end_ip", 71)))
        profile = str(self.app.config.get("credentials.profile", "default"))
        creds = self.app.credentials.get_profile(profile)
        self.admin_user.delete(0, "end")
        self.admin_user.insert(0, creds.get("username", ""))
        # Don't prefill password from vault for safety; show placeholder only.

    def _save_setup(self) -> None:
        subnet = self.ip_prefix.get().strip()
        if not subnet:
            subnet = "172.16.9."
        if not subnet.endswith("."):
            subnet += "."
        try:
            start = int(self.ip_start.get().strip())
            end = int(self.ip_end.get().strip())
        except ValueError:
            self.setup_status.configure(text="Start/End must be numbers", text_color=PALETTE["danger"])
            return
        if start > end:
            start, end = end, start
        username = self.admin_user.get().strip()
        password = self.admin_pass.get()

        self.app.config.set("network.subnet", subnet)
        self.app.config.set("network.start_ip", start)
        self.app.config.set("network.end_ip", end)
        self.app.config.set("network.target_mode", "ip_range")
        self.app.config.save()

        profile = str(self.app.config.get("credentials.profile", "default"))
        if username:
            fields = {"username": username}
            if password:
                fields["password"] = password
            else:
                existing = self.app.credentials.get_profile(profile)
                if existing.get("password"):
                    fields["password"] = existing["password"]
            self.app.credentials.set_profile(profile, **fields)
            # Apply to running session so actions work immediately.
            self.app.actions.set_credentials(username, fields.get("password", ""))

        # Refresh targets/hosts across app.
        self.app.hosts = [Host(address=a) for a in self.app.config.targets()]
        self.app.selected_hosts = []
        if self.app.window is not None and hasattr(self.app.window, "refresh_host_views"):
            self.app.window.refresh_host_views()
        self.refresh(self.app.hosts)
        self.setup_status.configure(
            text=f"Saved: {subnet}{start}-{end} ({len(self.app.hosts)} PCs)",
            text_color=PALETTE["success"],
        )
        self.app.event_log.info(f"Lab setup saved: {subnet}{start}-{end}, user={username or '(unchanged)'}")

    def _save_log(self) -> None:
        path = self.app.event_log.save()
        self.app.event_log.info(f"Activity log saved to {path}")

    def apply_hosts(self, hosts: list[Host]) -> None:
        """Accept host updates from a global scan (all menus stay in sync)."""
        self.refresh(hosts)

    def refresh(self, hosts: list[Host] | None = None) -> None:
        hosts = list(hosts or getattr(self.app, "hosts", [])) or [
            Host(address=a) for a in self.app.config.targets()
        ]
        online = sum(1 for h in hosts if h.state == HostState.ONLINE)
        offline = sum(1 for h in hosts if h.state == HostState.OFFLINE)
        self.cards["total"].configure(text=str(len(hosts)))
        self.cards["online"].configure(text=str(online))
        self.cards["offline"].configure(text=str(offline))
        self.cards["selected"].configure(text=str(len(getattr(self.app, "selected_hosts", []))))
        if hasattr(self, "targets_label"):
            self.targets_label.configure(text=f"Targets: {len(self.app.config.targets())} lab computers")
        self.recent.configure(state="normal")
        self.recent.delete("1.0", "end")
        self.recent.insert("1.0", "\n".join(self.app.event_log.lines()[-8:]))
        self.recent.configure(state="disabled")


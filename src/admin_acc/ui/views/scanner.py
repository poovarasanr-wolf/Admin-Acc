"""Network scanner with ping, MAC cache and online statistics."""

from __future__ import annotations

import customtkinter as ctk

from ...transport.discovery import ping
from ..icons import icon
from ..theme import PALETTE


class ScannerView(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        toolbar = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        toolbar.pack(fill="x", padx=12, pady=(10, 8))
        ctk.CTkLabel(toolbar, text="Network Scanner", font=ctk.CTkFont(size=18, weight="bold")).pack(side="left", padx=14, pady=10)
        ctk.CTkButton(toolbar, text="Scan Lab", image=icon("refresh", 16), compound="left",
                      width=110, command=self.scan).pack(side="right", padx=6)
        self.stats = ctk.CTkLabel(toolbar, text="Not scanned", text_color=PALETTE["text_muted"])
        self.stats.pack(side="left", padx=12)
        self.box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=11),
                                  fg_color=PALETTE["terminal_bg"], text_color=PALETTE["terminal_fg"])
        self.box.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def apply_hosts(self, hosts) -> None:
        self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        online = 0
        for host in hosts:
            state = host.state.value.upper() if hasattr(host.state, "value") else str(host.state).upper()
            if state == "ONLINE":
                online += 1
            mac = host.mac if hasattr(host, "mac") else ""
            address = host.address if hasattr(host, "address") else str(host)
            self.box.insert("end", f"{address:<18} {state:<8} {mac}\n")
        self.box.configure(state="disabled")
        self.stats.configure(text=f"{online}/{len(hosts)} online")

    def scan(self) -> None:
        import threading

        def worker() -> None:
            hosts = self.app.scan_hosts()
            self.after(0, self.apply_hosts, hosts)
        threading.Thread(target=worker, daemon=True).start()

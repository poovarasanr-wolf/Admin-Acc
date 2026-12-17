"""Computer Grid: fixed-size status/live-screen tiles for all clients."""

from __future__ import annotations

import subprocess
import sys
import time

import customtkinter as ctk
from tkinter import messagebox

from ...core.models import Host, HostState
from ...features.live_monitor import MonitorEngine
from ..icons import icon
from ..theme import PALETTE, status_color
from .remote_control import RemoteControlWindow


class GridView(ctk.CTkFrame):
    GRID_PRESETS = ("4x4", "6x6", "8x8", "10x7")

    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.hosts: list[Host] = [Host(address=a) for a in app.config.targets()]
        self.engine = MonitorEngine(app.config, app.event_log)
        self.engine.on_frame = self._frame
        self.engine.on_state = self._state
        self.engine.on_error = self._error
        self._widgets: dict[str, ctk.CTkButton] = {}
        self._images: dict[str, object] = {}
        self._frame_signatures: dict[str, object] = {}
        self._last_frame_time: dict[str, float] = {}
        self._screen_size = (144, 78)
        # Per-host minimum interval (seconds) between applied frame updates.
        self.FRAME_THROTTLE = 0.5
        self._running = False
        self.selected: set[str] = set()

        toolbar = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        toolbar.pack(fill="x", padx=12, pady=(10, 8))
        ctk.CTkLabel(toolbar, text="Computer Grid", font=ctk.CTkFont(size=18, weight="bold")).pack(side="left", padx=14, pady=10)
        self.preset = ctk.CTkOptionMenu(toolbar, values=list(self.GRID_PRESETS), width=90,
                                        command=self.set_preset)
        self.preset.set(str(app.config.get("vnc.grid_preset", "10x7")))
        self.preset.pack(side="right", padx=6)
        ctk.CTkLabel(toolbar, text="Columns", text_color=PALETTE["text_muted"]).pack(side="right", padx=4)
        ctk.CTkButton(toolbar, text="Scan Now", image=icon("refresh", 16), compound="left",
                      width=100, command=self.scan).pack(side="right", padx=6)
        ctk.CTkButton(toolbar, text="Select All", width=90, command=self.select_all).pack(side="right", padx=6)
        ctk.CTkButton(toolbar, text="Clear", width=80, command=self.clear).pack(side="right", padx=6)

        self.canvas = ctk.CTkScrollableFrame(self, fg_color=PALETTE["bg"], corner_radius=10)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.render()

    def _tile_size(self, columns: int) -> tuple[int, int]:
        # Original compact Grid box size, shared with Live Monitor.
        return (116, 88)

    def set_preset(self, value: str) -> None:
        self.app.config.set("vnc.grid_preset", value)
        self.app.config.save()
        self.render()

    def render(self) -> None:
        for widget in self.canvas.winfo_children():
            widget.destroy()
        self._widgets.clear()
        self._images.clear()
        self._frame_signatures.clear()
        columns = max(1, self.app.config.grid_columns())
        tile_w, tile_h = self._tile_size(columns)
        self._screen_size = (tile_w - 8, max(48, tile_h - 24))
        for index, host in enumerate(self.hosts):
            button = ctk.CTkButton(
                self.canvas,
                text=f"{host.label}\n{host.state.value.upper()}",
                fg_color=PALETTE["surface_alt"],
                hover_color=PALETTE["surface_hover"],
                text_color=status_color(host.state.value),
                width=tile_w, height=tile_h,
                command=lambda h=host: self.open_actions(h),
            )
            button.grid(row=index // columns, column=index % columns,
                        padx=6, pady=6, sticky="nsew")
            button.grid_propagate(False)
            button.bind("<Double-Button-1>", lambda _event, h=host: self.open_remote(h))
            self._widgets[host.address] = button
        for column in range(columns):
            self.canvas.grid_columnconfigure(column, weight=1, minsize=tile_w)

    def _frame(self, address: str, image, state: HostState) -> None:
        def update() -> None:
            from customtkinter import CTkImage
            from PIL import Image as PILImage

            widget = self._widgets.get(address)
            if widget is None:
                return
            now = time.monotonic()
            last = self._last_frame_time.get(address, 0.0)
            if now - last < self.FRAME_THROTTLE:
                return
            self._last_frame_time[address] = now
            screen_w, screen_h = self._screen_size
            fixed = PILImage.new("RGB", (screen_w, screen_h), (8, 10, 16))
            thumb = image.copy()
            thumb.thumbnail((screen_w, screen_h), PILImage.Resampling.BILINEAR)
            fixed.paste(thumb, ((screen_w - thumb.width) // 2,
                                (screen_h - thumb.height) // 2))
            try:
                signature = hash(fixed.tobytes())
            except Exception:
                signature = None
            ctk_image = self._images.get(address)
            if ctk_image is None or signature is None or self._frame_signatures.get(address) != signature:
                ctk_image = CTkImage(light_image=fixed, dark_image=fixed,
                                     size=(screen_w, screen_h))
                self._images[address] = ctk_image
                self._frame_signatures[address] = signature
            host = next((h for h in self.hosts if h.address == address), None)
            if host:
                host.state = HostState.ONLINE
            widget.configure(image=ctk_image, text=f"{address}  [VNC ACTIVE]",
                             text_color=PALETTE["accent"], compound="top")
        self.after(0, update)

    def _state(self, address: str, state: HostState) -> None:
        def update() -> None:
            widget = self._widgets.get(address)
            if widget is not None and state != HostState.ONLINE:
                widget.configure(image=None, text=f"{address}\n{state.value.upper()}",
                                 text_color=status_color(state.value))
        self.after(0, update)

    def _error(self, address: str, _message: str) -> None:
        def update() -> None:
            widget = self._widgets.get(address)
            if widget is not None:
                widget.configure(image=None, text=f"{address}\nVNC ERROR",
                                 text_color=PALETTE["danger"])
        self.after(0, update)

    def apply_hosts(self, hosts: list[Host]) -> None:
        self.hosts = list(hosts)
        self.render()

    def scan(self) -> None:
        import threading

        def worker() -> None:
            hosts = self.app.scan_hosts()
            self.after(0, self._scan_complete, hosts)

        threading.Thread(target=worker, daemon=True, name="grid-scan").start()

    def _scan_complete(self, hosts: list[Host]) -> None:
        self.apply_hosts(hosts)
        if self._running:
            self._restart_streams()

    def _restart_streams(self) -> None:
        online = [h.address for h in self.hosts if h.state.value == "online"]
        if online:
            self.engine.start(online)
        else:
            self.engine.stop()

    def stop(self) -> None:
        """Stop all VNC streams (called when leaving this view)."""
        if self._running:
            self.engine.stop()
            self._running = False

    def resume(self) -> None:
        """Start streams for scanned-online PCs when this view is shown."""
        if self._running:
            return
        online = [h.address for h in self.hosts if h.state.value == "online"]
        if not online:
            return
        self.engine.start(online)
        self._running = True

    def select_all(self) -> None:
        self.app.selected_hosts = [host.address for host in self.hosts]
        self.app.event_log.info(f"Selected {len(self.app.selected_hosts)} computers")

    def clear(self) -> None:
        self.app.selected_hosts = []
        self.app.event_log.info("Computer selection cleared")

    def open_remote(self, host: Host) -> None:
        if self._running:
            self.engine.pause_host(host.address)
        RemoteControlWindow(self.winfo_toplevel(), host.address, self.app.config,
                            self.app.event_log, True,
                            on_close=lambda: self.engine.resume_host(host.address)
                            if self._running else None)

    def open_actions(self, host: Host) -> None:
        window = ctk.CTkToplevel(self.winfo_toplevel())
        window.title(f"{host.label} - Actions")
        window.geometry("400x620")
        window.transient(self.winfo_toplevel())
        window.attributes("-topmost", True)
        window.configure(fg_color=PALETTE["surface"])
        ctk.CTkLabel(window, text=host.label, font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(18, 10))
        entries: dict[str, ctk.CTkEntry] = {}
        ctk.CTkLabel(window, text="Process name").pack()
        entries["process"] = ctk.CTkEntry(window, width=260)
        entries["process"].insert(0, "chrome.exe")
        entries["process"].pack(pady=(0, 8))
        ctk.CTkLabel(window, text="MAC address").pack()
        entries["mac"] = ctk.CTkEntry(window, width=260)
        entries["mac"].insert(0, host.mac)
        entries["mac"].pack(pady=(0, 10))

        def run(key: str, *values) -> None:
            self.app.run_single_action(host.address, key, list(values))

        def remote(view_only: bool) -> None:
            if self._running:
                self.engine.pause_host(host.address)
            RemoteControlWindow(self.winfo_toplevel(), host.address, self.app.config,
                                self.app.event_log, view_only,
                                on_close=lambda: self.engine.resume_host(host.address)
                                if self._running else None)

        buttons = [
            ("VNC LIVE CONTROL", lambda: remote(False)),
            ("VNC VIEW ONLY", lambda: remote(True)),
            ("RDP SESSION", lambda: self._rdp(host.address)),
            ("CAPTURE SCREENSHOT", lambda: run("screenshot")),
            ("OPEN ADMIN SHARE", lambda: self._share(host.address)),
            ("PING SCAN", lambda: self._ping(host.address)),
            ("WAKE ON LAN", lambda: run("wol", entries["mac"].get())),
            ("KILL PROCESS", lambda: run("kill", entries["process"].get())),
            ("LOCK SCREEN", lambda: run("lock")),
            ("FORCE LOGOFF", lambda: run("logoff")),
            ("REBOOT", lambda: run("reboot")),
            ("SHUTDOWN", lambda: run("shutdown")),
        ]
        for label, command in buttons:
            color = PALETTE["danger"] if label in ("SHUTDOWN", "KILL PROCESS", "FORCE LOGOFF") else PALETTE["accent"]
            ctk.CTkButton(window, text=label, command=command, fg_color=color, width=300).pack(pady=3)

    @staticmethod
    def _rdp(address: str) -> None:
        if sys.platform == "win32":
            subprocess.Popen(["mstsc", f"/v:{address}"])

    @staticmethod
    def _share(address: str) -> None:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"\\\\{address}\\c$"])

    @staticmethod
    def _ping(address: str) -> None:
        from ...transport.discovery import ping

        messagebox.showinfo("Scan", f"{address} is {'online' if ping(address) else 'offline'}")


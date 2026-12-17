"""Live Monitoring wall: real-time VNC thumbnails for the entire lab."""

from __future__ import annotations

import time

import customtkinter as ctk

from ...core.models import Host, HostState
from ...features.live_monitor import MonitorEngine
from ..icons import icon
from ..theme import PALETTE, status_color
from .remote_control import RemoteControlWindow


class MonitoringView(ctk.CTkFrame):
    GRID_PRESETS = ("4x4", "6x6", "8x8", "10x7")

    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.config = app.config
        self.hosts: list[Host] = [Host(address=address) for address in app.config.targets()]
        self.engine = MonitorEngine(app.config, app.event_log)
        self.engine.on_frame = self._frame
        self.engine.on_state = self._state
        self.engine.on_error = self._error
        self._widgets: dict[str, ctk.CTkLabel] = {}
        self._images: dict[str, object] = {}
        self._frame_signatures: dict[str, object] = {}
        self._last_frame_time: dict[str, float] = {}
        self._screen_size = (352, 211)
        self._running = False
        # Per-host minimum interval (seconds) between applied frame updates.
        # Per-host (not global) so all tiles can refresh smoothly.
        # Per-host minimum interval (seconds) between applied frame updates.
        self.FRAME_THROTTLE = 0.5

        toolbar = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        toolbar.pack(fill="x", padx=12, pady=(10, 8))
        ctk.CTkLabel(toolbar, text="Live Monitor (Home)", font=ctk.CTkFont(size=18, weight="bold")).pack(side="left", padx=14, pady=10)
        self.count = ctk.CTkLabel(toolbar, text=f"Online: 0 | Offline: {len(self.hosts)}",
                                  font=ctk.CTkFont(size=12, weight="bold"),
                                  text_color=PALETTE["text_muted"])
        self.count.pack(side="left", padx=10)
        self.scan_button = ctk.CTkButton(
            toolbar, text="Scan PCs Status", width=170, height=34,
            fg_color=PALETTE["accent"], hover_color=PALETTE["accent_hover"],
            image=icon("refresh", 16), compound="left", command=self.scan,
        )
        self.scan_button.pack(side="right", padx=6)
        self.toggle = ctk.CTkButton(toolbar, text="Start Streams", width=120,
                                    image=icon("monitor", 16), compound="left", command=self.toggle_streams)
        self.toggle.pack(side="right", padx=6)
        self.view_button = ctk.CTkButton(toolbar, text="View Only", width=100, command=self.toggle_view_only)
        self.view_button.pack(side="right", padx=6)
        self.preset = ctk.CTkOptionMenu(toolbar, values=list(self.GRID_PRESETS), width=100, command=self.set_preset)
        self.preset.set(str(app.config.get("vnc.grid_preset", "10x7")))
        self.preset.pack(side="right", padx=6)
        ctk.CTkLabel(toolbar, text="Columns", text_color=PALETTE["text_muted"]).pack(side="right")
        self.view_only = False

        self.canvas = ctk.CTkScrollableFrame(self, fg_color=PALETTE["bg"], corner_radius=10)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.render()

    def _tile_size(self, columns: int) -> tuple[int, int]:
        # Same compact fixed boxes as the original Computer Grid.
        # The Columns preset only changes how many fit per row.
        return (116, 88)

    def render(self) -> None:
        for widget in self.canvas.winfo_children():
            widget.destroy()
        self._widgets.clear()
        self._images.clear()
        columns = max(1, self.config.grid_columns())
        tile_w, tile_h = self._tile_size(columns)
        self._screen_size = (tile_w - 8, max(48, tile_h - 24))
        for index, host in enumerate(self.hosts):
            tile_w, tile_h = self._tile_size(columns)
            tile = ctk.CTkFrame(self.canvas, fg_color=PALETTE["surface_alt"], corner_radius=8,
                                width=tile_w, height=tile_h)
            tile.grid(row=index // columns, column=index % columns, padx=6, pady=6, sticky="nsew")
            tile.grid_propagate(False)
            for column in range(columns):
                self.canvas.grid_columnconfigure(column, weight=1, minsize=tile_w)
            label = ctk.CTkLabel(tile, text=f"{host.label}\n{host.state.value.upper()}",
                                 font=ctk.CTkFont(size=13, weight="bold"),
                                 text_color=status_color(host.state.value))
            label.pack(expand=True, fill="both", padx=4, pady=4)
            label.bind("<Button-1>", lambda _event, h=host: self.open_remote(h))
            tile.bind("<Button-1>", lambda _event, h=host: self.open_remote(h))
            tile.bind("<Double-Button-1>", lambda _event, h=host: self.open_remote(h))
            label.bind("<Double-Button-1>", lambda _event, h=host: self.open_remote(h))
            self._widgets[host.address] = label

    def toggle_streams(self) -> None:
        if self._running:
            self.engine.stop()
            self._running = False
            self.toggle.configure(text="Start Streams")
            self.app.event_log.info("Live VNC streams stopped")
        else:
            self.engine.start([host.address for host in self.hosts])
            self._running = True
            self.toggle.configure(text="Stop Streams")
            self.app.event_log.info(f"Live VNC streams started for {len(self.hosts)} computers")

    def toggle_view_only(self) -> None:
        self.view_only = not self.view_only
        self.view_button.configure(text="View Only" if self.view_only else "Interactive")
        self.app.event_log.info(f"Remote control default: {'view only' if self.view_only else 'interactive'}")

    def set_preset(self, value: str) -> None:
        self.config.set("vnc.grid_preset", value)
        self.config.save()
        self.render()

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
            # Fixed-size 16:9 screen area, letterboxed (no crop / stretch).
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
                ctk_image = CTkImage(light_image=fixed, dark_image=fixed, size=(screen_w, screen_h))
                self._images[address] = ctk_image
                self._frame_signatures[address] = signature
            host = next((host for host in self.hosts if host.address == address), None)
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

    def open_remote(self, host: Host) -> None:
        if self._running:
            self.engine.pause_host(host.address)
        RemoteControlWindow(
            self.winfo_toplevel(), host.address, self.config,
            self.app.event_log, self.view_only,
            on_close=lambda: self.engine.resume_host(host.address)
            if self._running else None,
        )

    def scan(self) -> None:
        """Manually scan all clients, then refresh VNC streams for online PCs."""
        import threading
        from queue import Queue

        if getattr(self, "_scanning", False):
            return
        self._scanning = True
        self._scan_queue: Queue = Queue()
        self.scan_button.configure(text="Scanning...", state="disabled")
        self.app.event_log.info("Scan PCs Status started")

        def worker() -> None:
            try:
                self._scan_queue.put(self.app.scan_hosts())
            except Exception as exc:
                self.app.event_log.error(f"Client status scan failed: {exc}")
                self._scan_queue.put([])

        threading.Thread(target=worker, daemon=True, name="client-status-scan").start()
        self.after(120, self._poll_scan)

    def _poll_scan(self) -> None:
        try:
            hosts = self._scan_queue.get_nowait()
        except Exception:
            self.after(120, self._poll_scan)
            return
        self._scanning = False
        self._scan_complete(hosts)

    def apply_hosts(self, hosts: list[Host]) -> None:
        self.hosts = list(hosts)
        online = [host for host in hosts if host.state.value == "online"]
        self.render()
        self.count.configure(
            text=f"Online: {len(online)} | Offline: {len(hosts) - len(online)}",
            text_color=PALETTE["accent"],
        )

    def _scan_complete(self, hosts: list[Host]) -> None:
        self._scanning = False
        self.scan_button.configure(text="Scan PCs Status", state="normal")
        self.apply_hosts(hosts)
        online = [host for host in hosts if host.state.value == "online"]
        self.engine.stop()
        if online:
            self.engine.start([host.address for host in online])
            self._running = True
            self.toggle.configure(text="Stop Streams")
            self.app.event_log.info(f"Live VNC streams started for {len(online)} online computers")
        else:
            self._running = False
            self.toggle.configure(text="Start Streams")

    def stop(self) -> None:
        """Stop all VNC streams (called when leaving this view)."""
        if self._running:
            self.engine.stop()
            self._running = False
            self.toggle.configure(text="Start Streams")

    def resume(self) -> None:
        """Restart streams for scanned-online PCs (called when view shown)."""
        if self._running:
            return
        online = [host.address for host in self.hosts
                  if host.state.value == "online"]
        if not online:
            return
        self.engine.start(online)
        self._running = True
        self.toggle.configure(text="Stop Streams")




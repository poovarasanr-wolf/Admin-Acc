"""Full-screen interactive VNC remote-control window."""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time

import customtkinter as ctk
from PIL import Image

from ...core.models import HostState
from ...transport.vnc import VNCClient
from ..theme import PALETTE

_VNC_VIEWER_CANDIDATES = [
    r"C:\Program Files\UltraVNC\UltraVNC.exe",
    r"C:\Program Files (x86)\UltraVNC\UltraVNC.exe",
    r"C:\Program Files\RealVNC\VNC Viewer.exe",
    r"C:\Program Files (x86)\RealVNC\VNC Viewer.exe",
    r"C:\Program Files\vnvnc\vncviewer.exe",
    r"C:\Program Files (x86)\vnvnc\vncviewer.exe",
]


def find_vnc_viewer() -> str | None:
    """Locate a local VNC viewer executable, if installed."""
    for path in _VNC_VIEWER_CANDIDATES:
        if os.path.isfile(path):
            return path
    for name in ("vncviewer", "VNC Viewer.exe", "UltraVNC.exe", "uvnc.exe"):
        found = shutil.which(name)
        if found:
            return found
    return None


def launch_external_vnc_viewer(host: str, port: int) -> bool:
    """Launch the local VNC viewer against host:port. Returns True on success."""
    viewer = find_vnc_viewer()
    if not viewer:
        return False
    target = f"{host}:{port}"
    try:
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        subprocess.Popen([viewer, target], creationflags=flags)
        return True
    except Exception:
        return False


class RemoteControlWindow(ctk.CTkToplevel):
    def __init__(self, master, host: str, config, event_log, view_only: bool = False,
                 on_close=None) -> None:
        super().__init__(master)
        self.host = host
        self.config = config
        self.event_log = event_log
        self.view_only = view_only
        self._on_close = on_close
        self.title(f"{host} - {'View' if view_only else 'Control'}")
        self.geometry("1280x800")
        self.configure(fg_color=PALETTE["bg"])
        self.attributes("-topmost", True)
        self.after(100, lambda: self.attributes("-fullscreen", True))
        self.bind("<Escape>", lambda _event: self.attributes("-fullscreen", False))
        self._client: VNCClient | None = None
        self._stop = threading.Event()
        self._image_ref = None

        toolbar = ctk.CTkFrame(self, height=44, corner_radius=0, fg_color=PALETTE["surface"])
        toolbar.pack(fill="x")
        ctk.CTkLabel(toolbar, text=f"LIVE: {host}", font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=PALETTE["accent"]).pack(side="left", padx=12)
        self.mode_button = ctk.CTkButton(
            toolbar, text="View Only" if view_only else "Control", width=100,
            command=self.toggle_mode,
        )
        self.mode_button.pack(side="right", padx=6)
        ctk.CTkButton(toolbar, text="Fullscreen", width=100, command=self.fullscreen).pack(side="right", padx=6)
        port = int(self.config.get("vnc.port", 5900)) if self.config else 5900
        self.external_button = ctk.CTkButton(
            toolbar, text="External VNC", width=110,
            command=lambda: self.launch_external(port),
        )
        self.external_button.pack(side="right", padx=6)
        ctk.CTkButton(toolbar, text="Close", width=80, fg_color=PALETTE["danger"],
                      command=self.close).pack(side="right", padx=6)

        self.canvas = ctk.CTkLabel(self, text="Connecting...", fg_color=PALETTE["terminal_bg"])
        self.canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.canvas.bind("<ButtonPress-1>", self._mouse_press)
        self.canvas.bind("<ButtonRelease-1>", self._mouse_release)
        self.canvas.bind("<B1-Motion>", self._mouse_move)
        self.bind("<KeyPress>", self._key_press)
        self.bind("<KeyRelease>", self._key_release)

        threading.Thread(target=self._loop, daemon=True).start()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def toggle_mode(self) -> None:
        self.view_only = not self.view_only
        self.mode_button.configure(text="View Only" if self.view_only else "Control")

    def fullscreen(self) -> None:
        self.attributes("-fullscreen", True)

    def launch_external(self, port: int) -> None:
        if launch_external_vnc_viewer(self.host, port):
            self.event_log.info(f"Launched external VNC viewer for {self.host}:{port}")
        else:
            self.event_log.warn(f"External VNC viewer not found for {self.host}:{port}")

    def _loop(self) -> None:
        try:
            def stage(message: str) -> None:
                self.after(0, lambda m=message: self.canvas.configure(text=m))

            client = VNCClient(
                self.host,
                port=int(self.config.get("vnc.port", 5900)),
                password=str(self.config.get("vnc.password", "") or ""),
                timeout=float(self.config.get("vnc.connect_timeout", 3.0)),
                read_timeout=float(self.config.get("vnc.read_timeout", 15.0)),
                shared=True,
                logger=lambda message: stage(message),
            )
            stage(f"Connecting to {self.host}...")
            client.connect()
            self._client = client
            stage(f"Connected to {self.host} ({client.width}x{client.height})")
            interval = max(0.02, float(self.config.get("vnc.frame_interval_ms", 800)) / 1000.0 / 4)
            while not self._stop.is_set():
                frame = client.read_update()
                if frame is None:
                    time.sleep(0.1)
                    continue
                image = Image.frombytes("RGB", (frame.width, frame.height), frame.data)
                self.after(0, self._show, image)
                client.request_framebuffer(incremental=True)
                time.sleep(interval)
        except Exception as exc:
            self.event_log.error(f"Remote control {self.host}: {exc}")
            self.after(0, lambda: self.canvas.configure(text=f"Connection failed: {exc}"))

    def _show(self, image: Image.Image) -> None:
        from customtkinter import CTkImage

        self._image_ref = CTkImage(light_image=image, dark_image=image, size=image.size)
        self.canvas.configure(image=self._image_ref, text="")

    def _pointer(self, event, mask: int) -> None:
        if self.view_only or not self._client:
            return
        widget = event.widget
        width = max(1, widget.winfo_width())
        height = max(1, widget.winfo_height())
        x = int(event.x * self._client.width / width)
        y = int(event.y * self._client.height / height)
        try:
            self._client.pointer_event(x, y, mask)
        except Exception:
            pass

    def _mouse_press(self, event) -> None:
        self._pointer(event, 1)

    def _mouse_release(self, event) -> None:
        self._pointer(event, 0)

    def _mouse_move(self, event) -> None:
        self._pointer(event, 1)

    def _key_press(self, event) -> None:
        if self.view_only or not self._client:
            return
        try:
            self._client.key_event(ord(event.keysym[0]) if event.keysym else 0, True)
        except Exception:
            pass

    def _key_release(self, event) -> None:
        if self.view_only or not self._client:
            return
        try:
            self._client.key_event(ord(event.keysym[0]) if event.keysym else 0, False)
        except Exception:
            pass

    def close(self) -> None:
        self._stop.set()
        if self._client:
            self._client.close()
        if self._on_close:
            try:
                self._on_close()
            except Exception:
                pass
        self.destroy()

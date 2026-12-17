"""Multi-host live VNC monitoring engine.

One lightweight RFB connection per computer, with throttled frame requests,
automatic reconnects and callbacks that deliver thumbnails to the UI.
"""

from __future__ import annotations

import hashlib
import threading
import time
from typing import Callable, Iterable

from PIL import Image

from ..core.config import AppConfig
from ..core.logging import EventLog
from ..core.models import HostState
from ..transport.vnc import VNCClient, VNCError


class MonitorEngine:
    def __init__(self, config: AppConfig, event_log: EventLog) -> None:
        self.config = config
        self.event_log = event_log
        self.on_frame: Callable[[str, Image.Image, HostState], None] | None = None
        self.on_state: Callable[[str, HostState], None] | None = None
        self.on_error: Callable[[str, str], None] | None = None
        self._threads: dict[str, threading.Thread] = {}
        self._stop = threading.Event()
        self._clients: dict[str, VNCClient] = {}
        self._last_log: dict[str, float] = {}
        self._last_state: dict[str, str] = {}
        # Last seen frame digest per host (skip unchanged frames).
        self._last_frame_hash: dict[str, str] = {}
        self._generation = 0
        self._paused: set[str] = set()

    def _throttled_log(self, host: str, message: str, level: str = "WARN") -> None:
        now = time.monotonic()
        last = self._last_log.get((host, level, message))
        if last and now - last < 10:
            return
        # Also suppress rapid-fire different messages at WARN level.
        key = (host, level)
        if level == "WARN" and now - self._last_log.get(key, 0) < 8:
            return
        self._last_log[(host, level, message)] = now
        self._last_log[key] = now
        getattr(self.event_log, level.lower(), self.event_log.warn)(f"VNC {host}: {message}")

    def _set_state(self, host: str, state: HostState) -> None:
        if self._last_state.get(host) == state.value:
            return
        self._last_state[host] = state.value
        if self.on_state:
            self.on_state(host, state)

    @property
    def running(self) -> bool:
        return not self._stop.is_set()

    def start(self, hosts: Iterable[str]) -> None:
        self.stop()
        self._stop.clear()
        self._generation += 1
        hosts = list(hosts)
        # Stagger startup so 70 initial 1920x1080 frames do not arrive at
        # the same instant.
        for index, host in enumerate(hosts):
            self._spawn(host, min(index * 0.05, 3.0))

    def _spawn(self, host: str, delay: float) -> None:
        thread = threading.Thread(
            target=self._worker,
            args=(host, delay, self._generation),
            daemon=True, name=f"vnc-{host}",
        )
        self._threads[host] = thread
        thread.start()

    def pause_host(self, host: str) -> None:
        """Pause one host's thumbnail stream (e.g. while remote control is open)."""
        self._paused.add(host)
        client = self._clients.pop(host, None)
        if client:
            client.close()

    def resume_host(self, host: str) -> None:
        """Resume a paused host's thumbnail stream."""
        if host not in self._paused:
            return
        self._paused.discard(host)
        if not self._stop.is_set():
            self._spawn(host, 0.0)

    def stop(self) -> None:
        self._stop.set()
        self._generation += 1
        self._paused.clear()
        for client in list(self._clients.values()):
            client.close()
        self._clients.clear()

    def _worker(self, host: str, delay: float = 0.0, generation: int = 0) -> None:
        if delay:
            time.sleep(delay)
        active = lambda: (not self._stop.is_set()
                          and generation == self._generation
                          and host not in self._paused)
        port = int(self.config.get("vnc.port", 5900))
        password = str(self.config.get("vnc.password", "") or "")
        timeout = float(self.config.get("vnc.connect_timeout", 3.0))
        interval = max(0.1, float(self.config.get("vnc.frame_interval_ms", 350)) / 1000.0)
        width = int(self.config.get("monitoring.thumbnail_width", 320))
        height = int(self.config.get("monitoring.thumbnail_height", 200))
        quality = int(self.config.get("vnc.quality", 65))
        retry = 1.0
        failures = 0
        while active():
            client: VNCClient | None = None
            try:
                client = VNCClient(
                    host,
                    port=port,
                    password=password,
                    timeout=timeout,
                    read_timeout=float(self.config.get("vnc.read_timeout", 15.0)),
                    logger=lambda message: self._throttled_log(host, message, "INFO"),
                )
                client.connect()
                self._clients[host] = client
                self._set_state(host, HostState.ONLINE)
                retry = 1.0
                failures = 0
                while active():
                    frame = client.read_update()
                    if frame is None:
                        # No update yet; avoid a busy loop.
                        time.sleep(0.1)
                        continue
                    # Skip frames whose content did not change, so static
                    # desktops do not trigger thumbnail/UI work.
                    digest = hashlib.md5(frame.data).hexdigest()
                    if digest != self._last_frame_hash.get(host):
                        self._last_frame_hash[host] = digest
                        image = Image.frombytes("RGB", (frame.width, frame.height), frame.data)
                        image.thumbnail((width, height), Image.Resampling.BILINEAR)
                        if self.on_frame:
                            self.on_frame(host, image.copy(), HostState.ONLINE)
                    client.request_framebuffer(incremental=True)
                    time.sleep(interval)
            except (VNCError, OSError, ValueError) as exc:
                if active():
                    failures += 1
                    self._set_state(host, HostState.OFFLINE)
                    self._throttled_log(host, str(exc))
                    if self.on_error:
                        self.on_error(host, str(exc))
            finally:
                if client:
                    client.close()
                self._clients.pop(host, None)
            if active():
                # Back off, and after repeated failures slow right down so
                # unreachable PCs do not flood the log / CPU.
                wait = min(retry, 30.0) if failures >= 3 else min(retry, 10.0)
                time.sleep(wait)
                retry = min(retry * 1.5, 30.0)


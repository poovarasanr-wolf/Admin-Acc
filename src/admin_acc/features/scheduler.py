"""Ten-slot task scheduler persisted in the application configuration."""

from __future__ import annotations

import datetime as dt
import threading
import time
from typing import Callable

from ..core.config import AppConfig
from ..core.logging import EventLog


TASKS = (
    "Disabled",
    "Wake-on-LAN",
    "Profile Cleanup",
    "Screen Lock",
    "Force Logoff",
    "Remote Shutdown",
    "Popup Message",
)


class SchedulerDaemon:
    def __init__(self, config: AppConfig, event_log: EventLog, dispatch: Callable[[str, str], None]) -> None:
        self.config = config
        self.event_log = event_log
        self.dispatch = dispatch
        self._stop = threading.Event()
        self._last = ""
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="scheduler")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            now = dt.datetime.now()
            key = now.strftime("%Y-%m-%d %H:%M")
            if key != self._last:
                self._last = key
                self._tick(now)
            time.sleep(15)

    def _tick(self, now: dt.datetime) -> None:
        hour = now.strftime("%I")
        minute = now.strftime("%M")
        ampm = now.strftime("%p")
        for index, entry in enumerate(self.config.get("schedules", [])):
            if not isinstance(entry, dict) or not entry.get("enabled"):
                continue
            task = str(entry.get("task", "Disabled"))
            if task == "Disabled":
                continue
            if str(entry.get("hour", "")) == hour and str(entry.get("minute", "")) == minute and str(entry.get("ampm", "")) == ampm:
                self.event_log.info(f"Scheduled task {index + 1}: {task}")
                self.dispatch(task, str(entry.get("message", "")))

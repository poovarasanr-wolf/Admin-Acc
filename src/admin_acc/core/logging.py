"""Lightweight application logger with a thread-safe event callback."""

from __future__ import annotations

import datetime as dt
import threading
from typing import Callable

from .config import app_data_dir


class EventLog:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._lines: list[str] = []
        self._sinks: list[Callable[[str], None]] = []

    def add_sink(self, sink: Callable[[str], None]) -> None:
        with self._lock:
            self._sinks.append(sink)

    def log(self, message: str, level: str = "INFO") -> None:
        stamp = dt.datetime.now().strftime("%H:%M:%S")
        line = f"[{stamp}] [{level}] {message}"
        with self._lock:
            self._lines.append(line)
            sinks = list(self._sinks)
        for sink in sinks:
            try:
                sink(line)
            except Exception:
                pass

    def info(self, message: str) -> None:
        self.log(message, "INFO")

    def warn(self, message: str) -> None:
        self.log(message, "WARN")

    def error(self, message: str) -> None:
        self.log(message, "ERROR")

    def lines(self) -> list[str]:
        with self._lock:
            return list(self._lines)

    def save(self, prefix: str = "Audit") -> str:
        directory = app_data_dir()
        directory.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        target = directory / f"{prefix}_{stamp}.txt"
        with self._lock:
            target.write_text("\n".join(self._lines), encoding="utf-8")
        return str(target)


EVENT_LOG = EventLog()

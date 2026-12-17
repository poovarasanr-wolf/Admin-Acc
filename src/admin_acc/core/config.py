"""Application configuration storage and path resolution."""

from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path
from typing import Any

from ..version import APP_CONFIG_FILE, APP_NAME, APP_USER_DATA_DIR, APP_VERSION


DEFAULT_CONFIG: dict[str, Any] = {
    "schema": 1,
    "app": {"version": APP_VERSION, "appearance": "dark", "color_theme": "admin-acc"},
    "credentials": {"username": "", "remember": False, "profile": "default"},
    "network": {
        "target_mode": "ip_range",
        "subnet": "172.16.9.",
        "start_ip": 2,
        "end_ip": 71,
        "hosts_file": "PCs.txt",
        "only_online": False,
        "scan_threads": 20,
        "action_threads": 15,
    },
    "vnc": {
        "port": 5900,
        "password": "",
        "password_profile": "default",
        "profiles": {},
        "connect_timeout": 3.0,
        "read_timeout": 15.0,
        "frame_interval_ms": 800,
        "quality": 65,
        "grid_preset": "10x7",
    },
    "winrm": {
        "port": 5985,
        "timeout": 180,
        "action_timeout": 20,
        "compat_trusted_hosts": False,
        "compat_skip_cert_checks": False,
    },
    "monitoring": {
        "refresh_seconds": 2,
        "thumbnail_width": 320,
        "thumbnail_height": 200,
        "show_offline": True,
    },
    "schedules": [],
    "mac_cache": {},
}


def _deep_update(target: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    for key, value in source.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_update(target[key], value)
        else:
            target[key] = value
    return target


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_data_dir() -> Path:
    """Writable directory for configuration, logs and cached data."""
    if is_frozen():
        base = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    else:
        base = Path(__file__).resolve().parents[3]
    return base / APP_USER_DATA_DIR


def source_dir() -> Path:
    """Directory containing the source tree (or installed app directory)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def bundled_config_path() -> Path:
    return source_dir() / "config" / APP_CONFIG_FILE


def user_config_path() -> Path:
    return app_data_dir() / APP_CONFIG_FILE


class AppConfig:
    """Loads, validates and persists JSON configuration."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        self.path = user_config_path()
        self.load()

    def load(self) -> None:
        candidate = self.path if self.path.exists() else bundled_config_path()
        if not candidate.exists():
            return
        try:
            with candidate.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                _deep_update(self.data, loaded)
        except (OSError, ValueError):
            # Keep defaults when the stored file is damaged.
            pass

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(self.data, handle, indent=2, ensure_ascii=False)

    def get(self, path: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, path: str, value: Any) -> None:
        parts = path.split(".")
        node = self.data
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                child = {}
                node[part] = child
            node = child
        node[parts[-1]] = value

    def targets(self) -> list[str]:
        network = self.get("network", {})
        mode = network.get("target_mode", "ip_range")
        if mode == "hosts_file":
            path = Path(network.get("hosts_file", "PCs.txt"))
            if not path.is_absolute():
                path = source_dir() / path
            if not path.exists():
                return []
            result: list[str] = []
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                entry = line.strip()
                if entry and not entry.startswith("#"):
                    result.append(entry)
            return list(dict.fromkeys(result))
        subnet = str(network.get("subnet", "192.168.1."))
        if not subnet.endswith("."):
            subnet += "."
        try:
            start = int(network.get("start_ip", 1))
            end = int(network.get("end_ip", 254))
        except (TypeError, ValueError):
            return []
        return [f"{subnet}{octet}" for octet in range(min(start, end), max(start, end) + 1)]

    def grid_columns(self) -> int:
        preset = str(self.get("vnc.grid_preset", "10x7"))
        try:
            return max(1, int(preset.lower().split("x")[0]))
        except (ValueError, IndexError):
            return 8


CONFIG_FILE_NAME = APP_CONFIG_FILE
APP_TITLE = APP_NAME

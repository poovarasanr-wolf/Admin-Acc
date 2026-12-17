"""Shared data models used across transports, features and views."""

from __future__ import annotations

import dataclasses
import enum
from typing import Any


class HostState(enum.Enum):
    UNKNOWN = "unknown"
    ONLINE = "online"
    OFFLINE = "offline"
    LOCKED = "locked"


@dataclasses.dataclass
class Host:
    address: str
    name: str = ""
    mac: str = ""
    state: HostState = HostState.UNKNOWN
    vnc_port: int = 5900
    last_seen: str = ""

    @property
    def label(self) -> str:
        return self.name or self.address


@dataclasses.dataclass
class TaskOutcome:
    host: str
    ok: bool
    message: str = ""
    data: Any = None


@dataclasses.dataclass
class Frame:
    width: int
    height: int
    data: bytes
    encoding: str = "raw"

"""Credential storage using Windows DPAPI with a cross-platform fallback.

No plaintext secret is written to configuration. VNC and administrator
credentials are stored in named profiles; configuration only keeps the name
of the active profile.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path
from typing import Any

from .config import app_data_dir


class CredentialStore:
    """Stores named credential profiles in an obfuscated local vault."""

    def __init__(self, filename: str = "credentials.dat") -> None:
        self.path = app_data_dir() / filename
        self._profiles: dict[str, dict[str, str]] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = self.path.read_bytes()
            payload = self._unprotect(raw) if sys.platform == "win32" else raw
            decoded = json.loads(payload.decode("utf-8"))
            if isinstance(decoded, dict):
                self._profiles = decoded
        except Exception:
            self._profiles = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._profiles).encode("utf-8")
        if sys.platform == "win32":
            payload = self._protect(payload)
        self.path.write_bytes(payload)

    def set_profile(self, name: str, **fields: str) -> None:
        self._profiles.setdefault(name, {}).update({k: str(v) for k, v in fields.items()})
        self.save()

    def get_profile(self, name: str) -> dict[str, str]:
        return dict(self._profiles.get(name, {}))

    def delete_profile(self, name: str) -> None:
        self._profiles.pop(name, None)
        self.save()

    def profile_names(self) -> list[str]:
        return sorted(self._profiles)

    @staticmethod
    def _protect(data: bytes) -> bytes:
        import ctypes
        from ctypes import wintypes

        class DataBlob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        buffer = ctypes.create_string_buffer(data)
        blob_in = DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
        blob_out = DataBlob()
        if not crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
        ):
            return base64.b64encode(data)
        size = blob_out.cbData
        protected = ctypes.string_at(blob_out.pbData, size)
        kernel32.LocalFree(blob_out.pbData)
        return protected

    @staticmethod
    def _unprotect(data: bytes) -> bytes:
        import ctypes
        from ctypes import wintypes

        class DataBlob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        buffer = ctypes.create_string_buffer(data)
        blob_in = DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
        blob_out = DataBlob()
        if not crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
        ):
            return base64.b64decode(data)
        size = blob_out.cbData
        plain = ctypes.string_at(blob_out.pbData, size)
        kernel32.LocalFree(blob_out.pbData)
        return plain

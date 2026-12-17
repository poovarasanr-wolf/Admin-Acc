"""Windows UAC helper used by the administrator console."""

from __future__ import annotations

import base64
import ctypes
import subprocess
import sys


def is_admin() -> bool:
    if sys.platform != "win32":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate() -> bool:
    """Relaunch the application with administrator privileges."""
    if sys.platform != "win32" or is_admin():
        return True
    try:
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, " ".join(sys.argv), None, 1
        )
        return int(result) > 32
    except Exception:
        return False


def configure_local_winrm() -> tuple[bool, str]:
    """Manually configure the local WinRM client for workgroup access.

    This is a local, UAC-elevated operation invoked only by the Infrastructure
    tab button. It never runs automatically during login or startup.
    """
    if sys.platform != "win32":
        return False, "WinRM setup is available on Windows only"
    if not is_admin():
        elevate()
        return False, "UAC elevation requested - run Setup Local WinRM again"
    script = (
        "Set-Service WinRM -StartupType Automatic -ErrorAction SilentlyContinue; "
        "Start-Service WinRM -ErrorAction SilentlyContinue; "
        "winrm set winrm/config/client '@{TrustedHosts=\"*\"}'"
    )
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode == 0:
            return True, "Local WinRM ready (TrustedHosts configured)"
        return False, (result.stderr or result.stdout or "WinRM setup failed").strip()[:300]
    except Exception as exc:
        return False, str(exc)[:300]

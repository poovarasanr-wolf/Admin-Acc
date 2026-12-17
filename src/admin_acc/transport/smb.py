"""SMB administrative-share helper used by deployment and collection tasks."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .winrm import _escape


@contextmanager
def admin_share(host: str, username: str, password: str, drive: str = "c") -> Iterator[str]:
    """Mount an administrative share for the duration of the context."""
    share = f"\\\\{host}\\{drive}$"
    connect = subprocess.run(
        ["net", "use", share, _escape(password), f"/user:{host}\\{username}"],
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )
    try:
        if connect.returncode != 0:
            raise OSError(connect.stderr or f"could not connect to {share}")
        yield share
    finally:
        subprocess.run(
            ["net", "use", share, "/delete", "/y"],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )


def push_file(host: str, username: str, password: str, source: str, relative_destination: str) -> bool:
    try:
        with admin_share(host, username, password) as share:
            target = Path(share) / relative_destination.replace("/", "\\").lstrip("\\")
            target.parent.mkdir(parents=True, exist_ok=True)
            source_path = Path(source)
            destination = target / source_path.name if source_path.is_dir() else target
            if source_path.is_dir():
                shutil.copytree(source_path, destination, dirs_exist_ok=True)
            else:
                shutil.copy2(source_path, destination)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def pull_file(host: str, username: str, password: str, relative_source: str, local_directory: str) -> bool:
    try:
        with admin_share(host, username, password) as share:
            source = Path(share) / relative_source.replace("/", "\\").lstrip("\\")
            Path(local_directory).mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, Path(local_directory) / source.name, dirs_exist_ok=True)
            else:
                shutil.copy2(source, Path(local_directory) / source.name)
        return True
    except (OSError, subprocess.SubprocessError):
        return False

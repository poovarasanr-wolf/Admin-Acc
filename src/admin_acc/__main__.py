"""Executable entry point for Admin-Acc."""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from admin_acc.app import AdminApp  # noqa: E402


def main() -> None:
    AdminApp().start()


if __name__ == "__main__":
    main()

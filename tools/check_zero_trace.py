#!/usr/bin/env python3
"""Verify that no legacy branding survives in the Admin-Acc source tree."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "__pycache__", "build", "dist", "Output", "installer EXE"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".json", ".yml", ".yaml", ".bat", ".iss", ".spec", ".svg", ".ini", ".cfg"}

# Only the reference classroom product and its author are banned.
# The publisher credit strings requested for Admin-Acc are permitted.
FORBIDDEN = [
    r"\bveyon\b",
    r"\blab[\s\-_]?admin\b",
    r"\blabadminvit\b",
    r"\btobias\s+junghans\b",
    r"\btobydox\b",
    r"veyon\.io",
]
PATTERN = re.compile("|".join(f"(?:{item})" for item in FORBIDDEN), re.IGNORECASE)


def main() -> int:
    hits: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if path.resolve() == Path(__file__).resolve():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if PATTERN.search(line):
                hits.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:120]}")
    if hits:
        print("Legacy branding found:")
        print("\n".join(hits))
        return 1
    print(f"Brand verification passed: {len(FORBIDDEN)} legacy tokens absent from source tree.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

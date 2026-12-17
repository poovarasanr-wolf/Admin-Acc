#!/usr/bin/env python3
"""Generate the original Admin-Acc application icon."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "src" / "admin_acc" / "resources" / "images"


def build(size: int = 256) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    pad = int(size * 0.06)
    draw.rounded_rectangle(
        (pad, pad, size - pad, size - pad),
        radius=int(size * 0.20),
        fill="#0A1424",
        outline="#19C8A4",
        width=int(size * 0.035),
    )
    draw.line(
        [(int(size * .30), int(size * .70)),
         (int(size * .50), int(size * .28)),
         (int(size * .70), int(size * .70))],
        fill="#19C8A4",
        width=int(size * .055),
        joint="curve",
    )
    draw.line(
        [(int(size * .37), int(size * .56)), (int(size * .63), int(size * .56))],
        fill="#93A9C4",
        width=int(size * .028),
    )
    return image


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    icon = build()
    icon.save(TARGET / "admin-acc.png")
    icon.save(TARGET / "admin-acc.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"Wrote {TARGET / 'admin-acc.ico'}")


if __name__ == "__main__":
    main()

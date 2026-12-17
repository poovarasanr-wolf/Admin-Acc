"""Original vector-style icons drawn locally for UI widgets.

Each icon is generated with Pillow at the requested size, so no external
image assets or icon fonts are required at runtime. SVG masters live in
``resources/icons`` for future editing.
"""

from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw
from customtkinter import CTkImage

from .theme import PALETTE

_TRANSPARENT = (0, 0, 0, 0)


def _canvas(size: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGBA", (size, size), _TRANSPARENT)
    return image, ImageDraw.Draw(image)


def _draw(name: str, draw: ImageDraw.ImageDraw, s: int, fg: str) -> None:
    accent = fg
    muted = PALETTE["text_muted"]
    if name == "logo":
        draw.rounded_rectangle((s * .10, s * .10, s * .90, s * .90), radius=s * .22, outline=accent, width=max(2, s // 12))
        draw.line((s * .32, s * .68, s * .50, s * .30, s * .68, s * .68), fill=accent, width=max(2, s // 12), joint="curve")
        draw.line((s * .38, s * .56, s * .62, s * .56), fill=muted, width=max(1, s // 20))
    elif name == "monitor":
        draw.rounded_rectangle((s * .12, s * .18, s * .88, s * .70), radius=s * .08, outline=accent, width=max(2, s // 14))
        draw.rectangle((s * .40, s * .70, s * .60, s * .80), fill=accent)
        draw.line((s * .28, s * .84, s * .72, s * .84), fill=accent, width=max(2, s // 14))
        draw.line((s * .22, s * .32, s * .46, s * .32, s * .46, s * .56, s * .22, s * .56), fill=muted, width=max(1, s // 20))
    elif name == "remote":
        draw.ellipse((s * .20, s * .20, s * .80, s * .80), outline=accent, width=max(2, s // 14))
        draw.line((s * .50, s * .50, s * .78, s * .22), fill=accent, width=max(2, s // 14))
        draw.arc((s * .10, s * .10, s * .90, s * .90), 200, 280, fill=muted, width=max(1, s // 20))
    elif name == "lock":
        draw.rounded_rectangle((s * .24, s * .44, s * .76, s * .82), radius=s * .08, outline=accent, width=max(2, s // 14))
        draw.arc((s * .32, s * .18, s * .68, s * .56), 180, 360, fill=accent, width=max(2, s // 14))
        draw.ellipse((s * .46, s * .58, s * .54, s * .68), fill=accent)
    elif name == "power":
        draw.arc((s * .22, s * .22, s * .78, s * .78), 230, 490, fill=accent, width=max(2, s // 13))
        draw.line((s * .50, s * .12, s * .50, s * .50), fill=accent, width=max(2, s // 13))
    elif name == "demo":
        draw.rounded_rectangle((s * .10, s * .20, s * .90, s * .74), radius=s * .08, outline=accent, width=max(2, s // 14))
        draw.polygon([(s * .44, s * .36), (s * .44, s * .60), (s * .66, s * .48)], fill=accent)
    elif name == "message":
        draw.rounded_rectangle((s * .12, s * .20, s * .88, s * .72), radius=s * .10, outline=accent, width=max(2, s // 14))
        draw.polygon([(s * .26, s * .70), (s * .30, s * .86), (s * .44, s * .70)], fill=accent)
        for x in (.32, .50, .68):
            draw.ellipse((s * x, s * .40, s * (x + .06), s * .46), fill=muted)
    elif name == "transfer":
        draw.line((s * .18, s * .36, s * .82, s * .36), fill=accent, width=max(2, s // 14))
        draw.polygon([(s * .64, s * .24), (s * .82, s * .36), (s * .64, s * .48)], fill=accent)
        draw.line((s * .82, s * .66, s * .18, s * .66), fill=muted, width=max(2, s // 14))
        draw.polygon([(s * .36, s * .54), (s * .18, s * .66), (s * .36, s * .78)], fill=muted)
    elif name == "shield":
        draw.polygon([(s * .50, s * .12), (s * .84, s * .28), (s * .78, s * .64), (s * .50, s * .88), (s * .22, s * .64), (s * .16, s * .28)], outline=accent, width=max(2, s // 14))
        draw.line((s * .36, s * .50, s * .46, s * .62, s * .66, s * .38), fill=muted, width=max(2, s // 14))
    elif name == "refresh":
        draw.arc((s * .20, s * .20, s * .80, s * .80), 40, 320, fill=accent, width=max(2, s // 14))
        draw.polygon([(s * .70, s * .12), (s * .84, s * .24), (s * .66, s * .34)], fill=accent)
    elif name == "settings":
        draw.ellipse((s * .38, s * .38, s * .62, s * .62), outline=accent, width=max(2, s // 14))
        for angle in range(0, 360, 45):
            import math
            rad = math.radians(angle)
            x1 = s * .50 + math.cos(rad) * s * .30
            y1 = s * .50 + math.sin(rad) * s * .30
            x2 = s * .50 + math.cos(rad) * s * .42
            y2 = s * .50 + math.sin(rad) * s * .42
            draw.line((x1, y1, x2, y2), fill=accent, width=max(2, s // 18))
    else:
        draw.rounded_rectangle((s * .20, s * .20, s * .80, s * .80), radius=s * .08, outline=accent, width=max(2, s // 14))


@lru_cache(maxsize=128)
def image(name: str, size: int = 20, color: str | None = None) -> CTkImage:
    fg = color or PALETTE["accent"]
    raster, draw = _canvas(size)
    _draw(name, draw, size, fg)
    return CTkImage(light_image=raster, dark_image=raster, size=(size, size))


def icon(name: str, size: int = 20, color: str | None = None) -> CTkImage:
    return image(name, size, color)


ICON_NAMES = (
    "logo", "monitor", "remote", "lock", "power", "demo", "message",
    "transfer", "shield", "refresh", "settings",
)

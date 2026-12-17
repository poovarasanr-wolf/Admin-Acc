"""Original Admin-Acc visual theme."""

from __future__ import annotations

PALETTE = {
    "bg": "#0A1424",
    "surface": "#101E31",
    "surface_alt": "#16283F",
    "surface_hover": "#1C3552",
    "border": "#27425F",
    "accent": "#19C8A4",
    "accent_hover": "#13A88A",
    "accent_soft": "#123B36",
    "info": "#4C8DFF",
    "warning": "#F2B544",
    "danger": "#EF6464",
    "success": "#35D07F",
    "text": "#E8F1FA",
    "text_muted": "#93A9C4",
    "terminal_bg": "#07101D",
    "terminal_fg": "#19C8A4",
    "grid_online": "#19C8A4",
    "grid_offline": "#5C6F85",
    "grid_unknown": "#F2B544",
}

LIGHT_PALETTE = {
    "bg": "#F2F6FB",
    "surface": "#FFFFFF",
    "surface_alt": "#E7EEF7",
    "surface_hover": "#D9E6F5",
    "border": "#B8C9DD",
    "accent": "#0F9E83",
    "accent_hover": "#0B806B",
    "accent_soft": "#D6F3EC",
    "info": "#2F6FDB",
    "warning": "#B87812",
    "danger": "#C94242",
    "success": "#178C4F",
    "text": "#15273C",
    "text_muted": "#60758F",
    "terminal_bg": "#0B1626",
    "terminal_fg": "#0F9E83",
    "grid_online": "#0F9E83",
    "grid_offline": "#8C9AAB",
    "grid_unknown": "#B87812",
}

FONT_FAMILY = "Segoe UI"
MONO_FAMILY = "Consolas"

SPACING = {"xs": 4, "sm": 8, "md": 14, "lg": 22, "xl": 32}
RADIUS = 10

NAV_ITEMS = [
    ("dashboard", "Dashboard"),
    ("monitoring", "Live Monitoring"),
    ("remote", "Remote Control"),
    ("demo", "Demo"),
    ("lock", "Screen Lock"),
    ("messaging", "Messages"),
    ("power", "Power"),
    ("transfer", "File Transfer"),
    ("cleanup", "Cleanup"),
    ("blocker", "Site Blocker"),
    ("exam", "Exam Mode"),
    ("scanner", "Scanner"),
    ("scheduler", "Scheduler"),
    ("settings", "Settings"),
]


def color(key: str) -> str:
    return PALETTE.get(key, PALETTE["text"])


def apply_mode(mode: str) -> None:
    """Apply a palette before widgets are constructed (restart to switch)."""
    import customtkinter as ctk

    light = str(mode).lower() == "light"
    ctk.set_appearance_mode("light" if light else "dark")
    source = LIGHT_PALETTE if light else PALETTE_DARK
    PALETTE.clear()
    PALETTE.update(source)


PALETTE_DARK = dict(PALETTE)


def status_color(state: str) -> str:
    return {
        "online": PALETTE["grid_online"],
        "offline": PALETTE["grid_offline"],
        "locked": PALETTE["warning"],
    }.get(state, PALETTE["grid_unknown"])

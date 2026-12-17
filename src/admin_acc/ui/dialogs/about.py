"""About dialog generated entirely from application metadata."""

from __future__ import annotations

import customtkinter as ctk

from ...version import APP_COPYRIGHT, APP_DESCRIPTION, APP_LICENSE, APP_NAME, APP_VERSION, APP_BUILT_BY
from ..icons import icon
from ..theme import PALETTE


class AboutDialog(ctk.CTkToplevel):
    def __init__(self, master) -> None:
        super().__init__(master)
        self.title(f"About {APP_NAME}")
        self.resizable(False, False)
        self.transient(master)
        self.geometry("420x300")
        self.configure(fg_color=PALETTE["surface"])

        ctk.CTkLabel(self, text="", image=icon("logo", 56)).pack(pady=(24, 6))
        ctk.CTkLabel(self, text=f"{APP_NAME} v{APP_VERSION}", font=ctk.CTkFont(size=20, weight="bold")).pack()
        ctk.CTkLabel(self, text=APP_DESCRIPTION, text_color=PALETTE["text_muted"]).pack(pady=(4, 16))
        ctk.CTkLabel(self, text=APP_COPYRIGHT).pack()
        ctk.CTkLabel(self, text=f"Built by {APP_BUILT_BY}", text_color=PALETTE["text_muted"]).pack(pady=(4, 0))
        ctk.CTkLabel(self, text=f"License: {APP_LICENSE}", text_color=PALETTE["text_muted"]).pack(pady=(4, 16))
        ctk.CTkButton(self, text="Close", width=120, command=self.destroy).pack(pady=(0, 20))

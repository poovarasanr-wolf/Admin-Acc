"""Instant administrator login dialog.

Credentials entered here are applied to the active session immediately. No
network call of any kind is made while opening the application.
"""

from __future__ import annotations

import customtkinter as ctk

from ...core.elevation import is_admin
from ...core.logging import EventLog
from ..theme import PALETTE
from ...version import APP_NAME


class LoginDialog(ctk.CTkToplevel):
    def __init__(self, master, config, event_log: EventLog, on_success) -> None:
        super().__init__(master)
        self.config = config
        self.event_log = event_log
        self.on_success = on_success
        self.title(f"{APP_NAME} - Administrator Login")
        self.geometry("460x340")
        self.resizable(False, False)
        self.transient(master)
        self.configure(fg_color=PALETTE["surface"])

        ctk.CTkLabel(self, text="Administrator access", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(24, 6))
        status = "Elevated administrator session" if is_admin() else "Standard session - some actions need elevation"
        ctk.CTkLabel(self, text=status, text_color=PALETTE["accent"]).pack(pady=(0, 16))

        self.user = ctk.CTkEntry(self, placeholder_text="Administrator username", width=320)
        self.user.pack(pady=6)
        self.user.insert(0, str(config.get("credentials.username", "")))
        self.password = ctk.CTkEntry(self, placeholder_text="Password", show="*", width=320)
        self.password.pack(pady=6)
        self.remember = ctk.CTkCheckBox(self, text="Remember this credential")
        self.remember.pack(pady=8)
        self.hint = ctk.CTkLabel(self, text="Credentials are stored for this session only", text_color=PALETTE["text_muted"])
        self.hint.pack()
        ctk.CTkButton(self, text="Login", width=220, command=self.submit).pack(pady=(6, 4))
        ctk.CTkButton(self, text="Offline / Configure Only", width=220, fg_color="transparent",
                      command=self.offline).pack()
        ctk.CTkButton(self, text="Exit", width=220, fg_color="transparent",
                      command=master.destroy).pack()
        self.bind("<Return>", lambda _event: self.submit())
        self.grab_set()

    def _close(self) -> None:
        self.grab_release()
        self.destroy()

    def offline(self) -> None:
        """Open the console for configuration without applying credentials."""
        self._close()
        self.on_success("", "")

    def submit(self) -> None:
        username = self.user.get().strip()
        if not username:
            self.hint.configure(text="Enter a username, or choose Offline / Configure Only",
                                text_color=PALETTE["warning"])
            return
        password = self.password.get()
        if self.remember.get():
            self.config.set("credentials.username", username)
            self.config.set("credentials.remember", True)
            self.config.save()
        self.event_log.info(f"Administrator session started for {username}")
        self._close()
        self.on_success(username, password)

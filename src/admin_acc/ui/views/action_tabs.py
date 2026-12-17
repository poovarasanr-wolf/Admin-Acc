"""Declarative definitions for the administrative action tabs."""

from __future__ import annotations

import customtkinter as ctk

from ...version import APP_NAME
from ..theme import PALETTE


# key -> (method on ActionLibrary, positional value keys from the form)
ACTIONS: dict[str, tuple[str, tuple[str, ...]]] = {
    "deploy": ("deploy", ("source", "destination")),
    "collect": ("collect", ("source", "destination")),
    "cleanup": ("cleanup", ("profile", "folders", "root", "user_temp", "system_temp", "recycle_bin", "exclusions")),
    "cleanup_temp": ("cleanup_temp_only", ("profile",)),
    "block": ("deploy_hosts", ("hosts_content",)),
    "block_all": ("block_all", ()),
    "unblock_all": ("unblock_all", ()),
    "delete": ("delete_path", ("path",)),
    "message": ("send_message", ("message", "title")),
    "kill": ("kill_process", ("process",)),
    "lock": ("lock_screen", ()),
    "attention": ("attention", ("message",)),
    "logoff": ("logoff_user", ()),
    "gpupdate": ("gpupdate", ()),
    "flushdns": ("flush_dns", ()),
    "usb_disable": ("usb_disable", ()),
    "usb_enable": ("usb_enable", ()),
    "script": ("execute_script", ("script_path", "switches")),
    "exe": ("launch_exe", ("executable", "arguments")),
    "kiosk": ("launch_kiosk", ("kiosk_url", "browser")),
    "close_kiosk": ("close_kiosk", ("process",)),
    "internet_block": ("internet_block", ()),
    "internet_unblock": ("internet_unblock", ()),
    "disk": ("disk_check", ()),
    "reboot": ("reboot", ()),
    "shutdown": ("shutdown", ()),
    "abort_shutdown": ("abort_shutdown", ()),
    "timed_shutdown": ("timed_shutdown", ("delay", "message")),
    "inventory": ("inventory", ()),
    "screenshot": ("screenshot", ("screenshot_dir",)),
    "wol": ("wake_on_lan", ("mac",)),
}

# Field kinds: text, file, folder, textbox, check, combo
TAB_SPECS: dict[str, dict] = {
    "deploy": {
        "title": "File Deployment",
        "fields": [
            ("source", "Local file or folder", "file"),
            ("destination", "Destination on client", "text", "Users\\student\\Desktop"),
        ],
        "actions": [("START DEPLOYMENT", "deploy"), ("COLLECT FROM CLIENTS", "collect")],
    },
    "cleaner": {
        "title": "Profile Cleaner",
        "fields": [
            ("profile", "User profile", "combo", ["student", "Exam", "Admin"]),
            ("exclusions", "Protected files (comma separated)", "text"),
            ("Desktop", "Empty Desktop", "check"),
            ("Documents", "Empty Documents", "check"),
            ("Downloads", "Empty Downloads", "check"),
            ("Pictures", "Empty Pictures", "check"),
            ("Music", "Empty Music", "check"),
            ("Videos", "Empty Videos", "check"),
            ("root", "Clean profile root", "check"),
            ("user_temp", "Clean user TEMP", "check"),
            ("system_temp", "Clean Windows Temp", "check"),
            ("recycle_bin", "Empty Recycle Bin", "check"),
        ],
        "actions": [("RUN CLEANUP", "cleanup"), ("QUICK TEMP CLEAR", "cleanup_temp")],
    },
    "blocker": {
        "title": "Site Blocker",
        "fields": [("hosts_content", "Hosts rules", "textbox")],
        "actions": [
            ("APPLY RULES", "block"),
            ("BLOCK ALL CATEGORIES", "block_all"),
            ("UNBLOCK ALL", "unblock_all"),
        ],
    },
    "delete": {
        "title": "Remote File Delete",
        "fields": [("path", "Path relative to C:", "text", "Users\\student\\Downloads\\unwanted.exe")],
        "actions": [("DELETE PATH", "delete")],
    },
    "control": {
        "title": "Remote Control",
        "fields": [
            ("message", "Message", "text", "The session is ending soon. Please save your work."),
            ("title", "Popup title", "text", "Administrator Notice"),
            ("process", "Process name", "text", "chrome.exe"),
        ],
        "actions": [
            ("SEND MESSAGE", "message"), ("KILL PROCESS", "kill"), ("LOCK SCREEN", "lock"),
            ("ATTENTION MODE", "attention"), ("FORCE LOGOFF", "logoff"),
            ("POLICY UPDATE", "gpupdate"), ("FLUSH DNS", "flushdns"),
        ],
    },
    "exam": {
        "title": "Exam Mode",
        "fields": [
            ("script_path", "Script or installer", "file"),
            ("switches", "Install switches", "text", "/S"),
            ("executable", "Executable", "text", "chrome.exe"),
            ("arguments", "Arguments", "text"),
            ("kiosk_url", "Kiosk URL", "text"),
            ("browser", "Browser", "combo", ["Chrome", "Edge"]),
        ],
        "actions": [
            ("DISABLE USB", "usb_disable"), ("ENABLE USB", "usb_enable"),
            ("RUN SCRIPT", "script"), ("LAUNCH APP", "exe"),
            ("START KIOSK", "kiosk"), ("CLOSE KIOSK", "close_kiosk"),
            ("BLOCK INTERNET", "internet_block"), ("UNBLOCK INTERNET", "internet_unblock"),
        ],
    },
    "disk": {
        "title": "Disk Audit",
        "fields": [],
        "actions": [("CHECK DISK SPACE", "disk"), ("EXPORT INVENTORY", "inventory")],
    },
    "power": {
        "title": "Power Management",
        "fields": [
            ("delay", "Shutdown delay (seconds)", "text", "60"),
            ("mac", "MAC address for wake", "text"),
            ("message", "Shutdown warning", "text", "The session is ending soon."),
        ],
        "actions": [
            ("WAKE ON LAN", "wol"), ("REBOOT", "reboot"), ("SHUTDOWN", "shutdown"),
            ("TIMED SHUTDOWN", "timed_shutdown"), ("ABORT SHUTDOWN", "abort_shutdown"),
        ],
    },
}


class ActionTab(ctk.CTkFrame):
    """Builds a tab from a declarative field/action specification."""

    def __init__(self, master, spec: dict, on_action) -> None:
        super().__init__(master, fg_color="transparent")
        self.on_action = on_action
        self.values: dict[str, object] = {}
        self.buttons: list[ctk.CTkButton] = []

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(12, 6))
        ctk.CTkLabel(header, text=spec["title"], font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")
        ctk.CTkLabel(
            header,
            text="Actions run on every selected computer",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_muted"],
        ).pack(side="left", padx=12)

        body = ctk.CTkScrollableFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        for field in spec["fields"]:
            key, label, kind = field[0], field[1], field[2]
            default = field[3] if len(field) > 3 else None
            self._add_field(body, key, label, kind, default)

        action_frame = ctk.CTkFrame(self, fg_color="transparent")
        action_frame.pack(fill="x", padx=12, pady=(0, 12))
        for label, key in spec["actions"]:
            button = ctk.CTkButton(
                action_frame, text=label, height=38, font=ctk.CTkFont(size=12, weight="bold"),
                command=lambda action=key: self.on_action(action, self.collect()),
            )
            button.pack(side="left", padx=4, pady=4)
            self.buttons.append(button)

    def _add_field(self, parent, key: str, label: str, kind: str, default) -> None:
        """One self-contained row per field prevents labels/entries overlapping."""
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(8, 2))
        if kind == "check":
            variable = ctk.BooleanVar(value=bool(default))
            ctk.CTkCheckBox(
                row, text=label, variable=variable, font=ctk.CTkFont(size=13)
            ).pack(anchor="w", pady=3)
            self.values[key] = variable
            return

        ctk.CTkLabel(
            row, text=label, font=ctk.CTkFont(size=12, weight="bold")
        ).pack(anchor="w", pady=(0, 4))

        if kind == "combo":
            widget = ctk.CTkOptionMenu(
                row, values=list(default or []), width=520, font=ctk.CTkFont(size=12)
            )
            if default:
                widget.set(str(default[0]))
            widget.pack(anchor="w", fill="x")
        elif kind == "textbox":
            widget = ctk.CTkTextbox(
                row, height=150, font=ctk.CTkFont(family="Consolas", size=12)
            )
            if default:
                widget.insert("1.0", str(default))
            widget.pack(anchor="w", fill="x")
        elif kind in ("file", "folder"):
            sub = ctk.CTkFrame(row, fg_color="transparent")
            widget = ctk.CTkEntry(sub, width=520, font=ctk.CTkFont(size=12))
            widget.insert(0, str(default or ""))
            widget.pack(side="left", fill="x", expand=True)
            command = self._browse_file if kind == "file" else self._browse_folder
            ctk.CTkButton(
                sub, text="Browse", width=90, font=ctk.CTkFont(size=12),
                command=lambda w=widget, c=command: c(w),
            ).pack(side="left", padx=(8, 0))
            sub.pack(anchor="w", fill="x")
        else:
            widget = ctk.CTkEntry(row, width=520, font=ctk.CTkFont(size=12))
            if default:
                widget.insert(0, str(default))
            widget.pack(anchor="w", fill="x")
        self.values[key] = widget

    @staticmethod
    def _browse_file(widget) -> None:
        from tkinter import filedialog

        value = filedialog.askopenfilename()
        if value:
            widget.delete(0, "end")
            widget.insert(0, value)

    @staticmethod
    def _browse_folder(widget) -> None:
        from tkinter import filedialog

        value = filedialog.askdirectory()
        if value:
            widget.delete(0, "end")
            widget.insert(0, value)

    def collect(self) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, widget in self.values.items():
            if isinstance(widget, ctk.BooleanVar):
                result[key] = widget.get()
            elif isinstance(widget, ctk.CTkTextbox):
                result[key] = widget.get("1.0", "end").strip()
            else:
                result[key] = widget.get()
        folders = [name for name in ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")
                   if result.get(name)]
        result["folders"] = {name: bool(result.get(name, False)) for name in
                             ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")}
        result["_folders_enabled"] = folders
        return result

"""Main application window with full lab-console navigation."""

from __future__ import annotations

import customtkinter as ctk

from ..version import APP_FOOTER, APP_NAME, APP_VERSION, version_string
from .dialogs.about import AboutDialog
from .icons import icon
from .theme import PALETTE
from .views.action_tabs import TAB_SPECS, ActionTab
from .views.dashboard import DashboardView
from .views.grid import GridView
from .views.infrastructure import InfrastructureView
from .views.monitoring import MonitoringView
from .views.scanner import ScannerView
from .views.scheduler_view import SchedulerView
from .views.settings_view import SettingsView

NAV = [
    ("dashboard", "Dashboard", "logo"),
    ("monitoring", "Live Monitor", "monitor"),
    ("deploy", "Deploy", "transfer"),
    ("cleaner", "Cleaner", "shield"),
    ("blocker", "Blocker", "shield"),
    ("delete", "Delete", "shield"),
    ("control", "Control", "remote"),
    ("exam", "Exam", "shield"),
    ("disk", "Disk", "shield"),
    ("power", "Power", "power"),
    ("scanner", "Scanner", "refresh"),
    ("grid", "Grid", "monitor"),
    ("scheduler", "Scheduler", "shield"),
    ("infrastructure", "Infrastructure", "shield"),
    ("settings", "Settings", "settings"),
]

ALIASES = {
    "remote": "monitoring",
    "demo": "dashboard",
    "lock": "control",
    "messaging": "control",
    "transfer": "deploy",
}


class MainWindow(ctk.CTk):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.title(version_string())
        self.geometry("1440x900")
        self.minsize(1180, 720)
        self.configure(fg_color=PALETTE["bg"])
        self._views: dict[str, ctk.CTkFrame] = {}
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._busy = False

        self._build_sidebar()
        self._build_header()
        self._build_workspace()
        self._build_footer()
        self.app.event_log.add_sink(self._append_log)
        self.show_view("dashboard")
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(self, width=230, corner_radius=0, fg_color=PALETTE["surface"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=16, pady=(20, 16))
        ctk.CTkLabel(brand, text="", image=icon("logo", 40)).pack(side="left")
        ctk.CTkLabel(brand, text=APP_NAME, font=ctk.CTkFont(size=17, weight="bold")).pack(side="left", padx=10)
        for key, label, glyph in NAV:
            button = ctk.CTkButton(
                sidebar, text=label, image=icon(glyph, 18), compound="left", anchor="w",
                font=ctk.CTkFont(size=13), height=38,
                fg_color="transparent", hover_color=PALETTE["surface_hover"],
                text_color=PALETTE["text_muted"], command=lambda item=key: self.show_view(item),
            )
            button.pack(fill="x", padx=10, pady=2)
            self._nav_buttons[key] = button

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, height=62, corner_radius=0, fg_color=PALETTE["surface_alt"])
        header.pack(side="top", fill="x")
        header.pack_propagate(False)
        ctk.CTkLabel(header, text="LAB CONTROL CONSOLE", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=PALETTE["accent"]).pack(side="left", padx=20)
        self.status = ctk.CTkLabel(header, text="Not authenticated", text_color=PALETTE["warning"])
        self.status.pack(side="left", padx=10)
        ctk.CTkButton(header, text="About", width=70, command=lambda: AboutDialog(self),
                      fg_color="transparent", hover_color=PALETTE["surface_hover"]).pack(side="right", padx=6)
        ctk.CTkButton(header, text="Save Log", width=90, command=self.save_log,
                      fg_color="transparent", hover_color=PALETTE["surface_hover"]).pack(side="right", padx=6)

    def _build_workspace(self) -> None:
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        workspace.pack(fill="both", expand=True, padx=12, pady=10)
        self.content = ctk.CTkFrame(workspace, fg_color=PALETTE["bg"], corner_radius=10)
        self.content.pack(side="top", fill="both", expand=True)
        terminal = ctk.CTkFrame(workspace, height=176, fg_color=PALETTE["surface"], corner_radius=10)
        terminal.pack(side="bottom", fill="x", pady=(10, 0))
        terminal.pack_propagate(False)
        header = ctk.CTkFrame(terminal, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(6, 0))
        ctk.CTkLabel(header, text="ACTIVITY LOG", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=PALETTE["text_muted"]).pack(side="left")
        ctk.CTkButton(header, text="Cancel", width=70, height=26, fg_color=PALETTE["danger"],
                      command=self.app.cancel_actions).pack(side="right", padx=6)
        self.progress = ctk.CTkProgressBar(header, width=220)
        self.progress.set(0)
        self.progress.pack(side="right")
        self.log_box = ctk.CTkTextbox(terminal, font=ctk.CTkFont(family="Consolas", size=11),
                                      fg_color=PALETTE["terminal_bg"], text_color=PALETTE["terminal_fg"])
        self.log_box.pack(fill="both", expand=True, padx=10, pady=(4, 8))
        self.log_box.configure(state="disabled")

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, height=34, corner_radius=0, fg_color=PALETTE["surface"])
        footer.pack(side="bottom", fill="x")
        footer.pack_propagate(False)
        ctk.CTkLabel(footer, text=f"{APP_NAME} v{APP_VERSION}  |  {APP_FOOTER}",
                     font=ctk.CTkFont(size=10), text_color=PALETTE["text_muted"]).pack(side="left", padx=16)
        self.footer_status = ctk.CTkLabel(footer, text="Ready", font=ctk.CTkFont(size=10),
                                          text_color=PALETTE["success"])
        self.footer_status.pack(side="right", padx=16)

    def run_scan(self) -> None:
        self.show_view("monitoring")
        view = self._views.get("monitoring")
        if isinstance(view, MonitoringView):
            view.scan()

    def set_ready(self) -> None:
        self.status.configure(text="Administrator session active", text_color=PALETTE["success"])

    def set_busy(self, busy: bool, total: int = 0, completed: int = 0) -> None:
        self._busy = busy
        self.progress.set((completed / total) if busy and total else (0 if busy else 1))
        self.footer_status.configure(
            text=f"Working {completed}/{total}" if busy else "Ready",
            text_color=PALETTE["warning"] if busy else PALETTE["success"],
        )

    def show_view(self, key: str) -> None:
        key = ALIASES.get(key, key)
        # VNC streams must only run while a monitoring tab is visible.
        for name, view in self._views.items():
            if name in ("monitoring", "grid") and key not in ("monitoring", "grid") \
                    and hasattr(view, "stop"):
                view.stop()
        if key in ("monitoring", "grid"):
            for name, view in self._views.items():
                if name != key and name in ("monitoring", "grid") and hasattr(view, "stop"):
                    view.stop()
        for child in self.content.winfo_children():
            child.pack_forget()
        for name, button in self._nav_buttons.items():
            selected = name == key or ALIASES.get(name) == key
            button.configure(fg_color=PALETTE["accent_soft"] if selected else "transparent",
                             text_color=PALETTE["text"] if selected else PALETTE["text_muted"])
        if key not in self._views:
            self._views[key] = self._create_view(key)
        self._views[key].pack(fill="both", expand=True)
        if key in ("monitoring", "grid"):
            view = self._views[key]
            if hasattr(view, "resume"):
                view.resume()
        if key == "dashboard":
            view = self._views["dashboard"]
            if hasattr(view, "refresh"):
                view.refresh()

    def _create_view(self, key: str) -> ctk.CTkFrame:
        if key == "monitoring":
            return MonitoringView(self.content, self.app)
        if key == "grid":
            return GridView(self.content, self.app)
        if key == "scanner":
            return ScannerView(self.content, self.app)
        if key == "scheduler":
            return SchedulerView(self.content, self.app)
        if key == "infrastructure":
            return InfrastructureView(self.content, self.app)
        if key == "settings":
            return SettingsView(self.content, self.app)
        if key in TAB_SPECS:
            return ActionTab(self.content, TAB_SPECS[key], self.app.dispatch_action)
        if key == "dashboard":
            return DashboardView(self.content, self.app, self.show_view)
        frame = ctk.CTkFrame(self.content, fg_color=PALETTE["surface"], corner_radius=10)
        ctk.CTkLabel(frame, text=key.title(), font=ctk.CTkFont(size=22, weight="bold")).pack(pady=(32, 6))
        return frame

    def _append_log(self, line: str) -> None:
        def write() -> None:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", line + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, write)

    def refresh_host_views(self) -> None:
        for view in self._views.values():
            if hasattr(view, "apply_hosts"):
                try:
                    view.apply_hosts(self.app.hosts)
                except Exception:
                    pass

    def save_log(self) -> None:
        path = self.app.event_log.save()
        self.app.event_log.info(f"Activity log saved to {path}")

    def on_close(self) -> None:
        self.app.shutdown()
        self.destroy()

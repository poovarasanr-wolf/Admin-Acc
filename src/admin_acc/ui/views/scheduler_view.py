"""Ten-slot scheduler editor."""

from __future__ import annotations

import customtkinter as ctk

from ...features.scheduler import TASKS
from ..theme import PALETTE


class SchedulerView(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        header = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        header.pack(fill="x", padx=12, pady=(10, 8))
        ctk.CTkLabel(header, text="Task Scheduler", font=ctk.CTkFont(size=18, weight="bold")).pack(side="left", padx=14, pady=10)
        ctk.CTkButton(header, text="Save Schedules", width=130, command=self.save).pack(side="right", padx=6)
        self.entries = []
        body = ctk.CTkScrollableFrame(self, fg_color=PALETTE["surface_alt"], corner_radius=10)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        schedules = app.config.get("schedules", [])
        for row in range(10):
            data = schedules[row] if row < len(schedules) else {}
            frame = ctk.CTkFrame(body, fg_color="transparent")
            frame.grid(row=row // 2, column=row % 2, sticky="nsew", padx=10, pady=6)
            body.grid_columnconfigure(row % 2, weight=1)
            task = ctk.CTkOptionMenu(frame, values=list(TASKS), width=180)
            task.set(str(data.get("task", "Disabled")))
            task.grid(row=0, column=0, padx=4, pady=4)
            hour = ctk.CTkOptionMenu(frame, values=[f"{h:02d}" for h in range(1, 13)], width=70)
            hour.set(str(data.get("hour", "06")))
            hour.grid(row=0, column=1, padx=4)
            minute = ctk.CTkOptionMenu(frame, values=[f"{m:02d}" for m in range(60)], width=70)
            minute.set(str(data.get("minute", "00")))
            minute.grid(row=0, column=2, padx=4)
            ampm = ctk.CTkOptionMenu(frame, values=["AM", "PM"], width=70)
            ampm.set(str(data.get("ampm", "PM")))
            ampm.grid(row=0, column=3, padx=4)
            enabled = ctk.CTkCheckBox(frame, text="Enabled")
            enabled.select() if data.get("enabled") else enabled.deselect()
            enabled.grid(row=0, column=4, padx=6)
            message = ctk.CTkEntry(frame, width=520, placeholder_text="Message")
            message.insert(0, str(data.get("message", "")))
            message.grid(row=1, column=0, columnspan=5, padx=4, pady=4)
            self.entries.append((task, hour, minute, ampm, message, enabled))

    def save(self) -> None:
        schedules = [
            {
                "task": task.get(), "hour": hour.get(), "minute": minute.get(),
                "ampm": ampm.get(), "message": message.get(), "enabled": bool(enabled.get()),
            }
            for task, hour, minute, ampm, message, enabled in self.entries
        ]
        self.app.config.set("schedules", schedules)
        self.app.config.save()
        self.app.event_log.info("Ten scheduled tasks saved")

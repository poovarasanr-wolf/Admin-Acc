"""Application composition root and shared action dispatcher."""

from __future__ import annotations

import threading
from queue import Queue

import customtkinter as ctk

from .core.config import AppConfig, app_data_dir
from .core.credentials import CredentialStore
from .core.logging import EVENT_LOG
from .core.models import Host, HostState
from .core.threadpool import HostTaskRunner
from .features.demo import DemoBroadcast
from .features.scheduler import SchedulerDaemon
from .features.winrm_actions import ActionLibrary
from .transport.discovery import sweep
from .version import APP_NAME, APP_VERSION
from .ui.views.action_tabs import ACTIONS


class AdminApp:
    def __init__(self) -> None:
        self.config = AppConfig()
        from .ui.theme import apply_mode

        apply_mode(str(self.config.get("app.appearance", "dark")))
        ctk.set_default_color_theme("blue")
        ctk.set_widget_scaling(1.1)
        self.credentials = CredentialStore()
        self.event_log = EVENT_LOG
        self.runner = HostTaskRunner(int(self.config.get("network.action_threads", 15)))
        self.actions = ActionLibrary(self.config, self.credentials)
        self.demo = DemoBroadcast(self.actions, self.event_log)
        self.scheduler = SchedulerDaemon(self.config, self.event_log, self._scheduled_dispatch)
        self.selected_hosts: list[str] = []
        self.hosts: list[Host] = [Host(address=address) for address in self.config.targets()]
        self.window = None
        self._action_busy = False
        self._action_queue: Queue | None = None

    # ---- lifecycle -------------------------------------------------------

    def start(self) -> None:
        from .ui.main_window import MainWindow

        self.event_log.info(f"{APP_NAME} v{APP_VERSION} started")
        self.window = MainWindow(self)
        self.scheduler.start()
        self.window.after(150, self.show_login)
        self.window.mainloop()

    def show_login(self) -> None:
        if self.window is None:
            return
        from .ui.dialogs.login import LoginDialog

        LoginDialog(self.window, self.config, self.event_log, self.on_login)

    def on_login(self, username: str, password: str) -> None:
        self.actions.set_credentials(username, password)
        profile = str(self.config.get("credentials.profile", "default"))
        if username and self.config.get("credentials.remember", False):
            self.credentials.set_profile(profile, username=username, password=password)
        self.config.save()
        if self.window is not None:
            self.window.set_ready()

    def shutdown(self) -> None:
        self.scheduler.stop()
        self.demo.stop()
        if self.window is not None:
            view = self.window._views.get("monitoring")
            if view is not None and hasattr(view, "stop"):
                view.stop()
        self.config.save()
        self.event_log.info("Session closed")

    # ---- discovery -------------------------------------------------------

    def scan_hosts(self) -> list[Host]:
        macs = self.config.get("mac_cache", {})
        self.hosts = sweep(
            self.config.targets(),
            workers=int(self.config.get("network.scan_threads", 20)),
            known_macs=macs,
        )
        for host in self.hosts:
            if host.mac:
                macs[host.address] = host.mac
        self.config.set("mac_cache", macs)
        self.config.save()
        online = sum(1 for host in self.hosts if host.state == HostState.ONLINE)
        self.event_log.info(f"Scan complete: {online}/{len(self.hosts)} computers online")
        if self.window is not None:
            try:
                self.window.after(0, self.window.refresh_host_views)
            except Exception:
                pass
        return self.hosts

    # ---- action dispatch -------------------------------------------------

    def targets(self) -> list[str]:
        return list(self.selected_hosts or self.config.targets())

    def _call_action(self, host: str, key: str, values: dict):
        method_name, keys = ACTIONS[key]
        method = getattr(self.actions, method_name)
        arguments = []
        for item in keys:
            value = values.get(item, "")
            if item == "delay":
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    value = 60
            arguments.append(value)
        return method(host, *arguments)

    DESTRUCTIVE = {
        "kill", "delete", "logoff", "reboot", "shutdown", "timed_shutdown",
        "cleanup", "internet_block", "usb_disable", "abort_shutdown", "close_kiosk",
    }

    def dispatch_action(self, key: str, values: dict) -> None:
        """Start an action in the background so the UI never freezes."""
        if self._action_busy:
            self.event_log.warn("Another action is already running")
            return
        hosts = self._targets_for_action()
        if not hosts:
            self.event_log.warn("No reachable computers selected")
            return
        label = key.replace("_", " ").upper()
        if self.window and key in self.DESTRUCTIVE:
            from tkinter import messagebox

            if not messagebox.askyesno(
                "Confirm action",
                f"Run {label} on {len(hosts)} computer(s)?",
                parent=self.window,
            ):
                return
        self._action_busy = True
        self.runner.reset()
        queue: Queue = Queue()
        self._action_queue = queue
        if self.window:
            self.window.set_busy(True, len(hosts))
        self.event_log.info(f"{label} started on {len(hosts)} computers")
        worker = threading.Thread(
            target=self._action_worker,
            args=(key, values, hosts, queue),
            daemon=True,
            name=f"action-{key}",
        )
        if self.window is None:
            worker.run()  # headless/test mode
            return
        worker.start()
        self.window.after(120, self._poll_actions, key, len(hosts))

    def _targets_for_action(self) -> list[str]:
        targets = self.targets()
        if not bool(self.config.get("features.online_only_actions", True)):
            return targets
        online = {
            (host.address if hasattr(host, "address") else host)
            for host in self.hosts
            if getattr(host, "state", None) == HostState.ONLINE
        }
        if online:
            filtered = [host for host in targets if host in online]
            if filtered:
                return filtered
            self.event_log.warn("No scanned online targets; using configured list")
        return targets

    def _action_worker(self, key: str, values: dict, hosts: list[str], queue: Queue) -> None:
        completed = 0
        failures = 0
        try:
            for host, outcome in self.runner.run(hosts, lambda h: self._call_action(h, key, values)):
                completed += 1
                ok = bool(getattr(outcome, "ok", False))
                message = getattr(outcome, "message", str(outcome))
                queue.put(("progress", host, ok, message, completed))
                if not ok:
                    failures += 1
                if self.runner.cancelled:
                    break
            queue.put(("done", completed, failures))
        except Exception as exc:
            queue.put(("error", str(exc)))

    def _poll_actions(self, key: str, total: int) -> None:
        if self.window is None or self._action_queue is None:
            return
        queue = self._action_queue
        finished = False
        completed = 0
        failures = 0
        while True:
            try:
                item = queue.get_nowait()
            except Exception:
                break
            if item[0] == "progress":
                _, host, ok, message, completed = item
                level = self.event_log.info if ok else self.event_log.error
                level(f"[{host}] {message}")
                self.window.set_busy(True, total, completed)
            elif item[0] == "done":
                _, completed, failures = item
                finished = True
            elif item[0] == "error":
                self.event_log.error(f"Action failed: {item[1]}")
                finished = True
        if finished:
            self._action_busy = False
            self.window.set_busy(False, total, completed)
            label = key.replace("_", " ").upper()
            self.event_log.info(f"{label} finished: {completed - failures} succeeded, {failures} failed")
            return
        self.window.after(120, self._poll_actions, key, total)

    def cancel_actions(self) -> None:
        if self._action_busy:
            self.runner.cancel()
            self.event_log.warn("Cancellation requested")

    def run_single_action(self, host: str, key: str, values: list) -> None:
        mapping = {
            "kill": ("kill", ("process",)),
            "wol": ("wol", ("mac",)),
            "lock": ("lock", ()),
            "logoff": ("logoff", ()),
            "reboot": ("reboot", ()),
            "shutdown": ("shutdown", ()),
            "screenshot": ("screenshot", ("screenshot_dir",)),
        }
        if key not in mapping:
            return
        method_name, keys = mapping[key]
        data = {name: values[index] if index < len(values) else "" for index, name in enumerate(keys)}
        if key == "screenshot":
            data["screenshot_dir"] = str(app_data_dir() / "Screenshots")
        method = getattr(self.actions, method_name)
        args = [data.get(name, "") for name in keys]
        import threading

        def work() -> None:
            outcome = method(host, *args)
            level = self.event_log.info if outcome.ok else self.event_log.error
            level(f"[{host}] {outcome.message or outcome.host}")
        threading.Thread(target=work, daemon=True).start()

    # ---- demo and scheduling --------------------------------------------

    def start_demo(self) -> None:
        if self.demo.running:
            self.event_log.warn("Demo broadcast is already running")
            return
        self.demo.start(self.targets())

    def stop_demo(self) -> None:
        self.demo.stop()

    def _scheduled_dispatch(self, task: str, message: str) -> None:
        mapping = {
            "Profile Cleanup": "cleanup_temp",
            "Screen Lock": "lock",
            "Force Logoff": "logoff",
            "Remote Shutdown": "shutdown",
            "Popup Message": "message",
        }
        key = mapping.get(task)
        if not key:
            return
        values = {"profile": "student", "message": message, "title": "Scheduled Notice"}
        self.dispatch_action(key, values)

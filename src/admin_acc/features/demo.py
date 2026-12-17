"""Demo broadcast: share the administrator screen with selected computers."""

from __future__ import annotations

import tempfile
import threading
import time
from pathlib import Path
from typing import Iterable

from PIL import ImageGrab

from ..core.logging import EventLog
from ..transport.smb import admin_share
from .winrm_actions import ActionLibrary


class DemoBroadcast:
    def __init__(self, actions: ActionLibrary, event_log: EventLog) -> None:
        self.actions = actions
        self.event_log = event_log
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.hosts: list[str] = []

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self._stop.is_set())

    def start(self, hosts: Iterable[str], interval: float = 1.0) -> None:
        self.stop()
        self.hosts = list(hosts)
        if not self.hosts:
            return
        self._stop.clear()
        for host in self.hosts:
            outcome = self.actions._stage_interactive(host, "AdminAcc_Demo.ps1", _VIEWER_SCRIPT)
            if not outcome.ok:
                self.event_log.warn(f"Demo viewer on {host}: {outcome.message}")
        self._thread = threading.Thread(target=self._loop, args=(interval,), daemon=True)
        self._thread.start()
        self.event_log.info(f"Demo broadcast started to {len(self.hosts)} computers")

    def _loop(self, interval: float) -> None:
        local = Path(tempfile.gettempdir()) / "AdminAcc_Demo.jpg"
        while not self._stop.is_set():
            try:
                ImageGrab.grab().convert("RGB").save(local, "JPEG", quality=70)
                for host in list(self.hosts):
                    if self._stop.is_set():
                        break
                    try:
                        with admin_share(host, self.actions.username, self.actions.password) as share:
                            target = Path(share) / "Users" / "Public" / "AdminAcc_Demo.jpg"
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_bytes(local.read_bytes())
                    except Exception as exc:
                        self.event_log.warn(f"Demo frame to {host}: {exc}")
            except Exception as exc:
                self.event_log.warn(f"Demo capture: {exc}")
            time.sleep(max(0.25, interval))

    def stop(self) -> None:
        if not self.running:
            return
        self._stop.set()
        for host in self.hosts:
            try:
                with admin_share(host, self.actions.username, self.actions.password) as share:
                    marker = Path(share) / "Users" / "Public" / "AdminAcc_Demo.stop"
                    marker.write_text("stop", encoding="ascii")
            except Exception as exc:
                self.event_log.warn(f"Demo stop on {host}: {exc}")
        self.event_log.info("Demo broadcast stopped")


_VIEWER_SCRIPT = '''Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$img = 'C:\\Users\\Public\\AdminAcc_Demo.jpg'
$stop = 'C:\\Users\\Public\\AdminAcc_Demo.stop'
if (Test-Path $stop) { Remove-Item $stop -Force }
$form = New-Object System.Windows.Forms.Form
$form.FormBorderStyle = 'None'
$form.WindowState = 'Maximized'
$form.TopMost = $true
$form.BackColor = [System.Drawing.Color]::Black
$box = New-Object System.Windows.Forms.PictureBox
$box.Dock = 'Fill'
$box.SizeMode = 'Zoom'
$form.Controls.Add($box)
function Load-Image {
    if (Test-Path $stop) { $form.Close(); return }
    if (Test-Path $img) {
        try {
            $stream = [System.IO.File]::Open($img, 'Open', 'Read', 'ReadWrite')
            $new = [System.Drawing.Image]::FromStream($stream, $true)
            $old = $box.Image
            $box.Image = $new
            if ($old) { $old.Dispose() }
        } catch {}
    }
}
Load-Image
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 1500
$timer.Add_Tick({ Load-Image })
$timer.Start()
$form.ShowDialog() | Out-Null
$timer.Stop()
'''

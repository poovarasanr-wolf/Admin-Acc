"""Administrative actions executed through WinRM and SMB admin shares.

Every lab operation from the original console is implemented here in a
rebranded, self-contained form. Each method returns a :class:`TaskOutcome`.
"""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path
from typing import Callable

from ..core.config import AppConfig, app_data_dir
from ..core.credentials import CredentialStore
from ..core.models import TaskOutcome
from ..transport.smb import admin_share, pull_file, push_file
from ..transport.winrm import WinRMTransport, _escape
from .hosts_presets import BLOCK_ALL_HOSTS, UNBLOCK_ALL_HOSTS


def _ok(host: str, message: str = "OK") -> TaskOutcome:
    return TaskOutcome(host, True, message)


def _fail(host: str, message: str) -> TaskOutcome:
    return TaskOutcome(host, False, message)


class ActionLibrary:
    """Collection of per-host lab management operations."""

    def __init__(self, config: AppConfig, credentials: CredentialStore) -> None:
        self.config = config
        self.credentials = credentials
        self.username = ""
        self.password = ""
        self._transport_cache: dict[str, WinRMTransport] = {}

    def set_credentials(self, username: str, password: str) -> None:
        self.username = username
        self.password = password
        self._transport_cache.clear()

    def transport(self, host: str) -> WinRMTransport:
        transport = self._transport_cache.get(host)
        if transport is None:
            transport = WinRMTransport(
                username=self.username,
                password=self.password,
                port=int(self.config.get("winrm.port", 5985)),
                timeout=int(self.config.get("winrm.action_timeout", 20)),
                skip_certificate_checks=bool(self.config.get("winrm.compat_skip_cert_checks", False)),
            )
            self._transport_cache[host] = transport
        return transport

    def _run(self, host: str, script: str) -> TaskOutcome:
        result = self.transport(host).run(host, script)
        if result.ok:
            return _ok(host, (result.stdout or "OK").strip()[:400])
        return _fail(host, (result.stderr or result.stdout or "Command failed").strip()[:400])

    def _stage_interactive(self, host: str, script_name: str, body: str) -> TaskOutcome:
        """Stage an interactive task script on the target and launch it."""
        remote_name = f"C:\\Users\\Public\\{script_name}"
        try:
            with admin_share(host, self.username, self.password) as share:
                target = Path(share) / "Users" / "Public" / script_name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(body, encoding="utf-8")
            result = self.transport(host).interactive(host, script_name[:-4], remote_name)
            output = (result.stdout or "").strip()
            if result.ok:
                if "NO_USER" in output:
                    return _fail(host, "No active user session on client PC")
                if "LAUNCHED:" in output:
                    return _ok(host, f"Interactive task shown to {output.split(':', 1)[1].strip()}")
                return _ok(host, output or "Interactive task started")
            return _fail(host, (result.stderr or output or "Interactive task failed").strip()[:400])
        except Exception as exc:
            return _fail(host, str(exc)[:400])

    # ---- file operations -------------------------------------------------

    def deploy(self, host: str, source: str, destination: str) -> TaskOutcome:
        if not source or not Path(source).exists():
            return _fail(host, "Source file or folder does not exist")
        ok = push_file(host, self.username, self.password, source, destination)
        return _ok(host, "File deployment completed") if ok else _fail(host, "File deployment failed")

    def collect(self, host: str, relative_path: str, local_dir: str) -> TaskOutcome:
        ok = pull_file(host, self.username, self.password, relative_path, local_dir)
        return _ok(host, "File collection completed") if ok else _fail(host, "File collection failed")

    def delete_path(self, host: str, relative_path: str) -> TaskOutcome:
        if not relative_path.strip():
            return _fail(host, "No path specified")
        path = _escape(relative_path.strip().replace("/", "\\"))
        script = (
            f"$p = Join-Path 'C:\\' '{path}'; "
            "if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction Stop; 'Deleted' } "
            "else { 'Path not found' }"
        )
        return self._run(host, script)

    def execute_script(self, host: str, local_path: str, switches: str = "") -> TaskOutcome:
        if not local_path or not Path(local_path).exists():
            return _fail(host, "Script or installer not found")
        suffix = Path(local_path).suffix.lower()
        remote = f"C:\\Windows\\Temp\\{Path(local_path).name}"
        try:
            with admin_share(host, self.username, self.password) as share:
                target = Path(share) / "Windows" / "Temp" / Path(local_path).name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(Path(local_path).read_bytes())
        except Exception as exc:
            return _fail(host, str(exc)[:400])
        safe = _escape(remote)
        args = _escape(switches)
        if suffix == ".msi":
            command = f"Start-Process msiexec.exe -ArgumentList '/i \"{safe}\" {args}' -Wait -PassThru | Select-Object -ExpandProperty ExitCode"
            timeout = 600
        elif suffix in (".ps1",):
            command = f"& '{safe}'; 'Script completed'"
            timeout = 300
        elif suffix in (".bat", ".cmd"):
            command = f"cmd.exe /c \"{safe} {args}\"; 'Batch completed'"
            timeout = 300
        elif suffix in (".crt", ".cer", ".der"):
            command = f"Import-Certificate -FilePath '{safe}' -CertStoreLocation Cert:\\LocalMachine\\Root; 'Certificate imported'"
            timeout = 60
        else:
            command = f"Start-Process -FilePath '{safe}' -ArgumentList '{args}' -Wait -PassThru | Select-Object -ExpandProperty ExitCode"
            timeout = 300
        return self._run(host, command)

    # ---- cleanup ---------------------------------------------------------

    def cleanup(
        self,
        host: str,
        profile: str,
        folders: dict[str, bool],
        root: bool,
        user_temp: bool,
        system_temp: bool,
        recycle_bin: bool,
        exclusions: str,
    ) -> TaskOutcome:
        profile = _escape(profile or "student")
        excluded = [item.strip() for item in str(exclusions).split(",") if item.strip()]
        excluded_ps = ",".join(f"'{_escape(item)}'" for item in excluded) or "''"
        statements = [
            "$removed = 0",
            "function Clear-Folder($p, $ex) {",
            "  if (-not (Test-Path -LiteralPath $p)) { return }",
            "  Get-ChildItem -LiteralPath $p -Force -ErrorAction SilentlyContinue | ForEach-Object {",
            "    if ($ex -contains $_.Name) { return }",
            "    Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue",
            "    $script:removed++",
            "  }",
            "}",
            f"$base = \"C:\\Users\\{profile}\"",
            f"$ex = @({excluded_ps})",
        ]
        for name, enabled in folders.items():
            if enabled:
                safe_name = _escape(name)
                statements.append(f"Clear-Folder \"$base\\{safe_name}\" $ex")
        if root:
            statements.append("Clear-Folder $base $ex")
        if user_temp:
            statements.append('Clear-Folder "$base\\AppData\\Local\\Temp" $ex')
        if system_temp:
            statements.append('Clear-Folder "C:\\Windows\\Temp" $ex')
        if recycle_bin:
            statements.append(
                "Get-ChildItem 'C:\\$Recycle.Bin' -Force -ErrorAction SilentlyContinue | "
                "ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }; "
                "'Recycle bin cleared'"
            )
        statements.append("\"Removed $removed items\"")
        return self._run(host, "; ".join(statements))

    def cleanup_temp_only(self, host: str, profile: str) -> TaskOutcome:
        profile = _escape(profile or "student")
        return self._run(
            host,
            f"$paths = @(\"C:\\Users\\{profile}\\AppData\\Local\\Temp\",\"C:\\Windows\\Temp\"); "
            "foreach ($p in $paths) { Get-ChildItem -LiteralPath $p -Force -ErrorAction SilentlyContinue | "
            "Remove-Item -Recurse -Force -ErrorAction SilentlyContinue }; 'Temp folders cleared'",
        )

    # ---- hosts blocker ---------------------------------------------------

    def deploy_hosts(self, host: str, content: str) -> TaskOutcome:
        local = Path(tempfile.gettempdir()) / "AdminAcc_hosts.txt"
        local.write_text(content, encoding="utf-8")
        try:
            with admin_share(host, self.username, self.password) as share:
                target = Path(share) / "Windows" / "System32" / "drivers" / "etc" / "hosts"
                try:
                    backup = target.with_suffix(".accbak")
                    target.replace(backup)
                except OSError:
                    pass
                target.write_text(content, encoding="utf-8")
        except Exception as exc:
            return _fail(host, str(exc)[:400])
        finally:
            local.unlink(missing_ok=True)
        return self._run(host, "ipconfig /flushdns | Out-Null; 'Hosts rules applied'")

    def block_all(self, host: str) -> TaskOutcome:
        return self.deploy_hosts(host, BLOCK_ALL_HOSTS)

    def unblock_all(self, host: str) -> TaskOutcome:
        return self.deploy_hosts(host, UNBLOCK_ALL_HOSTS)

    # ---- control ---------------------------------------------------------

    def send_message(self, host: str, text: str, title: str = "Administrator Notice") -> TaskOutcome:
        safe_title = _escape(title)
        lines = "\n".join(f'                Self.lblMessage.Text = "{_escape(line)}"' for line in str(text).splitlines())
        body = f'''Add-Type -AssemblyName System.Windows.Forms
$form = New-Object System.Windows.Forms.Form
$form.Text = "{safe_title}"
$form.FormBorderStyle = 'None'
$form.WindowState = 'Maximized'
$form.TopMost = $true
$form.BackColor = [System.Drawing.Color]::FromArgb(10,20,36)
$lbl = New-Object System.Windows.Forms.Label
$lbl.Dock = 'Fill'
$lbl.ForeColor = [System.Drawing.Color]::FromArgb(232,241,250)
$lbl.Font = New-Object System.Drawing.Font("Segoe UI", 20, [System.Drawing.FontStyle]::Bold)
$lbl.TextAlign = 'MiddleCenter'
$lbl.Text = @"
{_escape(text)}
"@
$form.Controls.Add($lbl)
$btn = New-Object System.Windows.Forms.Button
$btn.Text = 'I Understand - Acknowledge'
$btn.Font = New-Object System.Drawing.Font("Segoe UI", 14, [System.Drawing.FontStyle]::Bold)
$btn.BackColor = [System.Drawing.Color]::FromArgb(25,200,164)
$btn.Dock = 'Bottom'
$btn.Height = 70
$btn.Add_Click({{ $form.Close() }})
$form.Controls.Add($btn)
$form.ShowDialog() | Out-Null
'''
        return self._stage_interactive(host, "AdminAcc_Message.ps1", body)

    def kill_process(self, host: str, name: str) -> TaskOutcome:
        clean = _escape(name.strip().replace(".exe", ""))
        if not clean:
            return _fail(host, "No process name specified")
        return self._run(
            host,
            f"$p = Get-Process -Name '{clean}' -ErrorAction SilentlyContinue; "
            f"if ($p) {{ Stop-Process -Name '{clean}' -Force -ErrorAction Stop; 'Process stopped' }} "
            f"else {{ 'Process not running' }}",
        )

    def lock_screen(self, host: str) -> TaskOutcome:
        return self._run(host, "rundll32.exe user32.dll,LockWorkStation; 'Workstation locked'")

    def logoff_user(self, host: str) -> TaskOutcome:
        return self._run(
            host,
            "$s = Get-CimInstance Win32_OperatingSystem; "
            "$null = Invoke-CimMethod -InputObject $s -MethodName Win32Shutdown -Arguments @{Flags=4}; 'Logoff requested'",
        )

    def attention(self, host: str, message: str = "Attention required") -> TaskOutcome:
        notice = self.send_message(host, message or "Attention required", "Attention Required")
        if not notice.ok:
            return notice
        return self.lock_screen(host)

    def gpupdate(self, host: str) -> TaskOutcome:
        return self._run(host, "gpupdate /force | Out-Null; 'Policy refreshed'")

    def flush_dns(self, host: str) -> TaskOutcome:
        return self._run(host, "ipconfig /flushdns | Out-Null; 'DNS cache flushed'")

    # ---- exam ------------------------------------------------------------

    def usb_toggle(self, host: str, enable: bool) -> TaskOutcome:
        value = 3 if enable else 4
        return self._run(
            host,
            f"Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\USBSTOR' -Name Start -Value {value} -Force; "
            f"'USB storage {'enabled' if enable else 'disabled'}'",
        )

    def internet_toggle(self, host: str, block: bool) -> TaskOutcome:
        action = "Block" if block else "Remove"
        return self._run(
            host,
            f"Get-NetFirewallRule -DisplayName 'AdminAccInternetControl' -ErrorAction SilentlyContinue | Remove-NetFirewallRule; "
            f"if ('{action}' -eq 'Block') {{ New-NetFirewallRule -DisplayName 'AdminAccInternetControl' -Direction Outbound -Action Block -Profile Any | Out-Null }}; "
            f"'Internet {'blocked' if block else 'unblocked'}'",
        )

    def usb_disable(self, host: str) -> TaskOutcome:
        return self.usb_toggle(host, False)

    def usb_enable(self, host: str) -> TaskOutcome:
        return self.usb_toggle(host, True)

    def internet_block(self, host: str) -> TaskOutcome:
        return self.internet_toggle(host, True)

    def internet_unblock(self, host: str) -> TaskOutcome:
        return self.internet_toggle(host, False)

    def launch_exe(self, host: str, executable: str, arguments: str = "") -> TaskOutcome:
        if not executable:
            return _fail(host, "No executable specified")
        exe = _escape(executable)
        args = _escape(arguments)
        return self._stage_interactive(
            host,
            "AdminAcc_AppLaunch.ps1",
            f"Start-Process -FilePath '{exe}' -ArgumentList '{args}'; 'Application launched'\n",
        )

    def close_process(self, host: str, name: str) -> TaskOutcome:
        return self.kill_process(host, name)

    def launch_kiosk(self, host: str, url: str, browser: str = "Chrome") -> TaskOutcome:
        if not url:
            return _fail(host, "No kiosk URL configured")
        browser = browser.lower()
        flag = "--kiosk" if "edge" in browser else "--app"
        exe = (
            "${env:ProgramFiles(x86)}\\Microsoft\\Edge\\Application\\msedge.exe"
            if "edge" in browser
            else "${env:ProgramFiles}\\Google\\Chrome\\Application\\chrome.exe"
        )
        body = f'''Add-Type -AssemblyName System.Windows.Forms
Start-Process -FilePath "{exe}" -ArgumentList '{flag}', '{_escape(url)}' -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
'''
        return self._stage_interactive(host, "AdminAcc_Kiosk.ps1", body)

    def close_kiosk(self, host: str, process: str = "chrome") -> TaskOutcome:
        return self.kill_process(host, process)

    # ---- power -----------------------------------------------------------

    def reboot(self, host: str) -> TaskOutcome:
        return self._run(host, "Restart-Computer -Force; 'Restart requested'")

    def shutdown(self, host: str) -> TaskOutcome:
        return self._run(host, "Stop-Computer -Force; 'Shutdown requested'")

    def abort_shutdown(self, host: str) -> TaskOutcome:
        return self._run(host, "shutdown.exe /a; 'Pending shutdown aborted'")

    def timed_shutdown(self, host: str, seconds, message: str) -> TaskOutcome:
        try:
            delay = max(0, int(seconds))
        except (TypeError, ValueError):
            delay = 60
        result = self._run(
            host,
            f"shutdown.exe /s /t {delay} /f /c \"{_escape(message)}\"; 'Timed shutdown scheduled'",
        )
        if result.ok and delay > 0:
            self.send_message(host, message, "Session Shutdown Warning")
        return result

    def inventory(self, host: str) -> TaskOutcome:
        script = (
            "$c = Get-CimInstance Win32_ComputerSystem; "
            "$o = Get-CimInstance Win32_OperatingSystem; "
            "$p = Get-CimInstance Win32_Processor | Select-Object -First 1; "
            "$d = Get-CimInstance Win32_LogicalDisk -Filter \"DeviceID='C:'\"; "
            "[pscustomobject]@{ Host=$env:COMPUTERNAME; User=$c.UserName; CPU=$p.Name; "
            "RAM_GB=[math]::Round($c.TotalPhysicalMemory/1GB,2); OS=$o.Caption; "
            "DiskFreeGB=[math]::Round($d.FreeSpace/1GB,2); DiskTotalGB=[math]::Round($d.Size/1GB,2) } | ConvertTo-Json -Compress"
        )
        return self._run(host, script)

    def disk_check(self, host: str) -> TaskOutcome:
        return self._run(
            host,
            "$d = Get-CimInstance Win32_LogicalDisk -Filter \"DeviceID='C:'\"; "
            "$free = [math]::Round($d.FreeSpace/1GB,1); "
            "\"C: free $free GB of $([math]::Round($d.Size/1GB,1)) GB\"",
        )

    def screenshot(self, host: str, local_directory: str) -> TaskOutcome:
        body = '''Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\\Users\\Public\\AdminAcc_Snapshot.jpg', [System.Drawing.Imaging.ImageFormat]::Jpeg)
$g.Dispose(); $bmp.Dispose()
'''
        staged = self._stage_interactive(host, "AdminAcc_Snap.ps1", body)
        if not staged.ok:
            return staged
        time.sleep(2)
        directory = Path(local_directory)
        directory.mkdir(parents=True, exist_ok=True)
        name = f"{host}_{time.strftime('%Y%m%d_%H%M%S')}.jpg"
        ok = pull_file(host, self.username, self.password, "Users\\Public\\AdminAcc_Snapshot.jpg", str(directory))
        if ok:
            candidate = directory / "AdminAcc_Snapshot.jpg"
            if candidate.exists():
                candidate.replace(directory / name)
        return _ok(host, "Screenshot captured") if ok else _fail(host, "Screenshot collection failed")

    def wake_on_lan(self, host: str, mac: str) -> TaskOutcome:
        from ..transport.discovery import broadcast_for, send_wake_on_lan

        subnet = str(self.config.get("network.subnet", "192.168.1."))
        ok = send_wake_on_lan(mac, broadcast_for(subnet))
        return _ok(host, "Wake-on-LAN packet sent") if ok else _fail(host, "Invalid MAC address")


ACTION_METHODS: dict[str, str] = {
    "deploy": "deploy",
    "cleanup": "cleanup",
    "hosts": "deploy_hosts",
    "delete": "delete_path",
    "message": "send_message",
    "kill": "kill_process",
    "lock": "lock_screen",
    "logoff": "logoff_user",
    "gpupdate": "gpupdate",
    "flushdns": "flush_dns",
    "usb_disable": "usb_disable",
    "usb_enable": "usb_enable",
    "script": "execute_script",
    "exe": "launch_exe",
    "kiosk": "launch_kiosk",
    "close_kiosk": "close_kiosk",
    "internet_block": "internet_block",
    "internet_unblock": "internet_unblock",
    "disk": "disk_check",
    "reboot": "reboot",
    "shutdown": "shutdown",
    "abort_shutdown": "abort_shutdown",
    "timed_shutdown": "timed_shutdown",
    "inventory": "inventory",
    "screenshot": "screenshot",
}

"""WinRM transport adapter.

PowerShell remoting is launched locally with a Base64 encoded command so no
script files are written to the administrator machine. Interactive desktop
actions are carried out by short-lived scheduled tasks on the target.
"""

from __future__ import annotations

import base64
import dataclasses
import subprocess
import sys


@dataclasses.dataclass
class WinRMResult:
    host: str
    stdout: str
    stderr: str
    returncode: int

    @property
    def ok(self) -> bool:
        return self.returncode == 0


class WinRMTransport:
    def __init__(
        self,
        username: str = "",
        password: str = "",
        port: int = 5985,
        timeout: int = 180,
        skip_certificate_checks: bool = False,
    ) -> None:
        self.username = username
        self.password = password
        self.port = port
        self.timeout = timeout
        self.skip_certificate_checks = skip_certificate_checks

    def _remote_script(self, host: str, script: str) -> str:
        credential = f"New-Object PSCredential ('{host}\\{self.username}', (ConvertTo-SecureString '{_escape(self.password)}' -AsPlainText -Force))"
        options = "$opt = New-PSSessionOption -SkipCACheck -SkipCNCheck -SkipRevocationCheck" if self.skip_certificate_checks else "$opt = New-PSSessionOption"
        return (
            f"Import-Module Microsoft.PowerShell.Security; "
            f"{options}; "
            f"$c = {credential}; "
            f"$s = New-PSSession -ComputerName '{host}' -Port {self.port} -Authentication Negotiate "
            f"-Credential $c -SessionOption $opt -ErrorAction Stop; "
            f"try {{ Invoke-Command -Session $s -ScriptBlock {{ {script} }} }} "
            f"finally {{ Remove-PSSession -Session $s -ErrorAction SilentlyContinue }}"
        )

    def run(self, host: str, script: str) -> WinRMResult:
        encoded = base64.b64encode(self._remote_script(host, script).encode("utf-16le")).decode("ascii")
        command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout + 30,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
            return WinRMResult(host, completed.stdout or "", completed.stderr or "", completed.returncode)
        except (OSError, subprocess.SubprocessError) as exc:
            return WinRMResult(host, "", str(exc), 1)

    def interactive(self, host: str, task_name: str, script_path: str, args: str = "") -> WinRMResult:
        """Run a script/executable in the active logged-on user session.

        Uses a transient Scheduled Task in the active user session.
        This is required for popups / GUI apps because WinRM runs in Session 0.
        """
        safe_task = _escape(task_name)
        safe_path = _escape(script_path)
        safe_args = _escape(args)
        script = rf"""
$loggedOnUser = (Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty UserName -ErrorAction SilentlyContinue)
if (-not $loggedOnUser) {{
    $loggedOnUser = (quser 2>$null | Select-Object -Skip 1 | Select-Object -First 1 |
        ForEach-Object {{ ($_ -replace '^\s*>\s*', '').Trim() -split '\s+' | Select-Object -First 1 }})
}}
if (-not $loggedOnUser) {{
    Write-Output 'NO_USER'
    exit 0
}}

$exe = '{safe_path}'
$arg = '{safe_args}'
# If a PowerShell script is staged, launch it via powershell.exe (not direct .ps1 execution).
if ($exe -match '(?i)\.ps1$') {{
    $argLine = "-NoProfile -WindowStyle Hidden -STA -ExecutionPolicy Bypass -File `"$exe`""
    if ($arg) {{ $argLine = $argLine + ' ' + $arg }}
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argLine
}} else {{
    if ($arg) {{
        $action = New-ScheduledTaskAction -Execute $exe -Argument $arg
    }} else {{
        $action = New-ScheduledTaskAction -Execute $exe
    }}
}}
$principal = New-ScheduledTaskPrincipal -UserId $loggedOnUser -LogonType Interactive
Register-ScheduledTask -TaskName '{safe_task}' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName '{safe_task}'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName '{safe_task}' -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
Write-Output "LAUNCHED:$loggedOnUser"
"""
        return self.run(host, script)


def _escape(value: str) -> str:
    return str(value).replace("'", "''")

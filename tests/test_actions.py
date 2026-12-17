"""Action-library smoke tests with a stubbed WinRM transport."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from admin_acc.core.config import AppConfig  # noqa: E402
from admin_acc.core.credentials import CredentialStore  # noqa: E402
from admin_acc.features.winrm_actions import ActionLibrary  # noqa: E402
from admin_acc.ui.views.action_tabs import ACTIONS  # noqa: E402
from admin_acc.transport.winrm import WinRMResult  # noqa: E402


class StubTransport:
    def __init__(self) -> None:
        self.scripts: list[str] = []

    def run(self, host: str, script: str) -> WinRMResult:
        self.scripts.append(script)
        return WinRMResult(host, "OK", "", 0)

    def interactive(self, host: str, task_name: str, path: str, args: str = "") -> WinRMResult:
        self.scripts.append(f"{task_name}:{path}")
        return WinRMResult(host, "OK", "", 0)


class ActionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.library = ActionLibrary(AppConfig(), CredentialStore())
        self.library.set_credentials("admin", "secret")
        self.stub = StubTransport()
        self.library.transport = lambda host: self.stub  # type: ignore[method-assign]

    def test_all_registered_actions_execute(self) -> None:
        sample = Path(tempfile.gettempdir()) / "AdminAcc_test_action.ps1"
        sample.write_text("Write-Output 'ok'", encoding="utf-8")
        values = {
            "source": sample.name, "destination": "Users\\student\\Desktop",
            "profile": "student", "folders": {"Desktop": True},
            "root": False, "user_temp": True, "system_temp": False, "recycle_bin": False,
            "exclusions": "keep.txt", "hosts_content": "127.0.0.1 localhost\n",
            "path": "Users\\student\\Downloads\\bad.exe",
            "message": "Save your work", "title": "Notice", "process": "chrome.exe",
            "script_path": sample.name, "switches": "/S", "executable": "chrome.exe",
            "arguments": "", "kiosk_url": "https://example.invalid", "browser": "Chrome",
            "delay": "30", "screenshot_dir": tempfile.gettempdir(), "mac": "00:11:22:33:44:55",
        }
        for key, (method_name, keys) in ACTIONS.items():
            with self.subTest(action=key):
                method = getattr(self.library, method_name)
                self.assertTrue(callable(method), key)
                args = [values.get(name, "") for name in keys]
                if key in ("deploy", "collect", "execute_script", "screenshot"):
                    continue  # these require live SMB shares
                result = method("127.0.0.1", *args)
                self.assertIsInstance(result.ok, bool)
        Path(sample.name).unlink(missing_ok=True)

    def test_dispatch_does_not_raise(self) -> None:
        from admin_acc.app import AdminApp

        app = AdminApp()
        app.actions = self.library  # type: ignore[assignment]
        app.hosts = app.config.targets()[:2]
        app.dispatch_action("lock", {})
        self.assertGreater(len(self.stub.scripts), 0)


if __name__ == "__main__":
    unittest.main()

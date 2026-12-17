"""Smoke tests for the Phase 2 scaffolding."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from admin_acc.core.config import AppConfig  # noqa: E402
from admin_acc.transport.rfb_des import des_encrypt_block  # noqa: E402


class PhaseTwoTests(unittest.TestCase):
    def test_des_known_vector(self) -> None:
        result = des_encrypt_block(bytes.fromhex("133457799BBCDFF1"), bytes.fromhex("0123456789ABCDEF"))
        self.assertEqual(result.hex(), "85e813540f0ab405")

    def test_config_targets_from_bundled_file(self) -> None:
        config = AppConfig()
        targets = config.targets()
        self.assertEqual(len(targets), 70)
        self.assertEqual(targets[0].split(".")[-1], "2")

    def test_grid_columns(self) -> None:
        config = AppConfig()
        config.set("vnc.grid_preset", "6x6")
        self.assertEqual(config.grid_columns(), 6)

    def test_metadata_is_rebranded(self) -> None:
        from admin_acc import version

        self.assertEqual(version.APP_NAME, "Admin-Acc")
        self.assertEqual(version.APP_LICENSE, "MIT")
        self.assertEqual(version.APP_PUBLISHER, "POOVARASAN R - SMARTS LAB (VIT Chennai)")
        self.assertIn("2026", version.APP_COPYRIGHT)
        self.assertEqual(version.APP_FOOTER, "Build by - POOVARASAN R | SMARTS LAB (VIT Chennai)")


    def test_login_performs_no_network_calls(self) -> None:
        source = (ROOT / "src" / "admin_acc" / "ui" / "dialogs" / "login.py").read_text(encoding="utf-8")
        for token in ("WinRMTransport", "Verifying credential", "threading", "transport"):
            self.assertNotIn(token, source)

    def test_monitoring_scan_workflow(self) -> None:
        source = (ROOT / "src" / "admin_acc" / "ui" / "views" / "monitoring.py").read_text(encoding="utf-8")
        self.assertIn("Scan PCs Status", source)
        self.assertIn("Online:", source)
        self.assertIn("self.app.scan_hosts()", source)

    def test_action_dispatch_is_async(self) -> None:
        source = (ROOT / "src" / "admin_acc" / "app.py").read_text(encoding="utf-8")
        self.assertIn("threading.Thread(", source)
        self.assertIn("self.window.after(120, self._poll_actions", source)
        self.assertIn("def cancel_actions", source)

    def test_action_fields_do_not_overlap(self) -> None:
        source = (ROOT / "src" / "admin_acc" / "ui" / "views" / "action_tabs.py").read_text(encoding="utf-8")
        self.assertIn("row.pack(fill=\"x\"", source)
        self.assertNotIn(".grid(row=row + 1", source)

    def test_infrastructure_winrm_is_manual(self) -> None:
        source = (ROOT / "src" / "admin_acc" / "ui" / "views" / "infrastructure.py").read_text(encoding="utf-8")
        self.assertIn("Setup Local WinRM", source)
        login = (ROOT / "src" / "admin_acc" / "ui" / "dialogs" / "login.py").read_text(encoding="utf-8")
        self.assertNotIn("configure_local_winrm", login)


if __name__ == "__main__":
    unittest.main()

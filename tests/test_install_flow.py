"""Local-only, synthetic installation tests. No real browser, account or launch agent."""

import contextlib
import importlib.util
import io
import json
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import manage  # noqa: E402
import pairing  # noqa: E402

spec = importlib.util.spec_from_file_location("mac_setup", ROOT / "macos/setup.py")
mac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mac)


class LocalExtensionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        overrides = patch.multiple(
            manage,
            STATE=self.path,
            BIN=self.path / "bin",
            PLIST=self.path / "agent.plist",
        )
        overrides.start()
        self.addCleanup(overrides.stop)
        manage.prepare()

    def test_user_consent_and_scope(self):
        data = pairing.files()
        self.assertNotIn("pair.json", data)
        self.assertNotIn("extension.key", data)
        manifest = json.loads(data["manifest.json"])
        self.assertNotIn("optional_host_permissions", manifest)
        self.assertNotIn("scripts", manifest["background"])
        self.assertEqual(set(manifest["permissions"]), {"storage", "alarms", "cookies"})
        self.assertEqual(
            manifest["host_permissions"],
            [
                "https://gemini.google.com/*",
                "https://google.com/*",
                "http://google.com/*",
                "http://127.0.0.1/*",
            ],
        )
        self.assertIn(
            "connect-src 'self' http://127.0.0.1:18083;",
            manifest["content_security_policy"]["extension_pages"],
        )
        self.assertNotIn("chrome.cookies", data["options.js"].decode())
        self.assertIn("button.onclick", data["options.js"].decode())

    def test_pairing_idempotent_and_local(self):
        folder = pairing.prepare_extension(self.path, manage.store)
        key = (self.path / "extension.key").read_bytes()
        self.assertEqual(len(key), 64)
        self.assertEqual(
            json.loads((folder / "pair.json").read_bytes())["key"].encode(), key
        )
        self.assertTrue(all(key not in v for v in pairing.files().values()))
        pairing.prepare_extension(self.path, manage.store)
        self.assertEqual((self.path / "extension.key").read_bytes(), key)
        with tempfile.TemporaryDirectory() as t:
            pairing.prepare_extension(Path(t), manage.store)
            self.assertNotEqual((Path(t) / "extension.key").read_bytes(), key)

    def test_tampering_rejected(self):
        with patch.dict(pairing.CHECKSUMS, {"popup.js": "0" * 64}):
            with self.assertRaises(SystemExit):
                pairing.prepare_extension(self.path, manage.store)
        self.assertFalse((self.path / "extension.key").exists())

    def test_upgrade_health_failure_rolls_back(self):
        (manage.BIN / "marker").write_text("old")
        manage.PLIST.write_bytes(
            plistlib.dumps(
                {
                    "Label": manage.LABEL,
                    "ProgramArguments": [str(manage.BIN / "manage.py"), "start"],
                }
            )
        )
        old_plist = manage.PLIST.read_bytes()

        def service(enable):
            if enable:
                manage.PLIST.write_bytes(old_plist)
            else:
                manage.PLIST.unlink()

        def install():
            (manage.BIN / "marker").write_text("new")

        with (
            patch.object(manage, "service", side_effect=service),
            patch.object(manage, "install", side_effect=install),
            patch.object(mac, "ready", return_value=False),
            patch.object(mac.subprocess, "run") as launch,
            patch.object(mac.registration, "register") as register,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(ValueError):
                mac.update(True)
            launch.assert_called_once()
            register.assert_not_called()
        self.assertEqual((manage.BIN / "marker").read_text(), "old")
        self.assertEqual(manage.PLIST.read_bytes(), old_plist)

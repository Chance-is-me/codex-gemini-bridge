import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "bridge"), str(ROOT / "scripts"), str(ROOT / "installer")]
import desktop  # noqa: E402
import profiles  # noqa: E402
import service  # noqa: E402

import bridge  # noqa: E402


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name)
        self.p = profiles.Profiles(self.base)
        self.rows = [
            dict(slot=n, hash=hashlib.sha256(str(n).encode()).hexdigest(), alias="Demo")
            for n in [6, 1, 2, 9, 11]
        ]
        self.p.save(self.rows, True)
        (self.base / "desktop-v2").write_text("18083")
        x = patch.object(bridge, "BASE", self.base)
        x.start()
        self.addCleanup(x.stop)

    def test_any_order(self):
        self.assertEqual(
            bridge.profile_modes()["auto"],
            ("slot-6", "slot-1", "slot-2", "slot-9", "slot-11"),
        )
        self.assertNotIn("slot-0", bridge.allowed_modes())
        with self.assertRaises(bridge.Notice):
            bridge.account_label("slot-0")
        with patch.object(
            bridge,
            "account_info",
            side_effect=[{"verified": True, "exhausted": True}] * 4
            + [{"verified": True, "exhausted": False}],
        ):
            self.assertEqual(bridge.select("auto"), "slot-11")

    def test_nondefault_and_empty(self):
        self.p.save(self.rows[3:4], True)
        self.assertFalse(bridge.secondary_configured())
        self.assertEqual(bridge.preference(), "slot-9")
        self.p.save([], False)
        self.assertFalse(bridge.allowed_modes())
        with self.assertRaises(bridge.Notice):
            bridge.select("auto")

    def test_duplicate_or_stale(self):
        with self.assertRaises(ValueError):
            self.p.save([self.rows[0], self.rows[0]], False)
        with self.assertRaises(ValueError):
            self.p.save([{**self.rows[0], "slot": 0}, self.rows[0]], True)
        with self.assertRaises(ValueError):
            self.p.reorder(
                dict(order=[6, 4], revision=self.p.read()["revision"], auto=False)
            )
        with self.assertRaises(ValueError):
            self.p.reorder(dict(order=[1], revision="old", auto=False))

    def test_legacy(self):
        self.p.file.unlink()
        (self.base / "account-mode").write_text("auto_secondary")
        r = self.p.migrate(
            {
                "primary_hash": self.rows[0]["hash"],
                "secondary_hash": self.rows[1]["hash"],
                "secondary_slot": 6,
            }
        )
        self.assertEqual([a["slot"] for a in r["accounts"]], [6, 0])
        self.assertTrue(r["auto"])

    def test_one_use(self):
        with (
            patch.object(desktop, "S", self.base),
            patch.object(service, "S", self.base),
        ):
            ticket = desktop.ticket("pair-ticket", 30)
            self.assertFalse(service.consume("pair-ticket", "0" * 64))
            self.assertTrue(service.consume("pair-ticket", ticket))
            self.assertFalse(service.consume("pair-ticket", ticket))
            old = desktop.ticket("pair-ticket", -1)
            self.assertFalse(service.consume("pair-ticket", old))

    def test_nondefault_port(self):
        with patch.object(desktop, "available", side_effect=lambda n: n == 18085):
            self.assertEqual(desktop.choose_port(18083), 18085)

    def test_unknown(self):
        with patch.object(
            bridge, "account_info", return_value={"verified": False}
        ) as check:
            with self.assertRaises(bridge.Notice):
                bridge.select("auto")
            check.assert_called_once_with("slot-6")


if __name__ == "__main__":
    unittest.main()


class LegacyTests(unittest.TestCase):
    def test_exact_cli_entry_and_user_config(self):
        import contextlib
        import io

        import manage
        import registration

        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "user"
            profile.mkdir()
            toml = profile / "config.toml"
            with (
                patch.object(manage, "STATE", Path(tmp)),
                patch.object(manage, "BIN", Path(tmp) / "bin"),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                old = registration.block("old-python").replace('"-X", "utf8", ', "")
                toml.write_text(
                    'model = "keep"\n'
                    + old
                    + '\n[mcp_servers.other]\ncommand = "keep"\n',
                    encoding="utf-8",
                )
                registration.register(profile, "new-python")
                updated = toml.read_text(encoding="utf-8")
                self.assertIn('model = "keep"', updated)
                self.assertIn('command = "keep"', updated)
                self.assertIn("new-python", updated)
                self.assertNotIn("old-python", updated)

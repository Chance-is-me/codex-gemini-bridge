"""Exercise Windows config merging against a temporary profile, never a live user."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("tomllib"), "requires Python 3.11+")
class WindowsMergeTests(unittest.TestCase):
    def test_round_trip(self):
        import tomllib

        src = Path(__file__).resolve().parents[1] / "windows/setup.py"
        spec = importlib.util.spec_from_file_location("win_setup", src)
        win = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(win)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            win.CODEX = base / "Codex"
            win.CODEX.mkdir()
            settings = win.CODEX / "config.toml"
            rules = win.CODEX / "AGENTS.md"
            settings.write_text('model = "keep-current"\n', encoding="utf-8")
            rules.write_text("Keep these rules.\n", encoding="utf-8")
            with patch.object(win.manage, "STATE", base / "app"):
                win.register()
                win.register()
                self.assertEqual(rules.read_text("utf-8").count(win.RSTART), 1)
                saved = tomllib.loads(settings.read_text("utf-8"))
                self.assertEqual(saved["model"], "keep-current")
                self.assertIn("gemini_web", saved["mcp_servers"])
                win.register(True)
                self.assertEqual(
                    settings.read_text("utf-8"), 'model = "keep-current"\n'
                )
                self.assertEqual(rules.read_text("utf-8"), "Keep these rules.\n")
                settings.write_text(
                    '[mcp_servers.gemini_web]\ncommand="existing"\n', encoding="utf-8"
                )
                with self.assertRaises(ValueError):
                    win.register()
                self.assertIn("existing", settings.read_text("utf-8"))

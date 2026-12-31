import contextlib
import http.client
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import manage  # noqa: E402


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.state = self.home / ".local/share/codex-gemini-bridge"
        override = patch.multiple(
            manage, HOME=self.home, STATE=self.state, BIN=self.state / "bin"
        )
        override.start()
        self.addCleanup(override.stop)

    def configure(self, dual):
        self.buf = io.StringIO()
        with (
            patch.object(sys.stdin, "isatty", return_value=True),
            patch(
                "getpass.getpass",
                side_effect=[
                    "sample@example.invalid",
                    "backup@example.invalid" if dual else "",
                ],
            ),
            patch("builtins.input", return_value="2"),
            contextlib.redirect_stdout(self.buf),
        ):
            manage.configure()
        return json.loads((self.state / "config.json").read_text())

    def test_binding_privacy(self):
        config = self.configure(True)
        self.assertEqual(config["secondary_slot"], 2)
        self.assertNotIn("@", json.dumps(config) + self.buf.getvalue())
        for name in [
            "local.key",
            "config.json",
            "admin-token",
            "account-mode",
            "secondary.enabled",
        ]:
            path = self.state / name
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(path.read_text().strip(), self.buf.getvalue().splitlines())
        with self.assertRaises(SystemExit):
            self.configure(True)

    def test_single(self):
        cfg = self.configure(False)
        self.assertFalse(cfg["secondary_hash"])
        self.assertEqual((self.state / "account-mode").read_text().strip(), "primary")
        self.assertFalse((self.state / "secondary.enabled").exists())

    def test_invalid_slots(self):
        for second, slot in [("one", 1), ("two", 0), ("two", 10), ("", 2)]:
            with self.assertRaises(ValueError):
                manage.settings("one", second, slot)

    @unittest.skipUnless(
        (ROOT / "dist/gateway").exists(),
        "build with scripts/build-gateway.sh for integration",
    )
    def test_single_dashboard(self):
        self.run_gateway(False)

    @unittest.skipUnless((ROOT / "dist/gateway").exists(), "build gateway first")
    def test_fresh_install_without_browser(self):
        self.run_gateway(True)

    def run_gateway(self, dual):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 18083))
            except OSError:
                self.skipTest("Port already in use")
        self.configure(dual)
        with contextlib.redirect_stdout(io.StringIO()):
            manage.install()
        env = {"HOME": str(self.home), "PATH": os.environ["PATH"]}
        cmd = [sys.executable, "-I", "-B"]
        proc = subprocess.Popen(
            cmd + [str(self.state / "bin/manage.py"), "start"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for i in range(60):
                self.assertIsNone(proc.poll())
                try:
                    with socket.create_connection(("127.0.0.1", 18083), timeout=0.3):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                self.fail("gateway did not start")
            for path in [
                "/v1/models",
                "/v1/local/status",
                "/v1/local/account",
                "/mcp",
                "/admin/api/cookies",
            ]:
                client = http.client.HTTPConnection("127.0.0.1", 18083, timeout=5)
                client.request("GET", path)
                self.assertEqual(client.getresponse().status, 401)
                client.close()
            cli = cmd + [str(self.state / "bin/control.py")]

            def call(args):
                result = subprocess.run(
                    cli + args, env=env, capture_output=True, check=True, timeout=10
                )
                return json.loads(result.stdout)

            self.assertFalse(call(["status"])["configured"])
            client = http.client.HTTPConnection("127.0.0.1", 18083, timeout=5)
            client.request("GET", "/status")
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            page = response.read().decode()
            token = re.search(r'<script nonce="([a-f0-9]+)">', page)[1]
            self.assertNotIn("__INITIAL__", page)
            self.assertNotIn("example.invalid", page)
            for name in ["local.key", "admin-token"]:
                self.assertNotIn((self.state / name).read_text().strip(), page)
            headers = {
                "X-Local-View": token,
                "Content-Type": "application/json",
                "Origin": "http://127.0.0.1:18083",
            }
            client.request("GET", "/status/state", headers=headers)
            snapshot = json.load(client.getresponse())
            self.assertEqual(len(snapshot["usage"]), 2 if dual else 1)
            client.request(
                "POST",
                "/status/mode",
                json.dumps({"mode": "secondary", "was": snapshot["mode"]}),
                headers,
            )
            response = client.getresponse()
            response.read()
            self.assertEqual(response.status, 200 if dual else 403)
            self.assertEqual(
                call(["status"])["mode"], "secondary" if dual else "primary"
            )
            if dual:
                self.assertEqual(call(["select", "auto"])["mode"], "auto")
                client.request("GET", "/status/state", headers=headers)
                self.assertEqual(json.load(client.getresponse())["mode"], "auto")
            client.close()
            result = subprocess.run(
                cli + ["call", "review"],
                env=env,
                input=b'{"changes":"synthetic"}',
                capture_output=True,
                timeout=10,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"synthetic", result.stdout + result.stderr)
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(5)


if __name__ == "__main__":
    unittest.main()

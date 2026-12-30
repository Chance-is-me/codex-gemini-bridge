import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bridge"))
import bridge as b


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        substitute = patch.object(b, "BASE", Path(self.temp.name))
        substitute.start()
        self.addCleanup(substitute.stop)
        (b.BASE / "secondary.enabled").touch()
        b.save_preference("auto")

    def test_tool_list(self):
        request = {"jsonrpc": "2.0", "method": "tools/list", "id": 1}
        self.assertEqual(len(b.rpc(request)["result"]["tools"]), 6)
        (b.BASE / "secondary.enabled").unlink()
        self.assertNotIn(
            "switch_account", [t["name"] for t in b.rpc(request)["result"]["tools"]]
        )

    def test_bad_args(self):
        for args in (
            {"question": ""},
            {},
            {"question": 123},
            {"question": "x", "path": "a"},
            {"question": "x", "model": "auto"},
            {"question": "汉" * 8001},
            {"changes": "汉" * 33000},
        ):
            name = "review" if "changes" in args else "consult"
            with self.assertRaises(b.Notice):
                b.validate(name, args)

    def test_privacy(self):
        with patch.object(b, "request") as req:
            for data in [
                "Password: example",
                "user@example.test",
                "__Secure-1PSID=test",
                "13" + "8" + "0" * 8,
                "/home/demo/file",
                "Authorization: test",
                "sk-proj-" + "x" * 24,
                "https://somebody:value@example.test",
                "Cookie: x=y",
                'GITHUB_TOKEN="xxxxx"',
                "-----BEGIN EC PRIVATE KEY-----",
                ".env.local",
                "API_KEY = abcdefg",
            ]:
                with self.subTest(data=data):
                    with self.assertRaises(b.Notice):
                        b.invoke("consult", {"question": data})
            req.assert_not_called()

    def test_disabled(self):
        with patch.object(
            b, "request", return_value={"data": [{"id": "gemini-3.6-flash"}]}
        ) as r:
            for name, key in [
                ("consult", "question"),
                ("review", "changes"),
                ("web_search", "query"),
            ]:
                with self.assertRaises(b.Notice):
                    b.invoke(name, {key: "test"})
            self.assertTrue(all(a[0] == ("/v1/models",) for a in r.call_args_list))

    def test_binding(self):
        data = {"bridge": 1, "configured": True, "secondary": True}
        with patch.object(b, "request", return_value=data):
            self.assertTrue(b.check_binding())
            for field in ("bridge", "configured", "secondary"):
                with patch.dict(data, {field: False}):
                    self.assertFalse(b.check_binding())

    def test_single(self):
        (b.BASE / "secondary.enabled").unlink()
        b.save_preference("primary")
        for mode in ["secondary", "auto", "auto_secondary"]:
            with self.assertRaises(b.Notice):
                b.save_preference(mode)
        with patch.object(b, "request") as req:
            with self.assertRaises(b.Notice):
                b.account_info("secondary")
            req.assert_not_called()

    def test_binding_gate(self):
        with (
            patch.object(b, "check_binding", return_value=False),
            patch.object(b, "models", return_value=set(b.MODELS.values())),
            patch.object(b, "request") as r,
        ):
            with self.assertRaises(b.Notice):
                b.invoke("review", {"changes": "sample"})
            r.assert_not_called()

    def test_chat(self):
        for name, key, route in [
            ("consult", "question", "neon"),
            ("review", "changes", "neon"),
        ]:
            with (
                patch.object(b, "select", return_value="primary"),
                patch.object(b, "check_binding", return_value=True),
                patch.object(b, "models", return_value=set(b.MODELS.values())),
                patch.object(
                    b,
                    "request",
                    return_value={
                        "choices": [
                            {
                                "message": {
                                    "content": "test answer",
                                    "reasoning_content": "not-for-display",
                                }
                            }
                        ]
                    },
                ) as r,
            ):
                answer = b.invoke(name, {key: "test input", "model": route})
                path, body = r.call_args.args
                self.assertEqual(path, "/v1/chat/completions")
                self.assertEqual(body["model"], "gemini-4-neon-thinking")
                self.assertEqual(body["reasoning_effort"], "high")
                self.assertIn("test input", body["messages"][0]["content"])
                self.assertNotIn("not-for-display", answer)
                self.assertIn("test answer", answer)
                self.assertEqual(
                    set(body), {"model", "stream", "messages", "reasoning_effort"}
                )

    def test_implicit_high(self):
        for name, key in [("consult", "question"), ("review", "changes")]:
            with (
                patch.object(b, "select", return_value="primary"),
                patch.object(b, "check_binding", return_value=True),
                patch.object(b, "models", return_value=set(b.MODELS.values())),
                patch.object(
                    b,
                    "request",
                    return_value={"choices": [{"message": {"content": "test"}}]},
                ) as r,
            ):
                b.invoke(name, {key: "sanitized input"})
                self.assertEqual(r.call_args.args[1]["model"], "gemini-4-neon-thinking")
                self.assertEqual(r.call_args.args[1]["reasoning_effort"], "high")
                self.assertEqual(
                    json.loads(b.invoke("status", {}))["reasoning_effort"], "high"
                )

    def test_search(self):
        with (
            patch.object(b, "select", return_value="primary"),
            patch.object(b, "check_binding", return_value=True),
            patch.object(b, "models", return_value=set(b.MODELS.values())),
            patch.object(
                b,
                "request",
                return_value={
                    "result": {"content": [{"type": "text", "text": "answer"}]}
                },
            ) as r,
        ):
            self.assertIn("answer", b.invoke("web_search", {"query": "public topic"}))
            path, body = r.call_args.args
            self.assertEqual(path, "/mcp")
            self.assertEqual(body["params"]["name"], "web_search")
            r.return_value = {
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": "sensitive"}],
                }
            }
            with self.assertRaises(b.Notice) as e:
                b.invoke("web_search", {"query": "test"})
            self.assertNotIn("sensitive", str(e.exception))

    def test_preference(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(b, "BASE", b.Path(root)),
        ):
            (b.BASE / "secondary.enabled").touch()
            for v in b.MODES:
                with patch.object(b, "request") as req:
                    b.invoke("switch_account", {"mode": v})
                    self.assertEqual(b.preference(), v)
                    req.assert_not_called()
            for v in ["unsupported", "other", "unknown"]:
                with self.assertRaises(b.Notice):
                    b.invoke("switch_account", {"mode": v})

    def test_switching(self):
        ok = {"verified": True, "exhausted": False}
        full = {"verified": True, "exhausted": True}
        with patch.object(
            b,
            "account_info",
            side_effect=[ok, full, ok, full, ok, full, full, full, {"verified": False}],
        ):
            self.assertEqual(b.select("auto"), "primary")
            self.assertEqual(b.select("auto"), "secondary")
            self.assertEqual(b.select("auto_secondary"), "primary")
            with self.assertRaises(b.Notice):
                b.select("primary")
            with self.assertRaises(b.Notice):
                b.select("auto")
            with self.assertRaises(b.Notice):
                b.select("auto")

    def test_unavailable_does_not_switch(self):
        for bad in [
            None,
            {},
            {"verified": False},
            {"verified": True, "exhausted": None},
            {"verified": True, "exhausted": "yes"},
        ]:
            with patch.object(b, "account_info", return_value=bad) as query:
                with self.assertRaises(b.Notice):
                    b.select("auto")
                query.assert_called_once_with("primary")

    def test_quota_integrity(self):
        h = {"window": "5h", "used": 1, "exhausted": False}
        w = {"window": "weekly", "used": 3.2, "exhausted": False}
        for windows, full, valid in [
            ([h, w], False, True),
            ([h, h], False, False),
            ([], False, False),
            ([h, w], True, False),
            ([h, dict(w, used=100, exhausted=True)], True, True),
        ]:
            data = dict(name="Primary", verified=True, exhausted=full, windows=windows)
            with patch.object(b, "request", return_value=data):
                self.assertEqual(b.account_info("primary")["verified"], valid)
                self.assertFalse(b.account_info("secondary")["verified"])

    def test_limiting(self):
        ok = {"verified": True, "exhausted": False}
        full = {"verified": True, "exhausted": True}
        with (
            patch.object(b, "models", return_value=set(b.MODELS.values())),
            patch.object(b, "check_binding", return_value=True),
            patch.object(b, "preference", return_value="auto"),
        ):
            with (
                patch.object(b, "account_info", side_effect=[ok, full, ok]),
                patch.object(b, "generate", side_effect=[b.Limit("test"), "ok"]) as g,
            ):
                self.assertEqual(b.invoke("review", {"changes": "sample"}), "ok")
                self.assertEqual(
                    [x.args[-1] for x in g.call_args_list], ["primary", "secondary"]
                )
            with (
                patch.object(b, "account_info", return_value=ok),
                patch.object(b, "generate", side_effect=b.Limit("test")) as g,
            ):
                with self.assertRaises(b.Notice):
                    b.invoke("review", {"changes": "sample"})
                self.assertEqual(g.call_count, 1)

    def test_stdio(self):
        lines = [
            dict(
                jsonrpc="2.0",
                id=1,
                method="initialize",
                params={"protocolVersion": "2025-06-18"},
            ),
            dict(jsonrpc="2.0", method="notifications/initialized"),
            dict(jsonrpc="2.0", id=2, method="tools/list"),
            dict(jsonrpc="2.0", id=3, method="tools/call", params={"name": "status"}),
            dict(
                jsonrpc="2.0",
                id=4,
                method="tools/call",
                params={
                    "name": "review",
                    "arguments": {"changes": "oauth_token=example"},
                },
            ),
            dict(jsonrpc="2.0", id=5, method="ping"),
        ]
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(b.__file__).resolve())],
            input="bad\n" + "".join(json.dumps(x) + "\n" for x in lines),
            text=True,
            capture_output=True,
            check=True,
            timeout=12,
            env={**os.environ, "HOME": self.temp.name},
        )
        error, init, tools, status, blocked, pong = [
            json.loads(line) for line in proc.stdout.splitlines()
        ]
        self.assertEqual(error["error"]["code"], -32700)
        self.assertEqual(init["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(tools["result"]["tools"]), 5)
        self.assertFalse(status["result"]["isError"])
        self.assertTrue(blocked["result"]["isError"])
        self.assertEqual(pong["result"], {})
        self.assertFalse(proc.stderr)


if __name__ == "__main__":
    unittest.main()

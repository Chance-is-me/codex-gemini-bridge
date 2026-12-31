"""Per-user start/stop operations. Only the owner can opt in to login startup."""

import json
import os
import plistlib
import shutil
import subprocess
from pathlib import Path

import manage
import registration

ROOT = Path(__file__).resolve().parents[1]
STATE = manage.STATE
WIN = os.name == "nt"
NAME = "CodexGeminiBridge"
LABEL = "local.codex-gemini-bridge.login"
AGENT = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def interpreter(root=ROOT, windowless=False):
    if WIN:
        return root / "runtime" / ("pythonw.exe" if windowless else "python.exe")
    return root / "runtime/bin/python3.13"


def windows_flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def codex_dir():
    custom = os.environ.get("CODEX_HOME")
    old = STATE / "codex-location"
    if old.exists():
        custom = old.read_text("utf-8").strip()
    return Path(custom).expanduser().absolute() if custom else Path.home() / ".codex"


def codex_available():
    paths = [
        Path("/Applications/ChatGPT.app"),
        Path("/Applications/Codex.app"),
        Path.home() / "Applications/Codex.app",
        Path.home() / ".local/bin/codex",
        Path("/opt/homebrew/bin/codex"),
        codex_dir() / "auth.json",
    ]
    if WIN:
        paths.extend(
            [
                STATE.parent / "Programs/Codex",
                STATE.parent / "Microsoft/WindowsApps/codex.exe",
            ]
        )
        paths.extend((STATE.parent / "Packages").glob("OpenAI.Codex_*"))
    return bool(shutil.which("codex") or any(p.exists() for p in paths))


def command(root=ROOT):
    return [
        str(interpreter(root, True)),
        "-I",
        "-B",
        "-X",
        "utf8",
        str(root / "installer/service.py"),
    ]


def login_state():
    if WIN:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                val = winreg.QueryValueEx(k, NAME)[0]
                if str(STATE).lower() not in val.lower():
                    raise ValueError("unrelated startup item")
                return True
        except FileNotFoundError:
            return False
    if not AGENT.exists():
        return False
    saved = plistlib.loads(AGENT.read_bytes())
    if saved.get("Label") != LABEL or str(STATE) not in str(
        saved.get("ProgramArguments")
    ):
        raise ValueError("unrelated login agent")
    return True


def set_login(yes, root=ROOT):
    if type(yes) is not bool:
        raise ValueError("invalid choice")
    current = login_state()
    if WIN:
        import winreg

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as k:
            if yes:
                winreg.SetValueEx(
                    k, NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command(root))
                )
            elif current:
                winreg.DeleteValue(k, NAME)
    else:
        if yes:
            AGENT.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            manage.store(
                AGENT,
                plistlib.dumps(
                    dict(
                        Label=LABEL,
                        ProgramArguments=command(root),
                        WorkingDirectory=str(STATE),
                        RunAtLoad=True,
                        Umask=0o077,
                        ProcessType="Background",
                    )
                ),
            )
        elif current:
            AGENT.unlink()
    return login_state()


def register(root=ROOT, **kwargs):
    registration.register(codex_dir(), str(interpreter(root)), **kwargs)


def probe():
    """Run a real stdio handshake using the registered command. No model call."""
    import tomllib

    try:
        config = tomllib.loads((codex_dir() / "config.toml").read_text("utf-8-sig"))
        m = config["mcp_servers"]["gemini_web"]
        if m.get("enabled", True) is not True:
            return False
        args = ["-I", "-X", "utf8", "-B", str(manage.BIN / "bridge.py")]
        if args != m["args"] or str(interpreter()) != m["command"]:
            return False
        lines = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-06-18"},
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        r = subprocess.run(
            [m["command"]] + args,
            input=("\n".join(map(json.dumps, lines)) + "\n").encode(),
            capture_output=True,
            timeout=7,
            creationflags=windows_flags(),
        )
        a, b = map(json.loads, r.stdout.splitlines())
        return (
            r.returncode == 0
            and "serverInfo" in a["result"]
            and {"consult", "review", "web_search"}
            <= {t["name"] for t in b["result"]["tools"]}
        )
    except Exception:
        return False

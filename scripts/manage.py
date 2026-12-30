"""Local installation helper. Run from a checkout with Python 3.9 or later."""

import argparse
import getpass
import hashlib
import json
import os
import plistlib
import re
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
WINDOWS = os.name == "nt"
STATE = (
    Path(os.environ.get("LOCALAPPDATA", HOME / "AppData/Local")) / "CodexGeminiBridge"
    if WINDOWS
    else HOME / ".local/share/codex-gemini-bridge"
)
GATEWAY = "gateway.exe" if WINDOWS else "gateway"
BIN = STATE / "bin"
LABEL = "local.codex-gemini-bridge.gateway"
PLIST = HOME / "Library/LaunchAgents" / (LABEL + ".plist")


def store(path, data, mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        os.chmod(tmp.name, mode)
    os.replace(tmp.name, path)


def identity(value):
    clean = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", clean):
        raise ValueError("Expected an email address")
    return hashlib.sha256(clean.encode()).hexdigest()


def prepare():
    for directory in (STATE, BIN, STATE / "data"):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if directory.is_symlink() or (
            not WINDOWS
            and (
                directory.stat().st_uid != os.getuid()
                or directory.stat().st_mode & 0o077
            )
        ):
            raise SystemExit(
                "State directories must be private, user-owned directories (0700)."
            )


def settings(primary, secondary="", slot=0):
    if bool(secondary) != bool(slot) or not 0 <= slot <= 9 or primary == secondary:
        raise ValueError(
            "Bind one default identity and optionally a distinct slot (1-9)."
        )
    return dict(
        host="127.0.0.1",
        port=18083,
        db_path=str(STATE / "data/gateway.db"),
        personal_only=True,
        primary_hash=primary,
        secondary_hash=secondary,
        secondary_slot=slot,
        admin_enabled=True,
        strict_model=True,
        fallback_anon=False,
        anon_first=False,
        temporary_chat=True,
        multi_turn=False,
        web_channel=False,
        log_requests=False,
        retention_days=1,
        retry_attempts=1,
        retry_on_timeout=False,
        request_timeout_sec=150,
        stream_idle_timeout_sec=90,
        per_ip_concurrent=2,
        default_model="gemini-4-neon-thinking",
    )


def install():
    gateway = ROOT / "dist" / GATEWAY
    if not gateway.is_file():
        raise SystemExit(
            "Build the pinned gateway with sh scripts/build-gateway.sh first."
        )
    prepare()
    for path in (
        ROOT / "bridge/bridge.py",
        ROOT / "bridge/control.py",
        gateway,
        Path(__file__),
    ):
        store(BIN / path.name, path.read_bytes(), 0o700 if path == gateway else 0o600)
    print("Installed program files in", BIN)
    print("Existing accounts, settings, and Codex configuration were left unchanged.")


def configure(single=False):
    prepare()
    if (STATE / "config.json").exists():
        raise SystemExit(
            "Already configured. Stop the service and back up your state before reconfiguring."
        )
    if not sys.stdin.isatty():
        raise SystemExit("Use an interactive terminal for initial configuration.")
    if single:
        print(
            "只绑定一个个人账号。输入该账号在 Gemini 显示的邮箱，输入时不回显。不要输入密码。"
        )
        first = identity(getpass.getpass("个人邮箱（输入后按回车）: "))
        second, slot = "", 0
    else:
        print(
            "Enter only addresses you control. Input is hidden. Never enter a password or browser session."
        )
        first = identity(getpass.getpass("Default Gemini address (slot 0): "))
        other = getpass.getpass(
            "Optional second address in the same session (Enter to omit): "
        ).strip()
        second = identity(other) if other else ""
        slot = (
            int(input("Second account's slot, 1 through 9: ").strip()) if second else 0
        )
    config = settings(first, second, slot)
    for name, prefix in [("admin-token", ""), ("local.key", "sk-gemini-")]:
        if not (STATE / name).exists():
            store(STATE / name, prefix + secrets.token_hex(32))
    if second:
        store(STATE / "secondary.enabled", "yes\n")
    else:
        (STATE / "secondary.enabled").unlink(missing_ok=True)
    store(STATE / "account-mode", "auto\n" if second else "primary\n")
    store(STATE / "config.json", json.dumps(config, indent=2) + "\n")
    print("Saved settings in", STATE)
    print(
        "Use the local admin-token file to sign in to the local admin panel. Do not share it."
    )


def start():
    prepare()

    def read(name):
        path = STATE / name
        if (
            not path.is_file()
            or path.is_symlink()
            or (
                not WINDOWS
                and (path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid())
            )
        ):
            raise SystemExit("Missing or unsafe state file: " + name)
        return path.read_text(encoding="utf-8").strip()

    cfg = json.loads(read("config.json"))
    if (
        cfg.get("host") != "127.0.0.1"
        or cfg.get("port") != 18083
        or cfg.get("db_path") != str(STATE / "data/gateway.db")
    ):
        raise SystemExit("Refusing unexpected listener or database path.")
    binary = BIN / GATEWAY
    if not binary.is_file() or binary.is_symlink():
        raise SystemExit("Run install first.")
    env = {
        "HOME": str(HOME),
        "PATH": "/usr/bin:/bin",
        "ADMIN_TOKEN": read("admin-token"),
        "API_KEY": read("local.key"),
    }
    os.chdir(STATE)
    args = [str(binary), "--config", str(STATE / "config.json")]
    if WINDOWS:
        for key in (
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "LOCALAPPDATA",
            "SystemDrive",
        ):
            if key in os.environ:
                env[key] = os.environ[key]
        env["PATH"] = str(Path(env["SystemRoot"]) / "System32")
        raise SystemExit(
            subprocess.run(args, env=env, stdout=subprocess.DEVNULL).returncode
        )
    os.execve(str(binary), args, env)


def codex():
    # Print a block for review. No writes to the user's Codex settings.
    print("[mcp_servers.gemini_web]")
    print("command = " + json.dumps(sys.executable, ensure_ascii=False))
    print(
        "args = " + json.dumps(["-I", "-B", str(BIN / "bridge.py")], ensure_ascii=False)
    )
    print("startup_timeout_sec = 12\ntool_timeout_sec = 450")


def service(activate):
    if sys.platform != "darwin":
        raise SystemExit("For other platforms run start with your own process manager.")
    domain = f"gui/{os.getuid()}"
    if activate:
        if not (BIN / GATEWAY).exists() or not (STATE / "config.json").exists():
            raise SystemExit("Run install and init first.")
        if PLIST.exists():
            raise SystemExit("Service already installed.")
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        spec = dict(
            Label=LABEL,
            ProgramArguments=[
                sys.executable,
                "-I",
                "-B",
                str(BIN / "manage.py"),
                "start",
            ],
            WorkingDirectory=str(STATE),
            RunAtLoad=True,
            KeepAlive=True,
            ThrottleInterval=15,
            Umask=0o077,
            StandardOutPath="/dev/null",
            StandardErrorPath="/dev/null",
        )
        store(PLIST, plistlib.dumps(spec))
        try:
            subprocess.run(["launchctl", "bootstrap", domain, str(PLIST)], check=True)
        except subprocess.CalledProcessError:
            PLIST.unlink()
            raise
    else:
        if (
            PLIST.is_symlink()
            or not PLIST.is_file()
            or plistlib.loads(PLIST.read_bytes()).get("Label") != LABEL
        ):
            raise SystemExit("No matching local service file.")
        if (
            subprocess.run(
                ["launchctl", "print", domain + "/" + LABEL],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ).returncode
            == 0
        ):
            subprocess.run(["launchctl", "bootout", domain + "/" + LABEL], check=True)
        PLIST.unlink()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = {
        "install": install,
        "init": configure,
        "start": start,
        "codex": codex,
        "enable": lambda: service(True),
        "disable": lambda: service(False),
    }
    parser.add_argument("command", choices=actions)
    args = parser.parse_args()
    try:
        actions[args.command]()
    except (ValueError, EOFError) as e:
        raise SystemExit("Invalid input or configuration.") from e


if __name__ == "__main__":
    main()

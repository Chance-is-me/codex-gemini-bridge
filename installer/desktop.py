"""Non-interactive per-user setup. The only interactive step lives in the browser."""

import hashlib
import hmac
import http.client
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "installer")]
import host  # noqa: E402
import manage  # noqa: E402
import pairing  # noqa: E402
import profiles  # noqa: E402

S = manage.STATE
VERSION = "2.0.0"
DESKTOP = S / "desktop-v2"


def port():
    value = int(DESKTOP.read_text("ascii")) if DESKTOP.is_file() else 18083
    if not 18083 <= value <= 18103:
        raise ValueError("Invalid local port")
    return value


def address(value):
    return "http://127.0.0.1:" + str(value)


def available(value):
    try:
        with socket.socket() as s:
            if not manage.WINDOWS:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", value))
            s.listen()
        return True
    except OSError:
        return False


def choose_port(preferred):
    for value in dict.fromkeys([preferred, *range(18083, 18104)]):
        if available(value):
            return value
    raise RuntimeError("No loopback port available")


def ticket(name, seconds):
    key = secrets.token_hex(32)
    manage.store(S / name, json.dumps(dict(key=key, until=int(time.time()) + seconds)))
    return key


def prepare_addon(root, number):
    # Preserve the original worker. No session, administrator or Google data in this build.
    all_files = pairing.files(root)
    src = root / "extension/desktop"
    folder = S / "chrome-extension"
    if folder.is_symlink():
        raise ValueError("Unsafe extension path")
    folder.mkdir(mode=0o700, exist_ok=True)
    for file in (
        "options.js",
        "options.html",
        "pair.css",
        "menu.js",
        "worker.js",
        "popup.html",
    ):
        all_files[file] = (src / file).read_bytes()
    manifest = json.loads(all_files["manifest.json"])
    manifest.update(version=VERSION, name="Codex × Gemini · 本机协作")
    manifest["permissions"].append("scripting")
    manifest["host_permissions"].append("https://accounts.google.com/*")
    manifest["background"] = {"service_worker": "worker.js"}
    manifest["externally_connectable"] = {"matches": ["http://127.0.0.1/*"]}
    manifest["content_security_policy"]["extension_pages"] = manifest[
        "content_security_policy"
    ]["extension_pages"].replace(":18083", ":" + str(number))
    all_files["manifest.json"] = json.dumps(manifest, ensure_ascii=False).encode()
    all_files["pair.json"] = json.dumps(
        dict(base=address(number), ticket=ticket("pair-ticket", 3600))
    ).encode()
    for name, content in all_files.items():
        manage.store(folder / name, content)
    return folder


def local(method, path, p, body=None):
    # No external proxies or redirects. A configured gateway must answer a challenge
    # before any local shutdown request is attempted.
    c = http.client.HTTPConnection("127.0.0.1", p, timeout=2)
    try:
        h = {"Content-Type": "application/json", "Origin": address(p)}
        if method == "POST" and path != "/status/probe":
            h["X-Dashboard"] = (S / "dashboard.key").read_text("ascii").strip()
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse()
        data = r.read()
        return r.status, data
    finally:
        c.close()


def our_gateway(p):
    if not DESKTOP.exists() or not (S / "dashboard.key").exists():
        return False
    try:
        status, data = local("GET", "/status", p)
        if status != 200 or b'data-gateway="v2"' not in data:
            return False
        challenge = secrets.token_hex(20)
        status, data = local("POST", "/status/probe", p, {"challenge": challenge})
        expected = hmac.new(
            (S / "dashboard.key").read_bytes(), challenge.encode(), hashlib.sha256
        ).hexdigest()
        return status == 200 and hmac.compare_digest(
            json.loads(data).get("proof", ""), expected
        )
    except (ValueError, OSError, http.client.HTTPException):
        return False


def stop(number):
    if our_gateway(number):
        local("POST", "/status/stop", number, {})
        for _ in range(60):
            if available(number):
                return
            time.sleep(0.15)
        raise RuntimeError("Previous service is still closing")


def launch(root, number):
    proc = subprocess.Popen(
        host.command(root),
        cwd=S,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=not manage.WINDOWS,
        creationflags=host.windows_flags(),
    )
    for _ in range(100):
        if proc.poll() is not None:
            break
        if our_gateway(number):
            return
        time.sleep(0.12)
    if proc.poll() is None:
        proc.terminate()
        proc.wait(8)
    raise RuntimeError("Gateway did not become ready")


def verify_tree(root):
    if not (root / "dist" / manage.GATEWAY).is_file():
        raise ValueError("Missing prebuilt gateway")
    if not host.interpreter(root).is_file():
        raise ValueError("Missing Python")
    pairing.files(root)
    for filename in (
        "dashboard/index.html",
        "installer/service.py",
        "bridge/bridge.py",
        "templates/AGENTS.md",
        "extension/desktop/worker.js",
    ):
        if not (root / filename).is_file():
            raise ValueError("Incomplete package")


def install():
    manage.prepare()
    verify_tree(ROOT)
    host.register(ROOT, validate_only=True)
    num = port()
    prior = our_gateway(num)
    legacy = False
    if sys.platform == "darwin" and manage.PLIST.is_file():
        import plistlib

        record = plistlib.loads(manage.PLIST.read_bytes())
        if record.get("Label") == manage.LABEL and str(
            manage.BIN / "manage.py"
        ) in record.get("ProgramArguments", []):
            legacy = True
    cfgfile = S / "config.json"
    cfg = (
        json.loads(cfgfile.read_text("utf-8"))
        if cfgfile.exists()
        else manage.settings("", pending_selection=True)
    )
    if cfg.get("host") != "127.0.0.1" or cfg.get("db_path") != str(
        S / "data/gateway.db"
    ):
        raise ValueError("Unexpected old configuration")
    if not DESKTOP.exists() and cfgfile.exists() and not legacy and not available(num):
        raise RuntimeError("Stop the old manually started version first")
    old_root = S / "installed"
    if any(
        x.is_symlink()
        for x in (old_root, S / "chrome-extension", S / "bin", cfgfile, DESKTOP)
    ):
        raise RuntimeError("Unsafe link")
    if not (S / "codex-location").exists():
        manage.store(S / "codex-location", str(host.codex_dir()))
    for name, prefix in [
        ("admin-token", ""),
        ("local.key", "sk-gemini-"),
        ("dashboard.key", ""),
        ("extension.key", ""),
    ]:
        if not (S / name).exists():
            manage.store(S / name, prefix + secrets.token_hex(32))
    autostart = host.login_state() or legacy
    if (
        prior
        and (S / "installed-version").is_file()
        and (S / "installed-version").read_text() == VERSION
        and "--repair" not in sys.argv
    ):
        host.register(old_root)
        prepare_addon(old_root, num)
        local("POST", "/status/doctor", num, {})
        return num
    with tempfile.TemporaryDirectory(dir=S, prefix=".stage-") as td:
        tmp = Path(td)
        stage = tmp / "next"
        # Executables and resources only, never copy a checkout or user state.
        for part in [
            "installer",
            "scripts",
            "bridge",
            "dashboard",
            "dist",
            "extension",
            "templates",
            "runtime",
            "gateway",
            "upstream",
        ]:
            shutil.copytree(ROOT / part, stage / part, symlinks=True)
        verify_tree(stage)
        if not manage.WINDOWS:
            for item in (host.interpreter(stage), stage / "dist/gateway"):
                item.chmod(0o700)
        if prior:
            stop(num)
        if legacy:
            manage.service(False)
        files = [
            cfgfile,
            DESKTOP,
            S / "profiles.json",
            S / "installed-version",
            S / "pair-ticket",
        ]
        saved = {f: f.read_bytes() if f.exists() else None for f in files}
        moved = []
        launched = False
        try:
            for name in ("installed", "bin", "chrome-extension"):
                d = S / name
                if d.exists():
                    d.rename(tmp / name)
                moved.append(name)
            stage.rename(old_root)
            manage.BIN.mkdir(mode=0o700)
            for name in ("bridge.py", "control.py"):
                manage.store(
                    manage.BIN / name, (old_root / "bridge" / name).read_bytes()
                )
            number = choose_port(num)
            cfg["port"] = number
            manage.store(cfgfile, json.dumps(cfg))
            profiles.Profiles(S).migrate(cfg)
            manage.store(DESKTOP, str(number))
            manage.store(S / "installed-version", VERSION)
            prepare_addon(old_root, number)
            launch(old_root, number)
            launched = True
            if autostart:
                host.set_login(True, old_root)
            host.register(old_root)
            try:
                local("POST", "/status/doctor", number, {})
            except (OSError, http.client.HTTPException):
                pass
            return number
        except BaseException:
            if launched:
                stop(number)
            for name in reversed(moved):
                d = S / name
                if d.exists():
                    d.rename(tmp / ("failed-" + name))
                if (tmp / name).exists():
                    (tmp / name).rename(d)
            for f, data in saved.items():
                if data is None:
                    f.unlink(missing_ok=True)
                else:
                    manage.store(f, data)
            if prior:
                launch(old_root, num)
            if legacy:
                host.set_login(False)
                manage.service(True)
            raise


def remove():
    if not DESKTOP.is_file():
        return
    if ROOT.is_relative_to(S):
        raise RuntimeError("Use the downloaded uninstaller")
    if S.is_symlink() or not (S / "installed-version").is_file():
        raise RuntimeError("Not a managed install")
    stop(port())
    host.set_login(False)
    host.register(remove=True)
    # Never recursively delete arbitrary user content. Only the named installation artifacts.
    for name in ("bin", "installed", "chrome-extension", "data", "backups"):
        target = S / name
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
    for name in (
        "desktop-v2",
        "profiles.json",
        "codex-location",
        "config.json",
        "secondary.enabled",
        "local.key",
        "admin-token",
        "account-mode",
        "extension.key",
        "browser-id",
        "pair-ticket",
        "dashboard.key",
        "ui-ticket",
        "installed-version",
        "sync-at",
    ):
        (S / name).unlink(missing_ok=True)
    try:
        S.rmdir()
    except OSError:
        pass


def entry():
    os.umask(0o077)
    if "--uninstall" in sys.argv:
        if "--confirm" not in sys.argv:
            raise SystemExit("Removal requires confirmation")
        remove()
        return
    number = install()
    if "--no-open" not in sys.argv:
        url = address(number) + "/status#" + ticket("ui-ticket", 120)
        if sys.platform == "darwin":
            command = ["/usr/bin/open"]
            if Path("/Applications/Google Chrome.app").is_dir():
                command.extend(["-b", "com.google.Chrome"])
            subprocess.run(command + [url], check=True)
        elif manage.WINDOWS:
            paths = [
                Path(os.environ[k]) / "Google/Chrome/Application/chrome.exe"
                for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
                if k in os.environ
            ]
            exe = next((p for p in paths if p.is_file()), None)
            if exe:
                subprocess.Popen([str(exe), url])
            else:
                os.startfile(url)
        else:
            webbrowser.open(url)


def start():
    # The OS releases this lock if an installer is killed. A second launch
    # must never replace files while the previous one is still upgrading.
    os.umask(0o077)
    S.parent.mkdir(parents=True, exist_ok=True)
    lock = S.parent / ".codex-gemini-bridge.lock"
    if lock.is_symlink():
        raise ValueError("安装锁不是正常文件。")
    with lock.open("a+b") as f:
        if manage.WINDOWS:
            import msvcrt

            if not f.tell():
                f.write(b"0")
                f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        entry()
    if "--uninstall" in sys.argv and not DESKTOP.exists():
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        start()
    except BaseException as error:
        if isinstance(error, SystemExit) and error.code == 0:
            raise
        # Do not include raw configs or private data in user-visible logs.
        msg = "安装未完成。请先退出旧版手动网关、检查 Codex 配置和文件权限，再重新运行安装包。"
        if (
            isinstance(error, ValueError)
            and type(error) is ValueError
            and not str(error).isascii()
        ):
            msg = str(error)
        if "--no-open" in sys.argv:
            raise
        if manage.WINDOWS:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, msg, "Codex Gemini Bridge", 16)
        elif sys.platform == "darwin":
            subprocess.run(
                [
                    "/usr/bin/osascript",
                    "-e",
                    'display alert "Codex Gemini Bridge" message "'
                    + msg.replace('"', "")
                    + '"',
                ]
            )
        raise SystemExit(1)

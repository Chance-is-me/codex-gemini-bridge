"""The private control plane. The public loopback route is owned by the Go gateway."""

import hashlib
import hmac
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "installer"), str(ROOT / "bridge")]
import host  # noqa: E402
import manage  # noqa: E402
import profiles  # noqa: E402

import bridge  # noqa: E402

S = manage.STATE


def read(name):
    p = S / name
    if p.is_symlink() or (not manage.WINDOWS and p.stat().st_mode & 0o077):
        raise PermissionError(name)
    return p.read_text("utf-8").strip()


def random_key():
    return secrets.token_hex(32)


def matches(a, b):
    return (
        isinstance(a, str)
        and a.isascii()
        and len(a) == 64
        and hmac.compare_digest(a, b)
    )


def consume(name, key):
    path = S / name
    try:
        d = json.loads(read(name))
        if time.time() > d["until"] or not matches(key, d["key"]):
            return False
        path.unlink()
        return True
    except (OSError, ValueError, KeyError):
        return False


class Controller:
    def __init__(self):
        self.p = profiles.Profiles(S)
        self.lock = threading.RLock()
        self.secret = random_key()
        self.stop = threading.Event()
        self.owner = read("dashboard.key")
        self.refreshing = False
        self.deferred = False
        self.synced = int(read("sync-at")) if (S / "sync-at").exists() else 0
        self.mcp = False
        self.validating = False
        self.cached = {}
        self.last_refresh = 0
        try:
            self.cached = json.loads(read("data/display.json"))
        except (ValueError, OSError):
            pass

    def diagnose(self, repair=False):
        if self.validating:
            self.deferred = True
            return
        self.validating = True

        def work():
            try:
                if repair:
                    host.register()
                    import desktop

                    desktop.prepare_addon(ROOT, desktop.port())
                self.mcp = host.probe()
            except Exception:
                self.mcp = False
            finally:
                self.validating = False
                if self.deferred:
                    self.deferred = False
                    self.diagnose()
                else:
                    self.refresh(force=True)

        threading.Thread(target=work, daemon=True).start()

    def refresh(self, force=False):
        with self.lock:
            if self.refreshing or (not force and time.time() - self.last_refresh < 12):
                return
            sel = self.p.read()
            self.last_refresh = time.time()
            self.refreshing = True

        def run():
            try:
                for choice in sel["accounts"]:
                    if self.p.read()["revision"] != sel["revision"]:
                        break
                    k = choice["hash"]
                    role = "slot-" + str(choice["slot"])
                    try:
                        info = bridge.account_info(role)
                    except Exception:
                        info = {"verified": False}
                    with self.lock:
                        if self.p.read()["revision"] != sel["revision"]:
                            break
                        if info.get("verified"):
                            self.cached[k] = dict(
                                at=int(time.time()),
                                verified=True,
                                paid=info["paid"],
                                windows=info["windows"],
                                exhausted=info["exhausted"],
                            )
                        else:
                            self.cached.setdefault(k, {})["verified"] = False
                            self.cached[k]["reason"] = info.get("reason", "unavailable")
                        manage.store(S / "data/display.json", json.dumps(self.cached))
            finally:
                with self.lock:
                    self.refreshing = False
                    if self.p.read()["revision"] != sel["revision"]:
                        self.refresh(force=True)

        threading.Thread(target=run, daemon=True).start()

    def selected(self, data):
        if not data.get("accounts") or not isinstance(data.get("revision"), str):
            raise ValueError()
        selected = self.p.save(data["accounts"], data["auto"], data["revision"])
        return self.changed(selected)

    def changed(self, state):
        allowed = {a["hash"] for a in state["accounts"]}
        self.cached = {k: v for k, v in self.cached.items() if k in allowed}
        manage.store(S / "data/display.json", json.dumps(self.cached))
        self.refresh(force=True)
        return {"ok": True, "revision": state["revision"]}

    def status(self, owner):
        sel = self.p.read()
        rows = []
        for item in sel["accounts"]:
            v = dict(self.cached.get(item["hash"], {}))
            if time.time() - v.get("at", 0) > 310:
                v["verified"] = False
            v.update(
                slot=item["slot"],
                alias=item["alias"] if owner else "账号 " + str(item["slot"]),
            )
            rows.append(v)
        try:
            auto = host.login_state()
        except Exception:
            auto = None
        return dict(
            accounts=rows,
            revision=sel["revision"],
            auto=sel["auto"],
            login=auto,
            owner=owner,
            mcp=self.mcp,
            checking=self.validating,
            detected=host.codex_available(),
            sync=self.synced,
            pending=self.refreshing,
            extension=read("browser-id")
            if (S / "browser-id").is_file() and owner
            else "",
            directory=str(S / "chrome-extension") if owner else "",
            version=read("installed-version"),
        )

    def post(self, path, body, h):
        with self.lock:
            now = int(h.get("X-Last-Sync", "0"))
            if now > self.synced:
                self.synced = now
                manage.store(S / "sync-at", str(now))
                self.refresh(force=True)
            if path.startswith("/v1/local/setup/"):
                ext = h.get("X-Extension-Origin", "").removeprefix(
                    "chrome-extension://"
                )
                if not re.fullmatch("[a-p]{32}", ext):
                    raise PermissionError()
                if path.endswith("/pair"):
                    if not consume("pair-ticket", body.get("ticket")):
                        raise PermissionError()
                    manage.store(S / "browser-id", ext)
                    return {"key": read("extension.key")}
                if (S / "browser-id").is_file() and read("browser-id") != ext:
                    raise PermissionError()
                if path.endswith("/selection"):
                    p = self.p.read()
                    return {
                        "revision": p["revision"],
                        "ids": [a["hash"] for a in p["accounts"]],
                        "auto": p["auto"],
                        "login": host.login_state(),
                    }
                if path.endswith("/confirm"):
                    res = self.selected(body)
                    if "login" in body:
                        host.set_login(body["login"])
                    manage.store(S / "browser-id", ext)
                    return res
                if path.endswith("/verify"):
                    self.refresh(force=True)
                    return {"ok": True}
                raise PermissionError()
            if path == "/status/probe":
                challenge = body.get("challenge", "")
                if not re.fullmatch("[a-f0-9]{40}", challenge):
                    raise ValueError()
                return {
                    "proof": hmac.new(
                        self.owner.encode(), challenge.encode(), hashlib.sha256
                    ).hexdigest()
                }
            owner = matches(h.get("X-Dashboard"), self.owner)
            if path == "/status/connect":
                if not consume("ui-ticket", body.get("ticket")):
                    raise PermissionError()
                return {"owner": self.owner}
            if path == "/status/read":
                return self.status(owner)
            if path == "/status/choose" and matches(h.get("X-Dashboard"), self.secret):
                return self.changed(
                    self.p.reorder({k: body[k] for k in ("slot", "auto", "revision")})
                )
            if path == "/status/refresh":
                self.refresh()
                return self.status(owner)
            if not owner:
                raise PermissionError()
            if path == "/status/save":
                self.changed(self.p.reorder(body))
            elif path == "/status/login":
                host.set_login(body["enabled"])
            elif path == "/status/repair":
                self.diagnose(True)
            elif path == "/status/doctor":
                self.diagnose()
            elif path == "/status/stop":
                threading.Timer(0.2, self.stop.set).start()
            else:
                raise PermissionError()
            return self.status(True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def valid(self):
        return matches(self.headers.get("X-Service"), self.server.manager.secret)

    def reply(self, status, data):
        content = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def do_GET(self):
        if not self.valid() or self.path != "/status":
            self.reply(403, {})
            return
        nonce = random_key()
        page = (
            (ROOT / "dashboard/index.html")
            .read_text("utf-8")
            .replace("__NONCE__", nonce)
            .encode()
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; img-src data:",
        )
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self):
        if not self.valid():
            self.reply(403, {})
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 24576:
                raise ValueError()
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError()
            self.reply(200, self.server.manager.post(self.path, data, self.headers))
        except PermissionError:
            self.reply(403, {"error": "请重新打开安装器确认此设备的权限。"})
        except (TypeError, KeyError, ValueError):
            self.reply(409, {"error": "设置已变更或选择无效，请刷新后重试。"})
        except Exception:
            self.reply(500, {"error": "本机操作没有完成，请运行修复。"})


def serve():
    os.umask(0o077)
    control = Controller()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.manager = control
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {
        k: os.environ[k]
        for k in (
            "HOME",
            "USERPROFILE",
            "LOCALAPPDATA",
            "WINDIR",
            "SystemRoot",
            "SystemDrive",
            "TEMP",
            "TMP",
        )
        if k in os.environ
    }
    env.update(
        API_KEY=read("local.key"),
        ADMIN_TOKEN=read("admin-token"),
        BRIDGE_PAIRING_KEY=read("extension.key"),
        BRIDGE_DESKTOP="2",
        BRIDGE_UI_PORT=str(server.server_port),
        BRIDGE_UI_SECRET=control.secret,
    )
    cfg = json.loads(read("config.json"))
    assert cfg["host"] == "127.0.0.1" and cfg["port"] == bridge.PORT
    proc = subprocess.Popen(
        [str(ROOT / "dist" / manage.GATEWAY), "--config", str(S / "config.json")],
        env=env,
        cwd=S,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=host.windows_flags(),
    )
    signal.signal(signal.SIGTERM, lambda *_: control.stop.set())
    try:
        control.diagnose()
        while not control.stop.wait(0.4):
            if proc.poll() is not None:
                raise SystemExit(proc.returncode)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    serve()

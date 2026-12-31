"""Interactive, per-user macOS install or upgrade. Never opens a browser."""

import http.client
import os
import plistlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import manage  # noqa: E402
import registration  # noqa: E402

CODEX = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def ready():
    for _ in range(40):
        c = http.client.HTTPConnection("127.0.0.1", 18083, timeout=1)
        try:
            c.request("GET", "/status")
            r = c.getresponse()
            if r.status == 200 and b"chrome-extension" in r.read():
                return True
        except OSError:
            pass
        finally:
            c.close()
        time.sleep(0.25)
    return False


def launch_agent_exists():
    if not manage.PLIST.exists():
        return False
    if manage.PLIST.is_symlink():
        raise ValueError("启动项是符号链接，已停止。")
    data = plistlib.loads(manage.PLIST.read_bytes())
    if data.get("Label") != manage.LABEL or str(
        manage.BIN / "manage.py"
    ) not in data.get("ProgramArguments", []):
        raise ValueError("同名启动项不是此安装器创建的，已停止。")
    return True


def update(existing):
    """Only manage our own files. Never snapshot browser sessions or the database."""
    # Verify the pinned payload before interrupting an existing instance.
    import pairing

    pairing.files()
    old_plist = manage.PLIST.read_bytes() if existing else None
    owned = [manage.BIN, manage.STATE / "chrome-extension"]
    if any(d.is_symlink() for d in owned):
        raise ValueError("目标目录是符号链接，未更新。")
    with tempfile.TemporaryDirectory(dir=manage.STATE, prefix=".upgrade-") as temp:
        temp = Path(temp)
        for d in owned:
            if d.exists():
                shutil.copytree(d, temp / d.name, symlinks=True)
        if existing:
            manage.service(False)
        try:
            manage.install()
            manage.service(True)
            if not ready():
                raise ValueError("新版网关未能启动，请检查系统后台权限或 18083 端口。")
            registration.register(CODEX, sys.executable)
        except BaseException:
            if manage.PLIST.exists() and launch_agent_exists():
                manage.service(False)
            for d in owned:
                if d.exists():
                    d.rename(temp / ("new-" + d.name))
                if (temp / d.name).exists():
                    (temp / d.name).rename(d)
            if existing:
                manage.store(manage.PLIST, old_plist)
                subprocess.run(
                    ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(manage.PLIST)],
                    check=True,
                )
                print("已恢复旧版程序和启动项。")
            raise


def main():
    if sys.platform != "darwin":
        raise SystemExit("此安装入口仅适用于 macOS。")
    os.umask(0o077)
    print("Codex × Gemini  ·  Mac 网页版")
    print("1 安装或更新    2 检查连接    3 解除连接")
    action = input("回车默认选 1 > ").strip() or "1"
    if action == "2":
        if not ready():
            raise ValueError("本机服务未就绪。请检查是否运行了旧版，或运行安装或更新。")
        print("用量页可访问。正在核对登录和用量，不会发送对话。")
        raise SystemExit(
            subprocess.call(
                [sys.executable, "-I", "-B", str(manage.BIN / "control.py"), "accounts"]
            )
        )
    if action == "3":
        if (
            input(
                "将停用登录启动项并移除自动添加的规则。保留本机数据。确认 [y/N] "
            ).lower()
            == "y"
        ):
            if launch_agent_exists():
                manage.service(False)
            registration.register(CODEX, sys.executable, remove=True)
            print("已解除。请在 Chrome 移除本机同步扩展。")
        return
    if action != "1":
        return
    print("安装位置", manage.STATE)
    print("将备份并合并 Codex 配置和规则，启动本机网关并在登录时运行。")
    print("只准备扩展文件，不会操作浏览器。需要你在 Chrome 中授权同步。")
    if input("输入 Y 继续 [y/N] ").strip().lower() != "y":
        return
    manage.prepare()
    registration.register(CODEX, sys.executable, validate_only=True)
    existing = launch_agent_exists()
    if not existing:
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 18083))
            except OSError:
                raise ValueError(
                    "18083 端口被占用，请先停止手动启动的旧网关，再安装。"
                ) from None
    if not (manage.STATE / "config.json").exists():
        manage.configure()
    else:
        print("沿用原账号和用量设置，无需重新填写。")
    if not (ROOT / "dist/gateway").is_file():
        raise ValueError("未找到网关。请下载 Mac 发行包，源码用户需先完成构建。")
    update(existing)
    print("\n网关已启动，Codex 配置已就绪。请重新打开 Codex。")
    print("1. 访问 chrome://extensions ，打开开发者模式 → 加载已解压的扩展程序。")
    print("2. 在选择器里按 ⇧⌘G，粘贴下面一行后按回车。")
    print(manage.STATE / "chrome-extension")
    print("3. 在扩展设置中确认启用。用量页 http://127.0.0.1:18083/status")
    print("已安装此扩展的用户只需点重新加载。日常无需打开终端。")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("已停止。")
    except ValueError as e:
        raise SystemExit(
            str(e)
            if type(e) is ValueError and not str(e).isascii()
            else "输入或配置格式不正确，请检查后重试。"
        )
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("无法完成安装。请检查文件权限、端口和登录启动项。")

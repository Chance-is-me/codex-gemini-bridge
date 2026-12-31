"""Windows single-account entry point. No elevation or browser automation."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import manage  # noqa: E402
import registration  # noqa: E402

CODEX = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex"))
RUNTIME = manage.STATE / "runtime"
PY = RUNTIME / "python.exe"
RSTART = registration.RSTART


def register(remove=False):
    registration.register(CODEX, PY, remove=remove)


def install():
    print("Codex × Gemini  |  Windows 单账号版")
    print(
        "仅绑定自己的个人账号，不需要第二个账号。不会安装浏览器扩展或读取浏览器登录数据。"
    )
    print("Codex 只有在你明确要求 Gemini 参与时才应发出材料。内容会交给 Google 处理。")
    print("将安装到", manage.STATE)
    print("将备份并合并以下目录里的 config.toml 和 AGENTS.md", CODEX)
    if input("输入 Y 同意安装，其他输入取消 [y/N] ").strip().lower() != "y":
        return
    registration.register(CODEX, PY, validate_only=True)
    manage.prepare()
    if (manage.STATE / "secondary.enabled").exists():
        raise SystemExit("已有双账号配置，单账号安装向导不会覆盖它。")
    if not (manage.STATE / "config.json").exists():
        manage.configure(single=True)
    manage.install()
    if RUNTIME.is_symlink():
        raise SystemExit("运行目录不可为符号链接。")
    shutil.copytree(ROOT / "runtime", RUNTIME, dirs_exist_ok=True)
    register()
    print(
        "完成。请运行 2-Start.cmd，再在 Chrome 扩展页加载上面显示的目录，打开扩展设置确认授权。"
    )


def run():
    if os.name != "nt":
        raise SystemExit("Windows only.")
    os.umask(0o077)
    action = sys.argv[1] if len(sys.argv) == 2 else ""
    if action == "install":
        install()
        return
    if action == "unlink":
        if (
            input("仅移除本工具写入的 Codex 配置和规则，保留本机数据。确认 [y/N] ")
            .strip()
            .lower()
            == "y"
        ):
            register(True)
            print("已解除连接。请按《先读我》清理保留的会话数据。")
        return
    if not PY.is_file():
        raise SystemExit("请先运行 1-Setup.cmd。")
    if action == "start":
        print("网关运行期间请保留这个窗口，可最小化。按 Ctrl+C 停止。", flush=True)
        print("用量与账号  http://127.0.0.1:18083/status", flush=True)
        print("首次使用请按网页下方的 Chrome 扩展指引授权。", flush=True)
        print("管理口令保存在", manage.STATE / "admin-token", flush=True)
        manage.start()
    raise SystemExit("未知操作。")


if __name__ == "__main__":
    try:
        run()
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("已停止。")
    except PermissionError:
        raise SystemExit(
            "文件不可写或正在使用。请先关闭旧网关，确认使用自己的 Windows 账号。"
        )
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        if type(exc) is ValueError and str(exc).isascii() is False:
            raise SystemExit(str(exc))
        raise SystemExit(
            "设置未完成。请查看《先读我》，确认文件完整、邮箱正确且 Codex 配置有效。"
        )

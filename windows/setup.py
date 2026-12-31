"""Windows single-account entry point. No elevation or browser automation."""

import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import manage  # noqa: E402

START = "# BEGIN codex-gemini-bridge"
END = "# END codex-gemini-bridge"
RSTART = "<!-- BEGIN codex-gemini-bridge -->"
REND = "<!-- END codex-gemini-bridge -->"
CODEX = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex"))
RUNTIME = manage.STATE / "runtime"
PY = RUNTIME / "python.exe"


def managed(old, begin, end, section):
    if old.count(begin) != old.count(end) or old.count(begin) > 1:
        raise ValueError("配置中的标记不完整，请先检查原文件。")
    if begin in old:
        left, rest = old.split(begin, 1)
        if end not in rest:
            raise ValueError("配置标记顺序异常。")
        old = left + rest.split(end, 1)[1].removeprefix("\n")
    if not section:
        return old
    sep = "\n" if old and not old.endswith("\n") else ""
    return old + sep + begin + "\n" + section.strip() + "\n" + end + "\n"


def block():
    args = ["-I", "-X", "utf8", "-B", str(manage.BIN / "bridge.py")]
    return "\n".join(
        [
            "[mcp_servers.gemini_web]",
            "command = " + json.dumps(str(PY), ensure_ascii=False),
            "args = " + json.dumps(args, ensure_ascii=False),
            "startup_timeout_sec = 12",
            "tool_timeout_sec = 450",
        ]
    )


def register(remove=False):
    import tomllib

    CODEX.mkdir(parents=True, exist_ok=True)
    config = CODEX / "config.toml"
    rules = CODEX / "AGENTS.md"
    changes = {}
    for path, begin, end in ((config, START, END), (rules, RSTART, REND)):
        if path.is_symlink():
            raise ValueError("请手动合并符号链接中的配置。")
        old = path.read_text("utf-8-sig") if path.exists() else ""
        if remove and begin not in old:
            continue
        section = ""
        if not remove:
            if path == config:
                current = tomllib.loads(old).get("mcp_servers", {})
                if "gemini_web" in current and START not in old:
                    raise ValueError("已有同名工具。为保留原设置，未改动配置。")
                section = block()
            else:
                section = (ROOT / "templates/AGENTS.md").read_text("utf-8")
        new = managed(old, begin, end, section)
        if path == config:
            tomllib.loads(new)
        if old != new:
            changes[path] = new
    if not changes:
        return
    backup = (
        manage.STATE / "backups" / datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    )
    backup.mkdir(parents=True)
    saved = {}
    for path in changes:
        saved[path] = path.read_bytes() if path.exists() else None
        if saved[path] is not None:
            manage.store(backup / path.name, saved[path])
    written = []
    try:
        for path, content in changes.items():
            if (path.read_bytes() if path.exists() else None) != saved[path]:
                raise ValueError("原配置刚被改动，请重试。")
            manage.store(path, content)
            written.append(path)
    except Exception:
        for path in written:
            if saved[path] is None:
                path.unlink()
            else:
                manage.store(path, saved[path])
        raise
    print("原有文件的备份目录", backup)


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
    print("完成。请运行 2-Start.cmd，再按《先读我》连接本机 Gemini 会话。")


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
        print("首次使用请点网页下方的「管理登录会话」。", flush=True)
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

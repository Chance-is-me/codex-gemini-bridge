"""Back up and merge only the managed Codex blocks on this computer."""

import datetime
import json
import sys
from pathlib import Path

import manage

ROOT = Path(__file__).resolve().parents[1]

START = "# BEGIN codex-gemini-bridge"
END = "# END codex-gemini-bridge"
RSTART = "<!-- BEGIN codex-gemini-bridge -->"
REND = "<!-- END codex-gemini-bridge -->"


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


def block(python):
    args = ["-I", "-X", "utf8", "-B", str(manage.BIN / "bridge.py")]
    return "\n".join(
        [
            "[mcp_servers.gemini_web]",
            "command = " + json.dumps(str(python), ensure_ascii=False),
            "args = " + json.dumps(args, ensure_ascii=False),
            "startup_timeout_sec = 12",
            "tool_timeout_sec = 450",
        ]
    )


def register(CODEX, python, remove=False, validate_only=False):
    try:
        import tomllib
    except ImportError:
        sys.path.insert(0, str(ROOT / "vendor"))
        try:
            import tomli as tomllib
        except ImportError:
            raise SystemExit(
                "请使用 Mac 发行包（已包含 TOML 支持），或 Python 3.11 及以上版本。"
            )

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
                    oldargs = current["gemini_web"].get("args", [])
                    if str(manage.BIN / "bridge.py") in oldargs:
                        # Existing CLI installation belongs to the user; keep its invocation.
                        continue
                    raise ValueError("已有其他 gemini_web 配置。为保留原设置，未覆盖。")
                section = block(python)
            else:
                if RSTART not in old and "## Codex 与 Gemini 协作" in old:
                    continue
                section = (ROOT / "templates/AGENTS.md").read_text("utf-8")
        new = managed(old, begin, end, section)
        if path == config:
            tomllib.loads(new)
        if old != new:
            changes[path] = new
    if validate_only or not changes:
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

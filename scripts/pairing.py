"""Prepare an opt-in, loopback-only installation of the pinned upstream extension."""

import hashlib
import json
import os
import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = Path("upstream/gemini-web2api-go/extension")
CHECKSUMS = {
    "background.js": "e3108bd7380e54ea83e6f2d60cfeec349260ef5ed2d127fd45725bb3b583a6ef",
    "popup.js": "3163f026f6db913a420d241d7bb5cd4a5d8ed54a4884f82497b9850f4f989985",
    "popup.html": "ce31577952bec650e9224a296a5bf3618c744c34ab54edf4ec51dea00050f615",
    "style.css": "6229c330a68008f9ef4afa058613d279f1339140f80c54264ef5b5b4864adf75",
}
LOCAL = ("manifest.json", "options.js", "options.html", "pair.css")


def files(root=ROOT):
    out = {}
    for name, expected in CHECKSUMS.items():
        path = root / UPSTREAM / name
        if not path.is_file():
            raise SystemExit(
                "缺少固定版本的上游扩展。源码版请运行 git submodule update --init --recursive。"
            )
        data = path.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit("上游扩展文件校验失败，请恢复仓库锁定的版本。")
        out[name] = data
    for name in LOCAL:
        out[name] = (root / "extension" / name).read_bytes()
    out["LICENSE.upstream"] = (root / "gateway/LICENSE.upstream").read_bytes()
    return out


def prepare_extension(state, store):
    payload = files()
    folder = state / "chrome-extension"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise SystemExit("扩展路径异常，请先检查安装目录。")
    folder.mkdir(mode=0o700, exist_ok=True)
    if os.name != "nt" and (
        folder.stat().st_mode & 0o077 or folder.stat().st_uid != os.getuid()
    ):
        raise SystemExit("扩展目录权限过宽。")
    path = state / "extension.key"
    if path.is_symlink() or (
        path.exists() and os.name != "nt" and path.stat().st_mode & 0o077
    ):
        raise SystemExit("本机配对文件权限异常。")
    if not path.exists():
        store(path, secrets.token_hex(32))
    key = path.read_text(encoding="ascii").strip()
    if not re.fullmatch("[0-9a-f]{64}", key):
        raise SystemExit("本机配对信息损坏。")
    payload["pair.json"] = json.dumps({"key": key})
    for name, data in payload.items():
        store(folder / name, data)
    return folder

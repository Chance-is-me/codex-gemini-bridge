"""Create the universal macOS release, including a pure Python TOML fallback."""

import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_files import ROOT, add_common  # noqa: E402

URL = "https://files.pythonhosted.org/packages/6e/c2/61d3e0f47e2b74ef40a68b9e6ad5984f6241a942f7cd3bbfbdbd03861ea9/tomli-2.2.1-py3-none-any.whl"
SHA = "cb55c73c5f4408779d0cf3eef9f762b9c9f147a77de7b258bef0a5628adc85cc"
wheel = (
    Path(sys.argv[1]).read_bytes()
    if len(sys.argv) > 1
    else urllib.request.urlopen(URL, timeout=50).read()
)
if hashlib.sha256(wheel).hexdigest() != SHA:
    raise SystemExit("TOML dependency checksum mismatch")
dest = ROOT / "dist/codex-gemini-bridge-macos.zip"
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as out:
    add_common(out)
    out.write(ROOT / "macos/install.command", "安装或更新.command")
    out.write(ROOT / "macos/setup.py", "macos/setup.py")
    out.write(ROOT / "dist/gateway.macos", "dist/gateway")
    out.write(ROOT / "dist/THIRD-PARTY-macos.txt", "THIRD-PARTY.txt")
    out.write(ROOT / "docs/macos.md", "先读我.txt")
    out.writestr(
        "查看用量.webloc",
        '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>URL</key><string>http://127.0.0.1:18083/status</string></dict></plist>',
    )
    with zipfile.ZipFile(io.BytesIO(wheel)) as tomli:
        for item in tomli.namelist():
            if item.startswith("tomli/") and item.endswith(".py"):
                out.writestr("vendor/" + item, tomli.read(item))
            if item.endswith("/LICENSE"):
                out.writestr("vendor/TOMLI-LICENSE.txt", tomli.read(item))
lines = []
for filename in (dest, dest.parent / "codex-gemini-bridge-windows-x64.zip"):
    if filename.is_file():
        lines.append(
            hashlib.sha256(filename.read_bytes()).hexdigest()
            + "  "
            + filename.name
            + "\n"
        )
(dest.parent / "SHA256SUMS.txt").write_text("".join(lines), encoding="ascii")
print("".join(lines))

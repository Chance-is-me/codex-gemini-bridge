"""Build the public ZIP from an explicit file list and a pinned Python distribution."""

import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip"
SHA = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
data = (
    Path(sys.argv[1]).read_bytes()
    if len(sys.argv) > 1
    else urllib.request.urlopen(URL, timeout=120).read()
)
if hashlib.sha256(data).hexdigest() != SHA:
    raise SystemExit("Unexpected Python ZIP digest")
dest = ROOT / "dist/codex-gemini-bridge-windows-x64.zip"
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=7) as out:
    for name in ["1-Setup.cmd", "2-Start.cmd", "3-Status.url", "4-Unlink.cmd"]:
        out.writestr(
            name,
            (ROOT / "windows" / name)
            .read_bytes()
            .replace(b"\r\n", b"\n")
            .replace(b"\n", b"\r\n"),
        )
    for name in [
        "bridge/bridge.py",
        "bridge/control.py",
        "scripts/manage.py",
        "windows/setup.py",
        "dist/gateway.exe",
        "dist/THIRD-PARTY.txt",
        "templates/AGENTS.md",
        "gateway/LICENSE.upstream",
        "LICENSE",
        "NOTICE.md",
        "SECURITY.md",
    ]:
        out.writestr(name, (ROOT / name).read_bytes())
    out.writestr(
        "先读我.txt", (ROOT / "docs/windows.md").read_text("utf-8").encode("utf-8-sig")
    )
    with zipfile.ZipFile(io.BytesIO(data)) as runtime:
        for path in runtime.namelist():
            if Path(path).name != path:
                raise ValueError("Invalid runtime archive path")
            out.writestr("runtime/" + path, runtime.read(path))
digest = hashlib.sha256(dest.read_bytes()).hexdigest()
(dest.parent / "SHA256SUMS.txt").write_text(digest + "  " + dest.name + "\n")
print(dest.name, digest)

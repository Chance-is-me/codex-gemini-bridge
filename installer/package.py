"""Build self-contained release archives. Run on macOS after compiling the gateways."""

import hashlib
import io
import json
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from release_files import add_common  # noqa: E402

DIST = ROOT / "dist"
CACHED = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DIST / "downloads"
CACHED.mkdir(exist_ok=True, parents=True)
VERSION = "2.0.0"


def get(file, url, expected):
    path = CACHED / file
    if not path.exists():
        with urllib.request.urlopen(url, timeout=120) as stream, path.open("wb") as out:
            shutil.copyfileobj(stream, out)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Digest mismatch: " + file)
    return path


def run(*args):
    subprocess.run(list(map(str, args)), check=True, cwd=ROOT)


def common(dest, win):
    dest.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        add_common(z)
        for part in [
            "installer/desktop.py",
            "installer/service.py",
            "installer/profiles.py",
            "installer/host.py",
            "dashboard/index.html",
        ]:
            z.write(ROOT / part, part)
        for f in sorted((ROOT / "extension/desktop").iterdir()):
            if f.suffix in (".js", ".html", ".css"):
                z.write(f, str(f.relative_to(ROOT)))
    with zipfile.ZipFile(buf) as z:
        z.extractall(dest)
    (dest / "dist").mkdir()
    shutil.copyfile(
        DIST / ("THIRD-PARTY.txt" if win else "THIRD-PARTY-macos.txt"),
        dest / "THIRD-PARTY.txt",
    )


def mac(meta, parent):
    tag = "arm64" if "aarch64" in meta["name"] else "x86_64"
    label = "apple-silicon" if tag == "arm64" else "intel"
    input_file = get(meta["name"], meta["url"], meta["digest"].removeprefix("sha256:"))
    with tarfile.open(input_file) as tar:
        tar.extractall(parent / "python-dist", filter="data")
    py = parent / "python-dist/python"
    app = parent / "Codex Gemini Bridge.app"
    res = app / "Contents/Resources"
    common(res, False)
    (res / "runtime/bin").mkdir(parents=True)
    shutil.copy2(py / "bin/python3.13", res / "runtime/bin/python3.13")
    shutil.copytree(
        py / "lib/python3.13",
        res / "runtime/lib/python3.13",
        ignore=shutil.ignore_patterns(
            "__pycache__",
            "site-packages",
            "test",
            "tests",
            "idlelib",
            "ensurepip",
            "tkinter",
            "turtledemo",
            "*.pyc",
            "config-3*",
            "_tkinter*",
        ),
    )
    run("lipo", DIST / "gateway.macos", "-thin", tag, "-output", res / "dist/gateway")
    (res / "dist/gateway").chmod(0o755)
    run("codesign", "--force", "--sign", "-", res / "dist/gateway")
    bin = app / "Contents/MacOS"
    bin.mkdir()
    shutil.copy2(DIST / ("launcher-" + tag), bin / "Bridge")
    info = dict(
        CFBundleExecutable="Bridge",
        CFBundlePackageType="APPL",
        CFBundleIdentifier="local.codexgemini.installer",
        CFBundleName="Codex Gemini Bridge",
        CFBundleShortVersionString=VERSION,
        CFBundleVersion="200",
        LSMinimumSystemVersion="12.0",
        NSHighResolutionCapable=True,
    )
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
    run("codesign", "--force", "--deep", "--sign", "-", "--timestamp=none", app)
    run("codesign", "--verify", "--deep", "--strict", app)
    return archive(app, "macos-" + label, app.name + "/")


def windows(parent):
    data = get(
        "winpython.zip",
        "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip",
        "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964",
    )
    folder = parent / "windows"
    common(folder, True)
    with zipfile.ZipFile(data) as z:
        z.extractall(folder / "runtime")
    for f in ["Setup.exe", "Uninstall.exe"]:
        shutil.copy2(DIST / "Setup.exe", folder / f)
    shutil.copy2(DIST / "gateway.exe", folder / "dist/gateway.exe")
    return archive(folder, "windows-x64", "Codex Gemini Bridge/")


def archive(root, name, prefix):
    path = DIST / f"codex-gemini-bridge-{name}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for f in sorted(root.rglob("*")):
            if f.is_file():
                if f.is_symlink():
                    raise ValueError(f.name)
                z.write(f, prefix + f.relative_to(root).as_posix())
    print(path.name, path.stat().st_size, flush=True)
    return hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name + "\n"


if __name__ == "__main__":
    checks = []
    for meta in json.loads((ROOT / "installer/macos/python-lock.json").read_text())[
        "files"
    ]:
        with tempfile.TemporaryDirectory() as tmp:
            checks.append(mac(meta, Path(tmp)))
    with tempfile.TemporaryDirectory() as tmp:
        checks.append(windows(Path(tmp)))
    (DIST / "SHA256SUMS.txt").write_text("".join(checks), encoding="ascii")

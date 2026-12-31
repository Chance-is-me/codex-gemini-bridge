"""Shared, explicit release allowlist. No home directory or generated pairing files."""

from pathlib import Path

from pairing import CHECKSUMS, LOCAL, UPSTREAM, files

ROOT = Path(__file__).resolve().parents[1]


def add_common(out):
    for name in (
        "bridge/bridge.py",
        "bridge/control.py",
        "scripts/manage.py",
        "scripts/pairing.py",
        "scripts/registration.py",
        "templates/AGENTS.md",
        "gateway/LICENSE.upstream",
        "LICENSE",
        "NOTICE.md",
        "SECURITY.md",
        "docs/extension.md",
    ):
        out.writestr(name, (ROOT / name).read_bytes())
    source = files()
    for name in CHECKSUMS:
        out.writestr((UPSTREAM / name).as_posix(), source[name])
    for name in LOCAL:
        out.writestr("extension/" + name, source[name])

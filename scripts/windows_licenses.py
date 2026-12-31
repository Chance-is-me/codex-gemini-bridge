"""Collect attribution for linked modules without shipping builder paths."""

import sys
from pathlib import Path

goroot, dist = map(Path, sys.argv[1:3])
platform = sys.argv[3] if len(sys.argv) > 3 else "windows"


def notices(root):
    matches = [
        p
        for p in root.iterdir()
        if p.is_file()
        and (
            p.name.upper().startswith(("LICENSE", "LICENCE", "COPYING"))
            or p.name.upper() in ("NOTICE", "PATENTS", "NOTICE.TXT")
        )
    ]
    if not any(
        p.name.upper().startswith(("LICENSE", "LICENCE", "COPYING")) for p in matches
    ):
        raise ValueError(f"Missing license for {root.name}")
    return "\n".join(p.read_text("utf-8", errors="replace") for p in sorted(matches))


blocks = ["Go runtime and standard library\n" + notices(goroot)]
for row in (dist / f"{platform}-deps.txt").read_text().splitlines():
    if not row:
        continue
    module, version, loc = row.split(" ", 2)
    if module == "github.com/bogdanfinn/fhttp" and version == "v0.6.8":
        # This net/http fork refers to Go's license in its file headers.
        blocks.append(
            module
            + " "
            + version
            + "\nhttps://github.com/bogdanfinn/fhttp/tree/v0.6.8\nGo net/http portions:\n"
            + notices(goroot)
        )
    else:
        blocks.append(module + " " + version + "\n" + notices(Path(loc)))
(
    dist / ("THIRD-PARTY.txt" if platform == "windows" else "THIRD-PARTY-macos.txt")
).write_text(("\n\n" + "=" * 66 + "\n\n").join(blocks), encoding="utf-8")
print("Third-party notice groups:", len(blocks))

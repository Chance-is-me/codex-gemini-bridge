"""Local, fixed commands for the account panel. No browser or UI automation."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge

try:
    if sys.argv[1:] == ["accounts"]:
        print(bridge.invoke("accounts", {}))
    elif len(sys.argv) == 3 and sys.argv[1] == "select":
        print(bridge.invoke("switch_account", {"mode": sys.argv[2]}))
    elif (
        len(sys.argv) == 3
        and sys.argv[1] == "call"
        and sys.argv[2] in ("consult", "review", "web_search")
    ):
        # Sanitized input only, always from stdin. Reuse MCP checks and routing.
        args = json.loads(sys.stdin.buffer.read(600000))
        print(bridge.invoke(sys.argv[2], args))
    elif sys.argv[1:] == ["status"]:
        print(bridge.invoke("status", {}))
    else:
        raise SystemExit(2)
except bridge.Notice as e:
    print(str(e), file=sys.stderr)
    raise SystemExit(1)
except Exception:
    raise SystemExit(1)

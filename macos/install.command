#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ -f macos/setup.py ]; then entry=macos/setup.py; else entry=setup.py; fi
for py in "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3" /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  if [ -x "$py" ] && "$py" -I -c 'import sys; sys.exit(sys.version_info < (3,9))' 2>/dev/null; then
    exec "$py" -I -B -X utf8 "$entry"
  fi
done
echo "需要 Python 3.9 或更高版本。请检查 Codex 本机运行环境，或从 python.org 安装 Python。"
exit 1

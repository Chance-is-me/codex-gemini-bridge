#!/bin/bash
# macOS release bootstrap. Does not need Git, Go, Python, or a checkout with submodules.
set -euo pipefail
umask 077
[ "$(uname -s)" = Darwin ] || { echo 'macOS only. Windows 用户请运行 install.ps1。' >&2; exit 1; }
case "${1:-}" in
    ""|--repair|--uninstall) ;;
    *) echo 'Usage: ./install.sh [--repair|--uninstall]' >&2; exit 2 ;;
esac
base=https://github.com/Chance-is-me/codex-gemini-bridge/releases/download/v2.0.0
if [ "$(sysctl -n hw.optional.arm64 2>/dev/null || true)" = 1 ]; then chip=apple-silicon; else chip=intel; fi
file="codex-gemini-bridge-macos-$chip.zip"
dir=$(mktemp -d "${TMPDIR:-/tmp}/codex-bridge-installer.XXXXXXXX")
cd "$dir"
echo "下载适用于 $chip 的预编译安装包…"
curl --proto '=https' --proto-redir '=https' --fail --show-error -sL --retry 2 "$base/$file" -o "$file"
curl --proto '=https' --proto-redir '=https' --fail --show-error -sL --retry 2 "$base/SHA256SUMS.txt" -o SHA256SUMS.txt
awk -v name="$file" '$2 == name && length($1)==64 {print $1 "  " name}' SHA256SUMS.txt > selected.sha
test "$(wc -l < selected.sha)" -eq 1
/usr/bin/shasum -a 256 -c selected.sha
/usr/bin/ditto -x -k "$file" .
/usr/bin/codesign --verify --deep --strict "Codex Gemini Bridge.app"
echo '请在安装窗口确认。安装完成会打开本机网页。'
/usr/bin/open -W "Codex Gemini Bridge.app" --args "$@"

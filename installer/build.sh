#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p dist
for arch in arm64 x86_64; do
  swiftc -O -target "$arch-apple-macosx12.0" installer/macos/main.swift -o "dist/launcher-$arch"
done
GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags="-s -w -H=windowsgui" -o dist/Setup.exe installer/windows/main.go
sh scripts/build-gateway.sh windows
sh scripts/build-gateway.sh macos
python3 -I -B installer/package.py "$@"

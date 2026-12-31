#!/bin/sh
# Build from a pristine, pinned tree. Never patch the user's submodule in place.
set -eu
umask 077
cd "$(dirname "$0")/.."
root=$PWD
source_dir=$root/upstream/gemini-web2api-go
revision=$(cat gateway/UPSTREAM_COMMIT)
if [ ! -f "$source_dir/go.mod" ] || [ "$(git -C "$source_dir" rev-parse HEAD)" != "$revision" ]; then
  echo 'Expected pinned upstream. Run git submodule update --init --recursive.' >&2
  exit 1
fi
build=$(mktemp -d "${TMPDIR:-/tmp}/codex-gemini-build.XXXXXXXX")
cleanup_build() {
  # The only tree removed is this invocation's private temporary directory.
  python3 -I -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$build"
}
trap cleanup_build EXIT
trap 'exit 1' INT TERM
git -C "$source_dir" archive --format=tar --output="$build/source.tar" "$revision"
mkdir "$build/src"
tar xf "$build/source.tar" -C "$build/src"
cd "$build/src"
git apply --no-index --check "$root/gateway/bridge.patch"
git apply --no-index "$root/gateway/bridge.patch"
cp "$root"/gateway/overlay/*.go "$root"/gateway/overlay/dashboard.html internal/app/
export GOWORK=off CGO_ENABLED=0
go mod download
go mod verify
go test -mod=readonly -trimpath -p 4 -timeout 150s ./...
mkdir -p "$root/dist"
case "${1:-native}" in
  native) output=gateway ;;
  windows) export GOOS=windows GOARCH=amd64; output=gateway.exe ;;
  macos)
    [ "$(uname -s)" = Darwin ] || { echo "Universal build needs macOS" >&2; exit 1; }
    for arch in arm64 amd64; do
      GOOS=darwin GOARCH=$arch go build -mod=readonly -trimpath -p 4 -ldflags='-s -w' -o "$build/$arch" .
    done
    /usr/bin/lipo -create "$build/arm64" "$build/amd64" -output "$root/dist/gateway.macos"
    /usr/bin/codesign --force --sign - "$root/dist/gateway.macos"
    /usr/bin/codesign --verify --strict "$root/dist/gateway.macos"
    "$root/dist/gateway.macos" --version
    go list -deps -mod=readonly -f '{{with .Module}}{{if not .Main}}{{.Path}} {{.Version}} {{.Dir}}{{end}}{{end}}' . | sort -u > "$root/dist/macos-deps.txt"
    python3 -I "$root/scripts/windows_licenses.py" "$(go env GOROOT)" "$root/dist" macos
    exit 0 ;;

  *) echo "Use: sh scripts/build-gateway.sh [native|windows|macos]" >&2; exit 1 ;;
esac
go build -mod=readonly -trimpath -p 4 -ldflags='-s -w' -o "$build/$output" .
cp "$build/$output" "$root/dist/$output.new"
chmod 700 "$root/dist/$output.new"
mv "$root/dist/$output.new" "$root/dist/$output"
if [ "$output" = gateway ]; then
  "$root/dist/gateway" --version
else
  go list -deps -mod=readonly -f '{{with .Module}}{{if not .Main}}{{.Path}} {{.Version}} {{.Dir}}{{end}}{{end}}' . | sort -u > "$root/dist/windows-deps.txt"
  python3 -I "$root/scripts/windows_licenses.py" "$(go env GOROOT)" "$root/dist"
fi

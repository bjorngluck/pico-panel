#!/bin/sh
# Copy panel firmware to the board. Never copy site.local, local/, or key files.
# Usage: ./flash.sh [--dry-run] [--port DEVICE]
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
DRY=0
PORT=""
while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) DRY=1 ;;
        --port)
            shift
            PORT=${1:?--port needs a device}
            ;;
        -h|--help)
            echo "usage: ./flash.sh [--dry-run] [--port DEVICE]"
            exit 0
            ;;
        *)
            echo "usage: ./flash.sh [--dry-run] [--port DEVICE]" >&2
            exit 2
            ;;
    esac
    shift
done

cd "$ROOT"

skip_secret() {
    case "$1" in
        site.local|site.local.*|*/site.local|*/site.local.*) return 0 ;;
        local|local/*|*/local|*/local/*) return 0 ;;
        *.pem|*.key|*.der) return 0 ;;
    esac
    return 1
}

list_files() {
    echo "main.py main.py"
    if [ -d firmware ]; then
        find firmware -type f -name '*.py' | sort | while read -r src; do
            skip_secret "$src" && continue
            echo "$src $src"
        done
    fi
    echo "tests/bench/gauge.py tests/bench/gauge.py"
    if [ -f tests/bench/display_strip.py ]; then
        echo "tests/bench/display_strip.py tests/bench/display_strip.py"
    fi
}

if [ "$DRY" -eq 1 ]; then
    list_files | while read -r src dest; do
        echo "$src -> $dest"
    done
    exit 0
fi

if ! command -v mpremote >/dev/null 2>&1; then
    echo "mpremote is not installed" >&2
    exit 1
fi

if [ -n "$PORT" ]; then
    MP="mpremote connect $PORT"
else
    MP="mpremote"
fi

$MP mkdir :firmware >/dev/null 2>&1 || true
$MP mkdir :tests >/dev/null 2>&1 || true
$MP mkdir :tests/bench >/dev/null 2>&1 || true

list_files | while read -r src dest; do
    dest_dir=$(dirname "$dest")
    if [ "$dest_dir" != "." ]; then
        $MP mkdir ":$dest_dir" >/dev/null 2>&1 || true
    fi
    $MP cp "$ROOT/$src" ":$dest"
    echo "copied $src -> :$dest"
done

$MP reset
echo "reset"

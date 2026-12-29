#!/bin/sh
# Host publish. Gate the firmware tree, then write the release into the bind mount.
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
cd "$ROOT"
DEST="gateway/deploy/local/releases"
prev=""
for arg in "$@"; do
    if [ "$prev" = "--dest" ]; then
        DEST=$arg
        prev=""
        continue
    fi
    if [ "$arg" = "--dest" ]; then
        prev="--dest"
    fi
done
python3 tools/gate.py
python3 tools/publish.py "$@"
VERSION=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["version"])' "$DEST/manifest.json")
echo "published $VERSION to $DEST"

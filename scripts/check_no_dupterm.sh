#!/bin/sh
# Fail when firmware mentions the interactive-console attach helper.
# git grep exits 1 when nothing matches. That is success here.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$root"
if git grep -n dupterm -- firmware/; then
  echo "refusing interactive console attach in firmware/" >&2
  exit 1
fi
exit 0

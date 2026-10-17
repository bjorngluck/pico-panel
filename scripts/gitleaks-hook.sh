#!/bin/sh
# Pre-commit: refuse tracked flash dumps, then scan with the local config if present.
set -e
hits=$(git ls-files | grep -E '(^|/)[^/]*\.bin$|(^|/)dumps/' || true)
if [ -n "$hits" ]; then
  echo "refusing tracked .bin or dumps/ path:" >&2
  echo "$hits" >&2
  exit 1
fi
if [ -f .gitleaks.local.toml ]; then
  cfg=.gitleaks.local.toml
else
  cfg=.gitleaks.toml
fi
exec gitleaks protect --config "$cfg" --verbose --redact --staged

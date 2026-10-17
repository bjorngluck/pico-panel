#!/bin/sh
# Pre-commit: use the gitignored local extension when it is present.
set -e
if [ -f .gitleaks.local.toml ]; then
  cfg=.gitleaks.local.toml
else
  cfg=.gitleaks.toml
fi
exec gitleaks protect --config "$cfg" --verbose --redact --staged

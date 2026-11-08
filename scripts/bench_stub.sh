#!/bin/sh
# Throwaway bench TLS listener. Not the production server.
# Serves local/bench-server.pem and local/bench-server.key from
# scripts/make_bench_ca.sh. Usage: scripts/bench_stub.sh [port]
# The port defaults to 10443. Run from anywhere; the script cds to the repo root.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$root"
port="${1:-10443}"
cert="$root/local/bench-server.pem"
key="$root/local/bench-server.key"
if [ ! -f "$cert" ] || [ ! -f "$key" ]; then
  echo "refusing: missing local/bench-server.pem or local/bench-server.key" >&2
  exit 1
fi
echo "$port"
exec openssl s_server -accept "$port" \
  -cert "$cert" -key "$key" -www

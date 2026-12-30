#!/bin/sh
# Build the gateway image and curl /health with a throwaway certificate.
# The certificate is created in a temp directory and is not a real key.

set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d)
PORT="${GATEWAY_PORT:-18443}"
NAME=pico-panel-gw-health
cleanup() {
    docker rm -f "$NAME" >/dev/null 2>&1 || true
    rm -rf "$TMP"
}
trap cleanup EXIT

if ! command -v docker >/dev/null 2>&1; then
    echo "docker is not available"
    exit 1
fi
if ! docker info >/dev/null 2>&1; then
    echo "docker is not available"
    exit 1
fi

mkdir -p "$TMP/certs" "$TMP/releases" "$TMP/data"
chmod 777 "$TMP/releases" "$TMP/data"
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 \
    -keyout "$TMP/certs/ca.key" -out "$TMP/certs/ca.pem" \
    -days 2 -nodes -subj "/CN=Test CA" >/dev/null 2>&1
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 \
    -keyout "$TMP/certs/tls.key" -out "$TMP/server.csr" \
    -nodes -subj "/CN=gateway.example" >/dev/null 2>&1
printf '%s\n' "subjectAltName=DNS:gateway.example" "basicConstraints=CA:FALSE" > "$TMP/server.ext"
openssl x509 -req -in "$TMP/server.csr" \
    -CA "$TMP/certs/ca.pem" -CAkey "$TMP/certs/ca.key" \
    -out "$TMP/certs/leaf.pem" -days 2 -set_serial 1 \
    -extfile "$TMP/server.ext" >/dev/null 2>&1
# fullchain.pem is the leaf plus the issuing cert. The panel only has the root.
cat "$TMP/certs/leaf.pem" "$TMP/certs/ca.pem" > "$TMP/certs/fullchain.pem"
# The test cert is throwaway. Mode 644 lets uid 10001 read it without a chown.
chmod 644 "$TMP/certs/fullchain.pem" "$TMP/certs/tls.key" "$TMP/certs/ca.pem" "$TMP/certs/ca.key"

docker build -f "$ROOT/gateway/Dockerfile" -t pico-panel-gateway:test "$ROOT"
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" \
    --read-only --cap-drop ALL --security-opt no-new-privileges \
    --tmpfs /tmp \
    --user 10001:10001 \
    -p "127.0.0.1:${PORT}:10444" \
    -e GATEWAY_PORT=10444 \
    -e GATEWAY_CERT_FILE=/certs/fullchain.pem \
    -e GATEWAY_KEY_FILE=/certs/tls.key \
    -e GATEWAY_PUBLISH=/releases \
    -e GATEWAY_DATA=/data \
    -e GATEWAY_LOG_LEVEL=info \
    -v "$TMP/certs:/certs:ro" \
    -v "$TMP/releases:/releases" \
    -v "$TMP/data:/data" \
    pico-panel-gateway:test

i=0
while [ "$i" -lt 30 ]; do
    if curl -fsS --retry 2 --retry-all-errors --retry-delay 1 \
        --resolve "gateway.example:${PORT}:127.0.0.1" \
        --cacert "$TMP/certs/ca.pem" \
        "https://gateway.example:${PORT}/health" >/dev/null; then
        echo "health ok"
        exit 0
    fi
    i=$((i + 1))
    sleep 1
done
docker logs "$NAME" || true
echo "health failed"
exit 1

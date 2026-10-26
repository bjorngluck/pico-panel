#!/bin/sh
# Throwaway bench CA and server cert. Not the production CA.
# Writes only under local/ (gitignored): bench-ca.pem, bench-ca.key,
# bench-server.pem, bench-server.key. ECDSA P-256.
# Usage: scripts/make_bench_ca.sh [dns-name]
# dns-name defaults to localhost. Pass the same name you put in site.local
# as the bench endpoint, for example: scripts/make_bench_ca.sh '<bench-host>'
set -eu
umask 077
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
out="$root/local"
case "$out" in
  */local) ;;
  *)
    echo "refusing to write outside local/" >&2
    exit 1
    ;;
esac
name="${1:-localhost}"
case "$name" in
  */*|*[[:space:]]*)
    echo "dns name must be a single token" >&2
    exit 1
    ;;
esac
mkdir -p "$out"
ca_key="$out/bench-ca.key"
ca_pem="$out/bench-ca.pem"
srv_key="$out/bench-server.key"
srv_pem="$out/bench-server.pem"
srv_csr="$out/bench-server.csr"
srv_cnf="$out/bench-server.cnf"
srl="$out/bench-ca.srl"

openssl ecparam -name prime256v1 -genkey -noout -out "$ca_key"
openssl req -new -x509 -key "$ca_key" -sha256 -days 30 \
  -subj "/CN=bench-ca" -out "$ca_pem"

openssl ecparam -name prime256v1 -genkey -noout -out "$srv_key"
cat > "$srv_cnf" <<EOF
[req]
distinguished_name = dn
req_extensions = v3_req
prompt = no
[dn]
CN = ${name}
[v3_req]
subjectAltName = DNS:${name}
basicConstraints = CA:FALSE
extendedKeyUsage = serverAuth
EOF
openssl req -new -key "$srv_key" -out "$srv_csr" -config "$srv_cnf"
openssl x509 -req -in "$srv_csr" -CA "$ca_pem" -CAkey "$ca_key" \
  -CAcreateserial -CAserial "$srl" -out "$srv_pem" -days 30 -sha256 \
  -extfile "$srv_cnf" -extensions v3_req
rm -f "$srv_csr" "$srv_cnf" "$srl"
echo "wrote $ca_pem and $srv_pem"

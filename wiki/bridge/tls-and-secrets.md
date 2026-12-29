# TLS and secrets

There is no plaintext path.

## Panel to bridge

The panel pins the issuing root CA (`bridge_ca_file` in `site.local`) and checks the hostname (`bridge_host`). TLS 1.2 or later.

```
bridge_host=bridge.example.invalid
bridge_port=8443
bridge_ca_file=local/bench-ca.pem
```

The CA file is either a public root or the throwaway bench CA. The bench CA is only for tests.

## Bridge to Home Assistant

`wss://` with full certificate and hostname verification. Set `ha_ca` to pin a CA. Leave `ha_ca` unset to use the system trust store. The hostname is still checked.

## Secret files

`ha_token`, `panel.keys`, and `tls.key` are Compose file secrets, mounted read-only. The bridge refuses to start if a secret file is not mode 600. When `pair_secret_file` is set and the file exists, that file must also be mode 600.

Secrets are never image layers and never `environment:`. The bridge refuses to start if a secret-named variable is set. The error names the variable, never the value.

`bridge/deploy/.env` holds only `BRIDGE_LAN_IP` and `BRIDGE_PORT`. `BRIDGE_LOG_LEVEL` is also allowed.

Keep these files out of git:

- `local/ha_token`
- `local/panel.keys`
- `local/tls.key`
- `local/tls.pem`
- `local/bridge.json`
- `bridge/deploy/.env`
- `site.local`

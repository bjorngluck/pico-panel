# Bridge troubleshooting

## The process will not start

- A secret file is not mode 600.
- `ha_url` is `ws://` or `http://`.
- A secret-named environment variable is set.
- `/etc/machine-id` is missing or empty.
- `local/bridge.json` is missing or points at missing files.

The error names the variable or file. It does not print the secret value.

## Compose

```
cd bridge/deploy
docker compose config
docker compose ps
docker compose logs --tail 50 bridge
```

`BRIDGE_LAN_IP` must be the host LAN address. `192.0.2.20` is only a documentation address.

`.env` must not contain the HA token, panel keys, or TLS key.

## Calls fail

| Error | Meaning |
| --- | --- |
| `bad_sig` | Unknown panel or bad HMAC |
| `unknown_action` | Action id is not on that panel's list |
| `replay` | Counter is not above the last accepted value |
| `blocked_low_battery` | Panel refused a counter write below 3.4 V |

Sensitive domains in config stop the bridge at load. MVP actions are lights only.

## TLS

The panel checks `bridge_host` against the certificate name. A bench CA works only when `bridge_ca_file` points at that CA. Do not use the bench CA for a real panel.

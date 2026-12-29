# Bridge

The panel talks only to this process. Home Assistant stays here: a WebSocket client behind a `DataSource`. The panel sends an action id. The bridge maps that id to one light toggle or one brightness.

Placeholders only: `bridge.example.invalid`, `ha.example.invalid`, `light.example_1`.

## Pages

- [Config and allow-list](config-and-allowlist.md)
- [TLS and secrets](tls-and-secrets.md)
- [Docker deploy](docker-deploy.md)

## What the bridge does today

- TLS listen on port 8443
- HMAC-SHA256 checks and a monotonic counter per panel
- Read allow-list and action allow-list
- MVP actions limited to `light.toggle` and `light.turn_on` with a fixed brightness
- Sensitive domains refused at config load
- Docker Compose with file secrets, uid 10001, read-only root

A one-time pairing secret can mint the panel key. Set `pair_secret_file` in the local config. Keys can still be provisioned by hand in `local/panel.keys`.

Source notes: [bridge/README.md](https://github.com/bjorngluck/pico-panel/blob/main/bridge/README.md).

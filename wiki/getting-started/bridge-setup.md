# Bridge setup

The panel talks only to the bridge. Home Assistant stays on the bridge host.

Full notes: [bridge/README.md](https://github.com/bjorngluck/pico-panel/blob/main/bridge/README.md).

## Local files

```
mkdir -p local
cp bridge/local.example.json local/bridge.json
```

Edit `local/bridge.json`. Set `ha_url` to the LAN `wss://` address of Home Assistant. Example shape: `wss://ha.example.invalid/api/websocket`.

Write these gitignored files:

- `local/ha_token`
- `local/panel.keys` (one `PHPK1.<panel_id>.<64 hex>` line per panel)
- `local/tls.key`
- `local/tls.pem`

Then:

```
sudo chown 10001:10001 local/ha_token local/panel.keys local/tls.key local/tls.pem
sudo chmod 600 local/ha_token local/panel.keys local/tls.key local/tls.pem
```

`tls.pem` is the certificate. Compose mounts it with mode 0644.

## Compose

```
cp bridge/deploy/.env.example bridge/deploy/.env
# set BRIDGE_LAN_IP to the host LAN address, for example 192.0.2.20
cd bridge/deploy
docker compose config
docker compose up -d --build
```

`.env` holds only `BRIDGE_LAN_IP` and `BRIDGE_PORT`. Never put the HA token, panel keys, or TLS key there.

A bench CA is only for tests: `scripts/make_bench_ca.sh bridge.example.invalid`. Do not use that CA for a real panel.

See [Docker deploy](../bridge/docker-deploy.md) and [TLS and secrets](../bridge/tls-and-secrets.md).

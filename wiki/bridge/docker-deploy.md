# Docker deploy

Only the owner is in the `docker` group.

## Start

From a checkout, after the local files in [Bridge setup](../getting-started/bridge-setup.md):

```
cp bridge/deploy/.env.example bridge/deploy/.env
# edit bridge/deploy/.env
cd bridge/deploy
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 bridge
```

To stop: `docker compose down`

`BRIDGE_LAN_IP` is the published host address, for example `192.0.2.20`. `BRIDGE_PORT` is the published host port. The container port stays 8443.

## Container

- uid 10001
- `read_only`
- `cap_drop: ALL`
- `no-new-privileges`
- one LAN port
- named volume `bridge_counters`
- `tmpfs` for `/tmp`
- base `python:3.12-slim` pinned by digest

`.env` is read by Compose for substitution. It is never passed into the container.

## Egress

Compose does not enforce egress. `bridge/deploy/egress.nft` is an example host firewall. It allows outbound TCP 443 only to the HA address and the PiHerder address. Replace `192.0.2.10` and `192.0.2.11` from the local config before loading it.

## Identity

At start the bridge reads `/etc/machine-id` and refuses to start if that file is missing or empty. It writes `identity.json` next to the counter file. The record lists `fleet.patch_all` under `exclude`.

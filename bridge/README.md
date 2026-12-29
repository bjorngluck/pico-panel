# Bridge

The panel talks only to this process. Home Assistant stays here: a WebSocket client (`auth`, `subscribe_entities`) behind a `DataSource`. The panel sends an action id. The bridge maps that id to one light toggle or one brightness.

Placeholders only in this tree: `bridge.example.invalid`, `ha.example.invalid`, `light.example_1`. Real addresses and the token live in the gitignored `local/` directory.

## TLS

There is no plaintext path. `ws://` and `http://` are refused when the local config loads. `ha_allow_plaintext` is not a setting.

The bridge listens with `tls_cert` and `tls_key` from the local config. A chain from a public CA is the normal case. `scripts/make_bench_ca.sh` is only for tests and the bench.

Home Assistant is `wss://` from the local config (the LAN address, not this example file). `ha_ca` is optional:

- Set `ha_ca` to a PEM file to pin that CA. The hostname is checked.
- Leave `ha_ca` unset to use the system trust store. The hostname is still checked.

The panel checks the bridge certificate against a CA file named in `site.local`. That file is either a public root or the bench CA. The name it checks is `bridge_host`.

```
bridge_host=bridge.example.invalid
bridge_port=8443
bridge_ca_file=local/bench-ca.pem
```

`site.local.example` lists the same keys. Copy it to `site.local` (gitignored) and point `bridge_ca_file` at the CA you actually trust.

## Allow-lists

`bridge/config.example.json` is the public policy: read ids, and actions that are only `light.toggle` or `light.turn_on` with a brightness from 0 to 255. Locks, alarms, covers, PIN actions and fleet actions are refused at config load. A config edit cannot add one.

Each call is `panel_id`, `action_id`, `counter`, and `HMAC-SHA256(key, panel_id|action_id|counter)`. The bridge compares the signature with `hmac.compare_digest`. It stores the last accepted counter per panel (atomic replace). A replay after a bridge restart is still rejected. The panel retires a block of 64 counters on boot (`HIGH_WATER_N`) so a crash cannot reuse one.

Subscribe checks `panel_id` and drops any id that is not on that panel's read allow-list.

The panel key file and the HA token file must be mode 600, or the process will not start. The TLS key is held to the same rule.

## Pairing

Onboarding can mint the panel key from a short one-time secret. Set `pair_secret_file` in the local config (see `bridge/local.example.json`). Optional `pair_panel_id` names the policy panel that receives the key.

Write the secret to that path, then `chmod 600`. If the file is set and present, the bridge refuses to start unless the mode is 600. The secret is never logged.

When `pair_secret_file` is set, `panel_key_file` may be missing or empty at boot. Policy panels without a key stay unusable until pairing succeeds. Without `pair_secret_file`, a missing panel key still refuses start.

The panel sends `{"op": "pair", "secret": "<text>"}` on the TLS line protocol. A match mints `PHPK1.<panel_id>.<64 hex>`, writes `panel_key_file` with mode 600, and clears the secret file so a second use returns `pairing_closed`. A wrong secret returns `invalid_secret`. Subscribe and call work with the new key immediately. The minted key is never logged.

The host process must be able to write `panel_key_file` and `pair_secret_file`. Compose file secrets stay read-only, so pairing writes belong on a host run or another writable mount.

## Identity

At start the bridge reads `/etc/machine-id` and refuses to start if that file is missing or empty. It writes `identity.json` next to the counter file. The record lists `fleet.patch_all` under `exclude`, so a future fleet patch skips this host. The Home Assistant host will also be excluded when fleet actions land (phase 2).

## Deploy (Docker Compose)

Only the owner is in the `docker` group. No other login user is in that group.

1. On the bridge host, for each login user, record `id` and `sudo -l` (see the checklist below).
2. Copy `bridge/local.example.json` to `local/bridge.json`. Set `ha_url` to the LAN `wss://` address of Home Assistant. Set `ha_ca` only when you pin a CA. Point the secret paths at the files below.
3. Write `local/ha_token`, `local/panel.keys`, `local/tls.key` and `local/tls.pem`. Then `sudo chown 10001:10001` and `sudo chmod 600` those files. `local/panel.keys` is one `PHPK1.<panel_id>.<64 hex>` line per panel. For pairing, write `local/pair_secret` and `chmod 600` that file as well.
4. Mint a bench certificate only for a test host: `scripts/make_bench_ca.sh bridge.example.invalid`. Do not use that CA for a real panel.
5. On the bridge host, from a checkout of this repo:

```
mkdir -p local
cp bridge/local.example.json local/bridge.json
# Write the HA token, panel keys, TLS key, and certificate into
# local/ha_token, local/panel.keys, local/tls.key, and local/tls.pem.
sudo chown 10001:10001 local/ha_token local/panel.keys local/tls.key local/tls.pem
sudo chmod 600 local/ha_token local/panel.keys local/tls.key local/tls.pem
cp bridge/deploy/.env.example bridge/deploy/.env
# edit bridge/deploy/.env
cd bridge/deploy
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 bridge
```

To stop: `docker compose down`

Write the secret contents before `chown`. Edit `bridge/deploy/.env` and set `BRIDGE_LAN_IP` to the host LAN address. `192.0.2.20` is a documentation address. `BRIDGE_PORT` is the published host port. The container port stays 8443. `docker compose config` is the check.

`.env` is only read by Compose for substitution and is never passed into the container. It is for non-secret settings only. Never put the HA token, panel keys or TLS key in it. The bridge refuses to start if a secret is set in the process environment.

The container runs as uid 10001, with a read-only root filesystem, `cap_drop: ALL`, and `no-new-privileges`. The token, panel keys and TLS key are Compose file secrets mounted read-only. They are not image layers and they are not `environment:`. Counter state is the named volume `bridge_counters`.

`bridge/deploy/egress.nft` is an example that allows outbound TCP 443 only to the HA address and the PiHerder address. Replace `192.0.2.10` and `192.0.2.11` from the local config before loading it.

The image base is `python:3.12-slim` pinned by digest. The process user in the image is 10001.

## PR checklist

Before a bridge PR:

- On the bridge host, for each login user: `id` and `sudo -l`.
- Only the owner is in the `docker` group.
- The Home Assistant user for this bridge is not an administrator.
- That user can log in from the local network only.
- A token for that user is refused from outside the LAN.
- `local/` files, `site.local`, tokens and keys are not in the diff.
- `gitleaks` is clean.

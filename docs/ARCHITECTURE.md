# Pico Panel: Architecture

Status: contracts for the MVP and the phase 2 PIN design. Where merged code on `main` and the target differ, each section says so under **Current (main)** and **Target**. Placeholders only: `bridge.example.invalid`, `ha.example.invalid`, `192.0.2.x`.

## 1. Overview

- **Panel.** Raspberry Pi Pico 2 W on the Waveshare Pico-Eval-Board, MicroPython. `framebuf` RGB565, dirty-region redraw into a strip buffer (no full framebuffer). SPI at 24 MHz is the working setting, pending the soak test. Measured: strip redraw 15.7 ms, full screen 128 ms. No C blit module. LVGL is parked.
- **Bridge.** Runs on a dedicated Pi in Docker Compose. It holds the HA token and every integration (HA now, PiHerder later). The panel never holds an HA token or any other upstream credential.
- **TLS everywhere.**
  - Panel to bridge: the panel pins the issuing root CA (`bridge_ca_file` in `site.local`) and checks the hostname (`bridge_host`). TLS 1.2 or later.
  - Bridge to HA: `wss://` with full certificate and hostname verification. `ha_ca` optionally pins a CA, otherwise the system trust store is used.
  - Plaintext is refused at config load: any `ws://` or `http://` string, and the `ha_allow_plaintext` key, stop the bridge.

## 2. DataSource contract (device)

One seam on the device. The UI only talks to a `DataSource`.

| Method | Meaning |
| --- | --- |
| `subscribe(ids, cb)` | Ask for state of these entity ids. Initial states and later updates arrive through `cb(entity_id, state)`. |
| `call(action_id)` | Run one action by id. Returns `{"ok": true}` or `{"ok": false, "error": ...}`. |
| `status()` | Link and counter health, for example `ok` or `blocked_low_battery`. |

Implementations:

- `BridgeClient` (`firmware/sources/bridge.py`): the production source.
- `FakeSource` (`spikes/sources/fake.py`): host tests and a board with no bridge.
- Direct HA: bench only, behind a build flag, never in a shipped image.

Actions carry only an action id. No entity id, service name, target or service data is ever sent for an action. The bridge resolves the id from its own config.

**Current (main).** `REQUIREMENTS_v1.md` section 3 still describes `call(entity_id, action, data)`. The merged code and this doc use `call(action_id)`; this doc wins. No direct HA source is merged yet. The panel link is request and reply, so `subscribe` returns a snapshot of initial states; pushed updates over the panel link are not wired yet (`BridgeClient.handle_state` exists for that). The base loop in `firmware/` joins Wi-Fi and opens that signed link after the voltage gate. The handheld draws a 3x2 tile grid from `bridge_ids` (`firmware/tiles.py`). Subscribe is still request and reply: the link re-subscribes on a timer and after a successful call. Layout pull from the bridge is not merged. Optional `tile_labels` and `tile_actions` in `site.local` override the subscribe name and the default `toggle_` action id.

## 3. Panel to bridge protocol

Transport: TLS, one JSON object per line, 1024 byte line cap both ways.

### Dev OTA (unsigned)

Homelab stage. No manifest signature yet.

```
{"op": "ota_manifest", "panel_id": "...", "page": 0, "sig": hex(HMAC-SHA256(key, "panel_id|ota_manifest|page"))}
{"op": "ota_chunk", "panel_id": "...", "path": "firmware/main.py", "offset": 0, "sig": hex(HMAC-SHA256(key, "panel_id|ota_chunk|path|offset"))}
```

The manifest is `version` plus a list of `{path, size, sha256}`. The file list is paged so each reply stays inside the 1024 byte line cap. Chunks are base64. The bridge serves from `ota_dir` in the local config. `scripts/build_ota_bundle.py` builds that directory from the repo app files.

### Call

```
{"panel_id": "...", "action_id": "...", "counter": N, "sig": hex(HMAC-SHA256(key, "panel_id|action_id|counter"))}
```

Bridge checks, in order:

1. Fields are well typed (`counter` is an int, not a bool).
2. `panel_id` has a key and a policy. An unknown panel returns `bad_sig` (no oracle for which panels exist).
3. Signature with `hmac.compare_digest`. Failure returns `bad_sig`.
4. `action_id` is on that panel's action allow-list, else `unknown_action`.
5. `counter` is above the last accepted counter for that panel, else `replay`. The last counter per panel is persisted with an atomic replace (write temp, fsync, rename), so a replay after a bridge restart is still refused.

Panel side: the counter store retires a block of 64 counters on boot (`HIGH_WATER_N` / `PERSIST_EVERY`), so a crash between saves can never reuse a counter. A new block is reserved with one atomic write before it is used. The live counter file is replaced in place (`os.replace` on the host, `os.rename` onto the live path on MicroPython). The old file is not deleted first. Below 3.4 V that write is skipped and calls return `blocked_low_battery` instead of risking a torn write. If `local/counter` exists but is not a counter, calls are refused and the mark is not reset to 0.

### Subscribe

```
{"op": "subscribe", "panel_id": "...", "ids": [...], "sig": hex(HMAC-SHA256(key, "panel_id|subscribe|id1,id2,..."))}
```

Signed and checked like a call (same `bad_sig` rules). The panel's id list is only a hint: the bridge filters it against that panel's read allow-list and returns only allowed ids and their states.

### Pairing (G15)

**Target.**

1. The panel has no key and shows the numeric pad. The operator generates a numeric enrollment code on the bridge.
2. The panel enters the code, the bridge mints the per-panel key, and the panel writes it to the reserved key sector with state byte `0xFF` (pending).
3. The panel proves it holds the key by sending HMAC(key, nonce) for a bridge nonce. When the bridge acks, the panel sets the state byte to `0x00` (committed).
4. If no valid proof arrives, the bridge deletes the pending key after 60 s. A panel that boots with a pending key discards it and pairs again.

**Current (main).** A short one-time pairing secret can mint the panel key. The phone form stores `pair_secret` in `site.local`. After Wi-Fi, NTP, and TLS, the panel sends `{"op": "pair", "secret": "<text>"}`. The bridge checks the secret with `hmac.compare_digest`, mints `PHPK1.<panel_id>.<64 hex>`, writes `panel_key_file`, and clears `pair_secret_file`. The panel writes `local/panel.keys` and removes `pair_secret` from `site.local`. Keys can still be provisioned by hand: `local/panel.keys` holds one `PHPK1.<panel_id>.<64 hex>` line per panel, and the device reads the same format from that gitignored key file. The panel counter lives at `local/counter`. `firmware/link.py` loads `site.local` (`wifi_ssid`, `wifi_psk`, `bridge_host`, optional `ntp_host`, `bridge_port`, `bridge_ca_file`, and comma-separated `bridge_ids`), joins Wi-Fi, sets the clock from `ntp_host` (or `pool.ntp.org` when that key is blank), then opens TLS and sends one subscribe. A blank `bridge_ca_file` uses `local/bench-ca.pem`. A blank `bridge_port` uses `8443`. TLS does not start before NTP succeeds. The TLS open uses `getaddrinfo`, `CERT_REQUIRED`, `load_verify_locations(cadata=...)`, and `server_hostname=bridge_host`. There is no insecure fallback. The bridge needs the raw key to verify HMAC, so the "stored only as a hash" wording in `REQUIREMENTS_v1.md` SEC-2 does not fit this protocol and needs a Security decision.

Copy firmware and local files from the repo root, with the board on USB:

```
mpremote mkdir :firmware
mpremote mkdir :firmware/sources
mpremote mkdir :tests
mpremote mkdir :tests/bench
mpremote mkdir :local
mpremote cp main.py :main.py
mpremote cp firmware/__init__.py :firmware/__init__.py
mpremote cp firmware/main.py :firmware/main.py
mpremote cp firmware/config.py :firmware/config.py
mpremote cp firmware/runtime.py :firmware/runtime.py
mpremote cp firmware/status.py :firmware/status.py
mpremote cp firmware/link.py :firmware/link.py
mpremote cp firmware/tiles.py :firmware/tiles.py
mpremote cp firmware/panel.py :firmware/panel.py
mpremote cp firmware/text.py :firmware/text.py
mpremote cp firmware/touch.py :firmware/touch.py
mpremote cp firmware/idle.py :firmware/idle.py
mpremote cp firmware/imu.py :firmware/imu.py
mpremote cp firmware/backlight.py :firmware/backlight.py
mpremote cp firmware/sources/__init__.py :firmware/sources/__init__.py
mpremote cp firmware/sources/base.py :firmware/sources/base.py
mpremote cp firmware/sources/bridge.py :firmware/sources/bridge.py
mpremote cp firmware/sources/counter.py :firmware/sources/counter.py
mpremote cp firmware/sources/hmacutil.py :firmware/sources/hmacutil.py
mpremote cp firmware/sources/keyfile.py :firmware/sources/keyfile.py
mpremote cp firmware/ota.py :firmware/ota.py
mpremote cp firmware/sources/atomic.py :firmware/sources/atomic.py
mpremote cp tests/bench/gauge.py :tests/bench/gauge.py
mpremote cp tests/bench/display_strip.py :tests/bench/display_strip.py
mpremote cp site.local :site.local
mpremote cp local/panel.keys :local/panel.keys
mpremote cp local/bench-ca.pem :local/bench-ca.pem
```

Use the CA path that `bridge_ca_file` names.

## 4. Action ids and allow-lists

Per panel, bridge config holds:

- a **read allow-list** of entity ids, and
- an **action allow-list** mapping `action_id` to exactly one HA service plus target (and fixed parameters).

MVP actions are lights only: `light.toggle`, and `light.turn_on` with a brightness from 0 to 255. The target must be a `light.` entity that is also on the panel's read list. Action ids are unique across panels.

Phase 2 actions (gates, alarm, covers, `fleet.check_updates`, `fleet.patch_all`) are refused at config load until Security has reviewed section 5. The check is in code: sensitive domains and tokens (`lock`, `alarm`, `cover`, `garage`, `pin`, `fleet`, `patch_all`, and more) in an action id, service, target, read id or panel id stop the bridge. A config edit cannot add one.

**Current (main).** Brightness is a fixed value per action id (for example `brightness_example_1` sets 180). There is no slider value on the wire. Allow-lists live in `bridge/config.example.json`, which the image ships and Compose passes as the policy file; see section 8.

## 5. PIN check (phase 2, for Security review)

Not built. Nothing in this section is live, and the bridge refuses every action that would need it.

- **Enforced on the bridge only.** The device is untrusted. A panel or layout cannot turn a PIN off.
- **On the wire.** The PIN entered on the device travels inside the same signed message as the action id and counter: the call gains a `pin` field and the HMAC input becomes `panel_id|action_id|counter|pin`. TLS protects it in transit; the HMAC binds it to that one action and counter, so it cannot be replayed or moved to another action.
- **Storage.** The bridge keeps only a salted slow hash (scrypt or argon2id) in a secret file, owner 10001, mode 600. Never logged.
- **Failures.** Per-panel failure counter with lockout and exponential backoff. Lockouts are logged and alert the operator.
- **Tiers per action**, in bridge config:
  - `none`
  - `pin_grace`: PIN, then a short grace window for the same panel
  - `pin_always`: PIN on every call
- **`fleet.patch_all`** is always `pin_always`, no grace window. The confirm screen shows the node count. The bridge patches one node at a time and stops at the first failure. It excludes the bridge host (by `/etc/machine-id`) and the HA host.
- **PiHerder token** is scoped to read plus apply updates. Nothing else.

**Current (main).** `bridge/identity.py` reads `/etc/machine-id` at start (missing or empty refuses startup) and writes `identity.json` with `fleet.patch_all` under `exclude`. HA host exclusion is not built. `REQUIREMENTS_v1.md` SEC-4 describes a bridge-issued single-use nonce per PIN request; this section uses the per-panel counter instead. Security to pick one.

## 6. Tiles and layout

- **Grid.** Fixed grid sized for 480x320. Tile sizes: `single`, `tall`, `wide`, `large`.
- **Tile types.** Closed set, each with its own renderer.
  - Display only: `sensor`, `weather`, `clock`, `doors`, `homelab`.
  - Action: `light`. Later `cover`, `lock`, `alarm` (phase 2, gated by section 5).
  - `subpage`: opens a folder-like page.
- **Home screen.** About 6 tiles.
- **Display settings.** Idle timeout, screen schedule, placeholders until NTP has synced.
- **Delivery.** Layout lives in bridge config and is served to the panel over the signed channel. The panel caches the last good copy on flash.

**Security condition.**

- Layout is data only and can never grant anything.
- A tile may only reference action ids already on that panel's action allow-list on the bridge.
- The bridge checks the allow-list on every call, whatever the layout says.
- The panel rejects a layout that fails its signature or names an unknown tile type, and keeps its cached copy.

**Not adopted.** On-device web setup page. A blanket "allow actions" switch.

**OTA.** Dev image only, unsigned, harden later. Production images stay BOOTSEL-only (THREAT_MODEL D11). The panel pulls the app bundle over the existing TLS link. The bridge never pushes. The bundle is `main.py`, `firmware/**/*.py`, and the bench modules the loop imports. It never includes `site.local`, `local/`, keys, or counter files.

**Current (main).** The firmware loop draws a 3x2 grid of `light.` and `switch.` tiles from `bridge_ids`. Locks, alarms, and covers stay hidden. The bridge does not serve layout yet. Spike pages in `spikes/ui/pages.py` remain the older pixel-bounds loader.

## 7. Homelab page (read only in MVP)

- **Home tile.** Nodes up / total, plus firing alert count. Colored by the worst state.
- **List page.** 5 rows per page, each with cpu, mem and disk bars.
- **Node detail.** cpu, mem, disk, temp, uptime, pending updates, alerts.
- **Alerts** are read only.
- **Source.** The bridge polls PiHerder and flattens results to summary ids that sit on the read allow-list like any entity. Node names shown on the panel are aliases from local bridge config.

**Current (main).** Not built.

## 8. Bridge config and deploy

**Config.**

- `local/bridge.json` (gitignored): `ha_url` (`wss://ha.example.invalid/api/websocket`), optional `ha_ca`, `tls_cert`, `tls_key`, `ha_token_file`, `panel_key_file`, optional `pair_secret_file` and `pair_panel_id`, `counter_path`, `listen_host`, `listen_port`, optional `ota_dir`.
- Per-panel read and action allow-lists (section 4).

**Secrets.** `ha_token`, `panel.keys` and `tls.key` are Compose file secrets, mounted read-only, owner 10001:10001, mode 600. The bridge refuses to start if a secret file is not mode 600. Secrets are never image layers and never `environment:`.

**Environment.** `bridge/deploy/.env` holds only `BRIDGE_LAN_IP` (for example `192.0.2.20`) and `BRIDGE_PORT`, read by Compose for substitution. No `env_file`. The bridge refuses to start if a secret-named variable is set (prefixes `BRIDGE_`, `HA_`, `HASS_`, `HOMEASSISTANT_`, `PANEL_`, `TLS_` with `TOKEN`, `SECRET`, `KEY`, `PASSWORD`). The error names the variable, never the value.

**Container.** uid 10001, `read_only`, `cap_drop: ALL`, `no-new-privileges`, one LAN port (`BRIDGE_LAN_IP:BRIDGE_PORT` to 8443), named volume `bridge_counters` for counter state, `tmpfs` for `/tmp`, base `python:3.12-slim` pinned by digest. Egress is limited to the HA and PiHerder addresses.

**Current (main).**

- The allow-lists are not in `local/bridge.json`. They are in `bridge/config.example.json`, baked into the image and passed as the second argument in `compose.yaml`. Moving them into `local/` (or a second local file) is open.
- The bridge enforces mode 600 in code but not the 10001 owner; ownership relies on the README steps and the Compose `uid`/`gid`.
- `tls.pem` (the certificate, not secret) is a Compose secret with mode 0644.
- `BRIDGE_LOG_LEVEL` is also allowed in the environment.
- Egress is not enforced by Compose. `bridge/deploy/egress.nft` is an example host firewall (TCP 443 to `192.0.2.10` and `192.0.2.11`) that has to be loaded by hand.

## 9. Power (summary)

- Low-voltage guard: warn ("charge me" plus a chirp) at 3.4 V, shut down to deep sleep at 3.3 V with backlight and Wi-Fi off.
- v0.1 runtime: 31.5 h usable at 20% backlight with Wi-Fi on.
- Deep sleep wakes on the button or a dock-sense change.

**Current (main).** The guard is merged in `firmware/`. Warn at 3.40 V with a chirp, clear at 3.45 V, shutdown at 3.30 V with backlight and Wi-Fi off, then deep sleep (`firmware/config.py`, `firmware/runtime.py`, `tests/bench/gauge.py`). Dock-sense wake from deep sleep is not merged yet. The panel client counter store in `firmware/sources/` refuses new counter blocks below 3.4 V (section 3). Missing or failing bridge config leaves the base loop running. The status page shows the link state on the last line, and `charge me` still wins while the warn flag is set.

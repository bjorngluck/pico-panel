# Architecture

The current contract is [docs/ARCHITECTURE.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/ARCHITECTURE.md).

## Pieces

- **Panel.** Pico 2 W, `framebuf` RGB565, dirty-region redraw into a strip buffer. No full framebuffer.
- **Bridge.** Docker Compose on a LAN host. Holds the HA token and every integration.
- **TLS.** Panel pins the CA and checks the hostname. Bridge to HA uses `wss://` with hostname verification.

## DataSource

The UI talks to a `DataSource`:

- `subscribe(ids, cb)`
- `call(action_id)`
- `status()`

Actions carry only an action id. The bridge resolves the id from its own config.

`BridgeClient` lives under `firmware/sources/`. `FakeSource` stays in `spikes/sources/`. After the voltage gate, `firmware/link.py` joins Wi-Fi and opens the signed bridge link.

## Current gaps

- Pairing is not merged.
- Layout is still device-local (`bridge_ids` plus optional `tile_labels` and `tile_actions`). The bridge does not serve pages yet.
- PIN checks are phase 2 and not built.
- Homelab page is not built.
- Egress is an example nftables file, loaded by hand.

Early design notes stay in `docs/*_v0.md` and `firmware/PLAN_v0.md`.

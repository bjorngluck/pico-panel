# Protocol

Source: [docs/ARCHITECTURE.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/ARCHITECTURE.md).

Transport: TLS, one JSON object per line, 1024 byte line cap both ways.

## Call

```
{"panel_id": "...", "action_id": "...", "counter": N, "sig": hex(HMAC-SHA256(key, "panel_id|action_id|counter"))}
```

Bridge checks, in order:

1. Fields are well typed (`counter` is an int, not a bool).
2. `panel_id` has a key and a policy. An unknown panel returns `bad_sig`.
3. Signature with `hmac.compare_digest`. Failure returns `bad_sig`.
4. `action_id` is on that panel's action allow-list, else `unknown_action`.
5. `counter` is above the last accepted counter for that panel, else `replay`.

The last counter per panel is persisted with an atomic replace. A replay after a bridge restart is still refused.

The panel retires a block of 64 counters on boot, so a crash between saves cannot reuse a counter. The live file is `local/counter`. The replace writes a temp file and puts it in place without deleting the live file first. Below 3.4 V that write is skipped and calls return `blocked_low_battery`. A counter file that exists but is corrupt refuses calls and is not reset to 0.

## Subscribe

```
{"op": "subscribe", "panel_id": "...", "ids": [...], "sig": hex(HMAC-SHA256(key, "panel_id|subscribe|id1,id2,..."))}
```

The panel's id list is only a hint. The bridge filters it against that panel's read allow-list. On the panel, `bridge_ids` in `site.local` is an optional comma-separated list for that subscribe. Each state is `{id, value}` and may also carry `brightness` and `name` when the bridge has them. The tile grid re-subscribes on a timer and after a successful call.

Actions carry only an action id. The bridge resolves the id from its own config.

## Dev OTA

Dev image only, unsigned, harden later. Production images stay BOOTSEL-only.

```
{"op": "ota_manifest", "panel_id": "...", "page": 0, "sig": hex(HMAC-SHA256(key, "panel_id|ota_manifest|page"))}
{"op": "ota_chunk", "panel_id": "...", "path": "firmware/main.py", "offset": 0, "sig": hex(HMAC-SHA256(key, "panel_id|ota_chunk|path|offset"))}
```

The manifest is a version and a list of `{path, size, sha256}`. Pages keep each reply inside the 1024 byte line cap. Chunks are base64. The panel pulls. The bridge serves from `ota_dir`. Bench steps: [Dev OTA bench](ota-dev.md).

## Pairing

The phone form asks for a short pairing secret. The panel stores it in `site.local` as `pair_secret`, then after TLS sends:

```
{"op": "pair", "secret": "<text>"}
```

The bridge checks the secret with `hmac.compare_digest`. A match returns `panel_id` and a minted `PHPK1.<panel_id>.<64 hex>` line. The panel writes `local/panel.keys` and removes `pair_secret` from `site.local`. A missing secret returns `pairing_closed`. A wrong secret returns `invalid_secret`. Keys can still be provisioned by hand in `local/panel.keys`.

The later enrollment-code flow is in `docs/ARCHITECTURE.md` section 3.

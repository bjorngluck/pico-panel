# Config and allow-list

## Local config

`local/bridge.json` is gitignored. Copy `bridge/local.example.json`. It holds:

- `ha_url` (`wss://ha.example.invalid/api/websocket`)
- optional `ha_ca`
- `tls_cert`, `tls_key`
- `ha_token_file`, `panel_key_file`
- optional `pair_secret_file`, optional `pair_panel_id`
- `counter_path`
- `listen_host`, `listen_port`
- optional `ota_dir` (dev-image OTA bundle directory)

Plaintext is refused at config load. Any `ws://` or `http://` string stops the bridge. `ha_allow_plaintext` is not a setting.

## Allow-lists

On current `main`, the read and action allow-lists live in `bridge/config.example.json`. The image ships that file. Compose passes it as the policy file.

Example panel id: `panel-example`. Example entities: `light.example_1`, `light.example_2`, `sensor.example_temp`.

Each action maps one `action_id` to exactly one HA service plus target. MVP actions are lights only. Brightness is a fixed value per action id. There is no slider value on the wire.

The target must be a `light.` entity that is also on the panel's read list. Action ids are unique across panels.

Locks, alarms, covers, PIN actions, and fleet actions are refused at config load. A config edit cannot add one.

Subscribe checks `panel_id` and drops any id that is not on that panel's read allow-list.

Moving the allow-lists into `local/` is still open. See [docs/ARCHITECTURE.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/ARCHITECTURE.md) section 8.

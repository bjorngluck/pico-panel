# Firmware

`firmware/` holds the base panel loop and the signed bridge client. Repo root `main.py` starts it. The panel talks only to the bridge. It does not talk to Home Assistant.

## What runs today

- Voltage gate before display or radio
- ILI9488 tile grid for lights and switches, with a status line for battery, link, OTA, and `charge me`
- Backlight from the light sensor
- Idle dim at 30 s and screen off at 120 s
- Touch and IMU motion wake the idle timer
- Warn at 3.40 V with a chirp
- Shut down at 3.30 V: log, blank, backlight off, Wi-Fi off, deep sleep
- After the voltage gate: Wi-Fi, NTP from `ntp_host` (or `pool.ntp.org` when that key is blank), then TLS and one subscribe

Missing or failing bridge config leaves the base loop running. The last status line shows the link state, and `charge me` still wins while the warn flag is set.

When `site.local` has no real Wi-Fi name and password, boot scans nearby networks, then shows the setup network `pico-panel` and `192.168.4.1`. The phone form asks for Wi-Fi, the bridge host, and a pairing secret. A save writes `site.local`, then resets the panel. After TLS the panel pairs, writes `local/panel.keys`, and drops the secret. Leave the pairing secret blank only when `local/panel.keys` is already on the board. An idle timeout continues the base loop with no link.

## Files on the board

| Path | Role |
| --- | --- |
| `site.local` | `wifi_ssid`, `wifi_psk`, `bridge_host`. Optional `ntp_host` (default `pool.ntp.org`), `bridge_port` (default `8443`), `bridge_ca_file` (default `local/bench-ca.pem`), comma-separated `bridge_ids`, `tile_labels`, and `tile_actions` |
| `local/panel.keys` | One `PHPK1.<panel_id>.<64 hex>` line. Never logged |
| `local/counter` | Panel call counter |
| CA file named by `bridge_ca_file` | Public root or the throwaway bench CA |

Copy `site.local.example` to `site.local` and replace every value that still starts with `<`. Keep `site.local`, `local/panel.keys`, and the CA private key off git. Do not put a Home Assistant token on the board.

## Copy firmware and local files

From the repo root, with the board on USB, `./flash.sh` copies the firmware. Then join `pico-panel` and open `http://192.168.4.1` if the board still needs Wi-Fi. The longer `mpremote` list below is the same copy, plus the private files that `flash.sh` leaves off:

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
mpremote cp firmware/ota.py :firmware/ota.py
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
mpremote cp firmware/sources/atomic.py :firmware/sources/atomic.py
mpremote cp tests/bench/gauge.py :tests/bench/gauge.py
mpremote cp tests/bench/display_strip.py :tests/bench/display_strip.py
mpremote cp site.local :site.local
mpremote cp local/panel.keys :local/panel.keys
mpremote cp local/bench-ca.pem :local/bench-ca.pem
```

Use the CA path that `bridge_ca_file` names. Reset the board after the copy. The root `main.py` starts the loop.

## What is not in this loop yet

- Pairing
- Layout pull from the bridge
- PIN checks
- Signed production OTA (dev-image pull is in [Dev OTA bench](ota-dev.md))

Bench steps for the grid: [Tile UI bench](tiles.md). See [Status and roadmap](status-and-roadmap.md) and [Protocol](protocol.md).

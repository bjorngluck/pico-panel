# Firmware

`firmware/` holds the panel boot, phone setup, TLS client, and ILI9488 drivers. `./flash.sh` copies those files to flash root. The panel talks to the gateway over TLS.

## What runs today

- Boot counts boots, then starts setup when `wifi.json` is missing
- Setup scans Wi-Fi, starts the `pico-panel` access point, and draws the session password on the 480x320 panel
- The phone form saves `wifi.json`. With saved credentials the panel starts Wi-Fi in the background and opens the tile grid at once
- The status bar shows `NoWiFi` until the join finishes, then `WiFi`. `GRID_COLS` and `GRID_ROWS` in `firmware/config.py` can grow the grid
- Tile 1, `Lights`, opens the Home Assistant lights grid from the last cache, then refreshes. Tile 4, `Alarm`, opens the alarm screen. Other home tiles still toggle locally
- The last tile, `Settings`, opens Settings. `Adjust` changes power, brightness, wake, and low-battery values on the panel. `Check for update` fetches `/manifest.json` and `/files/<name>` with `X-Code`. Boot does not install a release
- The backlight is driven to `BL_MAX` during setup
- ISRG Root X1 and ISRG Root X2 verify the gateway certificate

## Files on the board

| Path | Role |
| --- | --- |
| `wifi.json` | SSID, password, gateway URL, and code. Never copied by `flash.sh` |
| `settings.json` | On-panel power and brightness overrides. Never copied by `flash.sh` |
| `lights_cache.json` | Last Lights grid state. Never copied by `flash.sh` |
| `alarm_cache.json` | Last alarm state. Never copied by `flash.sh` |
| `ap.json` | Setup access point password |
| `panel.json` | Optional panel settings |
| `isrgrootx1.pem`, `isrgrootx2.pem` | Public roots |

## Copy firmware

From the repo root, with the board on USB:

```
./flash.sh
```

See [Status and roadmap](status-and-roadmap.md), [Protocol](protocol.md), and [Power profiles](power.md).

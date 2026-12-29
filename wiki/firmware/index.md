# Firmware

`firmware/` holds the panel boot, phone setup, TLS client, and ILI9488 drivers. `./flash.sh` copies those files to flash root. The panel talks to the gateway over TLS.

## What runs today

- Boot counts boots, then starts setup when `wifi.json` is missing
- Setup scans Wi-Fi, starts the `pico-panel` access point, and draws the session password on the 480x320 panel
- The phone form saves `wifi.json`, joins Wi-Fi, and checks `GET /status` with `X-Code`
- After `gateway ok`, the panel stays on Connected and waits for a tap on `Check for update`
- That tap fetches `/manifest.json` and `/files/<name>` with `X-Code`. Boot does not install a release
- The backlight is driven to `BL_MAX` during setup
- ISRG Root X1 and ISRG Root X2 verify the gateway certificate

## Files on the board

| Path | Role |
| --- | --- |
| `wifi.json` | SSID, password, gateway URL, and code. Never copied by `flash.sh` |
| `ap.json` | Setup access point password |
| `panel.json` | Optional panel settings |
| `isrgrootx1.pem`, `isrgrootx2.pem` | Public roots |

## Copy firmware

From the repo root, with the board on USB:

```
./flash.sh
```

See [Status and roadmap](status-and-roadmap.md) and [Protocol](protocol.md).

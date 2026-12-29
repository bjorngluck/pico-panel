# Architecture

Operator pages in this wiki describe the current tree. Engineering history stays in `docs/`.

## Pieces

- **Panel.** Pico 2 W, ILI9488 480x320, strip blits. Setup text is drawn with `firmware/text.py`.
- **Gateway.** Docker Compose HTTPS service. Checks the user code and serves firmware files.
- **TLS.** The panel verifies ISRG Root X1 and ISRG Root X2 and checks the hostname.

## Current loop

1. `boot.py` counts boots, then starts setup when `wifi.json` is missing.
2. Setup scans Wi-Fi, starts the `pico-panel` access point, and draws the session password.
3. The phone form saves `wifi.json`. The panel starts Wi-Fi in the background and opens the tile grid. The status bar shows `NoWiFi` until the join finishes.
4. The tile grid stays up. The last tile, `Settings`, opens Settings. A tap on `Check for update` fetches `/manifest.json` and `/files/<name>` with `X-Code`. Boot does not install a release.
5. `./flash.sh` copies firmware to flash root. It does not copy `wifi.json`, `ap.json`, or `panel.json`.

Early design notes stay in `docs/*_v0.md`.

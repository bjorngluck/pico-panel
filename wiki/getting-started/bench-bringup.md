# Bench bring-up

Phase 0 scripts live in `tests/bench/`. Full run sheet: [tests/bench/README.md](https://github.com/bjorngluck/pico-panel/blob/main/tests/bench/README.md).

## Flash

1. Download the official Pico 2 W UF2 from [micropython.org](https://micropython.org/download/RPI_PICO2_W/).
2. Record the SHA-256 of that file.
3. Hold BOOTSEL, copy the UF2, then use `mpremote`.

Do not flash a vendor UF2 from the Waveshare archive.

## First boot

From the repo root, with the board on USB:

```
./flash.sh
```

`flash.sh` copies the panel firmware. It does not copy `site.local`, `local/`, or key files.

When `site.local` on the board has no real Wi-Fi name and password, the panel boots into setup. It scans nearby networks, then the screen shows the network name `pico-panel`, a session password, `192.168.4.1`, and the found names when they fit.

1. Join the `pico-panel` network with the password on the screen.
2. Open `http://192.168.4.1` in a browser.
3. Pick a scanned Wi-Fi name or type one, enter the Wi-Fi password, the bridge host (or host:port), and the pairing secret. Leave the pairing secret blank only when `local/panel.keys` is already on the board. The panel resets and starts the base loop.

NTP host, bridge port, CA file, and bridge ids are not on that form. A blank `ntp_host` uses `pool.ntp.org`. A blank `bridge_ca_file` uses `local/bench-ca.pem`. A host with no port uses `8443`.

If setup sits idle, the access point turns off and the base loop continues with no link. KEY1 and RESET do not start setup.

## Site file

```
cp site.local.example site.local
```

Replace every value that still starts with `<`. Keep `site.local` out of git. Do not put a Home Assistant token in that file or on the board.

The throwaway bench CA is `local/bench-ca.pem`. `scripts/make_bench_ca.sh` writes it.

## Bring-up order

1. Gauge, docked, then undocked
2. Dock sense
3. Display init plus backlight current steps
4. Touch raw
5. Memory spike

`smoke.py`, `display_strip.py`, and `touch_raw.py` do not join Wi-Fi. Pico USB into the PC powers the board and skews dock current. Gauge, backlight, and battery runs unplug that USB after `main.py` is copied.

The current firmware loop is `main.py` at the repo root. It draws the tile grid when `bridge_ids` is set. It talks only to the bridge. Tile bench steps: [Tile UI bench](../firmware/tiles.md).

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

`flash.sh` copies the panel firmware. It does not copy `wifi.json`, `ap.json`, `panel.json`, or key files.

When `wifi.json` is missing, the panel boots into setup. It scans nearby networks, then the screen shows `Pico Panel WiFi setup`, the network name `pico-panel`, a session password, `192.168.4.1`, the gateway URL, and the found names.

1. Join the `pico-panel` network with the password on the screen.
2. Open `http://192.168.4.1` in a browser.
3. Pick a scanned Wi-Fi name or type one, enter the Wi-Fi password, the gateway URL, and the code. After join the panel checks the gateway over TLS and shows the tile grid, or an error.

If setup sits idle for 3 minutes, the access point turns off.

## Bring-up order

1. Gauge, docked, then undocked
2. Dock sense
3. Display init plus backlight current steps
4. Touch raw
5. Memory spike

`smoke.py`, `display_strip.py`, and `touch_raw.py` do not join Wi-Fi. Pico USB into the PC powers the board and skews dock current. Gauge, backlight, and battery runs unplug that USB after the firmware is copied.

The current firmware is `firmware/main.py`. `./flash.sh` copies it to flash root as `main.py`.

# Bench bring-up

Phase 0 scripts live in `tests/bench/`. Full run sheet: [tests/bench/README.md](https://github.com/bjorngluck/pico-panel/blob/main/tests/bench/README.md).

## Flash

1. Download the official Pico 2 W UF2 from [micropython.org](https://micropython.org/download/RPI_PICO2_W/).
2. Record the SHA-256 of that file.
3. Hold BOOTSEL, copy the UF2, then use `mpremote`.

Do not flash a vendor UF2 from the Waveshare archive.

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

The current firmware loop is `main.py` at the repo root. It draws a status page. It does not talk to Home Assistant.

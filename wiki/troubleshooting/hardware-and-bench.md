# Hardware and bench troubleshooting

Full run sheet: [tests/bench/README.md](https://github.com/bjorngluck/pico-panel/blob/main/tests/bench/README.md).

## Display

After `mpremote run display_strip.py`, expect eight colour bars and a 1 px white border, origin at the top left. Wrong colours or origin are a panel init issue, not a timing failure.

The bench requests 24 MHz and prints the actual baud. A strip median over 20 ms fails. A full screen over 150 ms fails.

The backlight is on by default. Firmware drives GP13 low first at boot.

## Touch

`touch_raw.py` asks for five taps and writes calibration. Touch stays at 2 MHz.

## Gauge and dock

Pico USB into the PC powers the board and skews dock current. Unplug that USB for gauge, backlight, and battery runs.

Dock sense is a digital level on GP27. Expect 10 `docked` lines and 10 `undocked` lines after the baseline.

A missing gauge shows `batt n/a` or `gauge n/a`.

## Charge

Charge from the board micro USB or the dock. Watch the chin bay. Stop if the shelf goes above about 45 C.

If USB_5V at the charger input lands under 4.53 V, charge current folds back. A 5.25 V dock supply is the phase 0 workaround.

## Site file

`site.local` must exist for Wi-Fi bench scripts. Replace every value that still starts with `<`. Host tests that expect a clean tree fail if `site.local` is present in the checkout.

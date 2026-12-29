# Hardware and bench

Display, touch, gauge, and dock sense scripts live in `tests/bench/`. `display_strip.py` and `gauge.py` are copied by `./flash.sh`.

If the setup screen is blank, confirm the backlight is on and that `firmware/text.py` is on the board. Setup draws `Looking for Wi-Fi networks`, then the `pico-panel` credentials.

Host tests that expect a clean tree fail if a local `site.local` is present in the checkout. Keep that file gitignored.

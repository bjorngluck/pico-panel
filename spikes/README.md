# Panel spikes

Throwaway spikes for an architect to choose from. This is not product code.
MicroPython 1.29 on a Pico 2 W, ILI9488 480x320 RGB565. SPI starts at 24 MHz
and falls back to 12 MHz. Display init is `spikes/core/display.py`. Host tests
call that same init with a fake SPI.

The panel sends action ids only. It does not store an upstream token. A
per-panel key lives in `spikes/local/panel.key` (git-ignored) and is never put
on the wire. The host bridge is the only place that maps an action id.

## What each part proves

| Path | Proves |
| --- | --- |
| `core/` | Main loop, dirty-region redraw, touch routing, backlight dim, idle screen-off, KEY1 home |
| `ui/` | Tile contract, 96x60 home button on sub-pages, 28 px home status bar, 4x2 lights grid |
| `sources/` | `subscribe(ids, cb)`, `call(action_id)`, `status()`, HMAC, counter, low-battery save skip |
| `mock_bridge.py` | Default-deny allow list, constant-time HMAC check, replay memory |

## Run on the host

```bash
pytest tests/test_spike_layout.py tests/test_spike_redraw.py tests/test_spike_touch.py tests/test_spike_core.py tests/test_spike_bridge.py tests/test_spike_counter.py tests/test_spike_contract.py tests/test_spike_gitleaks.py -q
python spikes/mock_bridge.py 8765
```

The mock bridge listens on `127.0.0.1` and reads the git-ignored key file.
Config uses host `example.invalid`. Create the key locally. Format:
`PHPK1.<panel_id>.<64 hex chars>`. Do not commit that file.

## Run on the board

Copy `spikes/` onto the Pico 2 W. Do not copy `site.local`, `local/`, logs,
`.uf2`, or `.bin` into git. Write the key on the board at
`spikes/local/panel.key`. Then:

```python
import spikes.core.loop as loop
loop.main()
```

`loop.main()` boots without reading KEY1 (GP2). The pin is armed only after
`start_runtime()`. A short press and the on-screen home button share one
handler: cancel a confirm or PIN prompt, then show home. A long press does
nothing.

Touch uses the 3-point affine in `spikes/calib.json`.

## What to measure

- `INFO redraw_ms` for each tile, and `INFO full_redraw_ms` for a full pass.
- `peak_mem_free` on those lines and on `INFO bridge_call`.
- `INFO rssi` when the radio returns a value.
- The strip buffer is 480x30 RGB565 (28800 bytes, 28.8 KB). A one-tile update
  sends that tile's window and `width * height * 2` bytes.

LVGL stays parked: an RP2350 MicroPython build still has to answer firmware size, heap headroom, and whether a prebuilt UF2 exists.

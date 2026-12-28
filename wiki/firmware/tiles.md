# Tile UI bench

Homelab stage. The handheld draws a 3x2 grid of lights and switches under the status line. Pairing, layout pull, and PIN checks stay later work.

Placeholders only: `bridge.example.invalid`, `light.example_1`, `switch.example_1`, `toggle_example_1`.

## What the panel shows

- Status line on top: battery, then the OTA state or the link state. `charge me` wins while the warn flag is set.
- Tiles for `bridge_ids` that start with `light.` or `switch.`. Locks, alarms, covers, and PIN tiles stay hidden.
- Label from optional `tile_labels` in `site.local`, else the subscribe `name`, else the entity object id.
- On, off, or a brightness number. A pending tap paints amber. A down link greys the last known state.
- Page dots when more than six tiles are configured. Swipe, or tap the left or right edge, to change page.

A tap sends one action id on the existing HMAC call path. The default action id is `toggle_` plus the entity object id, so `light.example_1` calls `toggle_example_1`. Override with optional `tile_actions`. The panel still sends only the action id. The bridge allow-list decides the service.

The current bridge allow-list accepts light toggle and light brightness. A switch tile can show state. A switch tap needs a matching action on that allow-list.

## Site file

Copy `site.local.example` to `site.local`. Keep it off git.

```
bridge_ids=light.example_1,light.example_2,switch.example_1
tile_labels=light.example_1:Lamp,switch.example_1:Fan
tile_actions=light.example_1:toggle_example_1,light.example_2:toggle_example_2
```

`tile_labels` and `tile_actions` are optional. Do not put a Home Assistant token in that file or on the board.

## Bench steps

1. Flash the firmware with `./flash.sh`. Copy `site.local`, `local/panel.keys`, and the CA file named by `bridge_ca_file`.
2. Confirm the bridge read list includes the same placeholder ids, and the action list includes the toggle ids.
3. Reset the board. After Wi-Fi, NTP, and TLS, the status line should read `ok` and the tiles should show the subscribe snapshot.
4. Tap a light tile. The tile should flip at once, then settle on the next subscribe refresh. A refused call or a timeout restores the previous state.
5. Drop the bridge or Wi-Fi. The loop keeps running. Tiles grey and ignore taps. The status line shows the link state.
6. Leave the panel idle. Dim at 30 s, screen off at 120 s. The first touch wakes the screen and does not toggle.
7. At 3.40 V the status line shows `charge me`. A tap that cannot reserve a counter block stays on the previous state (`blocked_low_battery`).

Host tests cannot see the glass. They check layout math, hit testing, toggle revert, dirty-region redraw, and link-down greying:

```
python -m pytest tests/test_tiles.py
```

## Redraw and RAM

The panel still has no full framebuffer. A 480x320 RGB565 frame would be 307200 bytes. Tile paint uses a 16-row band of one tile (about 5 KB at the 3x2 width) plus the 16-row status line (15360 bytes). The existing 480x40 strip (38400 bytes) stays for the empty-cell screen. Only a dirty tile is redrawn. A page change is the full tile-area redraw.

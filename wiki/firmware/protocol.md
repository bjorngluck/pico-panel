# Protocol

After `wifi.json` is saved, the panel starts Wi-Fi in the background and opens the tile grid. Gateway TLS with `X-Code` runs when the user taps `Check for update`. Boot does not fetch a release.

That tap sends `X-Code` on `GET /manifest.json` and `GET /files/<name>`. Those two paths also accept the existing `X-Device` and `X-Signature` HMAC headers. A request with neither credential gets 401. Reports go to `POST /report`. Pairing is `POST /pair`.

The Lights tile sends `X-Code` on `GET /lights` and `POST /lights/<id>/toggle`. A tap posts `{"on": true}` or `{"on": false}`. The gateway then calls Home Assistant `turn_on` or `turn_off` and returns that wanted state without reading the entity again. An empty body still toggles. The panel keeps one TLS session open while the Lights screen is showing, so later taps reuse the connection. The gateway keeps an in-memory cache of the entities in `lights.json`. It fills the cache at startup with one `GET /api/states` call, then follows Home Assistant WebSocket `state_changed` events. If the socket is down it reconnects with backoff and polls REST every 10 s. `GET /lights` is served from the cache. Each light includes `stale` and `age_ms`. `stale` is true when the socket is down and the last refresh is older than 30 s. The panel draws the Lights grid from RAM, or from `lights_cache.json` on flash, then refreshes and redraws only the tiles that changed. On first boot with no cache it draws unknown tiles and does not wait. `lights_cache.json` is written at most once a minute and is left alone by `flash.sh` and Check for update. The Lights screen is a 4x2 grid. Up to seven lights fill slots 0 to 6, with `Back` on slot 7. More than seven lights page six at a time, with `Next` or `Prev` on slot 6 and `Back` on slot 7.

Host timing with a fake Home Assistant that delays each REST call by 50 ms, and a panel fetch delayed by 80 ms:

| Path | Before | After |
| --- | --- | --- |
| Gateway `GET /lights` for 7 lights | 61 ms | 3.5 ms |
| Lights tile tap to grid drawn | 81 ms | 0.3 ms |

Tile 4 opens Alarm. The panel sends `X-Code` on `GET /alarm` and the alarm POST paths. The top bar shows the alarm state. Disarm, Arm, and Stay need a second tap. Panic needs two confirm screens. Details are on the [Alarm](../gateway/alarm.md) page.

The panel never turns certificate verification off.

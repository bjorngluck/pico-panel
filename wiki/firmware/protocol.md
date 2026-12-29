# Protocol

After `wifi.json` is saved, the panel starts Wi-Fi in the background and opens the tile grid. Gateway TLS with `X-Code` runs when the user taps `Check for update`. Boot does not fetch a release.

That tap sends `X-Code` on `GET /manifest.json` and `GET /files/<name>`. Those two paths also accept the existing `X-Device` and `X-Signature` HMAC headers. A request with neither credential gets 401. Reports go to `POST /report`. Pairing is `POST /pair`.

The Lights tile sends `X-Code` on `GET /lights` and `POST /lights/<id>/toggle`. A tap posts `{"on": true}` or `{"on": false}`. The gateway then calls Home Assistant `turn_on` or `turn_off` and returns that wanted state without reading the entity again. An empty body still toggles. The panel keeps one TLS session open while the Lights screen is showing, so later taps reuse the connection. The gateway reads Home Assistant and returns every light in `lights.json`. The Lights screen is a 4x2 grid. Up to seven lights fill slots 0 to 6, with `Back` on slot 7. More than seven lights page six at a time, with `Next` or `Prev` on slot 6 and `Back` on slot 7.

The panel never turns certificate verification off.

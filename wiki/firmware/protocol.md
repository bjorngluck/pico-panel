# Protocol

After `wifi.json` is saved, the panel starts Wi-Fi in the background and opens the tile grid. Gateway TLS with `X-Code` runs when the user taps `Check for update`. Boot does not fetch a release.

That tap sends `X-Code` on `GET /manifest.json` and `GET /files/<name>`. Those two paths also accept the existing `X-Device` and `X-Signature` HMAC headers. A request with neither credential gets 401. Reports go to `POST /report`. Pairing is `POST /pair`.

The Lights tile sends `X-Code` on `GET /lights` and `POST /lights/<id>/toggle`. The gateway reads Home Assistant and returns every light in `lights.json`. Up to five lights fill tiles 1 to 5. More than five lights page four at a time, with `Next` or `Prev` on tile 5 and `Back` on tile 6.

The panel never turns certificate verification off.

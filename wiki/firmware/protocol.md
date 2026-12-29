# Protocol

After Wi-Fi join the panel opens TLS to the gateway URL in `wifi.json`. It sends `X-Code` on `GET /status`. A 200 with `{"ok": true}` is success.

The panel then stays on the Connected screen. Firmware updates start only when the user taps `Check for update`. Boot does not fetch a release.

That tap sends `X-Code` on `GET /manifest.json` and `GET /files/<name>`. Those two paths also accept the existing `X-Device` and `X-Signature` HMAC headers. A request with neither credential gets 401. Reports go to `POST /report`. Pairing is `POST /pair`.

The panel never turns certificate verification off.

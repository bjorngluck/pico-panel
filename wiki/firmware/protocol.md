# Protocol

After Wi-Fi join the panel opens TLS to the gateway URL in `wifi.json`. It sends `X-Code` on `GET /status`. A 200 with `{"ok": true}` is success.

Firmware files are served from `GET /files/<name>`. The signed manifest is `GET /manifest.json`. Reports go to `POST /report`. Pairing is `POST /pair`.

The panel never turns certificate verification off.

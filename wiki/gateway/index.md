# Gateway

The panel talks to this HTTPS service after it joins Wi-Fi. The user code stays in `gateway/deploy/local/code` on the host. The panel stores the same code in `wifi.json` on flash.

`GET /health` is open. `GET /status` checks `X-Code` and returns `{"ok": true}`. `GET /manifest.json` and `GET /files/<name>` accept `X-Code` or the HMAC headers. Unsigned calls get 401. `POST /pair` and `POST /report` are the other endpoints. `GET /lights` and `POST /lights/<id>/toggle` use `X-Code` and the files in `/data/config`. `GET /lights` is served from an in-memory cache filled at startup and kept current over the Home Assistant WebSocket. A toggle body with a bool `on` calls Home Assistant `turn_on` or `turn_off` and returns that state. Alarm paths use the same cache and `X-Code`. See [Alarm](alarm.md). HTTP/1.1 clients may keep the TLS connection open.

- [Publish firmware](publish.md)
- [TLS and secrets](tls-and-secrets.md)
- [Docker deploy](docker-deploy.md)

Source notes: [gateway/README.md](https://github.com/bjorngluck/pico-panel/blob/main/gateway/README.md).

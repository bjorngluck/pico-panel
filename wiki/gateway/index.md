# Gateway

The panel talks to this HTTPS service after it joins Wi-Fi. The user code stays in `gateway/deploy/local/code` on the host. The panel stores the same code in `wifi.json` on flash.

`GET /health` is open. `GET /status` checks `X-Code` and returns `{"ok": true}`. `GET /manifest.json` and `GET /files/<name>` accept `X-Code` or the HMAC headers. Unsigned calls get 401. `POST /pair` and `POST /report` are the other endpoints. `GET /lights` and `POST /lights/<id>/toggle` use `X-Code` and the files in `/data/config`.

- [Publish firmware](publish.md)
- [TLS and secrets](tls-and-secrets.md)
- [Docker deploy](docker-deploy.md)

Source notes: [gateway/README.md](https://github.com/bjorngluck/pico-panel/blob/main/gateway/README.md).

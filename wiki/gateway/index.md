# Gateway

The panel talks to this HTTPS service after it joins Wi-Fi. The user code stays in `gateway/deploy/local/code` on the host. The panel stores the same code in `wifi.json` on flash.

`GET /health` is open. `GET /status` checks `X-Code` and returns `{"ok": true}`. `POST /pair`, `GET /manifest.json`, `GET /files/<name>`, and `POST /report` are the other endpoints.

- [Publish firmware](publish.md)
- [TLS and secrets](tls-and-secrets.md)
- [Docker deploy](docker-deploy.md)

Source notes: [gateway/README.md](https://github.com/bjorngluck/pico-panel/blob/main/gateway/README.md).

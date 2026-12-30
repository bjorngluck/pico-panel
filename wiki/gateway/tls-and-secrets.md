# TLS and secrets

The panel verifies the gateway certificate against ISRG Root X1 and ISRG Root X2. Hostname checks stay on. There is no path that turns verification off.

The certificate files are `gateway/deploy/local/certs/fullchain.pem` and `tls.key`. The user secret is `gateway/deploy/local/code`, mounted at `/data/code`.

Keep these off git:

- `gateway/deploy/.env`
- `gateway/deploy/local/`
- `wifi.json`, `ap.json`, and `panel.json` on the board
- `gateway/deploy/local/config/ha.json` (Home Assistant token)
- `gateway/deploy/local/config/alarm.json` (alarm code)

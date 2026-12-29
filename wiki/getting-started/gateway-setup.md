# Gateway setup

The gateway is the HTTPS service the panel checks after Wi-Fi join. Full notes: [gateway/README.md](https://github.com/bjorngluck/pico-panel/blob/main/gateway/README.md).

```
mkdir -p gateway/deploy/local/certs gateway/deploy/local/releases gateway/deploy/local/logs gateway/deploy/local/config
cp gateway/deploy/.env.example gateway/deploy/.env
# Drop fullchain.pem and tls.key into gateway/deploy/local/certs.
# Write the user secret into gateway/deploy/local/code.
chown 10001:10001 gateway/deploy/local/logs gateway/deploy/local/releases gateway/deploy/local/certs
cd gateway/deploy
docker compose up -d --build
```

`.env` holds `GATEWAY_BIND` and `GATEWAY_PORT`. The example bind is `192.0.2.10`. The default port is `10443`.

The panel form asks for `https://gateway.example.com:10443` and the same code that sits in `gateway/deploy/local/code`.

See [Docker deploy](../gateway/docker-deploy.md) and [TLS and secrets](../gateway/tls-and-secrets.md).

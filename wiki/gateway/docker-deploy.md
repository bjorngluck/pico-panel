# Docker deploy

```
cp gateway/deploy/.env.example gateway/deploy/.env
# edit gateway/deploy/.env
cd gateway/deploy
docker compose up -d --build
```

The Compose project is `pico-panel` and the container is `pico-panel-gateway`. Compose publishes `${GATEWAY_BIND}:${GATEWAY_PORT}`. The example bind is `192.0.2.10`. The default port is `10444`.

Releases live in `gateway/deploy/local/releases`. Logs live in `gateway/deploy/local/logs`. Certificates live in `gateway/deploy/local/certs`. Home Assistant config lives in `gateway/deploy/local/config` and is mounted read-only at `/data/config`. The container runs as uid 10001. Create those folders and `chown 10001:10001` `gateway/deploy/local/releases`, `gateway/deploy/local/logs`, and `gateway/deploy/local/certs` before start.

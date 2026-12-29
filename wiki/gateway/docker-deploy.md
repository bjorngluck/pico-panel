# Docker deploy

```
cp gateway/deploy/.env.example gateway/deploy/.env
# edit gateway/deploy/.env
cd gateway/deploy
docker compose up -d --build
```

Compose publishes `${GATEWAY_BIND}:${GATEWAY_PORT}`. The example bind is `192.0.2.10`. The default port is `10443`.

Releases live in `gateway/deploy/local/releases`. Logs live in `gateway/deploy/local/logs`. The container runs as uid 10001.

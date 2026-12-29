# Gateway troubleshooting

```
cd gateway/deploy
docker compose ps
docker compose logs --tail 50 gateway
```

`GET /health` should return 200. `GET /status` without `X-Code` should return 401. The panel shows Connected only after `/status` accepts the code.

If the container cannot write logs or releases, create `gateway/deploy/local/logs`, `gateway/deploy/local/releases`, and `gateway/deploy/local/certs`, then `chown 10001:10001` those folders before start.

# Gateway

HTTPS update service for one panel. It serves a directory that `publish` wrote, records `POST /report`, and checks the user code.

The certificate is a wildcard (or any other certificate) dropped into `/certs` by something outside this process. This service does not speak ACME. When the cert or key file mtime changes, or the process receives SIGHUP, it reloads the TLS context.

USB flash (`./flash.sh`) is only for an open board, and it does not copy credentials.

Name: `gateway.example.com`. Default listen port: `10444`.

HMAC stays on top of TLS. `GET /manifest.json` and `GET /files/<name>` accept `X-Code` (the same user code as `GET /status`) or `X-Device` plus `X-Signature`. `POST /report` needs `X-Device` and `X-Signature`. Unsigned calls get 401. `GET /health` carries no data. `GET /status` checks `X-Code` and returns `{"ok": true}`. `POST /pair` swaps a one-time code for a key. `GET /lights` and `POST /lights/<id>/toggle` use the same `X-Code` check. A toggle body with a bool `on` calls Home Assistant `turn_on` or `turn_off` and returns that state without a follow-up state read. HTTP/1.1 clients may keep the TLS connection open.

## Layout inside the container

| Mount | Mode | Contents |
| --- | --- | --- |
| `/certs` | read-only | `fullchain.pem` (leaf plus intermediates) and `tls.key`. External automation replaces these to rotate a wildcard. |
| `/releases` | read-write | `publish` output: `manifest.json` and `files/` |
| `/data` | read-write | Pairing codes, the user code, and reports. Each file is mode 600. |
| `/data/config` | read-only | `ha.json`, `lights.json`, and `alarm.json` for Home Assistant. |

Non-secret settings (port, cert paths, log level) come from the environment or from one JSON file (`gateway/config.example.json`). Do not put key material in the environment. The process refuses `GATEWAY_SECRET`, `GATEWAY_TOKEN`, `GATEWAY_PASSWORD`, and `GATEWAY_HMAC_KEY`.

Logs go to stdout.

## Publish and pair

On the host, from a checkout, publish with one command. It writes straight into `gateway/deploy/local/releases`. The running gateway reads that bind mount. A Docker rebuild is not needed.

```
./publish.sh
```

`./publish.sh` runs `python3 tools/gate.py`, then `python3 tools/publish.py`. With no flags, publish uses `--src firmware`, `--dest gateway/deploy/local/releases`, `--key gateway/deploy/local/code`, and `--channel dev`. Explicit flags still override those defaults. Publish refuses a firmware tree that has no passing gate record. There is no skip flag.

The same publish, spelled out:

```
python3 tools/gate.py
python3 tools/publish.py --src firmware --dest gateway/deploy/local/releases --key gateway/deploy/local/code --channel dev
```

Release files are mode 0644 and directories are mode 0755, so the uid 10001 gateway process can read a release the host user wrote. The host user must be able to write `gateway/deploy/local/releases` and read `gateway/deploy/local/code`.

Publish also ships `tests/bench/display_strip.py` and `tests/bench/gauge.py`. The panel posts a pairing code to `/pair` during phone setup, then stores the returned key on flash. `./flash.sh` copies the setup code and the public roots. It does not copy `wifi.json`, `ap.json`, or `panel.json`.

Pair on the host:

```
python3 tools/publish.py pair
```

In Compose, pair can still use the same entrypoint:

```
docker compose run --rm gateway pair
```

`pair` prints a one-time code that expires in 10 minutes. The panel posts that code to `/pair` and stores the returned key. A code that is expired or already used is rejected. Publish counts up from the last published manifest by itself, `--version` is an optional override, and the panel only installs a higher number. Every publish is a full release and includes `boot.py`, `update.py`, `setup_ap.py`, `tlsclient.py`, both root certs, `display_strip.py`, and `gauge.py`. The root certs land at the flash root. `--core` is accepted and changes nothing. `panel.json`, `wifi.json`, `ap.json`, and `*.key` are never published.

## Run

```
mkdir -p gateway/deploy/local/certs gateway/deploy/local/releases gateway/deploy/local/logs gateway/deploy/local/config
cp gateway/deploy/.env.example gateway/deploy/.env
# Drop fullchain.pem and tls.key into gateway/deploy/local/certs.
# Write the user secret into gateway/deploy/local/code.
# chmod 600 the key and the code. chmod 644 the certificate. chown 10001:10001 both cert files.
chown 10001:10001 gateway/deploy/local/logs gateway/deploy/local/releases gateway/deploy/local/certs
cd gateway/deploy
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 gateway
```

`.env` is only for Compose substitution of the bind address and the published port (`192.0.2.10` and `10444` in the example). It is not passed in as an env file. The container still listens on `GATEWAY_PORT` (default 10444).

The container runs as uid 10001, with a read-only root filesystem, `cap_drop: ALL`, and `no-new-privileges`. `/tmp` is a tmpfs. The image is `python:3.12-slim` and has no certificates or keys in its layers.

`GET /health` returns an empty 200. The Compose healthcheck is a loopback probe of that path. The panel never uses that probe and never turns verification off.

## Home Assistant lights

Compose bind-mounts `gateway/deploy/local/config` at `/data/config` read-only. Create that folder before start so Docker does not invent a directory. Missing files return 503 `{"error": "lights not configured"}`. `lights.json` is not capped. The gateway returns every configured light from an in-memory cache. Startup fills the cache with one Home Assistant `GET /api/states` call. A background WebSocket keeps configured entities current. If the socket is down, the gateway reconnects with backoff and polls REST every 10 s. `GET /lights` does not call Home Assistant. Each item includes `stale` and `age_ms`.

Example `gateway/deploy/local/config/ha.json`:

```
{
  "url": "https://ha.example.invalid:8123",
  "token": "replace-with-long-lived-token",
  "verify_tls": true
}
```

Example `gateway/deploy/local/config/lights.json`:

```
[
  {"id": "living", "label": "Living", "entity_id": "light.living_room"},
  {"id": "kitchen", "label": "Kitchen", "entity_id": "light.kitchen"}
]
```

Keep the token off git. Toggle accepts `light`, `switch`, `input_boolean`, and `fan` entities from that list. `POST /lights/<id>/toggle` with `{"on": true}` or `{"on": false}` sets that state. A body without a bool `on` still toggles.

To reload after a cert rotation: replace the files in `gateway/deploy/local/certs` (the mount is the whole directory, so automation can rename into place), or `docker kill -s HUP <container>`.

To stop: `docker compose down`

## Reverse proxy

The process always speaks TLS. A proxy in front of it can forward `gateway.example.com:10444` to the published port, or it can present the same certificate and connect onward to the gateway. Point the panel gateway URL at `https://gateway.example.com:10444`. The panel checks the hostname without the port, against one of the two roots in its protected core (ISRG Root X1, then ISRG Root X2, unless those files have been swapped).

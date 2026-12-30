# Hardening

## Gateway host

- Only the owner is in the `docker` group.
- Secret files mode 600.
- No secrets in Compose `environment:` or in `.env`.
- `gitleaks` before commit. CI scans full history.

## Secrets

- `gateway/deploy/.env`
- `gateway/deploy/local/`
- `wifi.json`, `ap.json`, and `panel.json` on the board
- `gateway/deploy/local/config/ha.json`
- `gateway/deploy/local/config/alarm.json` (alarm code)

## Panel

- Flash only the official Pico 2 W MicroPython UF2, or a later pinned build.
- Record the SHA-256 of every UF2 flashed.
- Keep `wifi.json` and the user code off git.
- Certificate verification is never skipped.

## Repo

Placeholders only: `192.0.2.x`, `gateway.example.com`. No real hostnames, LAN IPs, tokens, or entity names from a real home.

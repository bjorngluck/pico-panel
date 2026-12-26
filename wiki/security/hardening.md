# Hardening

## Bridge host

- Only the owner is in the `docker` group.
- The Home Assistant user for this bridge is not an administrator.
- That user can log in from the local network only.
- A token for that user is refused from outside the LAN.
- Load `bridge/deploy/egress.nft` after replacing the documentation addresses.

## Secrets

- Secret files mode 600, owner 10001.
- No secrets in Compose `environment:` or in `.env`.
- No Home Assistant token on the Pico.
- `gitleaks` before commit. CI scans full history.

## Panel

- Flash only the official Pico 2 W MicroPython UF2, or a later pinned build.
- Record the SHA-256 of every UF2 flashed.
- Keep `site.local` and panel keys off git.
- Production images keep the UART REPL off. Bench images keep it.

## Repo

Placeholders only: `192.0.2.x`, `*.example.invalid`, `light.example_1`. No real hostnames, LAN IPs, tokens, or entity names from a real home.

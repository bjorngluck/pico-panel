# Security policy

## Supported versions

| Version | Support |
|---------|---------|
| `main` | Current tree. Security fixes land here first |

## Reporting a vulnerability

**Please do not open a public GitHub issue for security vulnerabilities.**

Use [GitHub private vulnerability reporting](https://github.com/bjorngluck/pico-panel/security/advisories/new) on [bjorngluck/pico-panel](https://github.com/bjorngluck/pico-panel).

Include:

- Description of the issue and impact
- Steps to reproduce
- Affected commit if known
- Whether you plan a public write-up

## In scope

- Pico firmware under `firmware/`
- HTTPS gateway under `gateway/`
- Docker Compose deploy in `gateway/deploy/`

## Out of scope

- Physical USB flash extraction of an unlocked Pico 2 W. Anyone who can hold the handheld can reach USB, BOOTSEL, and flash. The panel is untrusted.

## No secrets

Do not put secrets in issues, pull requests, logs, or the public tree.

Files that stay off git:

- `wifi.json`, `ap.json`, and `panel.json`
- `gateway/deploy/.env`
- `gateway/deploy/local/`
- `.bin` and `.uf2` flash dumps
- Real LAN IPs and hostnames from a real home

The user code stays in `gateway/deploy/local/code` on the host and in `wifi.json` on the board.

Support for ordinary bugs and setup problems is [GitHub Issues](https://github.com/bjorngluck/pico-panel/issues).

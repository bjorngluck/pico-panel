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
- LAN bridge under `bridge/`
- Docker Compose deploy and the example egress rules in `bridge/deploy/`

## Out of scope

- Physical USB flash extraction of an unlocked Pico 2 W. Anyone who can hold the handheld can reach USB, BOOTSEL, and flash. The panel is untrusted.

## No secrets

Do not put secrets in issues, pull requests, logs, or the public tree.

Files that stay off git:

- `site.local`
- `bridge/deploy/.env`
- `local/bridge.json`
- `local/ha_token`
- `local/panel.keys`
- `local/tls.key`
- `local/tls.pem`
- `.bin` and `.uf2` flash dumps
- Real LAN IPs, hostnames, and Home Assistant entity names from a real home

The Home Assistant token stays on the bridge, never on the Pico. The panel holds only its own revocable panel key.

Support for ordinary bugs and setup problems is [GitHub Issues](https://github.com/bjorngluck/pico-panel/issues).

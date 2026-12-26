# Security policy

## Supported versions

| Version | Support |
|---------|---------|
| `main` | Current tree. Security fixes land here first |

## Reporting a vulnerability

**Please do not open a public GitHub issue for security vulnerabilities.**

Instead:

1. Use [GitHub private vulnerability reporting](https://github.com/bjorngluck/pico-panel/security/advisories/new) on [bjorngluck/pico-panel](https://github.com/bjorngluck/pico-panel), **or**
2. Email the maintainer via the address listed on [github.com/bjorngluck](https://github.com/bjorngluck).

Include:

- Description of the issue and impact
- Steps to reproduce
- Affected commit if known
- Whether you plan a public write-up

## What stays off the public tree

- `site.local`
- `bridge/deploy/.env`
- `local/bridge.json`
- `local/ha_token`
- `local/panel.keys`
- `local/tls.key`
- `local/tls.pem`
- `.bin` and `.uf2` flash dumps
- Real LAN IPs and hostnames

The panel is untrusted. Anyone who can hold the handheld can reach USB, BOOTSEL, and flash. The Home Assistant token stays on the bridge, never on the Pico. The panel holds only its own revocable panel key.

Support for ordinary bugs and setup problems is [GitHub Issues](https://github.com/bjorngluck/pico-panel/issues).

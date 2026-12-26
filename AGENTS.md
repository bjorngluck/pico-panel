# Agent notes

These notes are for coding agents working in this repository. Operator setup stays in [CONTRIBUTING.md](CONTRIBUTING.md), [README.md](README.md), and [bridge/README.md](bridge/README.md).

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) before changing the panel, the bridge, or the protocol. [SECURITY.md](SECURITY.md) lists what stays off the public tree.

## Public-repo hygiene

Anything committed here is public. Use generic names in code, tests, docs, and commit messages.

- Hosts: `bridge.example.invalid`, `ha.example.invalid`, and other `*.example.invalid` names.
- Addresses: `192.0.2.10` and other RFC 5737 documentation addresses in `192.0.2.x`.
- Do not use real hostnames, LAN IPs, tokens, or personal paths.
- The Home Assistant token stays on the bridge. Never put it on the Pico or in a committed file.
- Do not add em dashes in new prose. Use a period, a comma, or parentheses.

## Checks before a commit

```
python -m pytest tests
sh scripts/check_no_dupterm.sh
gitleaks detect --config .gitleaks.toml
```

# Agent notes

These notes are for coding agents working in this repository. Operator setup stays in [CONTRIBUTING.md](CONTRIBUTING.md), [README.md](README.md), and the [wiki](https://pico-panel-docs.hacknow.info/).

Read [wiki/developers/architecture.md](wiki/developers/architecture.md) before changing the panel, the gateway, or the protocol. [SECURITY.md](SECURITY.md) lists what stays off the public tree.

## Public-repo hygiene

Anything committed here is public. Use generic names in code, tests, docs, and commit messages.

- Hosts: `gateway.example.com` and other `*.example.com` names.
- Addresses: `192.0.2.10` and other RFC 5737 documentation addresses in `192.0.2.x`.
- The published wiki is `pico-panel-docs.hacknow.info`.
- Do not use real hostnames, LAN IPs, tokens, or personal paths.
- Keep the user code and Wi-Fi password out of committed files.
- Do not add `os.dupterm` in `firmware/`.
- Do not track `.bin`, `.uf2`, or `dumps/` paths.
- Do not add em dashes in new prose. Use a period, a comma, or parentheses.

## Checks before a commit

```
python -m pytest tests
sh scripts/check_no_dupterm.sh
gitleaks detect --config .gitleaks.toml
mkdocs build --strict
```

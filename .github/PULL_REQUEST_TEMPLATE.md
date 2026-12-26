## What changed and why

## Related issue

Link the related issue if there is one.

## How it was tested

- [ ] `python -m pytest tests`
- [ ] `sh scripts/check_no_dupterm.sh`
- [ ] `gitleaks detect --config .gitleaks.toml`
- [ ] `mkdocs build --strict` if wiki or MkDocs files changed

## Docs

Does this need an operator docs update?

- [ ] Wiki updated, or no docs change is needed

## Security

- [ ] The diff has no Wi-Fi, Home Assistant, panel, or TLS secrets
- [ ] The diff has no real LAN IPs, hostnames, or Home Assistant entity names from a real home
- [ ] Example addresses stay in `192.0.2.x` and example hosts stay in `*.example.invalid`

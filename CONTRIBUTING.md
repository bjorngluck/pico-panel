# Contributing to Pico Panel

Thanks for your interest in Pico Panel. The project is maintained by **Björn Glück** as the primary owner and approver. Contributions are welcome now that it is open source.

## How collaboration works

| You can | Maintainer |
|---------|------------|
| Open **Issues** (bugs, features, questions, support) | Triages, labels, prioritizes |
| Discuss in Issues / Discussions | Decides roadmap fit |
| Open **Pull Requests** | Reviews, requests changes, merges or closes |
| Fork and experiment | Fully encouraged under [MIT License](LICENSE) |

**Only the maintainer merges to `main`**. Opening a PR is a proposal.

## License

All contributions are offered under the **[MIT License](LICENSE)**. By submitting a PR you confirm you have the right to contribute the code and agree it may be distributed under the MIT license.

## Getting started

- Read the [README](README.md), the [wiki](https://pico-panel-docs.hacknow.info/), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [SECURITY.md](SECURITY.md).
- Bridge setup lives in [bridge/README.md](bridge/README.md). Case source lives in [hardware/case/README.md](hardware/case/README.md).
- Look for issues tagged `good first issue` or `help wanted`.

## Branch and pull request workflow

1. Fork the repo and create a branch from `main`.
2. Prefer small, focused PRs.
3. Include a clear description of what and why. Link related issues.
4. Update tests and documentation where relevant. Update the matching wiki page for a user-visible change.
5. Run the checks below.
6. Be responsive to review comments.

## Running checks

Install the pinned host-test dependencies, then run the host tests and the firmware console check:

```
python -m pip install -r requirements-dev.txt
python -m pytest tests
sh scripts/check_no_dupterm.sh
gitleaks detect --config .gitleaks.toml
```

Host tests check bridge behavior, protocol rules, and the current firmware loop on the host. They cannot see whether the glass painted a tile.

Install the pre-commit hook so gitleaks runs before each commit:

```
pre-commit install
```

That uses `.pre-commit-config.yaml` and runs `gitleaks` through `scripts/gitleaks-hook.sh`.

Docs build:

```
python -m pip install -r requirements-docs.txt
mkdocs build --strict
```

## Placeholders only

Committed examples use RFC 5737 addresses (`192.0.2.x`) and RFC 2606 names (`*.example.invalid`). Do not commit real hostnames, LAN IPs, tokens, or Home Assistant entity names from a real home.

| Do | Don't |
|----|--------|
| Update the matching wiki page when a user-visible contract changes | Leave a public behavior change undocumented |
| Prefer the same PR as the code | Put live hostnames, addresses, or secrets in docs |
| Keep example hosts as `bridge.example.invalid` and addresses as `192.0.2.x` | Commit `site.local`, tokens, panel keys, or TLS keys |

## Documentation

Operator docs live in **`wiki/`** (MkDocs, published at [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/)). Engineering notes live in **`docs/`**. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) is the current contract. Files named `*_v0.md` and the trees under `spikes/` are early design notes and throwaway spikes.

Full wiki edit flow: [wiki/developers/contributing-docs.md](wiki/developers/contributing-docs.md).

## Issues

Support goes through [GitHub Issues](https://github.com/bjorngluck/pico-panel/issues).

**Good issues include:**
- Clear title and description
- Expected vs actual behavior
- Commit or branch
- Steps to reproduce
- Relevant logs with secrets removed (Wi-Fi password, HA token, panel keys, TLS key, real IPs, hostnames, and real entity names)

Security issues: see [SECURITY.md](SECURITY.md). Do not open a public issue for a vulnerability.

Feature requests are welcome and will be considered against the current panel and bridge.

Questions can also go to [GitHub Discussions](https://github.com/bjorngluck/pico-panel/discussions).

## Pull requests

### What we look for

- Fits the panel: untrusted device, Home Assistant token on the bridge, TLS, allow-lists
- Clean code, updated docs, and no secrets
- No real LAN IPs, hostnames, tokens, entity names, or personal paths in the diff

## Questions and community

Open an [Issue](https://github.com/bjorngluck/pico-panel/issues) for support, or use [Discussions](https://github.com/bjorngluck/pico-panel/discussions).

If you want to fund development: [GitHub Sponsors](https://github.com/sponsors/bjorngluck) or [Buy me a coffee](https://www.buymeacoffee.com/bjorngluck). Wiki: [Support the project](https://pico-panel-docs.hacknow.info/support/).

Thank you for helping make Pico Panel better.

# Testing

```
python -m pip install -r requirements-dev.txt
python -m pytest tests
sh scripts/check_no_dupterm.sh
gitleaks detect --config .gitleaks.toml
```

Host tests check bridge behavior, protocol rules, and the current firmware loop on the host. They cannot see whether the glass painted a tile.

`scripts/check_no_dupterm.sh` fails if `firmware/` mentions the interactive console attach helper.

Docs:

```
python -m pip install -r requirements-docs.txt
mkdocs build --strict
```

Bench scripts run on the board. See [Bench bring-up](../getting-started/bench-bringup.md).

A local `site.local` can fail `tests/bench/test_phase0.py`, which asserts that file is absent. Keep `site.local` gitignored and move it aside for that host run if needed.

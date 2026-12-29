# Testing

```
python -m pip install -r requirements-dev.txt
python -m pytest tests
sh scripts/check_no_dupterm.sh
gitleaks detect --config .gitleaks.toml
```

Host tests check setup, flash, the gateway, and the bench scripts on the host. They cannot see whether the glass painted a line.

`scripts/check_no_dupterm.sh` fails if `firmware/` mentions the interactive console attach helper.

Docs:

```
python -m pip install -r requirements-docs.txt
mkdocs build --strict
```

Bench scripts run on the board. See [Bench bring-up](../getting-started/bench-bringup.md).

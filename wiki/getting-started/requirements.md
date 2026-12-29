# Requirements

## Panel

- Raspberry Pi Pico 2 W
- Official MicroPython UF2 for the Pico 2 W
- Waveshare Pico-Eval-Board, 3.5 inch 480x320 ILI9488, XPT2046 resistive touch
- Protected 1S LiPo, MAX17048 gauge, magnetic pogo dock

Parts list: [Bill of materials](../hardware/bom.md). Safety: [Safety](../hardware/safety.md).

## Host tools

| Tool | Why |
|------|-----|
| Python 3.12 | Host tests and the gateway image |
| Docker | Run the gateway |
| OpenSCAD | Export the case STLs |
| `mpremote` | Copy bench scripts to the board |
| `gitleaks` and `pre-commit` | Local secret checks |

## Repo checkout

```
git clone https://github.com/bjorngluck/pico-panel.git
cd pico-panel
```

Host tests:

```
python3 -m pip install -r requirements-dev.txt
python3 -m pytest tests
sh scripts/check_no_dupterm.sh
```

Use `python3` if `python` is not on your PATH.

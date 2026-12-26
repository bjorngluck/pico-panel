# Pico Panel

**DIY smart-home touch panel. The Pico talks only to a local bridge, and the Home Assistant token stays on that bridge.**

![Pico Panel handheld seated in the desk dock, front three-quarter view](hardware/case/png/dock_with_handheld.png)

[![CI](https://github.com/bjorngluck/pico-panel/actions/workflows/host-tests.yml/badge.svg)](https://github.com/bjorngluck/pico-panel/actions/workflows/host-tests.yml)
[![Docs](https://img.shields.io/badge/docs-wiki-red.svg)](https://pico-panel-docs.hacknow.info/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![MicroPython](https://img.shields.io/badge/MicroPython-blue.svg)](https://micropython.org/download/RPI_PICO2_W/)
[![GitHub stars](https://img.shields.io/github/stars/bjorngluck/pico-panel?style=flat&label=Stars)](https://github.com/bjorngluck/pico-panel)
[![Discussions](https://img.shields.io/badge/Discussions-github-blue.svg)](https://github.com/bjorngluck/pico-panel/discussions)
[![Issues](https://img.shields.io/badge/Issues-support-orange.svg)](https://github.com/bjorngluck/pico-panel/issues)
[![Sponsor](https://img.shields.io/badge/Sponsor-%231EAEDB?logo=githubsponsors&logoColor=fff&style=flat)](https://github.com/sponsors/bjorngluck)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-ffdd00?logo=buymeacoffee&logoColor=black&style=flat)](https://www.buymeacoffee.com/bjorngluck)

### Why Pico Panel?

A wall tablet or a phone can show Home Assistant. A dedicated panel should sit on the desk, show a few tiles, and stay a small MicroPython image. Layout policy, allow-lists, and every upstream credential belong on a computer you control. The handheld stays a Raspberry Pi Pico 2 W on a Waveshare Pico-Eval-Board.

### Key features

- 3.5 inch 480x320 touch panel on a Pico 2 W
- Desk dock with a lift-out handheld and a 1S LiPo
- Bridge service in Docker Compose: Home Assistant first, PiHerder later
- TLS on the panel-to-bridge link and on the bridge-to-HA link
- Per-panel HMAC keys, counters, and allow-lists
- MVP actions limited to lights
- Host tests for the bridge, protocol, and current firmware loop

### Current status

Hardware, dock and case source, the bridge MVP, and the architecture contracts are in place. The base panel loop in `firmware/` shows a status page, idle dim, and a cell-voltage guard. Tile UI, pairing, and the signed panel-to-bridge client are next. Early UI and protocol work lives under `spikes/`. Design history lives in `docs/*_v0.md`.

### Security model

The panel is untrusted. Anyone who can hold it can reach USB, BOOTSEL, and flash.

- The bridge stays on the LAN.
- Panel-to-bridge TLS pins the CA and checks the hostname.
- Calls use HMAC-SHA256 and a default-deny allow-list.
- The Home Assistant token stays on the bridge, never on the Pico.
- Real Wi-Fi, host, token, and entity values stay in gitignored local files.

See [SECURITY.md](SECURITY.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### Hardware

- Waveshare Pico-Eval-Board, 3.5 inch 480x320 ILI9488, XPT2046 resistive touch
- Raspberry Pi Pico 2 W
- Desk dock and handheld case (OpenSCAD source in `hardware/case/` and `hardware/dock/`)
- 1S LiPo, MAX17048 fuel gauge, magnetic pogo dock

![Pico Panel handheld closed view](hardware/case/png/handheld_closed.png)

![Pico Panel exploded assembly](hardware/case/png/exploded_panel.png)

Case notes, print settings, and renders: [hardware/case/README.md](hardware/case/README.md). Pin map: [docs/HW_NOTES.md](docs/HW_NOTES.md).

**Battery safety.** Use a protected 1S LiPo. The ETA6096 charger is set for about 1 A. Charge only between 0 C and 45 C, and never charge unattended. Keep the cell unplugged while wiring. Verify JST polarity with a meter before the first connection, and never short the leads. The board has no cell protection and no thermistor.

### Quick start

See the full **[Getting started guide](https://pico-panel-docs.hacknow.info/getting-started/)**.

Run the host tests:

```
python -m pip install -r requirements-dev.txt
python -m pytest tests
sh scripts/check_no_dupterm.sh
```

Start the bridge from a checkout. Details are in [bridge/README.md](bridge/README.md):

```
mkdir -p local
cp bridge/local.example.json local/bridge.json
# Write the HA token, panel keys, TLS key, and certificate into
# local/ha_token, local/panel.keys, local/tls.key, and local/tls.pem.
cp bridge/deploy/.env.example bridge/deploy/.env
# edit bridge/deploy/.env
cd bridge/deploy
docker compose up -d --build
```

Placeholders only in this tree: `bridge.example.invalid`, `ha.example.invalid`, `192.0.2.x`, `light.example_1`. Copy `site.local.example` to `site.local` for bench values. Keep `site.local`, `local/`, tokens, and keys out of git.

### Layout

Current tree:

- `bridge/`: bridge service and Docker Compose deploy
- `firmware/`: base panel loop (status page, idle, voltage guard)
- `hardware/case/` and `hardware/dock/`: OpenSCAD case and dock source
- `docs/ARCHITECTURE.md`: current panel, bridge, and protocol contracts
- `docs/HW_NOTES.md`: pin map to build to
- `tests/`: host tests and bench scripts
- `wiki/`: public docs, published at [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/)

Early design notes and spikes:

- `spikes/`: throwaway panel UI and protocol spikes
- `docs/REQUIREMENTS_v0.md`, `docs/REQUIREMENTS_v1.md`, `docs/THREAT_MODEL_v0.md`, `docs/HW_NOTES_v0.md`, `firmware/PLAN_v0.md`

Vendor wiki pages, drawings, and demo code are downloaded from the vendor. See [research/SOURCES.md](research/SOURCES.md).

### Prerequisites

- Python 3.12
- Docker, to run the bridge
- OpenSCAD, to export the case STLs
- MicroPython on a Raspberry Pi Pico 2 W, for bench bring-up
- `gitleaks` and `pre-commit`, for local secret checks

### Docs

Full docs and wiki: [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/)

- Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Bridge: [bridge/README.md](bridge/README.md)
- Case: [hardware/case/README.md](hardware/case/README.md)
- Pin map: [docs/HW_NOTES.md](docs/HW_NOTES.md)
- Security policy: [SECURITY.md](SECURITY.md)
- Coding agents: [AGENTS.md](AGENTS.md)

### Contributing

Pico Panel is open source under the MIT license. Contributions, issues, feature ideas, and PRs are welcome.

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

Support is through [GitHub Issues](https://github.com/bjorngluck/pico-panel/issues). Questions and setups can also go to [GitHub Discussions](https://github.com/bjorngluck/pico-panel/discussions).

If you find Pico Panel useful, consider [sponsoring the project](https://github.com/sponsors/bjorngluck) or [buying me a coffee](https://www.buymeacoffee.com/bjorngluck).

[![GitHub Sponsors](https://img.shields.io/badge/Sponsor-%231EAEDB?logo=githubsponsors&logoColor=fff&style=for-the-badge)](https://github.com/sponsors/bjorngluck)
&nbsp;
[![Buy me a coffee](https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=%E2%98%95&slug=bjorngluck&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff)](https://www.buymeacoffee.com/bjorngluck)

### License

MIT. See [LICENSE](LICENSE).

---

**Repository:** [github.com/bjorngluck/pico-panel](https://github.com/bjorngluck/pico-panel)

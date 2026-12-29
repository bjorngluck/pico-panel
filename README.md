# Pico Panel

**DIY touch panel. First boot starts a phone Wi-Fi form, then the Pico checks a local HTTPS gateway.**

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

A dedicated panel should sit on the desk and stay a small MicroPython image. The handheld is a Raspberry Pi Pico 2 W on a Waveshare Pico-Eval-Board. Wi-Fi, the gateway URL, and the user code are entered from a phone. The gateway stays on a computer you control.

### Key features

- 3.5 inch 480x320 touch panel on a Pico 2 W
- Desk dock with a lift-out handheld and a 1S LiPo
- Phone Wi-Fi setup on the `pico-panel` access point
- TLS gateway check with `X-Code` on `GET /status`
- On-screen `Check for update` tap. Boot does not install a release
- USB flash that copies firmware and no credentials
- Host tests for setup, flash, the gateway, and the bench scripts

### Current status

Hardware, dock and case source, firmware onboarding, and the HTTPS gateway are in place. `./flash.sh` copies the panel files to flash root. Design history lives in `docs/*_v0.md`.

### Security model

The panel is untrusted. Anyone who can hold it can reach USB, BOOTSEL, and flash.

- The gateway stays on the LAN.
- The panel verifies ISRG Root X1 and ISRG Root X2 and checks the hostname.
- `GET /status` requires the user code.
- Real Wi-Fi, host, and code values stay in gitignored local files.

See [SECURITY.md](SECURITY.md).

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

Start the gateway from a checkout. Details are in [gateway/README.md](gateway/README.md):

```
mkdir -p gateway/deploy/local/certs gateway/deploy/local/releases gateway/deploy/local/logs
cp gateway/deploy/.env.example gateway/deploy/.env
# Drop fullchain.pem and tls.key into gateway/deploy/local/certs.
# Write the user secret into gateway/deploy/local/code.
cd gateway/deploy
docker compose up -d --build
```

Placeholders only in this tree: `gateway.example.com`, `192.0.2.10`. Keep `wifi.json`, `gateway/deploy/.env`, `gateway/deploy/local/`, tokens, and keys out of git.

Copy firmware to the board:

```
./flash.sh
```

When `wifi.json` is missing, join `pico-panel` and open `http://192.168.4.1`.

### Layout

Current tree:

- `gateway/`: HTTPS gateway and Docker Compose deploy
- `firmware/`: boot, phone setup, TLS, and ILI9488 drivers
- `hardware/case/` and `hardware/dock/`: OpenSCAD case and dock source
- `docs/HW_NOTES.md`: pin map to build to
- `tests/`: host tests and bench scripts
- `wiki/`: public docs, published at [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/)

Vendor wiki pages, drawings, and demo code are downloaded from the vendor. See [research/SOURCES.md](research/SOURCES.md).

### Prerequisites

- Python 3.12
- Docker, to run the gateway
- OpenSCAD, to export the case STLs
- MicroPython on a Raspberry Pi Pico 2 W, for bench bring-up
- `gitleaks` and `pre-commit`, for local secret checks

### Docs

Full docs and wiki: [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/)

- Gateway: [gateway/README.md](gateway/README.md)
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

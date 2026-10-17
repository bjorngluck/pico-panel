# Pico Panel (working name)
Private working repo. Touch UI for a smart home on a Waveshare Pico-Eval-Board with a Raspberry Pi Pico 2 W (MicroPython), talking to a bridge service (Home Assistant first, later PiHerder and Grafana).

- `docs/`: `REQUIREMENTS_v1.md` (source of truth, rev 7), `THREAT_MODEL_v0.md`, `HW_NOTES_v0.md`, `REQUIREMENTS_v0.md` (history).
- `firmware/`: device code, frozen build config, `PLAN_v0.md`.
- `bridge/`: bridge service and plugins.
- `hardware/`: OpenSCAD case and dock source (STL and STEP exports go on tagged releases, not in git).
- `tests/`: bench tests (DK3, RS1 and the rest).
- `research/`: board notes and vendor demo code (private repo only).

Written as if public: placeholders only. Real host, CA pin and Wi-Fi go in the gitignored `site.local`. gitleaks runs as a pre-commit hook. A public repo later starts from a fresh, reviewed snapshot, never from this history.

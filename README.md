# Pico Panel (working name)
Private working repo. Touch UI for a smart home on a Waveshare Pico-Eval-Board with a Raspberry Pi Pico 2 W (MicroPython), talking to a bridge service (Home Assistant first, later PiHerder and Grafana).

- `docs/`: `REQUIREMENTS_v1.md` (source of truth, rev 8), `THREAT_MODEL_v0.md`, `HW_NOTES_v0.md` (rev 8), `REQUIREMENTS_v0.md` (history).
- `firmware/`: device code, frozen build config, `PLAN_v0.md`.
- `bridge/`: bridge service and plugins.
- `hardware/`: OpenSCAD case and dock source (STL and STEP exports go on tagged releases, not in git).
- `tests/`: bench tests (DK3, RS1 and the rest).
- `research/`: board notes and vendor demo code (private repo only).

Written as if public: placeholders only. Real host, CA pin and Wi-Fi go in the gitignored `site.local` (copy `site.local.example`). The throwaway bench CA is `local/bench-ca.pem` (gitignored). gitleaks runs as a pre-commit hook, and that hook also refuses any tracked `*.bin` or `dumps/` path. A public repo later starts from a fresh, reviewed snapshot, never from this history.

The committed `.gitleaks.toml` keeps home-domain rules generic. A gitignored `.gitleaks.local.toml` extends that config with the real suffix (`[extend] path = ".gitleaks.toml"`, plus one rule for the suffix). The pre-commit hook uses `.gitleaks.local.toml` when that file is present, and `.gitleaks.toml` otherwise.

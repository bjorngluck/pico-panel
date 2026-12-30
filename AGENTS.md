# Agent notes

Hard rules for coding agents in this repository. Conventions live in [CONVENTIONS.md](CONVENTIONS.md). Operator setup stays in [CONTRIBUTING.md](CONTRIBUTING.md) and the wiki.

## HARD RULES

- Gateway port is 10444. 10443 belongs to Pi Reader. Never change it.
- Compose project is `pico-panel`. Never run or document a docker compose command that can touch another project or container (Pi Reader runs on the same host).
- Work in `~/git/pico-panel` and confirm `git remote -v` is bjorngluck/pico-panel before any commit.
- One working branch for iteration. Do not open a new PR per fix. Merge to main only after it works on hardware. The owner merges. Never delete branches without the owner's yes.
- OTA publish is exactly: `cd ~/git/pico-panel && python3 tools/gate.py && python3 tools/publish.py --src firmware --dest gateway/deploy/local/releases --key gateway/deploy/local/code --channel dev`. No docker for publishing.
- OTA pulls are human-triggered only (Check for update). Never on boot.
- Onboarding, flash, publish and gateway follow Pi Reader like-for-like. Do not invent a different flow.
- KEY1 (GP2) and RESET have no boot-time action.
- No real hostnames, IPs, tokens, SSIDs or domains in code or docs. Use example.com / example.invalid / 192.0.2.x.
- Never use em dashes.
- Run `python3 tools/gate.py` before every commit.

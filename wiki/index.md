# Pico Panel documentation

**DIY touch panel.** The Pico joins Wi-Fi through a phone form, then checks a local HTTPS gateway.

<div class="ph-home-cta" markdown="1">
<div class="ph-home-cta__demo" markdown="1">

!!! tip "Support"
    Bugs, setup failures, and feature requests go to **GitHub Issues**.

    - **Issues:** [github.com/bjorngluck/pico-panel/issues](https://github.com/bjorngluck/pico-panel/issues)
    - **Discussions:** [Welcome thread](https://github.com/bjorngluck/pico-panel/discussions/23) and [all topics](https://github.com/bjorngluck/pico-panel/discussions)
    - **Security:** [SECURITY.md](https://github.com/bjorngluck/pico-panel/blob/main/SECURITY.md)

</div>
<div class="ph-home-cta__actions" markdown="1">

**On GitHub**

Star the project, join the discussion, or open an issue.

<p class="ph-cta-buttons" markdown="0"><a class="ph-btn ph-btn--star" href="https://github.com/bjorngluck/pico-panel">Star on GitHub <img alt="GitHub stars" src="https://img.shields.io/github/stars/bjorngluck/pico-panel?style=flat&amp;label=Stars&amp;labelColor=ffffff&amp;color=e60012"></a> <a class="ph-btn ph-btn--talk" href="https://github.com/bjorngluck/pico-panel/discussions">Join the discussion</a> <a class="ph-btn ph-btn--issue" href="https://github.com/bjorngluck/pico-panel/issues">Open an issue</a></p>

</div>
</div>

<figure class="ph-hero-logo" markdown>
  ![Pico Panel handheld seated in the desk dock, front three-quarter view](assets/dock_with_handheld.png)
</figure>

<p>
<a href="https://github.com/bjorngluck/pico-panel/blob/main/LICENSE"><img alt="License MIT" src="https://img.shields.io/badge/License-MIT-blue.svg"></a>
<a href="https://pico-panel-docs.hacknow.info/"><img alt="Docs wiki" src="https://img.shields.io/badge/docs-wiki-red.svg"></a>
<a href="https://github.com/bjorngluck/pico-panel/discussions"><img alt="Discussions" src="https://img.shields.io/badge/Discussions-github-blue.svg"></a>
<a href="https://github.com/bjorngluck/pico-panel/issues"><img alt="Issues support" src="https://img.shields.io/badge/Issues-support-orange.svg"></a>
</p>

## Status

| | |
|---|---|
| **Tree** | Hardware, dock and case source, firmware onboarding, and the HTTPS gateway are in place. |
| **Firmware** | `firmware/` holds phone Wi-Fi setup, TLS, and the ILI9488 drivers. `./flash.sh` copies those files to flash root. |
| **Source** | [github.com/bjorngluck/pico-panel](https://github.com/bjorngluck/pico-panel) |
| **Docs (this site)** | [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/) |
| **Support** | [GitHub Issues](https://github.com/bjorngluck/pico-panel/issues) |
| **Forum** | [GitHub Discussions](https://github.com/bjorngluck/pico-panel/discussions) |
| **License** | [MIT](https://github.com/bjorngluck/pico-panel/blob/main/LICENSE) |

If something is unclear or wrong, open a [GitHub Issue](https://github.com/bjorngluck/pico-panel/issues).

## What is Pico Panel?

Pico Panel is a desk dock with a lift-out handheld. The handheld is a Raspberry Pi Pico 2 W on a Waveshare Pico-Eval-Board. First boot starts the `pico-panel` access point. After join, the panel checks the gateway over TLS. A later firmware update starts only when the user taps `Check for update`.

### What it is for

| Pico Panel is for | Later work |
|-------------------|------------|
| A small panel with phone Wi-Fi setup | A tagged firmware release |
| TLS gateway check with a user code | Panel pages after the gateway check |
| Host tests and bench bring-up | Signed production updates |

## Start here

<div class="grid cards" markdown>

-   :material-server:{ .lg .middle } **Run the gateway**

    ---

    Certs, the user code, and Docker Compose.

    [:octicons-arrow-right-24: Gateway setup](getting-started/gateway-setup.md)

-   :material-chip:{ .lg .middle } **Bench bring-up**

    ---

    Official MicroPython, then `./flash.sh` and the phase 0 scripts.

    [:octicons-arrow-right-24: Bench](getting-started/bench-bringup.md)

-   :material-shield-lock:{ .lg .middle } **Security model**

    ---

    TLS, hostname checks, and files that stay off git.

    [:octicons-arrow-right-24: Security](security/index.md)

-   :material-battery:{ .lg .middle } **Battery safety**

    ---

    Protected 1S LiPo and charge limits.

    [:octicons-arrow-right-24: Safety](hardware/safety.md)

</div>

## How the system fits together

```mermaid
flowchart LR
  Phone[Phone form] --> Panel[Pico 2 W panel]
  Panel --> Gateway[HTTPS gateway]
```

| Capability | What it does | Why it matters |
|------------|--------------|----------------|
| Setup AP | Shows `pico-panel` and `192.168.4.1` | First boot needs no USB Wi-Fi file |
| Gateway | Checks `X-Code` on `GET /status` | The panel confirms the saved code over TLS |
| Firmware | ILI9488 drawing and flash-root copy | The 480x320 panel can show setup text |
| Case and dock | OpenSCAD handheld and desk dock | Charge through the pogo dock |

## Documentation map

| Section | What you will learn |
|---------|---------------------|
| [Getting started](getting-started/index.md) | Requirements, gateway, bench |
| [Hardware](hardware/index.md) | Parts, pins, case, safety |
| [Gateway](gateway/index.md) | TLS, Docker, user code |
| [Firmware](firmware/index.md) | Setup, flash, protocol |
| [Security](security/index.md) | Threat model and hardening |
| [Troubleshooting](troubleshooting/index.md) | Gateway and bench failures |
| [Developers](developers/index.md) | Architecture, tests, wiki edits |
| [Support the project](support.md) | Sponsors and Buy Me a Coffee |

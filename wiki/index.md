# Pico Panel documentation

**DIY smart-home touch panel.** The Pico talks only to a local bridge. The Home Assistant token stays on that bridge.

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
| **Tree** | Hardware, dock and case source, bridge MVP, and architecture contracts are in place. |
| **Firmware** | Base panel loop is in `firmware/`: status page, idle dim, and cell-voltage guard. Tile UI, pairing, and the signed panel client are next. |
| **Source** | [github.com/bjorngluck/pico-panel](https://github.com/bjorngluck/pico-panel) |
| **Docs (this site)** | [pico-panel-docs.hacknow.info](https://pico-panel-docs.hacknow.info/) |
| **Support** | [GitHub Issues](https://github.com/bjorngluck/pico-panel/issues) |
| **Forum** | [GitHub Discussions](https://github.com/bjorngluck/pico-panel/discussions) |
| **License** | [MIT](https://github.com/bjorngluck/pico-panel/blob/main/LICENSE) |

If something is unclear or wrong, open a [GitHub Issue](https://github.com/bjorngluck/pico-panel/issues).

## What is Pico Panel?

Pico Panel is a desk dock with a lift-out handheld. The handheld is a Raspberry Pi Pico 2 W on a Waveshare Pico-Eval-Board. Home Assistant stays on a LAN bridge. The panel holds only its own revocable key.

### What it is for

| Pico Panel is for | Later work |
|-------------------|------------|
| A small LAN panel that talks only to the bridge | Tile UI and pairing on the handheld |
| Allow-listed light actions | PIN-gated locks, alarms, and covers |
| Host tests and bench bring-up | A tagged firmware release |

## Start here

<div class="grid cards" markdown>

-   :material-server:{ .lg .middle } **Run the bridge**

    ---

    Local config, secrets, and Docker Compose.

    [:octicons-arrow-right-24: Bridge setup](getting-started/bridge-setup.md)

-   :material-chip:{ .lg .middle } **Bench bring-up**

    ---

    Official MicroPython, then the phase 0 scripts.

    [:octicons-arrow-right-24: Bench](getting-started/bench-bringup.md)

-   :material-shield-lock:{ .lg .middle } **Security model**

    ---

    LAN-only bridge, TLS, HMAC, and allow-lists.

    [:octicons-arrow-right-24: Security](security/index.md)

-   :material-battery:{ .lg .middle } **Battery safety**

    ---

    Protected 1S LiPo and charge limits.

    [:octicons-arrow-right-24: Safety](hardware/safety.md)

</div>

## How the system fits together

```mermaid
flowchart LR
  HA[Home Assistant] --> Bridge[LAN bridge]
  Bridge --> Panel[Pico 2 W panel]
  Panel --> Tiles[Status page today]
```

| Capability | What it does | Why it matters |
|------------|--------------|----------------|
| Bridge | Holds the HA token and allow-lists | The panel never stores an upstream credential |
| Protocol | HMAC-SHA256, counters, default deny | A stolen panel key is limited to that panel's list |
| Firmware loop | Status page, idle, voltage guard | The handheld can run on the bench today |
| Case and dock | OpenSCAD handheld and desk dock | Charge through the pogo dock |

## Documentation map

| Section | What you will learn |
|---------|---------------------|
| [Getting started](getting-started/index.md) | Requirements, bridge, bench |
| [Hardware](hardware/index.md) | Parts, pins, case, safety |
| [Bridge](bridge/index.md) | Config, TLS, Docker |
| [Firmware](firmware/index.md) | Current loop, roadmap, protocol |
| [Security](security/index.md) | Threat model and hardening |
| [Troubleshooting](troubleshooting/index.md) | Bridge and bench failures |
| [Developers](developers/index.md) | Architecture, tests, wiki edits |
| [Support the project](support.md) | Sponsors and Buy Me a Coffee |

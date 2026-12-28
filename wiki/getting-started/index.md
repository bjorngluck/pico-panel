# Getting started

This section takes you from a checkout to a running bridge and a bench board.

## Path

| Step | Doc | Why |
|------|-----|-----|
| 1 | [Requirements](requirements.md) | Tools and parts |
| 2 | [Bridge setup](bridge-setup.md) | Local config, secrets, Compose |
| 3 | [Bench bring-up](bench-bringup.md) | Official MicroPython, `flash.sh`, first-boot Wi-Fi setup, and phase 0 scripts |

Then: [Firmware status](../firmware/status-and-roadmap.md) and [Hardware](../hardware/index.md).

## What you are setting up

| Piece | Role |
|-------|------|
| Panel | Pico 2 W on the Waveshare Pico-Eval-Board |
| Bridge | LAN service that holds the Home Assistant token |
| You | Host tests, local secrets, and bench scripts |

Placeholders only in the public tree: `bridge.example.invalid`, `ha.example.invalid`, `192.0.2.x`, `light.example_1`.

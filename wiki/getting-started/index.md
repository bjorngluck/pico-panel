# Getting started

This section takes you from a checkout to a running gateway and a bench board.

## Path

| Step | Doc | Why |
|------|-----|-----|
| 1 | [Requirements](requirements.md) | Tools and parts |
| 2 | [Gateway setup](gateway-setup.md) | Certs, user code, Compose |
| 3 | [Bench bring-up](bench-bringup.md) | Official MicroPython, `flash.sh`, first-boot Wi-Fi setup, and phase 0 scripts |

Then: [Firmware status](../firmware/status-and-roadmap.md) and [Hardware](../hardware/index.md).

## What you are setting up

| Piece | Role |
|-------|------|
| Panel | Pico 2 W on the Waveshare Pico-Eval-Board |
| Gateway | HTTPS service that checks the user code and serves firmware |
| You | Host tests, local secrets, and bench scripts |

Placeholders only in the public tree: `gateway.example.com`, `192.0.2.10`.

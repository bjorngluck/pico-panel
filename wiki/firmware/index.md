# Firmware

`firmware/` holds the base panel loop. Repo root `main.py` starts it. The loop does not talk to Home Assistant.

## What runs today

- Voltage gate before display or radio
- ILI9488 status page: light, battery, accel, and `charge me`
- Backlight from the light sensor
- Idle dim at 30 s and screen off at 120 s
- Touch and IMU motion wake the idle timer
- Warn at 3.40 V with a chirp
- Shut down at 3.30 V: log, blank, backlight off, Wi-Fi off, deep sleep

## What is not in this loop yet

- Tile UI
- Pairing
- Signed bridge client on the panel
- Layout pull from the bridge

Throwaway tile and protocol work lives in `spikes/`. See [Status and roadmap](status-and-roadmap.md) and [Protocol](protocol.md).

# Hardware

The handheld is a Raspberry Pi Pico 2 W on a Waveshare Pico-Eval-Board: 3.5 inch 480x320 ILI9488 and XPT2046 resistive touch.

## Pieces

| Piece | Role |
|-------|------|
| Eval board | Display, touch, charger, IMU, light sensor, buzzer |
| Pico 2 W | MicroPython host |
| MAX17048 | Fuel gauge on I2C1 |
| 1S LiPo | Handheld power |
| Desk dock | 5 V through a magnetic pogo, dock sense on GP27 |

## Pages

- [Bill of materials](bom.md)
- [Pins](pins.md)
- [Case and dock](case-and-dock.md)
- [Safety](safety.md)

Board facts: [docs/HW_NOTES.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/HW_NOTES.md) and [docs/HW_NOTES_v0.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/HW_NOTES_v0.md). Vendor drawings stay off this tree. Download them from [research/SOURCES.md](https://github.com/bjorngluck/pico-panel/blob/main/research/SOURCES.md).

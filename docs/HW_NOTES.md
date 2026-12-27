# Pico Panel: final pin map

Status: wiring for the phase 0 bench. Date: 2026-10-26.
Board facts and the earlier divider notes stay in `docs/HW_NOTES_v0.md`.
This page is the pin map to build to. MicroPython on the official Pico 2 W UF2 only.

INT on the MAX17048 is not connected. Firmware polls I2C1.

## Gauge (MAX17048, address 0x36)

| Signal | Pico header pin | GPIO / rail |
| --- | --- | --- |
| SDA | 9 | GP6 (I2C1 SDA) |
| SCL | 10 | GP7 (I2C1 SCL) |
| VIN | 36 | 3V3 |
| GND | 33 | GND |

## Dock sense

| Signal | Pico header pin | GPIO |
| --- | --- | --- |
| Dock tap | 32 | GP27, digital input, pull-down, debounced |

Docked is about 2.86 V. Undocked is 0 V. The tap is the 5.1k/6.8k divider on the pogo side of the diode, not a pogo data contact.

## Charge and dock 5 V

| Signal | Pico header pin | Net |
| --- | --- | --- |
| Charge GND | 38 | GND |

Dock 5 V comes in on the pogo (GND, 5V, NC, 5V, GND), through a 1N5822, into the board USB_5V net (ETA6096 VIN). The 1N5822 is the phase 0 reverse-block diode. An LM66100 ideal diode board is the planned drop-in swap in the same bay.

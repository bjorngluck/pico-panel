# Safety

The cell is a protected 1S LiPo. The eval board has no cell protection, no thermistor, no charge status line, and no power switch.

- Use a cell with an integrated protection PCM.
- Charge only between 0 C and 45 C.
- Never charge unattended.
- Keep the dock out of direct sun.
- Keep the cell unplugged while wiring.
- Check polarity of every battery plug with a meter before the first connection.
- Never short the leads.
- Stop charging if the shelf over the diode bay goes above about 45 C.

The ETA6096 charger is set for about 1.0 to 1.15 A. That is about 0.4C on a 2800 mAh cell. The charger has no NTC pin, so firmware cannot stop a hot charge. Case vents sit near the cell.

The phase 0 1N5822 drops about 0.4 to 0.5 V at 1 A and puts about 0.45 W of heat in the chin bay, next to the cell. Watch that bay while charging.

Charge from the board micro USB or the dock path. Charging from the Pico USB can sit at the charger UVLO and DPM points.

The firmware voltage guard warns at 3.40 V and shuts down at 3.30 V. The board still draws a few milliamps with the Pico asleep, so the cutoff only slows drain. An inline switch in the battery lead is recommended for storage.

Board facts: [docs/HW_NOTES_v0.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/HW_NOTES_v0.md) section 5. Requirements: [docs/REQUIREMENTS_v1.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/REQUIREMENTS_v1.md).

# Pins

The pin map to build to is [docs/HW_NOTES.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/HW_NOTES.md). Firmware constants live in `firmware/config.py`.

## Display and touch (SPI1)

| GPIO | Function |
| --- | --- |
| GP8 | LCD DC |
| GP9 | LCD CS |
| GP10 | SPI1 SCK |
| GP11 | SPI1 MOSI |
| GP12 | SPI1 MISO |
| GP13 | Backlight PWM. Drive low first at boot |
| GP15 | LCD reset |
| GP16 | Touch CS |
| GP17 | Touch pen IRQ |

SPI starts at 24 MHz for the LCD. Touch stays at 2 MHz.

## Gauge, dock, and sensors

| Signal | GPIO / rail |
| --- | --- |
| MAX17048 SDA | GP6 (I2C1) |
| MAX17048 SCL | GP7 (I2C1) |
| Gauge VIN | 3V3 |
| Dock tap | GP27, digital input, pull-down, debounced |
| Light sensor | GP26 |
| Buzzer | GP14 |
| KEY1 | GP2 |
| Charge GND | header pin 38 |

Docked is about 2.86 V on GP27. Undocked is 0 V. The tap is the 5.1k/6.8k divider on the pogo side of the diode.

INT on the MAX17048 is not connected. Firmware polls I2C1.

GP25 is a wireless chip pin on the Pico 2 W. Use `Pin("LED")`. GP22 is the SD card CS and stays unused in the MVP.

Do not use GP29 as a trusted battery reading. The gauge is the voltage source.

# Pico Panel: Hardware Notes v0

Status: groundwork for REQUIREMENTS_v0.md sections 4 and 9. Date: 2026-10-17 (rev 8: 5-way magnetic pogo, 2800 mAh pocket, phase 0 1N5822, polled pick-up wake, M2 inserts).
No firmware in here. Everything is tagged:

- **[SCH]** confirmed from the Waveshare schematic (Pico-Eval-Board.pdf, Altium export dated 2021-06-22, single sheet).
- **[WIKI]** confirmed from the Waveshare wiki text or its official images (pinout and dimension drawing).
- **[DS]** from a component datasheet.
- **[MEAS-3P]** third party measurement (not ours).
- **[EST]** estimate or inference. Needs a bench check or calipers.

Evidence crops from the schematic (rendered at 400 dpi with pdftoppm) are in `hardware/src/` (`crop_eta.png`, `crop_path.png`, `crop_i2c.png`, `crop_usb.png`, `crop_leds.png`, `crop_u15.png`, `crop_icm.png`, `crop_sel.png`, `crop_pico.png`) together with the PDF, its text dump, the dimension drawing (`dim.jpg`), the pinout image (`details-inter.jpg`) and the ETA6096 datasheet.

---

## 1. Eval board facts

### 1.1 Battery connector

| Question | Answer | Tag |
| --- | --- | --- |
| Schematic symbol | H2 "Header 2+0", 2 pins | [SCH] |
| Pin 2 | VBAT (battery +). Goes to charger BATS/inductor node and to D1 anode | [SCH] |
| Pin 1 | Battery minus. Goes to the drain of Q1 (AO3400 N-MOSFET), whose source is GND | [SCH] |
| Silkscreen | "-" on the pin nearer the board centre, "+" on the pin nearer the bottom edge, both on the left side of the connector (seen from the Pico side) | [WIKI] dimension photo |
| Connector type | White 2 pin shrouded header, horizontal (side entry) style. Pin pitch measured from the photo against the 5 mm WS2812B: about 2.0 mm, so JST PH 2.0 (not XH 2.5) | [EST] from photo scale |
| Action | Before plugging any cell in, check the cell's red lead lands on "+". Many cheap PH2.0 cells are wired opposite to Adafruit/SparkFun convention. Q1 gives reverse polarity protection (see 1.4), but do not rely on it | [EST] |

### 1.2 Charger (U8, ETA6096)

| Question | Answer | Tag |
| --- | --- | --- |
| Input | VIN = USB_5V (net), 1 uF (C31). PMID 2x 22 uF, 2.2 uH / 2 A inductor, 10 uF on VBAT | [SCH] |
| ISET resistor | R13 = 160 kOhm to AGND | [SCH] |
| Waveshare's table on the sheet | "R2: 160k = 1A, 82k = 2A, 66k = 2.5A" (labelled R2 on the note, the part is R13) | [SCH] |
| Datasheet points | 82 kOhm = 2 A, 150 kOhm = 1.2 A typ. CV 4.21 V typ (4.17 to 4.25). Precharge 200 mA below 2.9 V. Termination fixed at 130 mA. Recharge at 160 mV below CV. Input UVLO 4.5 V rising, input DPM (VHOLD) 4.53 V, OVP 6.08 V, 32 V standoff. Thermal regulation at 85 C die, shutdown 150 C | [DS] |
| Resulting charge current | About 1.0 A (Waveshare) to 1.14 A (linear interpolation in 1/R between the two datasheet points). Call it **1.0 to 1.15 A** | [SCH] + [EST] |
| STAT (pin 9) | **Not connected.** Drawn with no net. Not on a GPIO and not on an LED. The board has no charge LED at all | [SCH] |
| NTC / TS input | **ETA6096 has no NTC or TS pin** (pins are VIN, PMID, PGND, NC, SW, BATS, AGND, ISET, STAT, AGND). So no battery temperature protection exists, by design of the chip | [DS] + [SCH] |
| Safety timer | None listed in the datasheet | [DS] |
| Charge current control | Datasheet shows an optional PWM into ISET via a resistor to trim current live. Not wired on this board | [DS] + [SCH] |

### 1.3 USB and power sources

| Item | Detail | Tag |
| --- | --- | --- |
| Board micro USB (USB.J1, "USB TO UART") | VBUS pin goes straight to net USB_5V. Feeds ETA6096 VIN and CP2102N REGIN/VBUS | [SCH] |
| Pico micro USB | Pico VBUS (header pin 40) goes through **D2 (B5819WS Schottky)** into USB_5V. So the Pico's own USB port can also run the charger and the CP2102N, but not the other way round | [SCH] |
| CP2102N supply | REGIN from USB_5V only, so it is **unpowered on battery** (0 mA). It cannot be powered from the battery | [SCH] |
| Charging via Pico USB | Works in principle, but USB_5V is then 5 V minus a Schottky drop (about 0.3 to 0.5 V at up to 1 A) plus cable drop. That sits right at the ETA6096 UVLO (4.5 V) and DPM (4.53 V), so expect reduced or unreliable charge current from the Pico port. Charge from the board's micro USB | [EST] |

### 1.4 Power path

| Item | Detail | Tag |
| --- | --- | --- |
| Battery to system | VBAT -> **D1 B5819WS Schottky** -> VSYS (Pico pin 39). One way: VSYS cannot back-feed the cell | [SCH] |
| MOSFET | **Q1 AO3400 (N-channel) in the battery minus lead**, source to GND, drain to connector pin 1, gate pulled to VBAT through R17 1.2 kOhm. This is low-side **reverse polarity protection**, not an ideal diode and not a cell protector (no over-discharge, over-current or short protection) | [SCH] |
| When USB on Pico port | Pico VSYS is about 4.7 V from the Pico's internal diode, D1 is reverse biased, system runs from USB, charger is fed via D2 | [SCH] + Pico DS |
| When USB only on board port | Pico has no VBUS. System runs from charger output: USB_5V -> ETA6096 -> VBAT -> D1 -> VSYS. The system load is drawn from the charger output in parallel with the cell | [SCH] |
| Consequence | On board USB with screen on (system about 150 to 200 mA), the charger's output never falls below the 130 mA termination threshold, so it stays in CV and **holds the cell at 4.2 V indefinitely** (no termination, no timer). That ages the cell and is a reason to charge a full-time wall panel via the Pico's USB, or to plan for USB-only operation with the cell removed | [EST] from [DS] behaviour |
| On/off switch | **None.** Only SW1 (KEY1) and SW2 (RUN). With a cell plugged in, the board is always powered | [SCH] |
| Power LED | L5 from VSYS via R20 2 kOhm to GND, always on, about 0.8 to 1 mA from the cell | [SCH] + [EST] current |

### 1.5 Regulators on the eval board

| Ref | Part | From | To | Feeds | Tag |
| --- | --- | --- | --- | --- | --- |
| U1 | RT9193-33 LDO | VSYS | 3V3_A | PCM5101A analog | [SCH] |
| U12 | RT9193-18 LDO | 3V3 (Pico) | 1V8 | ICM-20948 VDD/VDDIO, LSF0204 A side | [SCH] |
| U15 | unlabelled, same 5 pin LDO pinout (VIN, GND, EN, BYP, VOUT) | VSYS | LED-A | LCD backlight. EN = LCD_BL (GP13) with R6 10 kOhm pull-up **to VSYS** (backlight defaults ON; GP13 sees VSYS when high-Z, fine on RP2350 5 V tolerant digital pads but not on ADC pins) | [SCH] |
| LCD cathodes | three 2.2 Ohm resistors (R1 to R3) from LED-K pins to GND | | | | [SCH] |

Backlight implication [EST]: brightness is set by an LDO output of about 3.3 V minus LED Vf across 2.2 Ohm, so it is very sensitive to Vf and to VSYS. On battery VSYS is VBAT minus about 0.3 V (D1), so once VBAT drops below about 3.6 V the LDO is in dropout and **the backlight visibly dims as the battery runs down**. Battery current for the backlight equals LED current (linear path, no efficiency gain).

### 1.6 Battery sensing (VSYS / GP29)

| Question | Answer | Tag |
| --- | --- | --- |
| Divider on the eval board | **None.** VBAT is not routed to any header pin or GPIO | [SCH] |
| GP29 | Not on the 40 pin header. Only the Pico 2 W's internal VSYS/3 divider (R5, R6) to GPIO29/ADC3 exists. On the W, GPIO29 is also the CYW43 SPI clock and GPIO25 (wireless CS) must be high to enable the divider. RPi: "monitored on ADC channel 3 when a wireless transmission isn't in progress ... a crude battery voltage monitor" | Pico 2 W DS |
| What ADC3 sees | On battery: VBAT minus D1 drop (current and temperature dependent, about 0.2 to 0.35 V). On Pico USB: about 4.7 V (battery invisible). On board USB only: charger output (about 4.2 V while charging) | [SCH] + [EST] |

### 1.7 I2C1 voltage domains

| Item | Detail | Tag |
| --- | --- | --- |
| Level shifter | U13 LSF0204PWR. VCCA = 1V8 (A side, ICM-20948), VCCB = 3V3 (B side, Pico). OE via R32 10k to 1V8 | [SCH] |
| 1.8 V side | ICM_SDA, ICM_SCL with R25/R26 4.7k to 1V8. ICM-20948 VDD and VDDIO on 1V8 | [SCH] |
| **3.3 V side** | **GP6 (I2C_SDA) and GP7 (I2C_SCL) are the 3.3 V side, with R27/R28 4.7k pull-ups to 3V3.** Any 3.3 V I2C device can be attached directly to GP6/GP7 (Pico header pins 9 and 10) with 3V3 (pin 36) and GND. No pins need freeing | [SCH] |
| ICM-20948 address | AD0/SDO pulled to GND by R35 10k -> **0x68**. Demo code uses 0x68 and 0x0C | [SCH] + demo code |
| AK09916 (0x0C) | Lives on the ICM's internal aux bus (AUX_CL/AUX_DA unconnected externally). Appears on the main bus at 0x0C only if the ICM is put in I2C bypass mode | [SCH] + ICM DS behaviour |
| ICM INT / FSYNC | Go through the LSF0204 B1/B2 to GP22/GP21 only via **R12 / R10, which are NC (not fitted)**. Fitted by default are R14/R11 (0R) that give GP22/GP21 to SD_D3/SD_D2. So IMU interrupt (wake on motion) needs a resistor swap (fit R12, remove R14) and **costs the SD card entirely**: GP22 is SD_D3, which is also the chip select in SPI mode (Waveshare's MicroPython SD demo uses `Pin(22)` as CS). Corrected 2026-10-17, the first draft wrongly said SPI mode SD survives | [SCH] + demo code |

### 1.8 Board edges and parts (from the official dimension drawing)

The drawing (`hardware/src/dim.jpg`, https://www.waveshare.com/w/upload/1/10/Pico_Eval_Board_Spec001.jpg) is the **Pico side** (back). "Top" edge = edge with the micro USB. Dimensioned values are [WIKI]; values marked ~ are scaled from the drawing (7.03 px/mm) and are [EST], +/- 1 mm.

| Feature | Edge | Position from left edge (Pico side view) | Tag |
| --- | --- | --- | --- |
| Board | | 86.00 x 57.20 mm, holes on 77.80 x 49.00 mm, 4.10 mm from edges | [WIKI] |
| Board micro USB ("USB TO UART") | top | ~15.4 to 23.5 mm (centre ~19.4 mm). **Sits between the Pico header rows, directly under the Pico's own micro USB** (Pico centre ~19 mm) | [EST] |
| Pico 2 W micro USB | top | centre ~19 mm, overhangs top edge slightly; higher up (on the Pico) than the board USB | [EST] |
| Audio jack (opening faces top) | top | 47.64 to 56.62 mm. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. The jack is still on the eval board. | [WIKI] |
| microSD slot (card from top edge) | top | 62.96 to 78.85 mm | [WIKI] |
| RESET button (side actuated) | bottom | 8.28 to 17.25 mm | [WIKI] |
| KEY1 button (side actuated) | bottom | 20.18 to 29.15 mm | [WIKI] |
| Buzzer (round, tall part) | near bottom | ~32 to 41 mm, ~2 to 10 mm from bottom edge | [EST] |
| WS2812B "RGB" | near bottom | ~41.6 to 46.6 mm, ~3.5 to 10 mm from bottom edge | [EST] |
| Battery connector | near bottom | ~52 to 60 mm, ~1.5 to 10 mm from bottom edge | [EST] |
| Charger inductor "2R2" | bottom right | ~75 to 82 mm, near bottom edge | [EST] |
| LDR | left edge | ~42 to 46.5 mm from top edge, body sticks out past the left edge | [EST] |
| PWR / TXD / RXD LEDs | left edge | ~8 to 19 mm from top edge | [EST] |
| Pico 2 W antenna | | end of the Pico away from USB, i.e. near the bottom edge above RESET/KEY (~8 to 30 mm) | [EST] from Pico DS |

From the LCD (front) side everything is mirrored left to right if you flip the board about its vertical axis: x_front = 86 - x_back. So from the front, the SD slot is top left, the jack top middle, both micro USBs top right, LDR on the right edge, RESET/KEY bottom right.

### 1.9 Heights and stack

No height drawing exists in the wiki or schematic. All [EST]:

| Layer | Height | Basis |
| --- | --- | --- |
| LCD module with resistive touch | ~3.6 mm (+ tape) | similar 3.5 in ILI9488 IPS RTP module: 54.66 x 82.94 x 3.6 mm (4D Systems) |
| Eval PCB | 1.6 mm | standard |
| Female headers on board | ~8.5 mm | standard 2.54 mm female header |
| Pico 2 W on male headers | + ~2.5 mm spacer, 1 mm PCB, ~3 mm tallest parts (USB, BOOTSEL) | Pico DS (1 mm PCB) + typical parts |
| Back side envelope above eval PCB | **~15 mm** with Pico fitted. Tallest other back side parts: buzzer (~9 to 10 mm), audio jack (~5 to 6 mm), battery connector (~4 to 6 mm). Logic ICs and FPC are ~2 mm. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. | |
| Total board stack | ~3.6 + 1.6 + 15 = **~20 mm** before case walls | |

Measure with calipers before CAD: header height, buzzer height, jack height, Pico top.

---

## 2. Fuel gauge options

All candidates have no address clash with ICM-20948 (0x68) or AK09916 (0x0C).

| Option | Addr | Supply / logic | Method | Breakout | Fit here | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| **MAX17048** | 0x36 (fixed) | powered from the cell (2.5 to 4.5 V); I2C open drain, fine with 3.3 V pull-ups | ModelGauge voltage based SOC, no sense resistor | **Adafruit #5580** (STEMMA QT, two JST PH ports as pass-through, 10k pull-ups, about USD 6, in stock). SparkFun Qwiic MAX17048 (SPX-17715) is retired | **Best fit.** Battery -> gauge -> eval board battery header. I2C to GP6/GP7 on the 3.3 V side. No pins freed | Very low draw (tens of uA). SOC %, voltage, charge rate %/h, alert pin (not needed). Adafruit pull-ups parallel the board's 4.7k: about 3.2k total, fine |
| LC709203F | 0x0B | 2.5 to 5 V | voltage + model | Adafruit #4712 (historical) | Would fit electrically | **Discontinued by onsemi**; Adafruit moved its Feathers to MAX17048 in 2023. Avoid |
| BQ27441-G1 | 0x55 | cell powered, 1.8 V I/O internal LDO | true coulomb counting with 10 mOhm sense resistor | SparkFun Battery Babysitter (PRT-13777, combines BQ24075 charger + BQ27441) | Usable for gauging only; its own charger would fight/duplicate the ETA6096 unless wired carefully | Needs design capacity config. More accurate under changing load, more effort |
| INA219 / INA226 | 0x40 to 0x4F (strap) | 3 to 5.5 V, 3.3 V I2C | shunt current + bus voltage; coulomb counting in firmware | Adafruit INA219 (#904), many generic INA226 modules (0.1 Ohm shunt) | Fits on I2C1 3.3 V side. Shunt goes in series with the battery lead (signed, sees charge and discharge) | Great for **measuring the real power budget** on the bench. SOC needs own integration and drift handling. INA219 draws about 1 mA unless put in power-down |
| Resistor divider on a freed ADC pin | n/a | | VBAT/2 into ADC | none needed | Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. GP27 is dock sense, so a VBAT divider would use GP28. Those nets stay tied to PCM5101A LRCK/BCK inputs (high-Z) until the DAC is out of circuit. VBAT tap at the battery header pin 2 | e.g. 100k/100k + 100 nF: max 2.1 V at 4.2 V, ~21 uA drain. Voltage only, SOC via a lookup curve, load dependent. Keep impedance moderate because of RP2350 GPIO leakage erratum E9 (input buffer must be off for ADC use) |
| Pico ADC3 (VSYS/3) | n/a | | built in | none | already there | Crude: Schottky offset, blind on Pico USB, conflicts with Wi-Fi SPI on GPIO29. Fallback only |

**Recommendation:** Adafruit MAX17048 (#5580) inline between cell and the eval board's battery header, Qwiic/STEMMA QT cable to GP6/GP7/3V3/GND tapped at the Pico header (pins 9, 10, 36, 38). Keeps audio and SD. For bench characterisation borrow an INA219/INA226 once to measure the real state currents below.

Optional extra now that audio out is removed (GP27 is taken by dock sense, see 7.3): GP28 for ETA6096 STAT (open drain, pull-up to 3V3 not VSYS) or as a VBAT divider backup, with GP3 as a further spare. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. STAT is a bare pin on a DFN3x3 with no trace, so that is a fine-wire mod, not a beginner job.

---

## 3. Power budget

### 3.1 Component figures

| Load | Rail | Figure used | Source / note | Tag |
| --- | --- | --- | --- | --- |
| Pico 2 W, idle, no Wi-Fi | VSYS | 34 to 38 mA | peppe8o, VSYS from an 18650, MicroPython | [MEAS-3P] |
| Pico 2 W, Wi-Fi connected, power saving | VSYS | 60 mA | peppe8o | [MEAS-3P] |
| Pico 2 W, Wi-Fi connected, power saving off | VSYS | 80 mA | peppe8o | [MEAS-3P] |
| Pico 2 W, underclocked 20 MHz / deepsleep (MicroPython) | VSYS | 22 to 23 mA | peppe8o (MicroPython "deepsleep" on rp2 is not true dormant) | [MEAS-3P] |
| Pico 2 W, Wi-Fi requests | USB 5 V | 50 to 70 mA | YouTube short (5.17 V) | [MEAS-3P] |
| ILI9488 3.5 in IPS backlight, full | VSYS via LDO | **120 mA** typ (range 80 to 150) | similar module: 6 LEDs, 20 mA each typ, 25 mA max, Vf 3.2 V. This board uses 3 cathode channels x 2.2 Ohm from a ~3.3 V LDO, so the real value depends on Vf and VSYS. **Measure** | [EST] |
| Backlight dimmed (25 % PWM on GP13) | | ~30 mA | proportional | [EST] |
| Backlight off (GP13 low) | | ~0.4 mA through R6 (VSYS / 10k) | | [SCH] + [EST] |
| ILI9488 logic + 2x 74HC4094, 74HC4040, 74HC04 | 3V3 | 5 to 6 mA while displaying, ~0.1 mA in ILI9488 sleep-in | typical TFT logic | [EST] |
| XPT2046 | 3V3 | ~0 (power-down between conversions with PENIRQ armed, uA range) | | [EST] |
| ICM-20948 | 1V8 | accel only 68.9 uA, gyro 1.23 mA, mag 90 uA (wiki); use 0.1 mA (accel only or sleeping) | Waveshare wiki | [WIKI] |
| CP2102N | USB_5V only | 0 on battery. Possible back-feed through the TXD LED (L4, 3V3 -> 1k -> CP_TX) into the unpowered chip: check if TXD LED glows faintly on battery | | [SCH] + [EST] |
| PCM5101A idle | 3V3 + 3V3_A | ~1 mA standby (DVDD 0.5 to 0.8 mA at 3.3 V + AVDD/CPVDD 0.2 to 0.4 mA). Drops further in power-down after BCK and LRCK are low for > 1 s | TI datasheet | [DS] |
| WS2812B idle (off) | VSYS | ~0.7 mA (0.5 to 1 mA) | common measurements | [EST] |
| PWR LED L5 | VSYS | ~0.8 mA | (VSYS - ~1.9 V) / 2k | [EST] |
| LDO quiescent U1, U12, U15 | | ~0.1 mA each | RT9193 class | [EST] |
| LDR divider (R8 is the photoresistor, R9 10k to GND) | 3V3 | up to ~0.3 mA, use 0.2 | | [SCH] + [EST] |
| ETA6096 at BAT (no USB) | | 20 uA | | [DS] |

Conversions: the Pico figures are measured at VSYS, so they already include the RT6154 buck-boost efficiency. Small 3V3-rail loads cost about 3.3 / (3.5 V x 0.88) = 1.07 x their current at VSYS, which changes the totals by under 1 mA, ignored. Battery current equals VSYS current (D1 is in series; it costs about 0.3 V x I in heat but not mAh). LDO-fed loads (backlight, 3V3_A) pass their current straight through.

### 3.2 State totals (battery current) [EST]

| Load | A: screen full | B: screen dimmed 25 % | C: screen off, Wi-Fi connected | D: Wi-Fi off, light sleep, wake on touch |
| --- | --- | --- | --- | --- |
| Pico 2 W | 75 (Wi-Fi + rendering) | 65 | 55 (Wi-Fi power save, CPU idle) | 22 |
| Backlight | 120 | 30 | 0.4 | 0.4 |
| LCD logic + shift regs | 6 | 5 | 0.1 (sleep-in) | 0.1 |
| PCM5101A | 1 | 1 | 1 | 1 |
| WS2812B off | 0.7 | 0.7 | 0.7 | 0.7 |
| PWR LED | 0.8 | 0.8 | 0.8 | 0.8 |
| LDOs, LDR, IMU, misc | 0.6 | 0.6 | 0.5 | 0.5 |
| **Total (rounded)** | **~205 mA** | **~103 mA** | **~58 mA** | **~25 mA** |
| Plausible range | 160 to 250 | 90 to 130 | 45 to 70 | 20 to 30 |

Board floor that firmware cannot switch off: PCM5101A + WS2812B + PWR LED + LDOs + R6 = about **3 to 4 mA**. Removing R20 (PWR LED) saves ~0.8 mA.

### 3.3 Runtime

Formula: runtime (h) = nominal mAh x 0.85 usable / state current (mA). With 0.90 usable, add about 6 %. 0.85 is a fair figure from 4.2 V down to a ~3.4 V firmware cut-off at these low C-rates (below 0.2C). The backlight dims below ~3.6 V anyway.

Example: 2000 mAh in state A: 2000 x 0.85 = 1700 mAh / 205 mA = 8.3 h.

| Cell | Usable (0.85) | A full (205 mA) | B dimmed (103 mA) | C off + Wi-Fi (58 mA) | D sleep (25 mA) | Mixed wall day* (82 mA) |
| --- | --- | --- | --- | --- | --- | --- |
| 1000 mAh pouch | 850 mAh | 4.1 h | 8.3 h | 14.7 h | 34 h | 10.4 h |
| 2000 mAh pouch | 1700 mAh | 8.3 h | 16.5 h | 29.3 h | 68 h | 20.8 h |
| 2800 mAh pouch | 2380 mAh | 11.6 h | 23.1 h | 41.0 h | 95 h | 29.1 h |
| 3000 mAh pouch | 2550 mAh | 12.4 h | 24.8 h | 44.0 h | 102 h | 31.2 h |
| 18650 3000 mAh | 2550 mAh | 12.4 h | 24.8 h | 44.0 h | 102 h | 31.2 h |
| 18650 3500 mAh | 2975 mAh | 14.5 h | 28.9 h | 51.3 h | 119 h | 36.4 h |

*Mixed: 10 % full, 20 % dimmed, 70 % screen off with Wi-Fi: 0.1 x 205 + 0.2 x 103 + 0.7 x 58 = 81.7 mA.

Range check (state A, 160 to 250 mA): 2000 mAh gives 6.8 to 10.6 h; 3500 mAh gives 11.9 to 18.6 h.

Takeaway: with Wi-Fi always connected, **no practical cell gives more than about 1.5 to 2 days**. G5 "unattended for weeks" means USB power. The battery suits a handheld or a UPS role, or needs a Wi-Fi-off sleep mode (state D) to reach 3 to 5 days.

### 3.4 Charge time at ~1.0 to 1.15 A [EST]

Rule of thumb: CC phase delivers ~80 % at I_chg, then a CV tail. ETA6096 terminates at a fixed 130 mA.

| Cell | C-rate at 1.07 A | CC part (0.8 x C / I) | Total incl. CV tail | Note |
| --- | --- | --- | --- | --- |
| 1000 mAh | **~1.1C** | ~0.75 h | ~1.0 to 1.2 h | **FLAG: at or above 1C.** Termination at 130 mA = 0.13C ends at ~90 to 95 % |
| 2000 mAh | ~0.53C | ~1.5 h | ~2.0 to 2.3 h | OK for most cells |
| 3000 mAh | ~0.36C | ~2.2 h | ~2.8 to 3.2 h | OK |
| 3500 mAh | ~0.31C | ~2.6 h | ~3.3 to 3.7 h | OK |

Add 5 to 20 % if charging from the board USB while the panel is running (the system load is taken from the charger output). Below 2.9 V the charger precharges at 200 mA.

If a small cell must be used: raise R13 to cut charge current. Interpolating the two datasheet points gives roughly 220k = 0.9 A and 330k = 0.67 A, but that is an extrapolation; ETA says to contact them for other values. Measure after any change.

---

## 4. Cells and fit

Typical generic dimensions (thickness x width x length, mm). Vendors vary by +/- 1 mm, and the protection PCB plus lead often adds 3 to 5 mm on one end. [EST]

| Cell | Typ. capacity | Size | Notes |
| --- | --- | --- | --- |
| 503450 | ~1000 mAh | 5 x 34 x 50 | slim, but 1C charge flag |
| 103450 | ~1800 to 2000 mAh | 10 x 34 x 50 | same footprint as 503450, twice as thick |
| 804050 | ~2000 mAh | 8 x 40 x 50 | |
| 104060 | ~2500 to 3000 mAh | 10 x 40 x 60 | |
| 805060 | ~2500 to 3000 mAh | 8 x 50 x 60 | |
| 18650 (bare / protected) | 3000 to 3500 mAh | dia 18.3 to 18.6 x 65 (protected 67 to 70) | Holder (e.g. single cell PCB holder) about 77 x 21 x 20 |

Space behind the 86 x 57.2 board (Pico side) [EST, from dimension drawing scale]:

- Pico zone: x ~8 to 30 mm, full board height, ~15 mm tall. Keep the bottom end (antenna) clear of metal and of pouch cells (aluminium laminate).
- **Free zone right of the Pico:** about x 34 to 85 mm by y 13 to 47 mm (51 x 34 mm). Low parts only (SOIC logic, FPC, SD slot ~2 mm at its lower end). Bounded by the audio jack and SD slot at the top and by buzzer, RGB LED, battery connector and charger inductor along the bottom. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later.

| Option | Where | Fits? | Est. case depth |
| --- | --- | --- | --- |
| 503450 or **103450** (34 x 50) | in the free zone beside the Pico, on a 3 mm foam pad, 50 mm along the long edge | **Yes, tight** (verify with calipers). 10 mm thick cell top at ~13 mm stays inside the ~15 mm Pico envelope | **~23 to 25 mm** (1.5 front + 3.6 LCD + 1.6 PCB + 15 + 1.5 back wall) |
| 804050, 104060, 805060 | too big for the free zone, so a full layer behind everything | Yes in footprint (60 x 50 fits in 86 x 57) | ~31 to 35 mm. Must not cover the Pico antenna end |
| 18650 in holder | behind everything along the 86 mm side, or in a desk stand foot / wedge | Yes along the long side | ~42 to 45 mm stacked; slim if the cell goes in a stand base |

**Chosen cell (rev 8):** 1S LiPo **2800 mAh, 10.4 Wh, measured 79 x 57 x 4.9 mm**, protection to be confirmed, with a JST PH 2.0 lead, polarity matched to the board silkscreen. It does not sit in the free zone beside the Pico. It has its own **80 x 58 x 6.5 mm pocket** under a **1.2 mm printed shelf**. Standoffs rise from the shelf. The pouch never takes screw load. Charge at the stock ~1.0 to 1.15 A is about 0.4C.

Case v0 depth, front to back, pending stack-up review (sums to 32.9 mm, handheld 98.8 x 80.4 x 32.9 mm): front wall 2.0, foam 0.5, LCD 3.6 (measure), PCB 1.6, under board 15.0 (measure; headers plus Pico), air 0.5, shelf 1.2, cell pocket 6.5, back wall 2.0. A flush-soldered Pico is a phase 1 option and lands about 22 to 24 mm. The dock is 105.8 x 72 x 51.6 mm at 65 degrees.

The earlier 103450 / ~2000 mAh "beside the Pico" fit is historical. A protected 18650 in a stand base remains an option only if this pouch is dropped.

---

## 5. Battery safety flags

1. **No cell protection on the board.** Only reverse polarity protection (Q1) and the D1 Schottky. Use only cells with an integrated protection PCM (over-charge, over-discharge, over-current, short). Protection on the chosen 2800 mAh cell is to be confirmed. For 18650 use a protected cell or a holder with a 1S protection board.
2. **No NTC / temperature sensing.** ETA6096 has no TS pin; the charger only regulates its own die temperature (85 C). Li-ion should normally charge only between about 0 and 45 C and discharge between about -20 and 60 C (check the cell datasheet). A sealed case in sun or near a window can exceed 45 C. Mitigations: case vents near the cell, keep the cell away from the charger corner (bottom right), firmware warning using the RP2350 or ICM-20948 die temperature as a proxy (it cannot stop charging), or pick a cell with an internal thermal fuse/PTC.
3. **1C charge on a 1000 mAh cell.** 1.0 to 1.15 A into 1000 mAh is ~1.1C. Many small pouch cells allow 0.5C standard, 1C max. Use 2000 mAh or larger, or raise R13.
4. **No termination while running on board USB.** System load above 130 mA keeps the charger in CV at 4.2 V forever, no safety timer. Prefer powering a permanent wall panel from the Pico's USB, accept the ageing, or remove the cell for USB-only installs.
5. **No power switch.** The panel cannot be fully turned off; the floor is ~3 to 4 mA even with the Pico asleep. A drained cell keeps being pulled to its PCM cut-off and then sits there. Add an inline switch in the battery lead (or a switched adapter) for storage and shipping, and have firmware shut down at ~3.4 V.
6. **Polarity.** Check red lead vs board "+" before first connection. JST PH cells are not standardised.
7. **Charging from the Pico USB** may be slow or flaky (D2 drop vs 4.5 V UVLO / 4.53 V DPM). Not a hazard, but confusing in testing.

---

## 6. Things to measure on the bench

- Real backlight current at 100 % on USB and on battery at 4.0 V / 3.7 V / 3.5 V, and at several PWM duties.
- Pico 2 W current with our firmware: Wi-Fi connected with each power management mode, during a WebSocket session, and in light sleep.
- Board floor with the Pico removed (cell on VBAT, measure current): confirms the 3 to 4 mA estimate and any CP2102N back-feed.
- Actual charge current from the board USB and from the Pico USB.
- Header, buzzer, jack and Pico top heights for the case model.
- Connector pitch with calipers (2.0 vs 2.5 mm).

---

## 7. Dock and wake

Context (decided 2026-10-17, updated rev 8): the primary build is a desk dock with a lift-out handheld. The 2800 mAh cell in section 4 is always fitted. The dock feeds 5 V into the board's USB_5V net (charger input) through the connector in 7.0. No board rework. Audio is never started on dock builds. The GP14 option, the 3-contact pogo, and the 47k/68k and 5.6k/8.2k dividers below are historical. A wall build (USB, no cell) stays optional.

### 7.0 Rev 8 dock, diode, cell and wake

| Item | Decision |
| --- | --- |
| Dock connector | 5-way magnetic pogo, 2.8 mm pitch, 11.2 mm pin span, 1.5 mm mounting holes. Keyed cradle lip so the handheld seats one way. |
| Pogo pinout | GND, 5V, NC, 5V, GND. |
| Acceptance | DK0, USB tester inline: under 0.1 V drop at 1 A. Otherwise fall back to a 2.54 mm 5-pin pogo with the same pinout. |
| Data | No data on the dock. Power and ground only. Dock sense is the GP27 divider on the 5 V rail, not a pogo contact. |
| Dock sense | Stays on GP27. From the 5 V pogo rail through the divider, 5.1k (top) / 6.8k (bottom). Firmware reads GP27 as a digital input with pull-down and debounce, not an ADC read. DK0 hot leakage: GP27 stays under 0.8 V with the diode at about 50 C. Ratio 0.571 is a build-config value measured in DK0, not hardcoded. GP22 is the SD card CS and is never used. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. |
| Phase 0 diode | 1N5822 reverse-block between the 5 V pogo rail and USB_5V, divider on the pogo side. |
| v1 diode | LM66100 replaces the 1N5822 in the same bay. About 0.45 W of diode heat near the cell is one reason. |
| DK0 leakage | Undocked, USB in, 1N5822 warmed to about 50 C. GP27 stays under 0.8 V (logic low). If it fails, swap the divider to 510/680 (same 0.571 ratio) and retest. If USB_5V at the charger input (ETA6096 VIN) lands under the 4.53 V cut-back, accept slower charging until the LM66100 in v1. During the charge run, a probe thermometer on the shelf over the diode bay is read every 30 s (or touch-checked). Stop charging if the shelf goes above about 45 C. ICM-20948 die temperature is logged every 30 s next to charge state as case-wide context only. |
| Cell | 1S LiPo 2800 mAh, 10.4 Wh, measured 79 x 57 x 4.9 mm, in an 80 x 58 x 6.5 mm pocket under a 1.2 mm printed shelf. Standoffs rise from the shelf. The pouch never takes screw load. |
| Case fasteners | M2 heat-set inserts. |
| Pick-up to wake, polled | ICM-20948 magnetometer powered down at boot. Accelerometer stays in low-power mode with wake-on-motion. While dimmed, firmware polls the interrupt status register over I2C every 250 ms (tunable). No IMU interrupt pin in v1. Deep sleep wake sources are the button and a dock-sense change only. |
| Chin bay | The 1N5822 and the 5.1k/6.8k divider sit in a 20 x 12 x 7.1 mm bay on the handheld shelf beside the pogo. The divider taps the pogo rail ahead of the diode. The dock holds only the USB input. The LM66100 uses the same bay in v1. DK0 uses a probe thermometer on the shelf over the diode bay during charge (about 0.45 W) and stops charging above about 45 C. Add a vent or a foam pad if it is warm. |
| RTC | Out of v1 unless phase 0 shows NTP over 3 s. |

### 7.1 Dock contacts and current

| Item | Detail | Tag |
| --- | --- | --- |
| Where pogo 5V lands | Net USB_5V: ETA6096 VIN (C31 1 uF), CP2102N REGIN/VBUS, cathode of D2, board micro USB VBUS | [SCH] |
| Pogo 5V current | Charger output is regulated to ~1.0 to 1.15 A total (cell + system, since the system hangs off VBAT). Input is about 1.14 A x 4.2 V / (0.9 x 5 V) = **~1.06 A**, plus a few mA for CP2102N and the divider | [EST] |
| Contact rating | Rev 8 uses two 5 V and two GND pins (see 7.0) so the pair shares the ~1.1 A. The centre pin is NC. Rate each power pin at 1 A or more. Accept the 2.8 mm part only if DK0 drop at 1 A is under 0.1 V | [EST] |
| Dock supply voltage | Must stay above the ETA6096 DPM threshold (4.53 V) at the pogo pads under ~1.1 A, or the charge current folds back. Use a 5.1 to 5.2 V supply and short, thick wiring | [DS] + [EST] |
| Divider load on the dock | Rev 8: 5.1k + 6.8k = 11.9k, ~0.42 mA at 5 V, from the dock only. The 510/680 fallback is ~4.2 mA and is used only if DK0 hot leakage fails. Trivial either way | [EST] |
| ESD | Pogo pads are exposed. The ETA6096 VIN has a 32 V standoff. GP27 is behind 5.1k, so a small TVS or 100 nF at the pin is cheap insurance | [DS] + [EST] |

### 7.2 Back-feed when undocked

| Path | Result | Tag |
| --- | --- | --- |
| USB_5V to Pico VBUS through D2 | D2 (B5819WS) has its **anode on Pico VBUS and its cathode on USB_5V**, so dock power cannot flow into Pico VBUS. Only diode reverse leakage gets through: uA range at 25 C, more when hot, into the Pico's VBUS pull-downs (R10/R1). Harmless | [SCH] |
| Pico VBUS sense | On the Pico 2 W, VBUS sense is **WL_GPIO2 on the CYW43439** (not GPIO24; on the W, GPIO24 is the wireless SPI data/IRQ line). Because of D2 it **does not see dock power**, as expected. It only goes high when a cable is in the Pico's own USB port. D2 leakage on a hot day could lift VBUS by a few tens to a few hundred mV, well below a logic high in normal conditions | Pico 2 W DS + [SCH] + [EST] |
| Battery back into USB_5V / pogo pads through the ETA6096 | The ETA6096 has an input OVP switch between VIN and PMID, and the datasheet gives only 20 uA quiescent at BAT (VBAT 3.6 V). There's no statement of a VIN back-drive path, so expect the pads to sit near 0 V when undocked on battery. The datasheet does not state reverse blocking explicitly, so **bench check: undocked, cell fitted, measure pogo 5V to GND (expect well under 0.5 V)** | [DS] + [EST] |
| **Surprise: pads go live from a USB cable** | If a cable is plugged into the board micro USB, the pogo 5V pad sits at the full USB 5 V. If a cable is in the Pico's USB, it sits at ~4.6 V (through D2). A short across exposed pads (keys, a metal desk) then shorts the host port, through D2 in the second case. The divider also reads "docked" whenever a cable is plugged in | [SCH] |
| Phase 0 part (rev 8) | **1N5822** reverse-block diode between the 5 V pogo rail and USB_5V, divider on the pogo side. A Schottky drop can put USB_5V at the charger input (ETA6096 VIN) under the 4.53 V cut-back; DK0 records that, and slower charging is accepted until v1. The diode is about 0.45 W while charging; DK0 reads a probe thermometer on the shelf over the bay every 30 s and stops charging above about 45 C. ICM-20948 die temperature is logged every 30 s with charge state as case-wide context only. Leakage rises when the diode is hot: DK0 warms it to about 50 C, undocked with USB in, and requires GP27 under 0.8 V (logic low). If that fails, swap the divider to 510/680 (same 0.571 ratio) and retest | [EST] |
| v1 part | Replace the 1N5822 with an ideal diode (TI LM66100, 1.5 A, ~80 mOhm, SC-70), still with the divider on the pogo side. The pads stay dead unless docked, and the drop stays clear of the 4.53 V DPM | [EST] |

### 7.3 Dock sense pin: GP27 (I2S BCK), final

**Decided (rev 8, sense read updated):** GP27 stays the dock sense pin, 5.1k/6.8k, ratio measured in DK0 and stored as build config (7.0). Firmware reads it as a digital input with pull-down and debounce, not an ADC read. DK0 hot leakage: GP27 stays under 0.8 V with the diode at about 50 C. GP22 is the SD card CS and is never used. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. The 5.6k/8.2k figures in the rest of this section are the previous pass. The GP14 analysis below is kept for history only; that rework is dropped.

**GP14 path (historical, dropped) [SCH]:** GP14 = net BEEP -> **R29 1 kOhm** -> base of **Q2 S8050** (NPN). **R31 10 kOhm** from base to GND. Emitter to GND. Collector to buzzer **B1** pin 2, B1 pin 1 to 3V3. Nothing else is on GP14 (schematic net BEEP and the Waveshare pinout image).

- Without rework, the divider (27.8k Thevenin, 2.96 V open circuit) drives the base through R29. The node is clamped near Vbe (~0.7 to 0.8 V), so GP14 **reads low** and Q2 is partly on, giving a buzzer tick or hum (it may also sound if B1 is an active type). **Rework is needed.**
- **Rework: remove R29.** GP14 is then fully isolated. R31 holds Q2 off and the buzzer stays silent. Leave Q2, R31 and B1 in place (or remove B1 too if you want the board quieter, not required). The handheld loses the buzzer.

**GP27 path [SCH]:** GP27 = net AUDIO_BCK, wired **directly** to PCM5101A pin 13 (BCK). Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. No series resistor, no pull-up or pull-down on the board. Also on the PCM5101A [SCH]: DVDD (pin 20) = **3V3 from the Pico** (on whenever the Pico runs). AVDD and CPVDD = 3V3_A from U1 (fed from VSYS). SCK, FLT, DEMP and FMT are tied to GND. XSMT is tied to 3V3.

| Check | GP27 | Tag |
| --- | --- | --- |
| BCK abs max | Digital input -0.3 to **3.9 V** (DVDD at 3.3 V). 2.96 V is fine. Even a 5.5 V dock gives 3.25 V | [DS] |
| Failsafe | Inputs are "failsafe LVCMOS Schmitt trigger", so a voltage on BCK is OK even with DVDD unpowered | [DS] |
| DAC VIH | 0.7 x DVDD = 2.31 V, so the DAC sees a static "high" on BCK. Harmless | [DS] |
| DAC pulls | The datasheet lists none on BCK. Input leakage is +/-10 uA max (IIH/IIL) | [DS] |
| Effect on the divider and ADC | Worst-case 10 uA x 3.3k (Thevenin of 5.6k/8.2k) = 0.03 V error. Typical leakage is far lower (nA), so in practice negligible. As a digital input it doesn't matter either way | [DS] + [EST] |
| DAC power state | With BCK held high while docked, the DAC sits in clock-halt **standby** (~1 mA) instead of power-down (power-down needs BCK and LRCK low for > 1 s). Undocked, the 8.2k pulls BCK low and power-down is allowed again. While docked the 1 mA comes from the dock, so it doesn't matter | [DS] |
| RP2350 side | GP27 is an ADC-capable pin, so **not 5 V tolerant** (keep it under IOVDD + 0.3 = 3.63 V; the divider gives at most 3.25 V even at 5.5 V). Firmware does not read it as an ADC. Docked and undocked are the digital level after debounce. With the LM66100 and the divider on the pogo side, a USB cable no longer reaches the divider, so the pin stays a logic low unless the dock is present (bench test DK3, under 0.8 V) | RP2350 DS + [EST] |
| Cost | Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. GP28 can take a VBAT divider or ETA6096 STAT | REQUIREMENTS_v0 |

**Decision: GP27.** No soldering, the buzzer stays, and the DAC is safe with the pin used as a digital input. Firmware never starts I2S/PIO audio. The GP14 + R29 rework is dropped. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later.

### 7.4 VIH check and divider values (current: 5.1k/6.8k, see 7.0; 5.6k/8.2k is the previous pass)

- RP2350, IOVDD = 3.3 V (RP2350 datasheet, table 1436): **VIH min 2.0 V**, VIL max 0.8 V, hysteresis 0.2 V. FT pads (GP14) take up to 5.5 V with IOVDD powered and 3.63 V without. 2.96 V gives ~0.96 V margin above VIH on either pin. Without the LM66100, a cable in the Pico USB would give 2.72 V and false-read as docked; with it on the pogo side, the divider sees no USB power. [DS]
- **RP2350-E9 (A2 stepping only):** a Bank 0 pad with its input buffer on, sitting between VIL and VIH, can source ~120 uA and hold itself near 2.2 V. Only a pull of **8.2 kOhm or lower** overcomes it. The earlier 47k/68k proposal had a 27.8k Thevenin resistance, so on an A2 chip the pin can **stick high after undocking** while the voltage decays through 0.8 to 2.0 V. [DS]
  - Check the chip marking on the Pico 2 W (RP2350A0A2 vs A0A4). A4 is not affected by E9.
  - **Previous pass: 5.6k top / 8.2k bottom**: 5 V x 8.2 / 13.8 = 2.97 V, Thevenin 3.3k, 0.36 mA from the dock only.
  - **Current (rev 8): 5.1k top / 6.8k bottom**: 5 V x 6.8 / 11.9 = 2.86 V, ratio 0.571, Thevenin about 2.9k, 0.42 mA from the dock only. Bottom 6.8k is still under the 8.2k E9 limit. Firmware stores the ratio DK0 measures and does not hardcode 6.8/11.9. Fallback if hot 1N5822 leakage fails DK0: **510 / 680 ohm**, same 0.571 ratio.
  - The docked test is the digital input, not an ADC read, so the 6.8k bottom resistor stays (it is under the 8.2k E9 limit) and firmware also enables the internal pull-down, then debounces. In digital mode the strong pull-down is what holds the pin.

### 7.5 Wake sources

| Source | Pin | Hardware | Notes | Tag |
| --- | --- | --- | --- | --- |
| Touch | GP17 | XPT2046 PENIRQ, active low, R7 100k pull-up to 3V3 | Works as a wake/edge source if the XPT2046 is left in power-down with PENIRQ enabled between reads | [SCH] |
| KEY1 | GP2 | SW1 to GND, **no external pull-up** | Needs the internal pull-up (pull-ups are not affected by E9) | [SCH] |
| Dock / undock | GP27 (digital input, pull-down, debounce, not ADC) | 5.1k/6.8k divider from the 5 V pogo rail, pogo side of the phase 0 1N5822 (7.0). GP22 is SD card CS and is never used. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. | Both edges are useful: dock = power present, undock = wake the screen / switch to battery mode. Deep sleep may use this edge | [SCH] + 7.0 |
| Pick-up | ICM-20948 accel, polled | **No IMU interrupt pin in v1.** INT still reaches GP22 only via R12 (NC). Fitting R12 means removing R14, and that **kills the SD card** | v1: power the magnetometer down at boot, leave the accel in low-power wake-on-motion, and poll the interrupt status register over I2C every 250 ms (tunable) while dimmed. Deep sleep wake sources are the button and a dock-sense change only. A fly-wire of INT stays out of v1 | [SCH] + demo code |
| LDR | GP26 (ADC0) | R8 photoresistor + R9 10k | **Not a wake source**: analog only, no comparator. Poll it on a timer | [SCH] |
| RESET | RUN | SW2 | Hard reset, not a wake | [SCH] |

Whether a given pin edge can bring MicroPython's rp2 `lightsleep` back depends on firmware support. Verify on the bench (no firmware written here).

### 7.6 Charger termination rule while docked

The system is fed from the charger output (USB_5V -> ETA6096 -> VBAT -> D1 -> VSYS). The ETA6096 only terminates when its **total output** (cell + system) falls below **130 mA** typ, and it has no timer.

- Screen full (~205 mA) or even dimmed 25 % (~103 mA, too close to 130 with tolerances) means **it never terminates**: the cell is held at 4.2 V for as long as it's docked.
- **Rule: when docked and the cell is near full, blank the backlight** (or hold it at 10 % or less: Pico ~65 + backlight ~12 + logic ~8 = ~85 mA, verify). Screen off with Wi-Fi is ~58 mA, which leaves ~70 mA of taper margin. On a 2000 mAh cell that ends charge at ~0.035C, essentially full.
- "Near full" without STAT: use the MAX17048 (VCELL of 4.1 V or more, so the CV phase has started, and CRATE falling to ~0) or, failing that, a voltage threshold.
- Touch while docked and full: show the screen for a timeout, then blank again.
- **Surprise: after termination the dock does not power the panel.** The charger stops switching, and the system runs from the cell through D1 until VBAT drops 160 mV (~4.05 V), then charging restarts. At ~58 mA that cycle repeats every few hours, with shallow cycles at high state of charge. That's much kinder than a permanent 4.2 V float, but the cell is never truly "resting". A dock that both shows the screen all day and spares the cell would need a hardware power path (dock 5 V straight to VSYS through an ideal diode). Note for v2.
- Wall build (USB, no cell): no termination issue. With no cell the charger output feeds VSYS directly. Check the ETA6096 no-battery behaviour on the bench (the datasheet lists "No-Battery detection"). The cleaner option is to power the wall build from the Pico's USB port, which feeds VSYS directly.

### 7.7 Power modes (design note, no firmware here)

- **Wi-Fi linger:** after the last user interaction or HA command, keep Wi-Fi up for a configurable linger time (e.g. 60 to 300 s) so follow-up taps stay fast, then drop the radio. This is the biggest saver: state C (~58 mA) vs state D (~25 mA), see 3.2.
- **Scheduled sync:** outside interaction, wake on a timer and sync, e.g. hourly, only inside an active window such as 07:00 to 21:00 (configurable). Each sync does **NTP first** (TLS certificate checks need a correct clock), then the HA state refresh, then the radio goes off again. Outside the window, no syncs, only user wake.
- **Wake sources configurable:** touch (GP17), KEY1 (GP2), dock/undock (GP27, see 7.3), timer, and later RTC alarm (7.8) or IMU motion (needs a fly-wire, 7.5). Each can be enabled or disabled in config.
- Docked overrides: when docked, follow the charger termination rule (7.6). Wi-Fi may stay up because power comes from the dock while charging, but after termination the panel runs from the cell again.

### 7.8 RTC (out of v1 unless phase 0 shows NTP over 3 s)

| Item | Detail |
| --- | --- |
| v1 | **Out of v1** unless phase 0 shows NTP over 3 s. The rows below are the design to use only if that measurement brings it back |
| Purpose | Keeps time across resets and through a flat main cell, so schedule windows (7.7) work before the first NTP sync. **NTP is still required for TLS** and stays the source of truth; the RTC is only a fallback and is set from NTP on each sync |
| Bus | I2C1 on the 3.3 V side: GP6 (SDA) / GP7 (SCL), 3V3 and GND from the Pico header (pins 9, 10, 36, 38), alongside the MAX17048 |
| Backup | Needs its own coin cell or supercap. A flat main cell means no 3V3 at all |
| Pull-ups | Board 4.7k + MAX17048 board 10k + typical RTC module 4.7k in parallel = ~1.9k, which is fine at 3.3 V (~1.7 mA sink). Remove module pull-ups if more devices are added |
| Alarm / wake | An RTC INT/SQW output as a wake source needs a free pin (GP28 or GP3). Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. |
| Module | The operator has one, **type to be confirmed** |

Address check on I2C1 (3.3 V side, plus the IMU behind the LSF0204):

| Device | Address | Clash? |
| --- | --- | --- |
| ICM-20948 (as fitted, AD0 pulled low by R35) | 0x68 | |
| AK09916 (only in ICM bypass mode) | 0x0C | |
| MAX17048 | 0x36 | no |
| **DS3231** | **0x68** | **Clashes with the ICM-20948.** Fix: move the IMU to 0x69 (remove R35 and pull AD0 to **1V8**, e.g. 10k to 1V8; AD0 is on the 1.8 V side, never tie it to 3V3), or drop the IMU |
| AT24C32 EEPROM on common DS3231 modules | 0x57 (A0 to A2 strappable, 0x50 to 0x57) | no |
| PCF8563 | 0x51 | no |
| RV-3028-C7 | 0x52 | no |

Case: reserve about **20 x 15 x 5 mm** for the RTC, e.g. in the free zone right of the Pico (1.9 / 4) next to the cell, away from the Pico antenna end. That size fits small PCF8563 / RV-3028 breakouts or a mini DS3231 "Pi" module. **The common DS3231 ZS-042 board (about 38 x 22 mm, with a CR2032 holder) does not fit that allowance.** It also has a charging diode/resistor feeding the coin cell, meant for LIR2032; with a non-rechargeable CR2032 that diode or resistor should be removed. Confirm the module type before reserving space.

## 8. Sources

Cited datasheet sources are local only. They are not in the repo.

- Waveshare Pico-Eval-Board wiki: https://www.waveshare.com/wiki/Pico-Eval-Board
- Schematic: https://files.waveshare.com/upload/9/9e/Pico-Eval-Board.pdf
- Dimension drawing: https://www.waveshare.com/w/upload/1/10/Pico_Eval_Board_Spec001.jpg
- Pinout image: https://www.waveshare.com/w/upload/c/c0/Pico-Eval-Board-details-inter.jpg
- Demo code (ICM address 0x68, AK09916 0x0C): https://files.waveshare.com/upload/5/5a/Pico-Eval-Board-Code.zip
- ETA6096 datasheet: https://datasheet.lcsc.com/datasheet/pdf/d82126163ae6546187e6b9824fa38a5d.pdf?productCode=C7465538 and http://www.eta-semi.com/wp-content/uploads/2022/03/ETA6096_V1.4.pdf
- Raspberry Pi Pico 2 W datasheet: https://datasheets.raspberrypi.com/picow/pico-2-w-datasheet.pdf
- Pico W vs Pico 2 W power measurements (peppe8o): https://peppe8o.com/raspberry-pi-pico-w-power-consumption/
- Pico 2 W power short: https://www.youtube.com/shorts/loiJWJ7GjLA
- 3.5 in ILI9488 IPS module backlight and thickness reference (4D Systems): https://resources.4dsystems.com.au/datasheets/4dlcd/4DLCD-35480320-IPS/
- TI PCM5101A datasheet: https://www.ti.com/lit/ds/symlink/pcm5101a.pdf
- Adafruit MAX17048 #5580: https://www.adafruit.com/product/5580 and pinouts: https://learn.adafruit.com/adafruit-max17048-lipoly-liion-fuel-gauge-and-battery-monitor/pinouts
- SparkFun Qwiic MAX17048 (retired): https://www.sparkfun.com/qwiic-fuel-gauge-max17048.html
- SparkFun Battery Babysitter (BQ27441): https://www.sparkfun.com/sparkfun-battery-babysitter-lipo-battery-manager.html
- LC709203F replacement by MAX17048 (Adafruit blog): https://blog.adafruit.com/2022/08/11/the-great-search-a-non-sense-resistor-lipoly-battery-monitor-replacement-for-lc709203-thegreatsearch-digikey-digikey-adafruit/
- RP2350 datasheet (VIH table 1436, erratum E9): https://pip-assets.raspberrypi.com/categories/1214-rp2350/documents/RP-008373-DS-2-rp2350-datasheet.pdf
- TI LM66100 ideal diode: https://www.ti.com/product/LM66100
- Li-ion charging temperature limits (Battery University BU-410): https://batteryuniversity.com/article/bu-410-charging-at-high-and-low-temperatures

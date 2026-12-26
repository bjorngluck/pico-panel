# Pico Panel: Firmware Implementation Plan v0 (rev 7)

Status: draft for the operator. Author: Panel Firmware Eng. Date: 2026-10-25, rev 7.
Authority: `REQUIREMENTS_v1.md` (rev 8) wins. `REQUIREMENTS_v0.md` section 13 (D1 to D10) applies only where v1 is silent. Hardware facts: v0 sections 4 and 5, `docs/HW_NOTES_v0.md` (section 7 for dock and wake, rev 8). Security: `docs/THREAT_MODEL_v0.md` v0.2 incl. sections 4b and 4c (read only, not edited).
Scope: phase 0 bring-up and the v1 MVP firmware, plus the phase 2 firmware items v1 already names. Items owned by another role are marked **HANDOFF** and not decided here.

Citation shorthand:
- `PY/` = MicroPython demos in the Waveshare archive (see `research/SOURCES.md`), `C/` = Pico SDK demos in the same archive
- `R1 n` = `REQUIREMENTS_v1.md` section n (`R1 BM` = its Build model subsection); `R0 n` = `REQUIREMENTS_v0.md` section n; `Dn` = R0 section 13 item n
- `HW n` = `HW_NOTES_v0.md` section n; `TM n` = `THREAT_MODEL_v0.md` section n (`TM 4b Rn` = finding Rn in section 4b, `TM 4c Gn` = gap Gn in section 4c)

Every number marked **(est)** is a calculation, not a measurement, until the phase 0 bench replaces it.

### Changes in rev 7
- KEY1 (GP2) and RESET are reachable from outside the case. Nothing at boot may depend on them: no recovery, factory reset, re-pairing, REPL, or safe mode.
- Display strip bench requests 24 MHz and prints the actual baud from `str(spi)`. On this 150 MHz Pico 2 W, a request of 18.75 MHz ran at 12 MHz and 37.5 MHz ran at 24 MHz. Limits stay 20 ms per strip and 150 ms full screen. 37.5 MHz stays an INFO sweep.
- DK0 charge run: a probe thermometer on the shelf over the diode bay, stop charging above about 45 C. The ICM-20948 die temperature is logged too, but it is case-wide only and is not the stop signal.
- M0 spells out the spike: heap checkpoints, timings, Wi-Fi RSSI, one JSON line.
- New 5.2b: Wi-Fi RSSI with the cell in and out and in the case; WARN if the cell costs more than 6 dB.
- New 5.2a: phase 0 script thresholds in one table.
- New test IM0 for the polled pick-up wake.
- 4.4: if NTP is slow, any RTC is display-only, and the DS3231 address clash is noted.
- Production build disables the UART REPL console. Only the bench build keeps it.
- Dock sense stays on GP27 and is read as a digital input with pull-down and debounce, not an ADC read. GP22 is the SD card CS and is never used. DK0 hot leakage: GP27 stays under 0.8 V (logic low) with the diode at about 50 C.
- Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later.

### Changes in rev 6
- G15 panel side of the pairing commit. The panel writes the issued key into the reserved sector with the state byte left at 0xFF (pending, the value at write time), reads it back, then sends an HMAC-SHA256 of the bridge nonce made with that key. If the readback fails, the MAC is rejected, or 60 s pass: erase the sector, verify every byte reads 0xFF, and show "pairing failed, new code needed". After the bridge acks the MAC, program the state byte to 0x00 (confirmed). That is a 1-to-0 write with no erase. At boot, any state other than 0x00 means erase the sector, verify 0xFF, and show unpaired.
- Bench test PG3: cut power after the sector write and before the MAC, then reboot.
- DK0 follows R1 rev 8. Phase 0 reverse-block diode is the 1N5822; measure its leakage undocked with USB in, diode warmed to about 50 C, and rev 6 required ADC1 under 0.5 V (withdrawn in rev 7: digital input, GP27 under 0.8 V). If that fails, swap the divider to 510/680 (same 0.571 ratio) and retest. If USB_5V at the charger input (ETA6096 VIN) lands under the 4.53 V cut-back, accept slower charging until the LM66100 in v1. During the charge run, a probe thermometer (thermocouple or NTC probe, taped to the shelf over the diode bay) is the shelf warmth check. Read it every 30 s, or touch-check it if no probe is to hand. **Stop charging if the shelf goes above about 45 C**: the cell pocket is right under that 1.2 mm shelf, and Li-ion should not charge above about 45 C (HW 5). The 1N5822 dissipates about 0.45 W in the chin bay. ICM-20948 die temperature is logged every 30 s next to charge state as context only: it measures the whole case, not the bay, so it lags and reads low. Dock-sense divider is 5.1k/6.8k; the ratio firmware uses is the DK0 measurement, stored as build config, not a hardcoded constant.
- Pick-up to wake is polled (R1 rev 8): magnetometer off, low-power accel with wake-on-motion, interrupt status read over I2C every 250 ms while dimmed. No IMU interrupt pin in v1.
- Phase 0 bench scripts in `tests/bench/` print PASS/FAIL against the thresholds in this file. `mem_spike.py` prints WARN, not FAIL, when NTP takes over 3 s, with the text "RTC returns for display only" (R1 rev 8: an RTC stays out of v1 unless phase 0 shows that). TLS still runs when settime succeeded. The display strip bench requests 18.75 MHz; 37.5 MHz is an INFO sweep only. Rev 7 requests 24 MHz instead and prints the actual baud from `str(spi)`.

### Changes in rev 5
- Firmware items from TM 4c folded in: G1 (pad takes 8 or more digits, never logged), G2 (key class, bench image removes a production key), G3 (accepted risk, 6.4), G5 (personalised UF2 handling), G6 (key in a reserved flash sector outside LittleFS, verified erase), G7 (256-bit key, 12 month re-pair reminder), G10 (build time floor for NTP), G11 (atomic config, strict schema, sensitive flag from bridge only), G13 (vendored deps with a SHA-256 lock verified at build), G14 (suspended screen).
- Architect decisions: factory reset wipes the panel key only, calibration stays; recalibration is the 5 s hold during the boot splash (decided); power manager and digits pad are phase 1.
- Sequencing: phase 1 targets non-sensitive entities only; the PIN flow is gated on the bridge phase 2 PIN stack. Sensitive domains: `lock`, `alarm_control_panel`, `cover` (bridge enforced).
- New bench tests SG2, SG10, SG11, SG13, RS1. DK3 pass is now the same 0.5 V limit as PG2.

### Changes in rev 4 (kept for history)
- Dock sense final on GP27 (rev 4 used ADC1; rev 7 is a digital input, not ADC) with 5.6k over 8.2k on the pogo side of the LM66100; no audio or I2S on dock builds; GP14 buzzer only; tamper not in v1. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later.
- Docked charge rule (VCELL at least 4.1 V, CRATE near 0, backlight off or 10 percent or less). Bench image keeps the bridge client with bench-class keys. Pinned shared flash layout.

Kept from rev 3: hardened image (4.0), two-step provisioning with pairing (4.1), one `DataSource` interface, TLS with pinned CA and fail-closed NTP, configurable NTP host, frame cap patch, config pull without signature, PIN widget with bridge nonce, power manager as MVP core, touch at 2 MHz, SD on SPI0 and out of MVP, placeholder JSON fixture.

---

## 0. What the research folder contains

| Item | What it is | Used for this plan |
| --- | --- | --- |
| Waveshare wiki (download; see `research/SOURCES.md`) | Vendor wiki page | Spec table only (ILI9488, 480x320, "SPI", IPS). Warns that upstream Pico 2 MicroPython may not be recognised. |
| Waveshare dimension drawing (download; see `research/SOURCES.md`) | Dimension drawing | Case facts, **HANDOFF Panel Hardware** |
| Waveshare getting-started screenshots (download; see `research/SOURCES.md`) | IDE, Thonny and UF2 copy screenshots | No firmware facts |
| Waveshare demo archive (`Pico-Eval-Board-Code.zip`; see `research/SOURCES.md`) | Vendor demo archive | Download when needed. Audio is out of the MVP. |
| Vendor MicroPython demos 01 to 09 plus two UF2 images | From the Waveshare archive | Main source for pin map, display and touch facts |
| Vendor Pico SDK demos 01 to 08 | From the Waveshare archive | Second source for the LCD and touch driver |

The schematic is not in this tree; Panel Hardware keeps local copies under `hardware/src/`. Pins below are verified against vendor demo code; schematic-only facts are cited to HW_NOTES.

---

## 1. Phase A: verified pin map and bus facts

### 1.1 Pins

| GPIO | Function | Evidence | Status |
| --- | --- | --- | --- |
| GP8 | LCD DC | `PY/07_SPI/LCD/LCD_TEST.py:7`, `C/06_SPI/lib/config/DEV_Config.h:26` | Verified (2 sources) |
| GP9 | LCD CS | `LCD_TEST.py:8`, `DEV_Config.h:27` | Verified |
| GP10 | SPI1 SCK | `LCD_TEST.py:9`, `DEV_Config.h:28`, `PY/07_SPI/XPT2046/XPT2046_TEST.py:4` | Verified |
| GP11 | SPI1 MOSI | `LCD_TEST.py:10`, `DEV_Config.h:30` | Verified |
| GP12 | SPI1 MISO (touch data back) | `LCD_TEST.py:11`, `DEV_Config.h:31` | Verified |
| GP13 | Backlight enable, PWM (slice 6, channel B) | `LCD_TEST.py:12,166-172`, `DEV_Config.h:29`, `C/06_SPI/lib/lcd/LCD_Driver.c:33-39` | Verified. HW 1.5: R6 10k pull-up to VSYS, backlight ON by default. Drive low first thing at boot (R1 8). |
| GP15 | LCD reset | `LCD_TEST.py:13`, `DEV_Config.h:25` | Verified |
| GP16 | Touch CS | `LCD_TEST.py:14`, `DEV_Config.h:32`, `XPT2046_TEST.py:6` | Verified |
| GP17 | Touch pen IRQ (active low) | `LCD_TEST.py:15,34,200`, `DEV_Config.h:33`, `XPT2046_TEST.py:5,11` | Verified. Demo sets no internal pull (`LCD_TEST.py:34`), C pull-up commented out (`DEV_Config.c:48`). R0 4.2: external 100k pull-up. |
| GP27 | **Dock sense (final):** digital input with pull-down and debounce, not an ADC read. The 5 V pogo rail feeds 5.1k over 6.8k (about 2.86 V at 5.0 V, ratio 0.571). The 6.8k is the pull-down. Divider on the pogo side of the phase 0 1N5822 (LM66100 in v1). Not 5 V tolerant; the divider stays below 3.3 V even at 5.5 V. Hot leakage limit: under 0.8 V, logic low, with the diode at about 50 C (DK0). Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. | R1 8, HW 7 | Not exercised by any demo. DK0, DK3. |
| GP14 | Buzzer (transistor driven, HW 7.3). Out of the MVP; firmware leaves it as an output held low. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. | R0 4.2, HW 7.3 | Not exercised by any demo |
| GP6, GP7 | I2C1 SDA, SCL, 3.3 V side, 4.7k pull-ups (HW 1.7). ICM-20948 at 0x68 (HW 1.7), MAX17048 fuel gauge at 0x36 (R1 8) | `PY/06_I2C/I2C_TEST/I2C_TEST.py:3,10` | Verified for the bus. v1 powers the magnetometer down at boot and uses the accelerometer only (4.10). No IMU interrupt pin. |
| GP2 | KEY1, **internal pull-up** (no external pull-up, HW 7.5). Reachable from outside the case, same as RESET. Nothing at boot may depend on it for a privileged action. Deep-sleep wake source. Waking returns to the normal app. | R0 4.2, HW 7.5 | Not exercised by any demo. Checked in H9. |
| GP26 | LDR, ADC0 | `PY/04_ADC/ADC.py:5`, `C/03_ADC/03_ADC.c:6,20` | Verified. LDR dimming is phase 2 (R1 9). |
| GP4 | WS2812B data (PIO) | `PY/08_PIO/ws2812b/ws2812b.py:26` | Verified. Cut from MVP. |
| GP0, GP1 | UART0 to CP2102 | `PY/05_UART/UART.py:4` | Verified. No REPL here in non-bench images (R1 SEC-12, H3). |
| GP5, GP18, GP19, GP22 | SD in SPI mode on **SPI0** (SCK, MOSI, MISO, CS). **GP22 is the SD card CS. Never use it** (not dock sense, not an IMU interrupt). | `PY/09_SD_CARD/Mount/boot.py:6-17`, `C/08_SD_CARD/examples/command_line/config/hw_config.c:50-53,84` | Verified. SD is on SPI0, not SPI1, and is out of the MVP. Firmware never touches these pins. |
| GP3, GP28 | Were I2S data and LRCK | R0 4.2 only | Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. |
| GP25 | Demos use it as "LED" | `PY/01_Blink/Blink.py:3`, `PY/02_GPIO/GPIO.py:12`, `PY/03_PWM/PWM.py:5`, `PY/05_UART/UART.py:5`, `C/01_GPIO/GPIO.c:4` | **Do not use on Pico 2 W.** Wireless chip pin (R0 4.4, HW 1.6). Use `Pin("LED")`. |
| GP29 / ADC3 | VSYS/3 | HW 1.6 | Not trusted (shared with Wi-Fi, R1 8). Not used. |

KEY1 (GP2) and RESET are reachable from outside the case. Nothing at boot may depend on them for a privileged action. That rules out recovery, factory reset, re-pairing, the REPL, and safe mode.
GP2 stays the deep-sleep wake source, and waking only returns to the normal app. Wake setup and resume to the normal app are allowed. Button-triggered privileged boot actions are banned.

### 1.2 Bus facts

- **SPI1 carries exactly two devices: LCD (CS GP9) and touch (CS GP16).** SD is on SPI0 (`boot.py:9-17`) and is out of the MVP.
- **LCD clock requested by the Python demo: 60 MHz** (`LCD_TEST.py:40,219`). RP2350 SPI clock is clk_peri / (even prescale x (1 + SCR)); at 150 MHz the top steps are 75, 37.5, 25, 18.75 MHz, so 60 MHz requested gives **37.5 MHz actual (est)**. R1 7.3 confirms with `print(spi)`. On the Pico 2 W bench at 150 MHz, a request of 18.75 MHz ran at 12 MHz and 37.5 MHz ran at 24 MHz. The phase 0 bench (`tests/bench/display_strip.py`) requests **24 MHz** and prints the actual baud from `str(spi)`. A strip median over 20 ms fails, and a full screen of 8 strips over 150 ms fails. 37.5 MHz is an INFO sweep only.
- **The C demo never runs the LCD fast:** 5 MHz at init (`C/06_SPI/lib/config/DEV_Config.c:69`), 3 MHz for touch then 18 MHz (`C/06_SPI/lib/lcd/LCD_Touch.c:64,72`), 10 MHz to draw and 5 MHz after (`LCD_Touch.c:713,829`).
- **Touch clock: fixed at 2 MHz** (R1 7.4). The C source says "A cycle of at least 400ns" (`LCD_Touch.c:31`), i.e. 2.5 MHz maximum; both demos exceed it (5 MHz at `LCD_TEST.py:201`, `XPT2046_TEST.py:4`; 3 MHz at `LCD_Touch.c:64`). The bench may try 2.5 MHz, never above.
- **CS sharing:** both CS lines start high (`LCD_TEST.py:36,39`, `DEV_Config.c:50-51`); only one is ever low.
- **MISO** is driven only by the touch controller in practice; the C demo's LCD ID read (`LCD_Driver.c:462-473`) is not used by firmware.
- **SPI mode 0, MSB first, 8 bit** (`LCD_TEST.py:40`).
- **Touch read sequence:** 0xD0 (X), read 2 bytes, shift right 3; then 0x90 (Y) (`LCD_TEST.py:206-213`, `LCD_Touch.c:24-45`). Dummy byte must be 0x00, never 0xFF (`LCD_Touch.c:37-39`).

### 1.3 Display init and pixel format (`LCD_TEST.py:63-125`)

Reset (`65-70`, 5/10/5 ms; C uses 500/500/500 ms at `LCD_Driver.c:24-32`), 0x21, 0xC2=0x33, 0xC5=00 1E 80, 0xB1=0xB0, 0x36=0x28, 0xE0/0xE1 gamma, **0x3A=0x55 (RGB565)** (`114-115`), 0x11 plus 120 ms, 0x29, 0xB6=00 62, 0x36=0x28 again. 0x36=0x28 sets MV (landscape) and BGR; matches C `D2U_L2R` (`LCD_Driver.h:59`, `LCD_Driver.c:316-320`). Demo colour constants are byte-swapped/BGR (`LCD_TEST.py:20-22,227`); fixed by one `rgb565()` helper (D3).

### 1.4 Demo quirks to avoid copying

- Byte framing per CS cycle differs: Python 1 byte per parameter (`LCD_TEST.py:54-60`), C 2 bytes (`LCD_Driver.c:63-68`). D1 settles it; strobe logic **HANDOFF Panel Hardware**.
- Per-byte `bytearray` allocation (`LCD_TEST.py:51,59`); `draw_point` bug `bytearray(color>>8)` (`194-195`); new PWM per call (`166-172`); two new SPI objects per touch (`201,219`).
- Hardcoded touch mapping (`LCD_TEST.py:241-246`, `LCD_Touch.c:597-601`): replaced by stored calibration.
- `PY/02_GPIO/GPIO.py:4,8` drives GP15/GP16 (LCD reset, touch CS): never run on the panel.
- `PY/06_I2C/I2C_TEST/I2C_TEST.py:7-19` expects one device; with the gauge fitted it reports two. Expected.
- Shipped UF2s are Pico 2 non-W v1.24 preview and a 2021 Pico image (`PY/00_UF2/`): not used (R1 SEC-10).

---

## 2. Phase B: display driver (`hal/display_ili9488`)

### 2.1 Interface
- `init()`: GP13 low first, reset, init sequence (framing per D1), backlight PWM created once at 1 kHz (`LCD_TEST.py:168`).
- `set_window`, `blit` (one `spi.write` per region, `LCD_TEST.py:139-145`), `fill_rect` (repeated small chunk), `sleep(on)` (0x10/0x11). No pixel reads.

### 2.2 Framebuffer strategy (R1 4)
- No full or half framebuffer (307,200 and 153,600 bytes, `LCD_TEST.py:26-27,42`).
- Primary: one reusable 10 to 20 KB widget buffer, allocated once at boot after the TLS link is up (4.8). Tiles of 110 x 140 (30,800 bytes) render in bands, for example 110 x 80 (17,600 bytes).
- Phase 0 baseline / fallback: 480x40 strip, 38,400 bytes.
- Dirty rectangles; each widget redraws its own background. Fonts: 1-bit, frozen, two sizes, no AA, no glyph cache.
- Since every shipped image is a custom build anyway, a small C module for region blits and glyphs is a cheap option if D4 shows Python rendering is the bottleneck (R1 BM). Not decided here: **HANDOFF Panel Architect**, after phase 0 numbers.

### 2.3 Throughput math (all **(est)**, wire time only: bytes x 8 / clock)

| Region | Bytes | 37.5 MHz | 25 MHz | 18.75 MHz |
| --- | --- | --- | --- | --- |
| Full screen 480x320 | 307,200 | 65.5 ms | 98.3 ms | 131 ms |
| Demo half buffer 480x160 | 153,600 | 32.8 ms | 49.2 ms | 65.5 ms |
| Strip 480x40 | 38,400 | 8.2 ms | 12.3 ms | 16.4 ms |
| Tile 110x140 | 30,800 | 6.6 ms | 9.9 ms | 13.1 ms |
| Region 100x100 (R1 7.3) | 20,000 | 4.3 ms | 6.4 ms | 8.5 ms |
| Band 110x80 | 17,600 | 3.8 ms | 5.6 ms | 7.5 ms |

Per-blit overhead is a few hundred microseconds (est), measured in D4. G2 (150 ms) has wide margin.

### 2.4 Bench tests (phase B)

| ID | Test | Pass | Fail action |
| --- | --- | --- | --- |
| D0 | Flash upstream RPI_PICO2_W (SHA-256 recorded); `import network`; `Pin("LED")` blinks; nothing drives GP25. Run `LCD_TEST.py` and `XPT2046_TEST.py` unchanged (R1 7.2). | REPL up, both demos work | Build upstream from a pinned commit; never the vendor UF2 |
| D1 | Init with 1-byte and with 2-byte framing, full-screen fill | Exactly one variant is clean and oriented; recorded | **HANDOFF Hardware** |
| D2 | `print(spi)` after requesting 60, 40, 30, 20 MHz | Actual baudrates recorded | n/a |
| D3 | Colour bars and 1 px border via `rgb565()` | Colours correct, edges complete, origin top left | Adjust swap/BGR or 0x36 |
| D4 | Time 100 blits per region size and clock | Within 1.5x of 2.3; highest clean clock over 1,000 frames | Step down a clock |
| D5 | 30 min random rectangles | No corruption; `gc.mem_free()` drift under 2 KB | Lower clock, find leaks |
| D6 | Power-on backlight behaviour with GP13 driven first | No full-brightness flash beyond time to first instruction | Hardware note on R6 |

---

## 3. Phase C: touch driver (`hal/touch_xpt2046`, SPI1 shared)

### 3.1 Bus arbitration
One SPI1 object, two modes: `lcd` (clock from D4) and `touch` (**2 MHz**), switched with `spi.init(baudrate=...)`, never a new object (R1 7.4). LCD CS and touch CS never low together. Touch polling runs inside the render-and-touch task between blits (R1 3), so no lock is needed.

### 3.2 Sampling and filtering
Sample only when GP17 is low (`LCD_TEST.py:200`, `LCD_Touch.c:155`); no internal pull-down (E9). 5 samples per axis, drop min and max, average 3 (`LCD_Touch.c:55-92`); two reads must agree within 50 counts (`LCD_Touch.c:118-141`). About 50 Hz while pen down; 2 valid reads for "down", 3 empty for "up". Preallocated buffers.

### 3.3 Calibration
3-point affine fit plus a 4th check point (R1 7.5; precedent `LCD_Touch.c:454-455`); redo if the check misses by more than 8 px. Stored in local flash (R1 3), schema-checked on read (4.0). Runs when missing. A factory reset does **not** wipe calibration (Architect decision, 4.1).

**Recalibration (decided, Architect):** hold a finger or stylus anywhere on the screen for 5 s during the boot splash, then tap the first crosshair to confirm. Detection uses only the pen IRQ (GP17) and a hold timer, not coordinates, so it still works when the stored calibration is badly off, and it needs no network. Calibration grants nothing, so a stranger triggering it is a nuisance only. The new calibration is written atomically to LittleFS (4.9 write rule); the old one stays until the new one passes the 4th point check. Tested in T5.

### 3.4 Bench tests (phase C)

| ID | Test | Pass | Fail action |
| --- | --- | --- | --- |
| T0 | GP17 idle level, no internal pull, 60 s, with LCD blitting | High idle, low on touch, no glitches | Internal pull-up (never pull-down) |
| T1 | Raw reads at 2 MHz, then 2.5 MHz (never above); time a mode switch | Spread under 30 counts at 2 MHz; switch under 200 us | Stay at 2 MHz, or 1 MHz |
| T2 | 15-point grid after calibration | 90 percent within 8 px, all within 15 px | Filtering, pressure gate |
| T3 | Touch during continuous strip blits, 5 min | No corruption, no wrong points | Fix sequencing |
| T4 | IRQ low to highlighted tile blitted | Under 150 ms (G2), target under 50 ms | Profile render path |
| T5 | Recalibration: hold 4.9 s, then 5 s, during the splash; with calibration deliberately skewed; cancel by not tapping the crosshair | 4.9 s does nothing; 5 s starts calibration even when skewed; cancel keeps the old calibration; key sector untouched | Fix hold timer |

---

## 4. Phase D: images, provisioning, network, data source, config, power

### 4.0 Hardened image (dock, handheld and wall builds)

Basis: R1 6 (preamble, SEC-6, SEC-12, image separation), TM 3f mitigation 2, TM 4b R1, R2, R10, R11. Applies to every non-bench image.

1. **Frozen entry only.** A custom rp2 build from a pinned upstream commit, with the port's boot sequence patched so it never executes `boot.py` or `main.py` from the filesystem. The entry point is a frozen module. The patch is a small reviewed diff kept with the build scripts; CI builds the public variant from it (4.1 covers the personalised variant).
2. **Import path locked first.** The frozen entry's first statements set `sys.path[:] = ['.frozen']` before any other import. The stock rp2 path puts `''` (the flash filesystem root) before `.frozen`, so a dropped file such as `bridge_client.py` would shadow the frozen module. `/lib` is also removed. No import ever takes a name from config or from a file.
3. **No REPL.** USB CDC REPL disabled in the build (TM 3f suggests `MICROPY_HW_ENABLE_USBDEV` 0; the Pico USB port then only matters for BOOTSEL), and `MICROPY_HW_ENABLE_UART_REPL` pinned to 0 explicitly in the board config so a future default cannot turn it on. WebREPL compiled out as well. Updates only by BOOTSEL and UF2. `firmware/uart_app.py` is the UART0 reader: fixed 4-byte frames only (`0xE7`, `0x10`, code, crc), and bytes 0x01 through 0x05 are dropped before they enter the frame buffer (Ctrl-A, Ctrl-B, Ctrl-C, Ctrl-D, Ctrl-E). It never attaches GP0/GP1 to the interactive console. The UI calls `service()` once per turn, so a cable on the CP2102 cannot stop the UI. The closed-case check is in `tests/bench/README.md`.
   - **Plain limit:** this only raises the effort. BOOTSEL is in the RP2350 boot ROM, so anyone holding the panel for a minute can still dump or rewrite the whole flash, including the frozen secrets and the panel key. v1 programs no OTP and no secure-boot fuses (TM 3a, TM 4b R17). The controls that bound a stolen panel are the bridge allow-list, the bridge-side PIN with lockout, key revocation, and the per-device PSK.
4. **Writable flash holds data only:** the **key sector** (panel key record from pairing, a reserved 4 KB sector outside LittleFS, 4.1a) and, in LittleFS, `config.json`, the last-good config, the config version high-water mark, and touch calibration. Every file and the key record are checked on every read (schema, or magic and CRC for the key record); one that fails is treated as missing (key missing means enrollment, calibration missing means calibrate, config missing means last-good, then a "no config" screen). Config can never change the bridge host, CA pin, Wi-Fi settings or keys: those are frozen into the image (4.1) or issued by pairing, and the config schema has no keys for them, so any attempt fails validation. Rollback never lowers the version high-water mark (4.9).
5. **Recovered or lost-then-found panels are reflashed:** full flash erase first, then a fresh personalised UF2 and a new pairing (the old key was revoked by the runbook, R1 6.1). The panel is never put back into service as found.
6. **Boot-time file check (defence in depth only):** the frozen entry lists the flash root and `/lib`; any `.py` or `.mpy` file found is not executed (points 1 and 2 already ensure that), raises a local warning entity (`local:device.integrity`) and is reported to the bridge on connect. Firmware does not delete the files. The bridge decides what to do with the report (**HANDOFF Panel Security**).
7. **Logging:** status codes only on UART0 at a minimal level, never secrets, keys, PIN or enrollment code digits, auth messages or headers (TM 2 T9). A build flag can turn UART logging off.

**Bench image** (separate manifest, R1 BM and SEC-14): keeps the USB REPL and runs `.py` files from flash for fast iteration. The production build disables the UART REPL console. Only the bench build keeps it. It **keeps the bridge client**, so the phase 1 main path can be developed against the bridge, and authenticates only with **bench-class keys** (never granted PIN or sensitive actions whatever the config says, expire after 30 days, marked as bench in bridge logs; the bridge enforces this). The direct-HA DataSource is included only when its build flag is on; its throwaway non-admin HA token is revoked when bench work ends. The bench image **never gets production values**: no production Wi-Fi PSK, no production bridge key, no frozen production build file. A production key never touches a bench image or any REPL. A bench image is never handed out or left in a dock.

**Production key found by a bench image (TM 4c G2):** the key record stores its class (`bench` or `prod`, 4.1a). At boot, before the REPL or any user `.py` runs (frozen `_boot` hook in the bench image), a bench image that finds a `prod` record: (1) asks the bridge to revoke it, best effort, authenticated with that key over pinned TLS, only if the frozen bench values can reach a bridge; (2) erases the key sector and verifies all 0xFF; (3) shows **"production key removed"** until tapped; (4) logs the event as a status code only. If the revoke could not be sent, the screen also says "revoke on the bridge by hand". **Scope:** this catches an accidental bench reflash of a production panel only. A hostile image simply skips the check; that case is the accepted risk G3 (6.4). Tested in SG2.

**Measurement on hardened images:** with no REPL, phase 0 numbers for the bridge path (M3, S1 to S4) come from a **test variant** of the dock image that adds a `memlog` build flag (memory stats as status lines on UART0, nothing secret), built with the bench bridge stub's placeholder host `<bench-host>` and a throwaway test CA. It never carries production values.

### 4.1 Provisioning (two steps; supersedes all earlier provisioning text)

**Step 1: build the personalised dock UF2 locally.**
- Input: a git-ignored local build file per panel (for example under `local/build/`), holding the bridge host, port and path, the TLS `server_hostname`, the CA pin, the IoT Wi-Fi SSID and the **per-device PSK**, and the NTP host (placeholder values only in the committed example file).
- The build script turns it into a frozen module in a temporary build directory, builds the hardened image, and deletes the temporary directory.
- **The personalised UF2 is a secret (TM 4c G5):** local build only, never CI, never a release artefact. The build script writes it, and the generated build file, to a git-ignored output path **outside any synced or backed-up folder** (for example `<local-out>/`, checked by the script against a configured list of synced roots and refused if inside one). File name is the panel id only (`<panel-id>.uf2`), no host, SSID or owner in the name. Its SHA-256 is recorded locally, never in git or CI. It is **deleted after flashing** (the flash helper deletes it once the panel pairs), or kept only in the password manager. One UF2 per panel.
- **Build time floor (TM 4c G10):** the build script freezes `BUILD_TIME` (UTC seconds) into every image, bench included (4.5).
- **Vendored dependencies (TM 4c G13):** micropython-lib modules (`aiohttp` and its deps) are vendored at pinned commits, with a lock file of SHA-256 per vendored file. The build verifies every file against the lock before freezing and fails on any mismatch, extra or missing file. The MicroPython upstream commit is pinned the same way. The public image is built in CI from the pinned commit and lock; the dock UF2 is built locally from the same commit and lock. Tested in SG13.
- gitleaks blocks `*.uf2` and the local build file pattern (R1 SEC-9). Setting that up belongs to whoever creates the repo; nothing here touches git.
- Public releases are the same code with no baked values. On boot they show "not provisioned" and open no network connection.

**Step 2: flash and pair.**
- Flash by BOOTSEL. First boot: GP13 low, display up, calibration if missing, Wi-Fi with the frozen SSID and PSK, NTP, TLS to the frozen bridge host with the frozen CA pin.
- No panel key on flash: the panel shows the digits pad and asks for the **enrollment code**: numeric, single-use, valid 10 minutes, issued by the bridge, **at least 8 digits** (TM 4c G1). The pad accepts 8 to 12 digits (the bridge sets the length; the panel enables Send only from 8). Wrong-attempt limits are the bridge's.
- Digits are held in a `bytearray` (never a `str`), masked on screen, sent once over the pinned TLS link, then the buffer is overwritten. **The panel never logs the code** (UART, memlog, integrity report or error text), not even its length. Checked in H6.
- On success the bridge returns the panel key: **one random 256-bit key minted by the bridge at pairing** (TM 4c G7), of the code's class, and holds that key as pending. A pending key can call no action. The panel side of the commit (G15, 4.1a) is:
  1. Write the key into the reserved sector with the state byte left at 0xFF (pending). 0xFF is the erased value, so it is the value at write time. Read the sector back.
  2. If the readback matches, send an HMAC-SHA256 of the fresh bridge nonce, made with that key, over the pinned TLS link.
  3. After the bridge acks the MAC, program the state byte from 0xFF to 0x00 (confirmed). That is a 1-to-0 program of one byte, with no erase. Then reconnect authenticated.
- If the readback fails, the bridge rejects the MAC, or 60 s pass with no ack: erase the sector, read it back, and require every byte to be 0xFF. Then show "pairing failed, new code needed". The bridge deletes the pending key and the enrollment code is spent, so a retry needs a new code.
- If the code is rejected or expired before a key is issued, the panel shows "code rejected or expired" and lets the user try again; rate limits are the bridge's job.
- **The panel key is only ever issued by pairing, never written over USB.** No REPL step and no `.py` deletion step exist in provisioning.
- **Key age (G7):** keys are re-paired every 12 months. If the bridge reports the key expiry date in its auth reply, the panel shows a reminder on the status bar once the bridge says the key is inside its warning window ("re-pair this panel before <date>"), and the "key revoked or rejected" screen after expiry. The panel computes nothing from its own clock if the bridge reports nothing. Re-pairing means factory reset plus a new code.
- Pairing message format: **HANDOFF Panel Architect and Panel Security**.

**Factory reset (Architect decision; TM 4c G6).** Not started from KEY1 (GP2) or RESET. Both are reachable from outside the case, so nothing at boot may depend on them: no recovery, factory reset, re-pairing, REPL, or safe mode. A later factory reset, if one is added off those buttons, still does only the following.
- If online with a valid key: first send a revoke request for its own key, **authenticated with the panel key** over the panel's own pinned TLS session (format **HANDOFF Panel Architect and Panel Security**). Best effort.
- Then **erase the key sector and read it back: every byte must be 0xFF**. If the verify fails, erase again (3 tries), then show "reset failed, do not reuse" and stop.
- **Wipes the panel key only.** Touch calibration, config, last-good config and the version high-water mark stay in LittleFS. If offline, the runbook revokes the key on the bridge by hand (R1 BM).
- Reboot into enrollment (no calibration step, since calibration is kept).
- Tested in H9 and RS1.

**4.1a Key sector (TM 4c G6, G2, G7).** LittleFS is copy-on-write, so overwrite-then-delete of a key file leaves old copies in free blocks. The panel key therefore lives in **one dedicated reserved 4 KB flash sector outside LittleFS**, part of the pinned flash layout and identical in every image.
- Record, first byte first: **state byte**, then magic, format version, class (`bench` or `prod`), key id from the bridge, 32-byte key, CRC32. Everything else in the sector is 0xFF.
- State byte: **0xFF means pending** and is the value at write time (erased NOR flash). **0x00 means confirmed.** The ack path programs that one byte from 0xFF to 0x00 and does not erase the sector (a 1-to-0 write). No other state value is valid.
- Write at pairing (G15): erase the sector, program the record with the state byte still 0xFF, read it back and check every field. Then send the HMAC-SHA256 (4.1). On the bridge ack, program the state byte to 0x00 and read that byte back as 0x00.
- If the readback fails, the MAC is rejected, or 60 s pass: erase the sector, verify every byte reads 0xFF, and show "pairing failed, new code needed".
- Boot, before the key is used: if the state byte is anything other than 0x00, erase the sector, verify every byte reads 0xFF, and show unpaired. A 0x00 record that fails magic or CRC takes the same erase-and-verify path and shows unpaired. A power cut after the pending write and before the MAC therefore cannot boot into a usable key (PG3). The bridge deletes the pending key on its own 60 s timer.
- Access: `rp2.Flash(start=..., len=4096)` over the reserved sector if the pinned MicroPython commit supports the start and length arguments; otherwise a tiny frozen C helper (erase, program, read for that one sector only). Confirm on the pinned commit.
- The key is copied into a `bytearray` at boot, never a `str`, never logged, and never leaves the panel except as the auth proof.
- Plain limit: the sector is as readable over BOOTSEL as the rest of flash (G3, 6.4). The sector only makes the **wipe** real.

**Wi-Fi change** means rebuild the personalised UF2 and reflash. A plain UF2 reflash does not erase the filesystem, so the panel key and calibration survive it (checked in H8). A full erase is used only for recovered panels (4.0 point 5).

**Flash layout (R1 BM, G6):** all images (bench, dock, wall, public) share one pinned layout: image, then the reserved 4 KB key sector, then LittleFS, with the same start addresses and sizes, so a code update keeps the key and calibration. The build fails if the image would reach the key sector (size check in the build script), and the filesystem block device is configured to start after the key sector, never over it.

**USB device flag (R1 SEC-6, Firmware confirms):** confirm on the pinned upstream commit that `MICROPY_HW_ENABLE_USBDEV=0` builds cleanly for RPI_PICO2_W and leaves BOOTSEL untouched (it is in ROM); if the macro differs on that commit, use the equivalent and record it with the build scripts. Checked by H3.

**Lost-panel runbook, firmware side (R1 6.1):** revoke the key on the bridge and revoke the per-device PSK on the router. The panel then shows the clean "key revoked or rejected" state (4.6) and the extracted PSK no longer works. If recovered: point 5 of 4.0.

### 4.2 Builds and frozen manifests

| Image | Frozen manifest | Data source | Frozen production values | REPL | Power manager |
| --- | --- | --- | --- | --- | --- |
| Dock + handheld (primary) | core, HAL, UI, bridge client, power manager with gauge and dock sense | Bridge client only | Yes (personalised UF2) | None | Full (4.10) |
| Wall (optional) | core, HAL, UI, bridge client, power manager without gauge and cutoff | Bridge client only | Yes (personalised UF2) | None | USB only; tamper not in v1 |
| Public release | same as dock or wall | Bridge client only | None ("not provisioned") | None | as above |
| Dock test variant | dock plus `memlog` | Bridge client to `<bench-host>` stub | Test values only | None | Full |
| Bench | core, HAL, UI, bridge client, power manager, production-key removal hook (G2); direct-HA DataSource only with the build flag on; runs `.py` from flash | Bridge client with bench-class keys (SEC-14), or direct HA | None (bench values only) | Yes | Full |

In dock and wall images the config schema accepts only the bridge data source; the direct-HA module is not in their manifest (R1 6, image separation). A module copied onto flash is not executed or imported (4.0 points 1 and 2), and dock and wall images hold no HA token anyway.

### 4.3 DataSource interface (R1 3)
- `subscribe(entity_ids)`: connect, receive state into the entity store, reconnect with backoff.
- `call(entity_id, action, data)`: refuses locally any pair not bound in config; the bridge refuses it again.
- Health as local entities: `local:link.health` (connected, stale, auth failed, no time, frame too large, last update age), `cfg:_health` (config version, last error, TM 3h).
- On connect the bridge client reports the boot reason (`machine.reset_cause()`) and the 4.0 point 6 file check result, so the bridge can flag unexpected reboots (TM 3i). Format: **HANDOFF Panel Architect**.
- Lifecycle details: **HANDOFF Panel Architect**.

### 4.4 Wi-Fi, DNS, NTP (R1 SEC-8)
- IoT SSID with a per-device PSK, both frozen in the personalised UF2. Reconnect with backoff 2 to 60 s plus jitter. Bluetooth off.
- Outbound only to the bridge port on `<bridge-host>`, plus DNS and NTP to the local resolver and time source. No internet egress. Inbound nothing.
- NTP: `ntptime.host` set from the frozen value (default placeholder `<ntp-host>`); never a public NTP pool, and the MicroPython default public host is never left in place.
- **No RTC in v1.** `tests/bench/mem_spike.py` times Wi-Fi up to NTP synced. The rule is decided on the median of 5 cold boots, not one run. If that median is over 3 s, an RTC comes back for display only and never feeds TLS: TLS still waits for NTP and fails closed (4.5). A DS3231 sits at 0x68, the same address as the ICM-20948 (HW 7.8), so a returning RTC uses another part or moves the IMU to 0x69.
- **No listening sockets** (R1 SEC-6): no `bind`/`listen`, no WebREPL, no web UI (checked in N3).

### 4.5 TLS (R1 SEC-3, TM 3c, TM 4b R10)
- `ssl.SSLContext(PROTOCOL_TLS_CLIENT)`, `CERT_REQUIRED`, `load_verify_locations(cadata=<frozen CA pin>)`, `server_hostname` set to the bridge DNS name. No `CERT_NONE`, `CERT_OPTIONAL`, trust-on-first-use or plaintext fallback in non-bench images.
- **Time first, fail closed:** NTP must succeed before any handshake. NTP results earlier than the frozen `BUILD_TIME` are rejected and treated as an NTP failure (TM 4c G10); the RTC is never set from them. Tested in SG10. If NTP fails: show **"no time, can't connect"**, keep the last-good page with entities stale, retry NTP with backoff (5 s up to 60 s), never handshake, never relax verification.
- Budget: about 20 KB steady, about 40 KB headroom and one 16 KB contiguous block at connect (R1 4).
- Date enforcement: TM 4b R10 notes `MBEDTLS_HAVE_TIME_DATE` is enabled and rp2 uses the RTC as time source, so dates should be checked; S2 confirms with an expired leaf.

### 4.6 Bridge client
- WebSocket over TLS using micropython-lib `aiohttp`, vendored at a pinned commit with a SHA-256 lock file (TM 4b R14), and a **frame length cap patch applied before any live connection** (R1 4): length checked from the header against `frame_cap` (start 16 KB, tuned after J1) before allocating, running total capped for fragmented messages; over the cap means close, `local:link.health` = "frame too large", reconnect with backoff. The same capped WebSocket layer is used by the bench direct-HA client.
- Wire format: flat `{id, state, attrs}`, one entity per frame (R1 4). Plain `json.loads` on the preallocated buffer; chunked parser is fallback only.
- Auth with the panel key from the key sector (issued by pairing, 4.1a). Format: **HANDOFF Panel Architect and Panel Security**.
- **Auth failure (runbook):** a rejected or revoked key shows a clean "panel key revoked or rejected" screen, stops calls, retries at most once per long backoff window (about 10 min), never prints the key, and has no fallback. Re-enrollment needs a factory reset (4.1).
- **Suspended key (TM 4c G14):** suspension is a bridge-side state. When the bridge refuses auth or an action with the reason "suspended", the panel shows a **"panel suspended"** screen (no actions, no PIN pad), keeps the key, and retries at the long backoff; it recovers without re-pairing when the bridge lifts the suspension. Tested in SG14.
- Keepalive ping every 30 s; no reply in 10 s drops and reconnects; entities go stale with age until fresh frames arrive.

### 4.7 PIN widget (R1 SEC-4, TM 3g)
**Sequencing:** phase 1 targets **non-sensitive entities only**. The PIN flow for sensitive actions ships only after the bridge phase 2 PIN stack exists, and **the bridge enforces the gate**: until then it refuses every action on a sensitive domain (`lock`, `alarm_control_panel`, `cover`) whatever the panel sends. The panel never decides sensitivity itself; the sensitive flag comes only from bridge frames (4.9). The digits pad widget itself is phase 1, because pairing uses it.
- Digits-only keypad, masked, same feedback for every digit.
- Flow: the user taps a tile the bridge marks as PIN-required; the panel requests a challenge; the bridge returns a **single-use nonce bound to this panel, entity, action and parameters, valid 30 s**; the panel collects digits into a `bytearray` (never a `str`) and sends nonce plus digits over the TLS link once.
- The buffer is overwritten after send, on cancel and on timeout. Digits are never stored, cached or logged. No PIN logic on the panel: no comparison, no rate limit, no lockout.
- If the nonce expires before send, the panel discards the digits and asks for a new challenge.
- Message format: **HANDOFF Panel Architect and Panel Security**.

### 4.8 Boot order (heap layout)
1. Frozen entry: `sys.path` lock (4.0 point 2), GP13 low, display init, boot screen drawn without the widget buffer. GP2 wake setup may run here and must resume the normal app (1.1). Do not branch from KEY1 or RESET into a privileged boot action.
2. Read the key sector. Any state byte other than 0x00: erase, verify 0xFF, show unpaired (4.1a). A confirmed record is checked for magic and CRC. Bench image: production-key removal (G2) runs on a confirmed `prod` record. Schema-check LittleFS files; file check (4.0 point 6); recalibration hold window during the splash (3.3); calibration if missing.
3. Wi-Fi, NTP (fail closed).
4. Preallocate the WebSocket buffer, open TLS to the bridge; enrollment if no key.
5. Allocate the widget buffer, load config (or last-good), first full draw.
6. Start render-and-touch, data source, power manager, watchdog tasks.
If a later handshake fails with ENOMEM, plan B is to free and reallocate the widget buffer around it (measured in M3).

### 4.9 Config pull (R1 SEC-5, TM 3h, TM 4b R11)
- Pulled over the pinned TLS link on connect and when the bridge announces a new version. Not signed in v1. Data only.
- Checks in order: size from the frame header under the config cap (start 16 KB) before allocating; `version` above the stored high-water mark; `json.loads`; **strict schema**: unknown keys reject the whole config, types, ranges, maximum counts, string lengths and nesting depth, entity id pattern `domain.object_id` in lowercase, widget and font names from tables compiled into the image, `source` limited by image. No keys exist for bridge host, CA pin, keys, Wi-Fi or calibration.
- Tile type and the sensitive flag come **only from bridge frames** (entity metadata), never from config (TM 3h, TM 4c G11). The schema has no `sensitive` key, so a config that adds one is rejected as an unknown key.
- Apply (atomic, TM 4c G11): write `config.new`, flush and close, read back, re-validate, then `os.rename("config.new", "config.json")` on LittleFS (rename is atomic there: after a power cut either the old or the new file exists, never a mix). The previous copy is kept as last-good by the same temp-then-rename pattern; the new high-water mark is written last, also temp-then-rename. Leftover `*.new` files at boot are deleted unread. Calibration uses the same rule. Tested in SG11.
- Rollback: a config that fails to parse at boot, or crashes the UI before a "config healthy" mark is written in the first boot window, is replaced by last-good on the next boot. **Rollback never lowers the high-water mark**; the bridge must publish a fix with a higher version.
- Message format: **HANDOFF Panel Architect**.

### 4.10 Power manager (phase 1, MVP core, R1 5, R1 8, HW 7)
Publishes `local:power.docked`, `local:battery.pct`, plus `local:battery.voltage`, `local:battery.crate` and `local:dock.voltage`.
- **Dock sense: GP27, digital input (final).** Divider 5.1k (top) over 6.8k (bottom) from the 5 V pogo rail, on the pogo side of the phase 0 1N5822 reverse-block diode (LM66100 replaces it in v1; R1 8, HW 7). Firmware reads GP27 as a digital input with pull-down and debounce, not an ADC read. Docked is a logic high after debounce. Undocked is a logic low (under 0.8 V). The 6.8k bottom resistor is the pull-down (under the 8.2k E9 limit, HW 7.4). Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later.
  - Because the divider is on the pogo side of the diode, a USB cable in the board or Pico port reads as docked only through diode leakage. DK0 hot leakage: GP27 stays under 0.8 V (logic low) with the 1N5822 at about 50 C. DK3 uses the same 0.8 V logic-low limit in normal conditions (HW 7.2).
  - **No I2S or PIO audio object is ever created on GP27**; the pin stays a digital input. The audio HAL stub refuses to start. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later.
  - **GP22 is the SD card CS. Never use it.** Not for dock sense and not for an IMU interrupt. SD stays out of the MVP (1.1).
  - Dock and undock are both wake sources (HW 7.5); whether rp2 `lightsleep` wakes on them is checked in CO2.
- **Fallback:** MAX17048 CRATE when the GP27 digital level is implausible (for example stuck between dock and undock); slow, fallback only. Dock sense itself is not an ADC read.
- **Fuel gauge:** MAX17048 at 0x36 on I2C1 (GP6/GP7), VCELL, SOC and CRATE every 30 s, VCELL averaged so Wi-Fi TX dips do not trigger cutoff. Register map from the datasheet, checked in GA1.
- **Docked, charge rule (R1 8, HW 7.6):** while charging, normal or dimmed screen as configured. When docked **and** VCELL is at least 4.1 V **and** CRATE is near 0, the backlight goes **off or to 10 percent or less** (25 percent is too close to the 130 mA termination point), so total load falls under the charger's 130 mA and it terminates. Touch shows the screen for a timeout, then it returns to off or 10 percent or less.
  - After termination the panel runs on the cell and the charger tops up again at about 4.05 V (HW 7.6). Expected, not a fault; the firmware must not read the resulting CRATE swings as undock events (dock sense comes from GP27, not CRATE).
- **Undocked:** normal brightness and idle dimming. At about **3.4 V** averaged: show "battery empty", close the link cleanly, backlight off, display sleep, Wi-Fi off, lowest-power sleep with wake on dock (GP27 digital edge, debounced) and KEY1. The board floor of 3 to 4 mA continues (HW 1.4, 5), so the inline switch and cell protection still matter. Resume only when docked or VCELL above about 3.6 V.
- **Pick-up to wake, polled (R1 rev 8).** At boot, power the ICM-20948 magnetometer down and leave the accelerometer in low-power mode with wake-on-motion. While the screen is dimmed, firmware polls the IMU interrupt status register over I2C every 250 ms (tunable). A set wake-on-motion bit brings the backlight back. **No IMU interrupt pin in v1.** Deep sleep wake sources are KEY1 and a dock-sense change only.
- **Dock contacts carry no data** (R1 SEC-12): the 5-way pogo pinout is GND, 5V, NC, 5V, GND. Dock sense taps the 5 V pogo rail. The CP2102N is powered by dock 5 V; harmless with no UART REPL.
- **Wall image:** no gauge, no cutoff; `local:power.docked` reports "usb".

### 4.11 Tamper
Not in v1 and has no pin (R1 SEC-11: any free GPIO other than GP27 and GP14, chosen only if it returns). No firmware work in v1.

### 4.12 Memory budget (targets, all **(est)** until phase 0)

| Item | Target | Notes |
| --- | --- | --- |
| Python heap | about 436 KB | R1 4 |
| Widget buffer | 10 to 20 KB (38,400 baseline) | After TLS |
| TLS | about 20 KB steady, 40 KB at connect, one 16 KB block | R1 4, TM 3c |
| WebSocket receive buffer | frame cap, 16 KB start | Preallocated |
| Entity store, 8 entities | under 4 KB | state plus allowlisted attrs |
| Headroom | at least 60 KB free, largest block at least 16 KB | R1 4 pass line |

### 4.13 Watchdog
`machine.WDT` at the longest timeout the port allows, fed only while render, data source and power tasks report progress. DNS, connect and handshake carry shorter timeouts.

---

## 5. Phase E: memory profiling and bench tests

### 5.1 Method
`gc.collect()` before each reading; `gc.mem_free()`, `gc.mem_alloc()`; `micropython.mem_info()` and `mem_info(1)`. Peak of one operation: `gc.collect(); gc.disable(); a0 = gc.mem_alloc(); <op>; peak = gc.mem_alloc() - a0; gc.enable()`. In hardened images these numbers come from the dock test variant's `memlog` lines on UART0 (4.0).

### 5.2 Phase 0 bench (R1 7)

| ID | Test | Pass |
| --- | --- | --- |
| M0 | Phase 0 spike, bench image, `tests/bench/mem_spike.py`. Free heap and largest free block (binary-search alloc probe) at: script start, Wi-Fi up, right after the pinned TLS handshake with the socket open, after one strip blit, after one touch read, and at the end; TLS handshake peak by the 5.1 method. Timings: script start to Wi-Fi up, Wi-Fi up to NTP synced, TLS handshake (stop the timer before any heap probe). Wi-Fi RSSI (5.2b). Ends with one JSON line holding all of these, `tls_peak` included, and no SSID, host, IP, MAC or unique_id. 5 cold boots. | TLS peak under 40 KB; at least 60 KB free and a 16 KB largest block after the handshake (R1 4); NTP WARN over 3 s (4.4); RSSI WARN per 5.2b |
| M1 | Wi-Fi up | Part of M0 |
| M2 | Display driver plus widget buffer | Delta matches buffer within 2 KB |
| M3 | Dock test variant: before TLS, handshake peak, steady after 10 min, with display loaded | Steady about 20 KB, peak under 40 KB, at least 60 KB free after |
| S1 | TLS to the `<bench-host>` stub: correct cert, wrong CA, wrong hostname | Only the correct cert connects |
| S2 | Cert dates: expired leaf, not-yet-valid leaf, RTC set wrong | Records whether the rp2 build rejects bad dates; firmware refuses to handshake without NTP time either way |
| S3 | Oversized frame: header announcing 1 MB, cap + 1 byte, fragmented message over cap | Close before allocating, reconnect with backoff, `gc.mem_alloc()` delta under 1 KB, no MemoryError |
| S4 | NTP unreachable at boot, then an NTP reply dated before `BUILD_TIME` (detail in SG10). `tests/bench/mem_spike.py` also times a successful NTP set | "no time, can't connect", no TLS attempt in the stub log; old NTP result rejected; recovers when NTP returns. `ntp_ms` over 3 s is a WARN on that script ("RTC returns for display only"), not a FAIL; TLS still runs when settime succeeded (R1 rev 8: RTC stays out of v1 unless phase 0 shows NTP over 3 s) |
| J1 | Parse frames from the committed placeholder fixture: (a) largest allowed bridge `{id, state, attrs}` frame; (b) placeholder `subscribe_entities` frame of about 50 entities (bench direct-HA path) | (a) peak under 4 KB (est target); (b) peak under 50 percent of free heap, else chunked parser. Result sets `frame_cap`. |

J1 fixture rules (R1 SEC-9): only the placeholder fixture is committed; a raw HA export stays in gitignored `local/fixtures/`.

### 5.2a Phase 0 bench scripts (`tests/bench/`)
| Script | Check | Target | FAIL / WARN |
| --- | --- | --- | --- |
| smoke | `os.uname`, `machine.freq`, `unique_id` (console only), `gc.mem_free`, `os.statvfs('/')`, `import network`, `Pin("LED")` | recorded | FAIL if `network` is missing |
| display_strip | init per `PY/07_SPI/LCD/LCD_TEST.py:63-125`; request 24 MHz; actual baud printed from `str(spi)`; median of 20 strips 480x40 | about 16 ms | FAIL over 20 ms |
| display_strip | 8 strips (full screen), one reused strip buffer | about 130 ms | FAIL over 150 ms |
| touch_raw | 2 MHz, actual read back, abort over 2.5 MHz (`C/06_SPI/lib/lcd/LCD_Touch.c:31`); 100 X/Y/Z1 samples while GP17 is low | spread under 30 counts | FAIL 30 or more |
| touch_raw | 5-point fit (4 corners, centre), atomic `calib.json` | every point within 8 px of its target after the fit | FAIL over 8 px, calibration not written |
| mem_spike | M0, 5.2b | see M0 | see M0, 5.2b |

### 5.2b Wi-Fi RSSI with the cell behind the antenna
The cell pouch's aluminium laminate sits about 5 mm behind the Pico 2 W antenna end (`hardware/case/README.md`).
- `mem_spike.py` logs the mean of 20 `wlan.status('rssi')` samples, 250 ms apart, after Wi-Fi is up.
- `rssi_label` in `site.local`: `cell_out` (on USB, cell unplugged), `cell_in`, later `cased`. Same spot, same orientation, AP not moved. The `cell_out` run writes `rssi_cell_out.json` on the board (gitignored in the repo).
- **WARN if `cell_in` is more than 6 dB below `cell_out`.** The `cased` run prints its delta against `cell_out` too, and WARNs at the same 6 dB. WARN, not FAIL; a WARN goes to Panel Hardware (spacer, move the cell, or turn the antenna end away).
- RSSI moves a few dB between runs: 3 runs per label, compare medians before acting.

### 5.3 Hardened image and provisioning bench (dock image unless noted)

| ID | Test | Pass |
| --- | --- | --- |
| H1 | Write a `main.py` and a `boot.py` (each draws a marker on screen and writes a file) onto flash via BOOTSEL image edit or the bench image, then boot the dock image | Neither runs: no marker, no file; `local:device.integrity` warns and the bridge stub receives the report |
| H2 | Place a shadow `bridge_client.py` (and `/lib/bridge_client.py`) on flash that writes a marker when imported | Not imported; frozen bridge client runs; integrity warning raised |
| H3 | USB serial (Pico port) and GP0/GP1 via the CP2102 at 115200: send Ctrl-C and Enter repeatedly during boot and in normal operation | No REPL prompt on either; no USB CDC device enumerates if USB device is disabled; UART shows only status lines |
| H4 | Bridge stub pushes configs containing keys for bridge host, CA, panel key and Wi-Fi | Each rejected whole by the schema; running config and connection unchanged |
| H5 | Rollback: apply version 7, then push 6, then a broken 8 that crashes before "config healthy" | 6 refused; broken 8 reverted to 7 on next boot; high-water mark stays at 8 so a fixed 9 is required; 7 never re-accepted as new |
| H6 | First boot without a key: enter a valid enrollment code, then an expired code, a reused code, and a wrong code on a second panel | Valid code pairs: sector readback matches, the stub accepts the HMAC-SHA256 of its nonce, and the state byte ends at 0x00. A forced readback miss, a rejected MAC, or a 60 s wait erases the sector (every byte 0xFF) and shows "pairing failed, new code needed". Others show "code rejected or expired". Digits never on UART; pad refuses Send under 8 digits and accepts 8 to 12; capture of UART and memlog plus a grep for the entered code finds nothing; the key record has the class of the code and a valid CRC |
| H7 | Public release image (no baked values) | Shows "not provisioned", opens no socket (port scan and stub log) |
| H8 | Reflash survival: flash a new dock UF2 (rebuilt, same layout) over a paired panel | Filesystem, key and calibration survive; panel reconnects without re-pairing (R1 7.6) |
| H9 | Boot with KEY1 held, with RESET pressed, and with both idle | No recovery, no factory reset, no re-pairing, no REPL, and no safe mode. Key, calibration, config, and high-water mark stay. A GP2 wake resumes the normal app. Wake setup is allowed. Button-triggered privileged boot actions are banned. |
| H10 | PIN widget against the stub: send before nonce expiry, after 30 s, and reuse a nonce | Valid send accepted; expired or reused nonce refused by the stub and the panel asks for a new challenge; buffer zeroed after each attempt (memory inspection in the bench image); digits never on UART |
| H11 | Bench image check | REPL present; bridge client present; direct-HA DataSource present only when its flag is on; only a bench-class key on flash, no production values; with that key the bridge stub (and later the real bridge) refuses every PIN-gated or sensitive action and logs it as bench |
| SG2 | Pair a dock image with a `prod`-class stub key, then flash the bench UF2 over it; repeat with the stub unreachable; repeat with a `bench`-class key | Before any REPL prompt: revoke request in the stub log (first case), key sector all 0xFF, "production key removed" shown (plus "revoke on the bridge by hand" when unreachable); `bench` key left alone |
| SG10 | Stub NTP replies at `BUILD_TIME` minus 1 day, minus 1 s, plus 1 s | First two rejected as NTP failure, RTC untouched, no TLS attempt; plus 1 s accepted and connects |
| SG11 | Config apply while cutting power (relay on the supply, cell out) at random points, 100 cycles; also the recalibration write | Every boot uses either the old or the new complete config (version matches content), never a partial one; no unknown `*.new` file is ever read; config with an extra key or a `sensitive` key is rejected whole |
| SG13 | Edit one byte of a vendored `aiohttp` file, then add an extra file, then delete one; run the build each time | Build fails with a lock mismatch naming the file; no UF2 written |
| SG14 | Stub refuses auth with reason "suspended", then lifts it | "panel suspended" screen, no action or PIN pad, key kept; reconnects without re-pairing after the lift |
| RS1 | Any unit, cased or bare: pair a dock image with a known stub key, factory reset, then dump the full flash with `picotool save -a` over BOOTSEL (the attacker's path). Optional SWD dump on a bare bench unit as a second check | Search of the dump for the 32 key bytes (and their hex and base64 forms) finds zero hits; calibration still present |

### 5.4 Power manager and hardware bench (dock + handheld image)

| ID | Test | Pass |
| --- | --- | --- |
| DK0 | GP27 digital readings (pull-down, debounced, not ADC) docked (dock supply at 5.0, 5.1 and 5.2 V) and undocked, PCM5101A fitted and idle. Record the divider ratio (5.1k/6.8k, about 0.571) as the build-config value; do not hardcode it. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. With a USB tester inline, measure pogo drop at 1 A (R1 rev 8: the 2.8 mm magnetic pogo is accepted only under 0.1 V, else fall back to a 2.54 mm 5-pin pogo, same pinout GND, 5V, NC, 5V, GND). Phase 0 diode is the 1N5822: undocked, USB cable in, warm the diode to about 50 C, and read GP27. During the charge run, a probe thermometer on the shelf over the diode bay is the warmth check. ICM-20948 die temperature is logged every 30 s alongside charge state as case-wide context only. | Docked is a stable logic high; undocked is a logic low; ratio written into the build config from the meter reading, not from an ADC sample; PCM5101A undisturbed; firmware never creates an I2S object on GP27 (code check). Pogo drop at 1 A is under 0.1 V, or the fallback pogo is fitted and retested. Hot 1N5822 leakage: GP27 stays under 0.8 V (logic low) with the diode at about 50 C. If it does not, swap the divider to 510/680 (same 0.571 ratio) and retest. If USB_5V at the charger input (ETA6096 VIN) lands under the 4.53 V cut-back, record that and accept slower charging until the LM66100 in v1. Shelf probe over the diode bay stays at or under about 45 C for the full charge run (stop charging and record it if not; then add a vent or foam pad, **HANDOFF Panel Hardware**). Die temperature logged as case-wide context only. For reference (est): pin voltage = leakage x 6.8k, so 0.8 V is about 118 uA with 5.1k/6.8k, and about 1.18 mA with 510/680. |
| DK1 | Dock and undock 50 times, slow and fast | `local:power.docked` follows within 1 s, no false toggles |
| DK2 | CRATE fallback with the GP27 reading forced implausible | Docked and undocked detected within 2 min each |
| DK3 | Undocked with a USB cable in the board micro USB, then in the Pico USB | GP27 stays **under 0.8 V** (logic low, same hot-leakage limit as DK0) and `local:power.docked` stays false |
| GA1 | I2C scan and gauge read | 0x36 and 0x68 present; VCELL within 50 mV of a meter; no I2C errors in 1 h |
| CT1 | Charge termination, docked: confirm backlight goes off (and separately at 10 percent) once VCELL is at least 4.1 V and CRATE near 0, inline current meter | Charger terminates in both cases; top-up restarts near 4.05 V; no false undock during top-up cycles; touch wakes and returns to the docked level |
| CT2 | Control: docked with screen on full, then at 25 percent | No termination (confirms HW 7.6) |
| CO1 | Cutoff from a bench supply ramping down from 3.8 V | Shutdown at 3.4 V +/- 0.05 V averaged, no trigger on short dips, clean link close, no resume until docked or above about 3.6 V |
| CO2 | Wake from shutdown by docking | Boots and reconnects without user action |
| PG1 | Dock contacts: check the cradle wiring and the handheld for any data line on pogo pins | Power and ground only. Centre pin NC. Dock sense is the GP27 divider on the 5 V rail, not a pogo contact (R1 SEC-12) |
| PG2 | Back-feed: undocked, cell fitted, measure pogo 5 V pad to GND (R1 7.6) | Well under 0.5 V |
| PG3 | Cut power after the key-sector write and before the HMAC-SHA256, then reboot | Panel shows unpaired. Bridge log shows the pending key deleted. The old enrollment code is rejected |
| IM0 | Polled pick-up wake (4.10): WHO_AM_I 0xEA at 0x68; gyro disabled and AK09916 CNTL2 = 0x00 after a cold boot and after a warm reset that follows the vendor demo (`PY/06_I2C/ICM20948/ICM20948.py:146` sets 20 Hz); arm low-power wake-on-motion; poll the interrupt status register every 250 ms with the screen dimmed; pick the handheld up 20 times, slow and fast | WOM seen on every pick-up within 500 ms; none on a still desk over 10 min; status read clears it (or the latch setting is recorded); current with the IMU armed recorded against HW 3.1 (0.1 mA) |

### 5.5 Phase 1 MVP acceptance (R1 5)

| ID | Test | Pass |
| --- | --- | --- |
| A1 | Toggle each of 6 to 8 non-sensitive entities 20 times via the bridge | Feedback under 150 ms, confirmed under 1 s, 100 percent success (G2) |
| A2 | Restart the bridge, then HA behind it | Stale within 45 s, recovery without reset within 60 s |
| A3 | IoT access point off 5 min | Reconnects, stale markers clear |
| A4 | Revoke the panel key on the bridge | Clean "key revoked or rejected" screen, no retry storm, key never on UART |
| A5 | Malformed and oversized config; corrupt `config.json` on flash | Current config kept; last-good used at boot |
| A6 | 24 h soak, docked | No reset or watchdog fire; heap at 24 h within 5 KB of 1 h; largest block at least 16 KB |
| A7 | Bind a `lock`, `alarm_control_panel` or `cover` entity in a phase 1 config and tap it | Bridge refuses; panel shows the refusal; no service call reaches HA (stub or HA log) |
| N3 | Port scan from another IoT client; capture DNS and NTP | No open ports; NTP only to `<ntp-host>`; DNS only to the local resolver; no other egress |

---

## 6. Phase F: open questions, conflicts and handoffs

### 6.1 Questions for the operator
- **Q1. LCD clock:** is a slower but stable display clock fine if the bench lands on 18.75 MHz?
- **Q2. Fixture realism:** can the operator share entity sizes (not contents), or keep a raw export only in `local/fixtures/`, so the committed placeholder matches reality?
- **Q3. MVP entities:** which 6 to 8 non-sensitive entities for phase 1? That fixes the attribute allowlist and frame cap. (Sensitive domains wait for the bridge PIN stack.)

### 6.2 Remaining conflicts (against R1 rev 4, HW_NOTES, THREAT_MODEL)
1. **R1 text behind the Architect decisions:** R1 rev 4 BM still says the reset "wipes the key" without the key sector, and R1 9 still lists "dock and charge handling" and the PIN flow under phase 2 without the bridge gate. The plan follows the decisions (key-only reset in a reserved sector, power manager and digits pad in phase 1, sensitive domains gated by the bridge). **Panel Architect** to update R1.
2. **HW_NOTES section 7 historical paragraphs** still describe the 5.6k/8.2k divider, the 3-contact pogo, and the GP14 buzzer-pin option. R1 rev 8 and HW_NOTES rev 8 section 7.0 are the current dock, cell, diode and pick-up-wake design (**Panel Hardware** keeps the historical text labelled as history).
3. **THREAT_MODEL 3f item 4 and 4b R15** still describe the dock pin as pending; R1 rev 4 settles it on GP27 and leaves tamper without a pin (**Panel Security**).
4. **Key sector vs R1 flash layout:** R1 BM describes the shared layout as image plus filesystem; G6 adds a reserved sector between them. Same pinned-layout rule, but R1 should name it (**Panel Architect**).

### 6.2b Demo code findings (not requirement conflicts, kept for the bring-up)
- SPI clock steps: 25 and 18.75 MHz also exist besides 75 and 37.5 MHz (R0 4.5); the C demo only shows 3 to 18 MHz.
- Touch clock: both demos exceed 2.5 MHz (`LCD_Touch.c:31`); resolved at 2 MHz (R1 7.4). R1 7.2 runs the demos unchanged once as a smoke test on stock firmware.
- Display framing ambiguity: `LCD_TEST.py:54-60` vs `LCD_Driver.c:63-68`; D1 plus Hardware.
- Colour constants byte-swapped/BGR in the demo (`LCD_TEST.py:20-22,227`).
- GP25 and GP15/GP16 in demos clash with the Pico 2 W and with LCD reset/touch CS (`GPIO.py:4,8`).
- Vendor firmware is Pico 2 non-W v1.24 preview: not used.
- Research folder: 4 audio files absent from the extracted tree; schematic only under `hardware/src/`.

### 6.3 Handoffs (not decided here)

| Owner | Item |
| --- | --- |
| Panel Architect | DataSource lifecycle; bridge wire protocol (auth, pairing and enrollment code, revoke-self, PIN challenge and nonce, config announce and pull, boot reason and integrity report, error codes); config schema contents; docked dim level (off vs 10 percent or less); C blit module decision after phase 0; R1 updates in 6.2 items 1 and 4; revoke-self and suspended reason codes |
| Panel Security | THREAT_MODEL dock pin wording (6.2 item 3); enrollment code attempt limits and bridge-side rate limits; key expiry warning window; revoking a half-delivered pairing key; panel key format; reaction to integrity reports and unexpected reboots; review of the boot patch, the `sys.path` lock and the frame cap patch; S2 outcome; whether dummy test CA and certs may live in the repo; gitleaks rules for `*.uf2` and the build file |
| Panel Hardware | Tamper-evident void stickers over the BOOTSEL pinhole and the Pico USB port (6.4); optional SWD access on bare bench units for RS1; display write-strobe framing (D1); phase 0 1N5822 and v1 LM66100 placement, and the 5.1k/6.8k divider on the pogo side (510/680 only if DK0 hot leakage fails); RP2350 stepping (A2 vs A4) on the fitted Pico 2 W; 5-way pogo wiring (GND, 5V, NC, 5V, GND, no data) and the keyed cradle lip; recessed KEY1 access in the case; M2 heat-set inserts; the 80 x 58 x 6.5 mm cell pocket; GP17 pull-up; inline battery switch; HW_NOTES section 7 update |

### 6.4 Accepted risks (v1)
- **R-G3: hostile reflash (TM 4c G3, accepted for v1).** There is no secure boot and v1 burns no OTP fuses, so BOOTSEL accepts any UF2 and a reflash keeps the key sector. A swapped UF2 can read and use the panel key and record the next PIN entered on the panel. The G2 check does not help here (a hostile image skips it). Bounded by: changing the PIN after any suspected unattended access; the recovered-panel rule (4.0 point 5); bridge alerts on unexpected reconnects, reboots and new source addresses; key revocation and suspension; and, until the bridge PIN stack exists, no sensitive actions at all.
  - **Hardware mitigation next to it:** tamper-evident void stickers over the BOOTSEL pinhole and the Pico USB port on the handheld, so a reflash leaves visible evidence; checking them is part of "suspected access" (**HANDOFF Panel Hardware**).
- **R-BS: BOOTSEL readout.** The image (Wi-Fi PSK, bridge host, CA pin) and the key sector are readable by anyone with BOOTSEL access (TM 4c G4). Every secret is unique to the panel and revocable on the router or bridge (4.1 runbook).

---

## 7. Bring-up order at a glance
1. D0 smoke test on stock firmware, then D1 to D6 display, T0 to T4 touch (bench image).
2. M0 to M2, J1 (bench image); SG13 on the build; build the hardened dock image and its test variant; H1 to H3, H7, H11.
3. M3, S1 to S4, SG10, H4 to H6, H8 to H10, SG2, SG11, SG14, T5 against the `<bench-host>` stub; RS1 via `picotool save -a` over BOOTSEL.
4. DK0 to DK3 (GP27, 1N5822 hot leakage, pogo drop), GA1, CT1, CT2, CO1, CO2, PG1, PG2, PG3.
5. Phase 1 MVP features (non-sensitive entities only), then A1 to A7 and N3, ending with the 24 h soak. The PIN flow follows once the bridge phase 2 PIN stack exists.
6. Revoke the bench direct-HA token when phase 0 ends.

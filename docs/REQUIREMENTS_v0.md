# Pico Panel: Requirements and Ideation v0

Status: draft for discussion. Working name "Pico Panel" (rename freely).
Owner: the maintainer. Date: 2026-10-17.

## 1. Vision

A small, battery capable, wall or desk touch panel that shows and controls the smart home at a glance. It runs MicroPython on a Raspberry Pi Pico 2 W fitted to a Waveshare Pico-Eval-Board. Home Assistant is the first and main data source. Integrations are modules, so PiHerder, Grafana and others can plug in later without touching the core. Built to be open sourced.

## 2. Goals

- G1. Show live state of a chosen set of HA entities and toggle them with one tap.
- G2. Feel responsive: tap to visual feedback under 150 ms, state confirmed from HA under 1 s on a healthy network.
- G3. Modular core: display, touch, networking, config and UI framework in the core; each data source is an integration module with a small, stable interface.
- G4. Config driven: which entities, pages and layout live in a config file, not in code.
- G5. Run unattended for weeks: reconnects Wi-Fi and HA on its own, survives HA restarts, watchdog backed.
- G6. Safe to publish: no secrets in the repo, documented threat model, least privilege by default.
- G7. Runs on battery for a useful time and charges over USB, inside a 3D printed case.

## 3. Non-goals (for now)

- Not a full HA dashboard replacement (no camera streams, maps, history graphs in MVP).
- No voice assistant, no audio streaming.
- No on-device editor for layouts in v1 (edit config on a computer, push to device).
- No cloud dependency and no remote access from outside the home network.
- Not targeting other boards in v1, but keep hardware access behind a small HAL so ports are possible.

## 4. Hardware summary

### 4.1 Pico-Eval-Board (Waveshare)

Source: https://www.waveshare.com/wiki/Pico-Eval-Board and its schematic https://files.waveshare.com/upload/9/9e/Pico-Eval-Board.pdf, plus the demo code https://files.waveshare.com/upload/5/5a/Pico-Eval-Board-Code.zip

| Item | Detail |
| --- | --- |
| Display | 3.5 inch IPS, 480 x 320, 65K colour (RGB565), ILI9488 controller |
| Display link | SPI from the Pico, converted to the panel's 16 bit parallel bus by on-board 74HC4094 shift registers and a 74HC4040 counter. Write only in practice. |
| Active area | 73.44 x 48.96 mm |
| Touch | Resistive, XPT2046 controller, on the same SPI bus as the LCD, with its own CS and a pen IRQ line |
| Backlight | PWM dimmable (GP13) |
| IMU | ICM-20948 9 axis (accel, gyro, magnetometer) on I2C1 through an LSF0204 level shifter (1.8 V side) |
| Light sensor | Photoresistor (LDR) on ADC0 (GP26) |
| RGB LED | One WS2812B on GP4 (PIO driven) |
| Buzzer | Transistor driven buzzer on GP14 |
| Audio | PCM5101A I2S DAC to a 3.5 mm jack (data GP3, BCK GP27, LRCK GP28). Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. |
| Storage | microSD slot wired for 4 bit SDIO (CLK GP5, CMD GP18, D0 to D3 GP19 to GP22). MicroPython demos use it in SPI mode. |
| USB to UART | CP2102 on GP0/GP1 with its own micro USB port |
| Buttons | KEY1 on GP2, plus a RESET (RUN) button |
| Battery | 2 pin battery header, ETA6096 switching Li-ion charger (about 1 A charge current per the schematic resistor table), feeds VSYS through a diode and MOSFET power path |
| Board size | 86.00 x 57.20 mm, four mounting holes on a 77.80 x 49.00 mm pattern, 4.10 mm from the edges |

### 4.2 Pin map (from schematic and demo code)

| GPIO | Use |
| --- | --- |
| GP0, GP1 | UART0 to CP2102 |
| GP2 | KEY1 button |
| GP3 | I2S data (audio). Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. |
| GP4 | WS2812B RGB LED |
| GP5 | SD CLK |
| GP6, GP7 | I2C1 SDA, SCL (IMU) |
| GP8 | LCD DC |
| GP9 | LCD CS |
| GP10, GP11, GP12 | SPI1 SCK, MOSI, MISO (LCD and touch) |
| GP13 | LCD backlight PWM |
| GP14 | Buzzer |
| GP15 | LCD reset |
| GP16 | Touch CS |
| GP17 | Touch IRQ (pen down, active low, 100k pull-up) |
| GP18 to GP22 | SD CMD, D0, D1, D2, D3 |
| GP26 | LDR (ADC0) |
| GP27, GP28 | I2S BCK, LRCK. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. |

Every header GPIO is already used by something on the board. Spare pins only come from giving up a feature (audio frees GP3, GP27, GP28; SD frees GP5, GP18 to GP22).

### 4.3 Raspberry Pi Pico 2 W

Source: https://www.raspberrypi.com/products/raspberry-pi-pico-2/

- RP2350A, dual Cortex-M33 (or dual Hazard3 RISC-V) at 150 MHz.
- 520 KB SRAM, 4 MB QSPI flash, no PSRAM.
- 2.4 GHz 802.11n Wi-Fi and Bluetooth 5.2 (CYW43439). 2.4 GHz only.
- Official MicroPython build RPI_PICO2_W, latest release v1.29.0 (https://micropython.org/download/RPI_PICO2_W/).
- Community probe on v1.29.0 reports about 436 KB total Python heap and about 2.5 MB of flash filesystem (https://dmccreary.github.io/clocks-and-watches/kits/sw-gc9b72/01-probe/). Treat as approximate until measured on our build.

### 4.4 Compatibility of Pico 2 W with this board

- Likely compatible. The board only uses the standard 40 pin header, and the Pico 2 W keeps the Pico pinout. The wireless chip uses internal pins (GP23, GP24, GP25, GP29) that the board does not touch.
- The Waveshare wiki lists Pico 2 firmware, but not the Pico 2 W specifically. Confirm on the bench.
- Known differences to handle:
  - The onboard LED on W boards is on the wireless chip (`Pin("LED")`), not GP25. Waveshare demos use GP25.
  - Battery voltage via VSYS on GP29 (ADC3) shares a pin with the wireless interface on W boards. Readings can be unreliable while Wi-Fi is active. Needs a test.
  - Waveshare warns that some upstream Pico 2 MicroPython images were not recognised and ships its own. Try upstream RPI_PICO2_W first, fall back if needed.
  - RP2350 erratum E9 (GPIO input with pull-down can latch). Touch IRQ has an external pull-up, so low risk, but avoid internal pull-downs on inputs.

### 4.5 Hardware constraints that shape the software

- A full 480 x 320 RGB565 frame is 307,200 bytes, about 70 percent of the heap. Waveshare's own demo uses a half height buffer (480 x 160) for this reason. Plan on strip or dirty rectangle rendering, not one full framebuffer.
- SPI1 speed is limited by the clock divider. At 150 MHz the realistic steps are about 75 or 37.5 MHz. A full frame push at 37.5 MHz takes about 65 ms. Partial updates are a must for smooth UI.
- LCD and touch share SPI1. The touch chip needs a much slower clock (the demo drops to 5 MHz), so every touch read means reconfiguring the bus. Keep touch polling and drawing in one task to avoid bus clashes.
- Resistive touch: needs calibration, works with a stylus or fingernail, no multi touch, no swipe gestures beyond simple drags. Larger tap targets (at least 60 x 60 px) are needed.
- The display path is write only, so no reading pixels back from the panel.

## 5. Software stack options

### 5.1 UI rendering

| Option | Pros | Cons |
| --- | --- | --- |
| Plain `framebuf` plus own widget layer | Upstream MicroPython, no custom firmware, full control of memory | We build widgets, fonts and layout ourselves. Only the built in 8 px font unless we add font rendering. |
| LVGL via lv_micropython or lvgl_micropython | Real widgets, anti aliased fonts, themes, animations | Needs a custom firmware build. RPI_PICO2_W is not in the binding's board list yet, community builds exist. Uses a lot of RAM next to Wi-Fi and TLS. Ties us to binding release cycles. |
| Small C module for the display driver plus Python widgets | Fast blits and fonts, still mostly Python | Custom firmware build, more work. |

LVGL notes: the LVGL binding issue for RP2350 was closed as working in Feb 2026 by building upstream board definitions with the binding as a user C module (https://github.com/lvgl/lv_binding_micropython/issues/362). A forum thread reports a working RPI_PICO2_W build but with manual steps (https://forum.lvgl.io/t/micropython-build-for-pico-2-w/23336). lvgl_micropython (https://github.com/lvgl-micropython/lvgl_micropython) supports rp2 but its board list does not show Pico 2 W.

Proposal: start with plain `framebuf` and a thin widget layer for the MVP, behind a `ui` interface. Spike LVGL in parallel on a branch and decide after measuring RAM with Wi-Fi and TLS active.

### 5.2 Home Assistant access

| Method | How | Memory and effort | Fit |
| --- | --- | --- | --- |
| REST API | `GET /api/states/<entity_id>`, `POST /api/services/<domain>/<service>`, Bearer long lived token | Lowest code size, one request at a time. Polling only, so state lags and costs radio time. Never fetch `/api/states` in full, it is far too large. | Good for commands and a fallback |
| WebSocket API | Auth with token, then `subscribe_entities` with an `entity_ids` list. Server sends initial compressed state, then small diffs. | Push updates, low traffic. Needs a WebSocket client (none in core MicroPython, small libraries exist or write about 200 lines). One long lived socket, plus TLS if used. Attribute heavy entities (media players) can still send big frames. | Best primary path |
| MQTT | HA MQTT integration plus a broker. Device subscribes to state topics, publishes commands. `umqtt.simple` or `mqtt_as`. | Very light on device, robust libraries. Needs a broker and HA side config (statestream or automations) to publish states. More moving parts on the server side. | Good alternative, also useful for PiHerder later |

Proposal: WebSocket `subscribe_entities` for state, service calls over the same socket (`call_service`). REST as fallback and for simple tests. Keep MQTT as a later integration module.

Other integrations later:
- PiHerder: its REST API with a read scoped token (fleet summary, job status, maybe trigger a whitelisted job).
- Grafana: no dashboards on device. Query a few single values (Prometheus via Grafana datasource proxy or a tiny server side endpoint) and render as big numbers or sparklines.

## 6. Architecture sketch

```
+--------------------------------------------------------+
| app: pages, layout from config, navigation, idle/dim   |
+--------------------------------------------------------+
| ui: widgets (tile, toggle, value, slider, list), theme |
|     dirty rect renderer, touch events                  |
+--------------------------------------------------------+
| core: event bus, entity store, config, scheduler,      |
|       logging, watchdog, power manager                 |
+----------------------+---------------------------------+
| integrations/        | hal/                            |
|   ha (first)         |   display_ili9488 (SPI1)        |
|   piherder (later)   |   touch_xpt2046 (SPI1 shared)   |
|   grafana (later)    |   backlight, ldr, buzzer, rgb   |
|   mqtt (later)       |   imu (wake on pickup), sd      |
+----------------------+---------------------------------+
| net: wifi manager, websocket client, http client, TLS  |
+--------------------------------------------------------+
| MicroPython RPI_PICO2_W (uasyncio)                     |
+--------------------------------------------------------+
```

Key ideas:
- One asyncio loop. Tasks: render, touch, each integration, power, watchdog feed.
- Entity store is the only thing the UI reads. Integrations write into it. A widget binds to an entity id like `ha:light.kitchen` or `piherder:fleet.backups_ok`.
- Integration interface (draft): `start()`, `stop()`, `entities()`, `call(entity_id, action, data)`, health status. Loaded by name from config, so unused modules cost no RAM.
- Config: `config.json` on flash (pages, widgets, entity bindings), `secrets.json` separate and never committed.
- Optional: second core for touch and rendering only if profiling shows a need. MicroPython `_thread` on rp2 is usable but adds complexity.

## 7. Screens and UX ideas

- Home: grid of 6 to 8 big tiles (2 rows x 4 at 480 x 320, each about 110 x 140 px). Tile shows icon, name, state colour. Tap toggles, long press opens detail.
- Rooms: one page per room, swipe replaced by tabs or arrow buttons (resistive touch).
- Scenes: big buttons for HA scenes or scripts (Good night, Away, Movie).
- Climate and sensors: big numbers for temperature, humidity, power use.
- Status bar: Wi-Fi, HA connection, battery, time.
- Fleet page (later): PiHerder summary (hosts up, last backup age, failed jobs).
- Metrics page (later): a few Grafana values with simple sparklines.
- Ambient mode: dim backlight using the LDR, clock and key stats. Wake on touch or when the IMU detects a pickup.
- Feedback: short buzzer click on tap (optional), RGB LED for alerts (for example red when an HA alert entity is on).
- Error states that are obvious: "HA offline", "token rejected", stale data greyed out with age.

## 8. Security notes

- Token storage: the HA long lived token lives in `secrets.json` on the device flash. Pico flash is readable by anyone with physical USB access (BOOTSEL), so treat the device as a holder of that token. Mitigations: dedicated HA user behind the bridge (see section 13), easy revoke. Do not store secrets on SD, it is easier to pull than flash is to dump.
- Least privilege in HA: create a dedicated non admin HA user for the panel. HA does not offer per entity permissions for normal users, so a non admin token can still read and control most entities. Document this honestly. If tighter control is needed, expose only selected entities through MQTT or a narrow proxy.
- PiHerder token later: use a read scoped token, add `jobs` only if the panel should trigger jobs.
- TLS: MicroPython on rp2 has `ssl` (mbedTLS). TLS to HA is possible but costs RAM (roughly tens of KB per connection) and handshake time. Certificate verification needs a CA cert on device and a correct clock (NTP). Plan: support TLS with verification as the default for anything leaving the LAN, allow plain `ws://` on a trusted LAN as a documented opt out. Measure RAM.
- No secrets in repo: `secrets.example.json` only, `.gitignore` for real secrets, a CI secret scanner before open sourcing.
- No real hostnames, IPs or internal domains in the repo or docs. Use placeholders like `<ha-host>`.
- Physical: anyone can tap the panel. Consider a PIN or "confirm" for sensitive entities (locks, alarm, garage).
- Bluetooth off unless used. No open listening ports on the device in v1.
- Firmware updates: manual over USB in v1. OTA later, signed if possible (RP2350 has secure boot features, but that is a later topic).

## 9. Power, battery and case

Power:
- USB 5 V through the eval board's micro USB, which also charges the battery (ETA6096, about 1 A).
- Battery: single cell Li-ion or LiPo on the 2 pin header. Confirm the connector type and polarity on the board before buying (photo looks like a PH2.0 style plug).
- Biggest power users: backlight and Wi-Fi. Expect a few hours on battery with screen on and Wi-Fi connected. Needs measuring.
- Power saving: dim or turn off backlight after idle, wake on touch IRQ or IMU motion, Wi-Fi power save mode, slower refresh when idle.
- Battery level: no dedicated gauge on the board. Options are VSYS via ADC3 (shared with Wi-Fi on W boards, test it) or adding a small fuel gauge (needs a free pin or I2C, which is shared with the IMU at 1.8 V via the level shifter, so check voltage domains).
- Charge status pin of the charger does not appear to be wired to a GPIO. To be confirmed on the schematic.

Case:
- Board 86.00 x 57.20 mm, holes on a 77.80 x 49.00 mm pattern. The LCD sits on the other side from the Pico and parts (check stack height with the Pico fitted).
- Openings needed: micro USB (charging and UART), Pico USB (flashing), RESET and KEY buttons, microSD (optional), LDR window, RGB LED light pipe. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. The eval-board audio jack is not a v1 opening.
- Battery bay behind the board, with strain relief for the lead.
- Mount options: desk stand with tilt, wall mount, magnetic back plate, or a standard wall box cover.
- Ventilation is not a big concern, but keep the charger IC area clear.
- Publish case as STEP plus STL in the repo, parametric source (OpenSCAD or FreeCAD) preferred for open source.

## 10. Open questions for the maintainer

1. Placement: one fixed wall panel, a handheld you carry around, or several panels?
2. Which 6 to 8 entities matter most for the MVP home page?
3. Is HA reachable over HTTPS on the LAN today, or plain HTTP? Do you want TLS in the MVP?
4. WebSocket first (proposed) or MQTT first? Do you already run an MQTT broker?
5. Do you want LVGL looks enough to accept a custom firmware build, or keep upstream MicroPython?
6. Battery target: how many hours on battery is "good enough"? Which cell size fits the case you have in mind?
7. Any sensitive entities (locks, alarm, garage) that need a PIN or confirm step?
8. Should the panel ever trigger PiHerder jobs, or only show status?
9. Licence for open sourcing (MIT, Apache 2.0, GPL)? And a project name.
10. Same agent team setup as PiHerder (architect, security, senior eng, observability), plus a hardware or case role?

## 11. Phased roadmap

Phase 0: Bench bring-up (1 to 2 sessions)
- Flash upstream RPI_PICO2_W MicroPython, confirm board works with Pico 2 W.
- Display init, colour order, strip rendering, measure SPI speed and frame times.
- Touch read and 4 point calibration stored in config.
- Measure free heap with Wi-Fi up, with and without a TLS socket.
- Test ADC3 battery reading with Wi-Fi active.

Phase 1: MVP
- Wi-Fi manager with reconnect, NTP time.
- HA integration: WebSocket auth, `subscribe_entities` for a configured list, `call_service` for toggle.
- One home page with 6 to 8 tiles, tap to toggle, state colours, stale and offline indicators.
- Config and secrets files, watchdog, basic logging to serial.
- Done when: shows and toggles a handful of HA entities reliably for 24 hours without a reset.

Phase 2: Usable daily
- Multiple pages and rooms, scenes, sensor values.
- Backlight dimming with LDR, idle sleep, wake on touch.
- Buzzer and RGB feedback, simple settings page.
- Battery reading and power saving modes.
- First case print and battery fit.

Phase 3: Modular and open source ready
- Freeze the integration interface, move HA into `integrations/ha`.
- PiHerder integration (read only fleet summary).
- Grafana or Prometheus single value integration.
- Repo hygiene: README, licence, secrets example, CI lint and secret scan, docs for building and flashing.

Phase 4: Later ideas
- LVGL based UI if the spike proves it fits.
- MQTT integration.
- OTA updates.
- IMU uses: wake on pickup, auto rotate.
- Alerts page fed by HA, PiHerder and Grafana alerts.

## 12. Risks to watch

- RAM: framebuffer, Wi-Fi, TLS and JSON parsing all compete for about 430 KB of heap.
- Rendering speed on a shared SPI bus with a write only display.
- Resistive touch UX and calibration drift.
- Pico 2 W specific quirks (LED pin, ADC3 sharing, firmware image recognition).
- HA permissions are coarse, so a leaked panel token is close to full control.

## 13. Architecture decisions (2026-10-17)

Historical. REQUIREMENTS_v1.md is the source of truth and wins on any conflict. Threat model: `docs/THREAT_MODEL_v0.md`.

- D1. Bridge in the middle. A small open source service on an always-on host (placeholder `<bridge-host>`) holds the HA token for a dedicated non-admin user. The panel never talks to HA directly once it leaves the bench (wall, desk dock or handheld). Direct HA over WebSocket is a bench-only mode.
- D2. Integrations move to the bridge. HA first, PiHerder and Grafana later, all run as bridge plugins. The device has exactly one data source: the bridge client. The device side plugin layer from section 6 is removed. Device contract: `subscribe(entity_ids)` and `call(entity_id, action, data)`, where the pair must be on the bridge allow-list. The entity store stays the only thing the UI reads.
- D3. The bridge sends trimmed state. Flat `{id, state, attrs}` with only allow-listed attributes, one entity per frame, hard frame cap on the device. This removes the large `subscribe_entities` frame from the device budget.
- D4. TLS always, also on the LAN (the operator prefers https). One TLS connection to the bridge with a pinned private CA. Budget about 20 KB steady and about 40 KB at connect. Plain `ws://` is a documented bench opt-out only.
- D5. Config is signed data, pulled from the bridge over the same link. Pages, widgets and entity bindings only, never code, never permissions. Version and signature checked, last good copy kept, rollback on parse failure. No listening ports and no web UI on the device. `secrets.json` on flash holds only Wi-Fi credentials, the panel key and the CA pin.
- D6. PIN for sensitive actions is enforced on the bridge. The panel only collects digits. Policy, hashed PIN, rate limit and lockout live on the bridge.
- D7. MVP scope cut: no IMU, audio, SD, RGB or buzzer code. HAL stubs remain. Fonts: 1 bit bitmap fonts frozen in flash, two sizes. LVGL spike waits for phase 0 heap numbers.
- D8. Rendering: no full or half framebuffer. Widget sized region buffer of 10 to 20 KB, or a 480x40 strip (38,400 bytes) as phase 0 baseline.
- D9. Power (revised 2026-10-17): the primary build is a handheld that lives in a desk dock and charges through pogo pins, with a 2000 mAh protected cell always fitted. The power manager is MVP core: dock detect, dim or blank when docked and full (so the charger can terminate), shutdown at about 3.4 V off the dock, fuel gauge (MAX17048 on I2C1). Power state is published as local entities in the entity store (for example `local:power.docked`, `local:battery.pct`), so the UI reads it like any other entity. The wall variant is optional, USB powered, no cell. See `docs/HW_NOTES_v0.md`.
- D10. Tamper switch is a nice-to-have, not v1. If fitted (GP14, buzzer is out of MVP), the event goes to the bridge, which suspends the panel key. Signed config is dropped for v1: pinned TLS from the bridge proves origin; keep version check, size cap, strict schema and rollback.

Open: the bridge is new scope (language, host, who builds it). The roadmap needs a bridge MVP in phase 1.

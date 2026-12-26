# Pico Panel: Requirements v1

Status: draft for the maintainer. Working name "Pico Panel". Date: 2026-10-17 (rev 8: 5-way magnetic pogo, 2800 mAh cell pocket, phase 0 1N5822, polled pick-up wake, M2 inserts, RTC gate).
Supersedes `REQUIREMENTS_v0.md` (kept for history). Inputs: v0 section 13 (D1 to D10), `docs/HW_NOTES_v0.md`, `firmware/PLAN_v0.md`, `docs/THREAT_MODEL_v0.md`, and team decisions from the Pico Panel group on 2026-10-17. Where v0 section 13 and this file disagree, this file wins.
Pin map and board facts: v0 sections 4 and 5 and `docs/HW_NOTES_v0.md` section 1.

## 1. Vision and goals

A desk dock with a lift-out handheld touch panel that shows and controls the smart home at a glance. Raspberry Pi Pico 2 W on a Waveshare Pico-Eval-Board (3.5 in 480x320 ILI9488, XPT2046 resistive touch), MicroPython. All integrations live in a bridge service; the panel talks only to the bridge. Built to be open sourced.

- G1. Live state of chosen entities, toggle with one tap.
- G2. Tap to visual feedback under 150 ms, confirmed state under 1 s.
- G3. Small device core with one data interface. New integrations are added on the bridge, not the device.
- G4. Config driven: pages, widgets and bindings are data, not code.
- G5. Runs unattended: reconnects on its own, watchdog backed. Weeks of uptime need the dock or USB.
- G6. Safe to publish and least privilege by default (section 6).
- G7. Primary build: handheld on battery that charges in the desk dock. Wall variant: USB only, no cell.

Non-goals for v1: full HA dashboard, cameras, maps, history graphs, voice or audio, on-device layout editor, cloud or remote access, other boards (keep a thin HAL), OTA.

## 2. Builds

| Build | Power | Data source | Status |
| --- | --- | --- | --- |
| Dock + handheld (primary) | 2800 mAh cell always fitted (protection to be confirmed), charges in the dock | bridge client | v1 target |
| Wall (option) | USB, no cell | bridge client | optional |
| Bench | USB | bridge client with bench keys (SEC-14), or direct HA behind a build flag | development only |

## 3. Device architecture

- One asyncio loop. Tasks: render and touch, data source, power manager, watchdog feed.
- The UI reads only the entity store. Widgets bind to entity ids. Health and power state are local entities in the same store (for example `local:link.health`, `local:power.docked`, `local:battery.pct`), so the status bar binds to them like any other widget.
- One `DataSource` interface:
  - `subscribe(entity_ids)`: connect, receive state into the store, reconnect with backoff.
  - `call(entity_id, action, data)`: sends only allow-listed (entity_id, action) pairs. Anything else is refused locally, and the bridge refuses it again.
- Two implementations:
  - Bridge client: the only one in dock, handheld and wall images.
  - Direct HA (WebSocket `subscribe_entities`): bench only, behind a build flag that is off by default. It never ships in a dock, handheld or wall image.
- No plugin registry, no loading modules by name from config, no device-side plugin contract. HA, PiHerder and Grafana are bridge plugins.
- Config holds pages, widgets, entity bindings and the per-widget attribute allowlist. It is pulled from the bridge (section 6, SEC-5). Touch calibration lives in local flash config.

## 4. Memory and rendering

| Item | Decision |
| --- | --- |
| Heap | about 436 KB (community figure, phase 0 replaces it) |
| Render buffer | 10 to 20 KB widget buffer (primary) or a 480x40 strip of 38,400 bytes (phase 0 baseline). No full or half framebuffer. Allocated once at boot. |
| Redraw | Only regions that change. Every widget redraws its own background (display is write only). |
| Fonts | 1-bit bitmap fonts frozen in flash, two sizes. No anti-aliasing, no glyph cache. |
| Storage | No SD in the MVP. Config and fonts on flash. Logs go to serial, never with secrets. |
| TLS | One connection to the bridge: about 20 KB steady, about 40 KB headroom and one 16 KB contiguous block at connect. Open it before render buffers fragment the heap. |
| Headroom | At least 60 KB free and a 16 KB largest block with everything running (phase 1 pass line). |

Wire format and frame cap:
- The bridge sends flat trimmed state `{id, state, attrs}`, one entity per frame, with only allow-listed attributes. The large `subscribe_entities` frame never reaches a shipped panel.
- The panel keeps a hard frame cap (start at about 16 KB, tuned on the bench), checked before allocating. On an oversized frame it closes and reconnects. The micropython-lib client has no cap, so add it before the first connection.
- Firmware's chunked JSON parser stays only as a fallback (bench direct-HA mode, or if phase 0 shows peaks over budget).

## 5. MVP scope

In: Wi-Fi manager with reconnect, NTP, bridge client, first-boot pairing and factory reset (Build model), entity store, one home page with 6 to 8 tiles, tap to toggle, stale and offline indicators, power manager (dock detect, fuel gauge, low battery shutdown), watchdog, serial logging.

Cut from the MVP: audio, SD, RGB LED, buzzer, media players. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. The ICM-20948 stays, with the magnetometer powered down at boot and only the accelerometer used. HAL stubs stay for the cut parts. The LVGL spike waits for phase 0 heap numbers.

Done when: shows and toggles the configured entities reliably for 24 h without a reset, with free heap at 24 h within 5 KB of the 1 h value.

## 6. Security

The bridge is required for every build except the bench, because the panel controls at least one lock, alarm, garage or cover and the handheld can be picked up by anyone. Assume anyone can reach the USB port. The bridge and the PIN carry the weight, not the case. Details: `docs/THREAT_MODEL_v0.md`.

**Hard rule (sensitive gate):** no sensitive entity (lock, alarm, garage) goes on any panel's allow-list until the whole phase 2 PIN stack (SEC-4, bridge phase 2 in section 9) has shipped and passed security review. Until then panels control non-sensitive entities only. The bridge code enforces this itself: until the phase 2 PIN stack is released, it refuses to put any lock, alarm, garage or cover entity on an allow-list, so a config edit cannot add one early.

- SEC-1 Bridge. Every non-bench build talks only to the bridge on an always-on host (`<bridge-host>`). The bridge holds the HA token of a dedicated non-admin HA user and exposes exact (entity_id, action) pairs from its own allow-list, with typed and range-checked parameters. The panel never holds an HA, PiHerder or Grafana credential.
- SEC-2 Panel credential. One random 256-bit key per panel, minted at pairing, stored on the bridge only as a hash, rotated by re-pairing every 12 months, revocable, never shared, never logged or shown, sent only over the pinned TLS link. Optional: the bridge pins each key to that panel's IoT network address.
- SEC-3 TLS always, LAN included (D4). CERT_REQUIRED, pinned private CA, `server_hostname` set to a DNS name. NTP must succeed before the handshake. If NTP is down, fail closed: show "no time, can't connect" and retry. Never skip certificate checks. The bridge may use a long-lived leaf cert. Firmware checks on the bench whether the rp2 build checks cert dates. Reject any NTP time earlier than the firmware build date.
- SEC-4 PIN for sensitive actions (alarm arm and disarm, unlock, garage open). This is the main control, and the bridge checks it. The bridge holds the PIN-required list and rejects any listed action without a valid PIN, whatever the panel or its config says. Each PIN request uses a single-use nonce from the bridge, bound to the exact panel, entity, action and parameters, valid 30 s, consumed on every attempt. Minimum length is set (proposed 6 digits, open question 8). Stored as argon2id or scrypt with a salt and a pepper kept apart from the hashes. After 5 failures, PIN actions lock out with waits that double each time; a manual reset on the bridge is required after 3 lockouts. Failures count per panel and across all panels within 15 min, and every lockout notifies the operator. The panel PIN must differ from the alarm keypad code. Every attempt is logged without the digits. The panel only collects digits (masked, digits-only widget), never logs or caches them, and wipes the buffer after sending.
- SEC-5 Config. Pulled from the bridge over the pinned TLS link, which proves origin and integrity, so config is not signed in v1. Data only, never code, never permissions. Config can never change the bridge host, the CA pin or the keys; those change only by provisioning. Keep a version check (high-water mark, and rollback to the last good copy never lowers the version), a size cap, strict schema checks, the last good copy, and rollback if the new copy fails. Config is written atomically (temp file, then rename) and rejects unknown keys. Tile type and the sensitive flag come from bridge metadata, never from config. Ed25519 signing is only needed if config ever arrives over SD or USB.
- SEC-6 No listening port, no web UI, no WebREPL on the panel. Bluetooth off. Dock, handheld and wall images compile out USB device support completely (`MICROPY_HW_ENABLE_USBDEV=0` or the equivalent for the pinned version, Firmware confirms), so there is no CDC and no USB REPL, and pin the UART REPL on GP0/GP1 off (`MICROPY_HW_ENABLE_UART_REPL=0`). Only the bench image has a REPL. Code updates go through the BOOTSEL ROM bootloader (UF2 over USB) only, which is why the Pico USB port stays reachable. BOOTSEL can still dump flash, so this raises the effort, it does not stop it. See Accepted risks (v1) below.
- SEC-7 Secrets. The IoT Wi-Fi SSID and per-device PSK, the bridge host and the CA pin are frozen into the dock image at build time (Build model). The panel key lives only in the reserved key sector on internal flash (Build model, flash layout), never in LittleFS. Nothing secret on SD, nothing imported from SD. See Build model for provisioning. The image and internal flash are readable by anyone with BOOTSEL access, so every secret in them is unique to this panel and revocable on the router or bridge.
- SEC-8 Network. The panel joins a dedicated IoT SSID with client isolation, ideally with a per-device PSK so a lost panel only rotates its own key. Default deny both ways. Outbound from the panel: only the bridge port on `<bridge-host>`, plus DNS and NTP to the local resolver and time source. No internet egress. HA, PiHerder and Grafana are not reachable from the IoT SSID. Inbound to the panel: nothing.
- SEC-9 Repo hygiene from the first commit: `.gitignore` for real config, secrets, the local build file and `*.uf2`; gitleaks pre-commit and in CI over full history, also blocking `*.uf2` and the local build file. Custom gitleaks rules for MAC addresses, coordinate pairs, SSIDs, private address ranges and the home domain suffix. No real hostnames, IPs, entity names or home photos committed. Placeholders like `<bridge-host>`. A raw `subscribe_entities` export is sensitive (person, zone and device_tracker coordinates, names, SSIDs, IPs, MACs): it stays in a gitignored folder (`local/fixtures/`) and only a placeholder fixture is committed.
- SEC-10 Supply chain: our own MicroPython build from a pinned upstream commit, SHA-256 recorded (shipped images need a custom build anyway, see Build model). No vendor UF2s, no `mip` on the device. Release images are built with the direct-HA flag off. Panel Python dependencies are vendored at pinned commits with a SHA-256 lock file. CI builds only the secret-free image from the pinned commit and records its hash; the dock UF2 is built locally from the same commit and lock file. The bridge's dependencies are pinned with hashes.
- SEC-11 Tamper (nice-to-have, not v1). Lid switch on any free GPIO, not GP27 (dock sense) or GP14 (buzzer). The event goes to the bridge, which suspends that panel's key and blocks PIN actions until the operator re-enables them. It only works while powered, so it is a tripwire, not a lock.
- SEC-12 Dock and serial. Dock pogo contacts carry power and the dock-detect signal (GP27) only, never USB data or UART; the dock has no USB data lines. Dock 5 V also powers the CP2102N, which is harmless with no UART REPL.
- SEC-13 No OTP or secure-boot fuses are programmed in v1.
- SEC-14 Bench keys. Bench keys are their own class in bridge code: never granted PIN or sensitive actions whatever the config says, expire after 30 days, and are marked as bench in the logs. The bench image keeps the bridge client so the bridge path can be developed; separation is enforced on the bridge. A production key never touches a bench image or any REPL. The key sector records its class (bench or production); a bench image that finds a production key wipes it at boot and asks the bridge to revoke it. Owner: Firmware.
- SEC-15 Suspend (G14). The bridge supports a suspended state per panel, separate from revoked, from v1: a suspended key cannot read or act, and the operator can re-enable it without re-pairing. The runbook and tamper response rely on it.
- Bench exception: the direct-HA DataSource with a non-admin throwaway HA user, on the bench only. Never in a dock, handheld or wall image. Revoke that user's token when bench work ends, so no pre-bridge credential outlives phase 0.
- Image separation and hardening: dock, handheld and wall images are built from a frozen-module manifest that leaves out the direct-HA client, and config can only select the bridge data source. Bench builds use a separate manifest. Stock MicroPython runs `boot.py` and `main.py` from flash, so shipped images are a custom build with a frozen entry point; `boot.py` and `main.py` on flash never run. The frozen entry resets `sys.path` to `['.frozen']` before any other import, so a module dropped on flash cannot shadow a frozen one. Writable flash holds data only (the reserved key sector, plus `config.json`, the last good config, calibration), each schema-checked on read. Any recovered panel is reflashed, re-paired and must pass the shipped-image checks (section 7) before reuse. Owner: Firmware.

### Accepted risks (v1)

- AR-1 No secure boot (SEC-13). BOOTSEL accepts any UF2 and a reflash keeps the panel key, so a swapped image could use the key and record the next PIN. Accepted for v1. Bounded by:
  - changing the PIN after any suspected unattended access, and the recovered-panel rule (6.1 step 6);
  - bridge alerts on unexpected reconnects or new source addresses (6.2);
  - dock handheld: a tamper-evident void sticker over the BOOTSEL pinhole and the Pico USB opening, replaced after every legit flash. A broken seal means change the PIN;
  - wall build: BOOTSEL and USB face the wall, security Torx screws.

### Build model

Two images, one codebase.
- Bench image: keeps the USB REPL, runs `.py` files from flash for fast iteration, keeps the bridge client with bench keys only (SEC-14). Direct-HA flag allowed.
- Dock, handheld and wall images: everything frozen, hardened as above, no USB device support and no REPL (SEC-6).
- Code updates: UF2 via BOOTSEL. Config: pulled from the bridge (SEC-5).
- Consequence: we build custom MicroPython either way, so staying on upstream is no longer an argument for plain framebuf. The UI choice turns on RAM only. A small C module for region blits and glyphs moves up as a cheap option; the LVGL spike still waits for phase 0 heap numbers.

Provisioning (two steps):
1. Build the dock UF2 locally from one gitignored local build file holding the bridge host, the CA pin, the IoT SSID and the per-device PSK, all frozen in. The public repo only has `<bridge-host>` and placeholders. Flash it.
2. First boot with no key: the panel shows the numeric pad (the PIN digit pad, so no full on-screen keyboard in v1). The operator generates an enrollment code on the bridge: at least 8 random digits, single use, of one class (bench or production), valid 10 min, void after 3 wrong tries. The bridge accepts enrollment only while a code is live, issues one key per code, never logs the code, and notifies the operator of every pairing (panel id, class, source address); the operator confirms each new key on the bridge. The panel sends it over pinned TLS and stores the issued key in the reserved key sector. (G15) Pairing is a two-step commit: the bridge holds the new key as pending; the panel writes it to the reserved sector, reads it back, and proves possession with a MAC over a fresh bridge nonce; only then does the bridge activate it. A pending key can call no action at all. With no proof within 60 s the bridge deletes it, logs it, and the enrollment code is spent, so a retry needs a new code. The panel key is only ever issued by pairing, never written over USB or any REPL.

- The dock UF2 is itself a secret file. Build it locally only: never in CI, never attached to a release, never shared. The UF2 and the build file go to a gitignored path outside synced folders, named by panel id only, and are deleted after flashing or kept in the password manager (one UF2 per panel with per-device PSKs). Hashes are recorded locally, never in git or CI. Public releases ship with no secrets baked in; other builders use their own local build file.
- Cost: one rebuild per Wi-Fi change, which is rare.
- Setup mode (the pairing pad) runs only when the panel has no key.
- Factory reset: hold KEY1 at boot and confirm. It wipes secrets only (the key); touch calibration stays. It asks the bridge to revoke it; if the panel is offline, the runbook says revoke on the bridge by hand. (G6) The revoke request is signed with the panel key about to be wiped, and the bridge acts on it only if that key is still valid. The key lives outside LittleFS in its own reserved 4 KB flash sector (LittleFS never overwrites in place, so a deleted file leaves readable copies). Reset erases that sector and reads it back to confirm every byte is 0xFF; calibration stays in LittleFS. A stranger doing this only wipes the panel and gains nothing.
- Touch recalibration: a 5 s hold anywhere on the screen during the boot splash.
- Flash layout: all images share one pinned layout (same filesystem start and size, plus one reserved 4 KB key sector outside the LittleFS partition, so the filesystem can never allocate or wear-level into it), so a code update keeps the key and calibration. The dock image must fit below the filesystem start; the build has a size check.

### 6.1 Lost or stolen panel runbook (v1)

1. Revoke that panel's key on the bridge.
2. Revoke that panel's per-device PSK and rebuild its UF2, or change the IoT Wi-Fi password and rebuild or re-provision the other IoT devices.
3. Check the bridge log for PIN attempts and actions since the last known-good time, plus the HA logbook.
4. Change the PIN, always (it may have been observed with no attempt logged).
5. If the bridge host may have been touched: rotate the bridge's HA token, any PiHerder or Grafana credentials, and the CA, then rebuild and re-pair panels.
6. If the panel is recovered: reflash, re-pair, and pass the shipped-image checks (section 7) before reuse.

### 6.2 Bridge hardening

The bridge is the crown jewel: it holds the HA, PiHerder and Grafana credentials, the PIN hashes and the allow-list.
- Its own credentials, never shared with PiHerder, even if it runs as a container on that fleet. Bridge secrets sit in a root-owned file mounted read-only, not in compose files or environment variables, and outside any PiHerder `files` path. No PiHerder token with the `files` scope covers the bridge host, and `docker` jobs on that host count as admin access to the bridge.
- Dedicated non-admin HA user named for the bridge, token with a 365-day lifespan, rotated. PiHerder token `read` only unless a job trigger is approved. Grafana via fixed queries only.
- Dedicated service user, no shell, sandboxed, listens only on the IoT-facing port. Secrets in a file readable only by the service user. The CA private key is kept offline, off the bridge host; the bridge holds only its leaf key and certificate. PIN hashes (argon2id or scrypt) with the pepper stored apart from them.
- Allow-list matching is exact pairs only: no templates, no free-form service data, no wildcard domains.
- Logs `panel id, action, entity, result, time`, plus PIN attempts and lockouts, never secrets or PIN digits.
- Enforces a maximum message size and a per-panel rate limit, accepts TLS 1.2 or later only, and alerts the operator on lockouts, pairings, revocations, unexpected reconnects and new source addresses.
- Backups are encrypted, with the pepper stored apart from them.
- Patched with the rest of the fleet.

## 7. Phase 0 bench

1. Flash upstream MicroPython RPI_PICO2_W. Confirm `Pin("LED")` and Wi-Fi import (demos use GP25, which belongs to the wireless chip on the W).
2. Run the Waveshare `LCD_TEST.py` and `XPT2046_TEST.py` demos unchanged to prove the Pico 2 W works on this board.
3. Measure:
   - free heap and largest block with Wi-Fi up,
   - actual SPI clock via `print(spi)` (a 60 MHz demo request lands on 37.5 MHz; the phase 0 strip bench requests 18.75 MHz),
   - time to push a 100x100 region,
   - heap before and after a TLS handshake, and whether the rp2 build checks cert dates,
   - oversized frame test: send a frame over the cap, confirm close and reconnect, and that heap stays flat,
   - peak heap parsing a sanitized `subscribe_entities` frame (bench direct-HA path only).
4. Touch: 2 MHz SPI clock (XPT2046 datasheet ceiling is 2.5 MHz, never above). Resolved. One shared SPI1 bus object re-initialised for each read, never a new object. LCD and touch CS are never low together.
5. Calibration: 3-point affine matrix stored on flash, with a 4th point as a check.
6. Shipped-image checks (also required for any recovered panel):
   - No REPL: no prompt on USB serial (no CDC device appears) or on GP0/GP1 at 115200 through the CP2102 (send Ctrl-C and Enter).
   - Dropped `main.py`: put one on flash with the bench image, flash the dock UF2, confirm it does not run.
   - Shadow module: put a `.py` named like a frozen module on flash, confirm the frozen one loads.
   - Reflash survival: flash a new dock UF2 over a paired panel, confirm the filesystem, key and calibration survive.
   - Pairing: no key shows the pad; an expired or reused code is refused; 3 wrong codes void the live code; a valid code pairs.
   - Bench over production: flash the bench UF2 over a paired production panel, confirm no usable production key remains and the bridge got the revoke request.
   - Factory reset: KEY1 at boot wipes the key, calibration survives.
   - DK0 dock sense: clean docked and undocked readings on GP27 as a digital input with pull-down and debounce (not ADC). Record the 5.1k/6.8k ratio as build config. USB tester inline: the 2.8 mm magnetic pogo is accepted only under 0.1 V drop at 1 A, else fit the 2.54 mm 5-pin fallback. Phase 0 1N5822 leakage, undocked with USB in and the diode at about 50 C: GP27 under 0.8 V, or swap to 510/680 and retest. USB_5V at the charger input (ETA6096 VIN) under the 4.53 V cut-back means slower charging until the LM66100 in v1. During the charge run, log ICM-20948 die temperature every 30 s alongside charge state (the measured shelf warmth check).
   - DK3 USB is not dock: undocked with a USB cable in the board micro USB, then in the Pico USB, `local:power.docked` stays false and the pogo pads stay dead (GP27 under 0.8 V, same hot-leakage limit as DK0; the 0.03 V figure is docked leakage error, not this limit).
   - RS1 Key wipe: pair, factory reset, dump all flash with `picotool save -a` over BOOTSEL (the attacker's path, works on a cased unit) and grep for the key bytes, expect zero hits.
   - PG2 back-feed: undocked with a cell fitted, the pogo 5 V pad reads well under 0.5 V.

Full pass and fail criteria: `firmware/PLAN_v0.md` sections 2.4, 3.4 and 5.2.

## 8. Hardware, case and power

Dock + handheld (primary):
- Handheld shell in PETG or ASA (not PLA near a charging cell). Front bezel window 73.44 x 48.96 mm, rear shell on the 77.80 x 49.00 mm hole pattern with M2 heat-set inserts. LDR window and vents near the cell. Recessed pinhole over BOOTSEL and a reachable Pico USB port, both on the dock-facing side. KEY1 (factory reset) as a recessed button on the bottom edge. A keyed cradle lip so the handheld seats one way. Depth is about 33 mm in case v0, pending stack-up review (handheld 98.8 x 80.4 x 32.9 mm, dock 105.8 x 72 x 51.6 mm).
- Cell: 1S LiPo, protection to be confirmed, 2800 mAh, 10.4 Wh, measured 79 x 57 x 4.9 mm. It sits in its own 80 x 58 x 6.5 mm pocket under a 1.2 mm printed shelf. Standoffs rise from the shelf. The pouch never takes screw load. Check polarity against the board silkscreen before first connection.
- Dock: weighted cradle tilted about 65 degrees, its own USB input, supply 5.1 to 5.2 V (stays above the charger's 4.53 V DPM under about 1.1 A). Dock connector is a 5-way magnetic pogo (2.8 mm pitch, 11.2 mm pin span, 1.5 mm mounting holes). Pogo pinout: GND, 5V, NC, 5V, GND. No data on the dock. Accept this connector only if DK0 shows under 0.1 V drop at 1 A with a USB tester inline; otherwise fall back to a 2.54 mm 5-pin pogo with the same pinout. Dock sense is taken from the 5 V pogo rail through the GP27 divider.

Wall (option): USB power, no cell. Rear-only USB entry, security Torx screws, no front button access. Lid tamper switch is optional (SEC-11, any free pin, not GP27 or GP14).

Power manager (firmware, MVP core):
- Dock sense (decided): GP27 as a digital input with pull-down and debounce, not an ADC read, no board rework. Divider 5.1k over 6.8k from the 5 V pogo rail (about 2.86 V at 5.0 V when docked, about 0.42 mA, drawn from the dock only). The 6.8k bottom resistor is the pull-down (under the 8.2k E9 limit). Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. Bench test DK0 (section 7).
- Reverse-block diode, phase 0: 1N5822 between the 5 V pogo rail and USB_5V inside the handheld, divider on the pogo side. v1 replaces it with the LM66100. DK0 measures 1N5822 leakage undocked with USB in, diode warmed to about 50 C; GP27 must stay under 0.8 V. If hot leakage fails that limit, swap the divider to 510/680 (same 0.571 ratio) and retest. If USB_5V at the charger input (ETA6096 VIN) lands under the 4.53 V cut-back, accept slower charging until the LM66100 in v1. The 1N5822 puts about 0.45 W of heat in the chin bay, next to the cell.
- Board facts: the backlight is on by default (GP13 pulled up to VSYS), so firmware drives GP13 low first thing at boot. The board draws about 3 to 4 mA with the Pico asleep, so the 3.4 V cutoff only slows drain; the inline switch and cell protection still matter. The board has no charge status line, so dock sense is the primary signal; fuel gauge charge rate is a slow fallback. KEY1 (GP2) uses the internal pull-up. The light sensor (GP26) is polled only. No IMU interrupt pin in v1 (GP22 stays SD chip select).
- Pick-up to wake, polled: at boot, power the ICM-20948 magnetometer down and run the accelerometer in low-power mode with wake-on-motion. While the screen is dimmed, firmware polls the interrupt status register over I2C every 250 ms (tunable). Deep sleep wake sources are the button and a dock-sense change only.
- Termination rule: the charger only stops when total current falls under about 130 mA. When docked and near full (4.1 V or more, charge rate near 0), the backlight goes off or to 10 % or less (25 % is too close). After termination the panel runs on the cell and tops up at about 4.05 V.
- Off the dock, shut down at about 3.4 V.
- Fuel gauge: MAX17048 at I2C 0x36 on GP6/GP7 (already the 3.3 V side with pull-ups). No pin changes for the gauge; SD stays. SD is on SPI0, not SPI1. VSYS on GP29 is not trusted (shared with Wi-Fi on the W).

Runtime, 2800 mAh (estimates scaled from the 2000 mAh table in HW_NOTES, bench confirms):

| State | Current | Runtime |
| --- | --- | --- |
| Screen full | ~205 mA | ~11 h |
| Screen dimmed 25 % | ~103 mA | ~22 h |
| Screen off, Wi-Fi up | ~58 mA | ~41 h |

41 h is screen off with Wi-Fi up. Charge is about 1 A (about 0.4C on 2800 mAh), roughly 3 h.

Battery safety:
- The board has no cell protection, no thermistor, no charge status line and no power switch. Use protected cells only (protection on the chosen cell is to be confirmed), add vents, add an inline switch in the battery lead, and rely on the firmware cutoff.
- Charge only between 0 and 45 C. Keep the dock out of direct sun.

## 9. Roadmap

- Phase 0: bench bring-up (section 7).
- Phase 1: MVP (section 5), including dock and charge handling (dock detect, the termination rule, 3.4 V cutoff, fuel gauge) and the digit pad widget (built for pairing). Bridge phase 1: allow-list, pairing with the enrollment code, hashed panel key, bench key class, TLS with pinned CA, message size cap, per-panel rate limit, trimmed one-entity frames, config pull, logging. Enough to toggle lights from the handheld. Non-sensitive entities only. Hardware in this phase: a flush-soldered Pico, with a handheld depth target of 24 mm or less. BOOTSEL and USB stay reachable, and RS1 recovery is unchanged. About 0.45 W of diode heat near the cell is a reason the LM66100 replaces the phase 0 1N5822 in v1.
- Phase 2: more pages and scenes, LDR dimming, idle sleep, PIN flow (reuses the phase 1 digit pad), first case and dock print. Bridge phase 2: the PIN stack (nonce, argon2id, lockouts), alerts, encrypted backups, key rotation.
- Sensitive gate (hard rule, section 6): no lock, alarm, garage or cover on any allow-list (enforced in bridge code) until the whole phase 2 PIN stack has shipped and passed security review.
- Phase 3: PiHerder and Grafana as bridge plugins, repo ready to publish (clean full-history gitleaks scan first).
- RTC is out of v1 unless phase 0 shows NTP over 3 s.
- Later: LVGL UI if the spike fits, MQTT, OTA (pull only, signed, A/B), an IMU interrupt pin (needs a fly-wire, GP22 is SD chip select; v1 polls instead), alerts page, wall variant with tamper switch. The LM66100 replaces the phase 0 1N5822.

## 10. Open questions for the maintainer

1. One panel or several?
2. How long must the handheld last off the dock? The fitted cell is 2800 mAh (about 11 h screen full, 22 h dimmed at 25 %, 41 h screen off with Wi-Fi up, estimates).
3. Which always-on host runs the bridge?
4. Does the bridge get its own repo or ship with the panel, and what language, and who builds it?
5. Can you run the 15 minute bench check of both Waveshare demos on your board?
6. Can you export one `subscribe_entities` initial frame from your HA? It stays in the gitignored fixtures folder and never goes into git.
7. Can your router do a dedicated IoT SSID with client isolation and per-device PSKs (SEC-8)?
8. PIN model: what minimum length (6 digits proposed), and which actions need the PIN (SEC-4)? The panel PIN must differ from your alarm keypad code.

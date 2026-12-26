# Pico Panel: Threat Model v0

Status: draft for review, revision v0.3. Scope: `REQUIREMENTS_v0.md`, `REQUIREMENTS_v1.md` rev 6 (both 2026-10-17, neither modified by Security) and the vendor material under `research/`. Author: Panel Security. Date: 2026-10-17.

Revision v0.1 (2026-10-17), decisions from the maintainer and the team:
- D1. The panel will control at least one lock, alarm, garage or cover. The bridge is mandatory for every build except the bench build.
- D2. Primary build is a handheld that lifts out of a desk dock (battery fitted, pogo charging). Wall mounting is optional. Assume anyone near the panel can reach USB and BOOTSEL.
- D3. PIN for sensitive actions: the panel only collects digits; the bridge holds the per-action PIN-required list, the hashed PIN, rate limit, lockout and attempt log (3g).
- D4. Remote config: the panel pulls data-only config from the bridge over the existing TLS link. No separate config signature in v1: TLS pinned to the bridge's private CA provides authenticity and integrity (3h).
- D5. NTP fails closed; certificate verification is never skipped (3c).
- D6. The bridge is the crown jewel and gets its own hardening section, its own credentials, and tamper handling (3i).
- D7. Captured HA frames: raw files stay in a gitignored folder; only sanitized fixtures are committed (3d).
- D8. The direct-HA data source is a bench-only build flag, off by default, never present in dock or wall images.

Revision v0.2 (2026-10-17), synced with `REQUIREMENTS_v1.md` rev 4:
- D9. Provisioning has two steps (3j). Step 1: a local build freezes the bridge host, CA pin, IoT SSID and per-device PSK into the dock UF2, from a gitignored local build file. Step 2: first-boot pairing with a single-use numeric enrollment code, valid 10 min, typed on the digit pad and sent over pinned TLS. The panel key comes only from pairing, never over USB.
- D10. The dock UF2 is a secret file. It is built locally only, never in CI or releases, and deleted or stored as a secret after flashing. gitleaks blocks `*.uf2` and the local build file.
- D11. Dock, handheld and wall images compile out USB device support (no CDC, no USB REPL) and keep the UART REPL off. The frozen entry point sets `sys.path` to frozen only, and no `.py` file on flash is ever executed. BOOTSEL (UF2 via the ROM bootloader) is the only code update path.
- D12. Bench keys are their own class in the bridge: never PIN or sensitive actions whatever the config says, expire after about 30 days, tagged in logs. Production keys never go on bench images.
- D13. Factory reset: hold KEY1 at boot and confirm. This wipes the secrets and asks the bridge to revoke the key if online; otherwise the runbook revokes it by hand. The worst a stranger can do with it is a denial of service; it grants no privilege.
- D14. Dock pogo contacts carry power only, never data. Dock sense on GP27 as a digital input with pull-down and debounce, not an ADC read. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. Tamper is not in v1; its pin is to be chosen.
- D15. The BOOTSEL pinhole is recessed and the Pico USB port is reachable, both on the dock-facing side. No OTP or secure-boot fuses in v1.

Revision v0.3 (2026-10-17), synced with `REQUIREMENTS_v1.md` rev 6:
- D16. Sensitive gate (hard rule): no lock, alarm or cover (garage, gate, shutter) on any allow-list until the whole bridge phase 2 PIN stack has shipped and passed security review. Bridge code enforces it by refusing the `lock`, `alarm_control_panel` and `cover` domains on an allow-list until phase 2 is released, so a config edit cannot bypass it.
- D17. Bridge in two phases. Phase 1: allow-list, pairing, hashed panel key, bench key class, pinned TLS, size cap, rate limit, config pull, logging. Phase 2: PIN stack, alerts, encrypted backups, key rotation.
- D18. AR-1 accepted risk: no secure boot (T32). Mitigations: PIN rotation after suspected unattended access, recovered-panel rule, bridge alerts on new source addresses, tamper-evident void stickers over the BOOTSEL pinhole and the Pico USB opening (replaced after every legitimate flash; a broken seal means change the PIN), wall build facing the wall with security Torx screws.
- D19. Factory reset wipes secrets only; touch calibration stays in LittleFS. The panel key lives outside LittleFS in its own reserved 4 KB flash sector. Reset erases that sector and verifies it reads back as all 0xFF (test RS1). The revoke request is signed with the key about to be wiped and honoured only while that key is valid (G6).
- D20. Suspend (SEC-15, G14): the bridge has a per-panel suspended state, separate from revoked, from v1.
- D21. Pairing is a two-step commit (G15): the bridge holds the new key as pending until the panel proves possession; a pending key can call nothing.

Placeholders used throughout: "the panel" (Pico 2 W on the eval board), "the dock", "the HA host", "the bridge host", "the PiHerder host", "the Grafana host", "the IoT SSID", "the main SSID". No real names, addresses or entity ids appear in this document; entity examples use `light.<room>` style.

## 0. Verdict in nine lines

1. Treat every byte on the panel as public, including the frozen Wi-Fi PSK and bridge host inside the image. The REPL paths are gone (D11), but anyone with a pin and a cable at the BOOTSEL pinhole can still dump the whole flash in about a minute. RP2350 secure boot does not change this for a MicroPython app, and there is no usable flash or filesystem encryption from MicroPython (3a).
2. A non-admin HA token is not least privilege. Non-admin users control every entity and can call user-defined `shell_command` actions and render templates over all state (3a). It never goes on the panel outside the bench build.
3. Architecture (decided): a narrow bridge on the bridge host holds all real credentials; the panel holds only a revocable, allow-list-bound panel key and talks TLS to the bridge (3b). The bridge is the crown jewel (3i).
4. Sensitive actions need a PIN verified at the bridge, with a single-use nonce per request, hashed storage, lockout and logging (3g). The realistic residual is a thief who watched the PIN being typed and still has Wi-Fi range; the runbook (3f) and lockout are what bound it.
5. With no secure boot, BOOTSEL accepts any UF2, and a reflash keeps the filesystem by design. So an attacker with a few unattended minutes can install firmware that keeps the panel key and records the next PIN typed (T32). This is the main residual of v1. It is accepted with eyes open as AR-1 (D18), and bounded by PIN rotation, logs, the recovered-panel rule and void stickers over BOOTSEL and USB.
6. Pairing replaces USB provisioning of the key (3j). The enrollment code is now a short-lived bearer secret: it needs a length, an attempt limit and a class (bench or production), or it becomes the cheapest way to mint a production key.
7. Remote config is data only, pulled over the pinned TLS link, version-monotonic, size-capped, strictly schema-validated, with last-known-good rollback. It cannot widen privilege because the allow-list lives on the bridge (3h).
8. TLS on the Pico 2 W is affordable for one long-lived connection: about 20 KB of heap steady state, one 16 KB contiguous block, around 1 s per handshake and only on reconnect (3c). It is mandatory on the LAN and fails closed without valid time.
9. The per-device IoT PSK and the dock UF2 that carries it are the highest-value secrets outside the bridge. Each panel gets its own PSK on an isolated IoT SSID, and the UF2 is handled like a key file (3j).

## 1. System, assets, trust boundaries, actors

### 1.1 Data flows (decided design, see 3b)

```
[household / guest finger]
        |  touch (TB1: physical), PIN digits, enrollment code at first boot
        v
+-------------------+   Wi-Fi, IoT SSID (TB2: radio/LAN)        +----------------+   LAN (TB3)    +-----------+
| the panel         | ---- wss + panel key, actions, PIN+nonce -> | bridge service | -- HA token -> | HA host   |
| Pico 2 W, MPY     | <--- trimmed state, config pull, nonces --- | (bridge host)  | -- PH token -> | PiHerder  |
| image: PSK, host, | ---- pairing: enrollment code (once) ---->  | allow-list,    | -- fixed q. -> | Grafana   |
|   CA pin (frozen) | <--- panel key (once, at pairing) -------- | PIN hash, log, |                +-----------+
| flash: panel key  | ---- factory reset: revoke me (if online)> | key classes    |
+-------------------+                                            +----------------+
   ^  Pico USB port: BOOTSEL (recessed pinhole) only, no USB CDC in shipped images   TB4, reachable by anyone (D2)
   ^  eval board micro USB = CP2102N UART on GP0/GP1, logs only, no REPL   TB4
   ^  dock pogo contacts: 5 V, ground, spare (power or nothing); dock sense taps 5 V into GP27; no data   TB4
   ^  microSD slot (unused in MVP)   TB4
   ^  developer laptop: local dock build (secret UF2), bench mpremote   TB5: supply chain / dev host
```

### 1.2 Assets (ranked by value to an attacker)

| ID | Asset | Where it lives | Why it matters |
| --- | --- | --- | --- |
| A1 | Wi-Fi credentials (per-device IoT PSK) | frozen into the dock UF2 image on panel flash (D9) | IoT SSID foothold for anyone who dumps the flash. Survives every HA-side mitigation. |
| A2 | HA long-lived access token (LLAT) | bridge host only (bench build excepted) | Non-admin LLAT = control of all entities, user-defined shell commands, read of all state incl. presence. Valid 10 years by default. |
| A3 | PiHerder API token | bridge host only, own token | `read` exposes fleet inventory (recon). `jobs` starts work on hosts. |
| A4 | Grafana credential | bridge host only | Viewer-level datasource proxy allows arbitrary queries against the datasource. |
| A5 | Panel key | panel flash (`secrets.json`, only ever from pairing), hash on the bridge | Bounded to the bridge allow-list. Designed to be cheap to lose. Together with an observed PIN it unlocks sensitive actions. |
| A6 | Physical safety actions (locks, alarm, garage, covers) | HA, reachable via bridge | Highest real-world impact. Decided in scope (D1). |
| A7 | PIN and PIN hash | in the user's head; hash and pepper on the bridge | Gate for A6. Short secret, so online lockout matters more than the hash. |
| A8 | Panel config (pages, widgets, bindings) | bridge config store, panel flash | Integrity: a bad config can mislead the user (wrong label on a lock tile) even if it cannot add powers. |
| A9 | Household privacy (presence, alarm state, routines, locations) | HA state, raw fixtures, screen | Visible to visitors; raw HA exports contain coordinates, names, SSIDs, IPs, MACs. |
| A10 | Integrity of firmware and app code | panel flash, repo, dev host | Malicious code on the panel uses the panel key and can record PINs. |
| A11 | Repo hygiene (open source) | public repo | Secrets, hostnames, entity names, photos, screenshots and fixtures leak home topology. |
| A12 | Availability of the panel | everywhere | Nuisance, not safety, as long as HA stays the source of truth. |
| A13 | Dock UF2 and local build file | laptop during the build, then deleted or in the password manager | Carries the per-device IoT PSK, bridge host and CA pin of one panel (D10). |
| A14 | Enrollment code | bridge, the operator's eyes, the panel's digit pad, for 10 min | Short-lived bearer secret: whoever uses it first gets a panel key of its class. |

### 1.3 Trust boundaries

- TB1 Physical touch: anyone holding the panel. Untrusted input by design, including PIN entry.
- TB2 Radio and LAN: Wi-Fi link, DHCP, DNS, NTP. Untrusted unless authenticated (TLS with verification).
- TB3 Server side: bridge host to HA, PiHerder, Grafana. Trusted LAN segment, still authenticated.
- TB4 Physical/USB/SD/dock: Pico USB port (BOOTSEL mass storage and PICOBOOT; USB CDC REPL on bench images only), eval board micro USB (CP2102 UART on GP0/GP1), dock pogo contacts, microSD slot, SWD pads, the external QSPI flash chip. Per D2, all reachable without tools.
- TB5 Build and supply chain: MicroPython firmware, the local dock build and its secret UF2, micropython-lib and third party packages, vendor UF2 images, LVGL builds, developer laptop, CI, the bridge's own dependencies.

### 1.4 Actors

| Actor | Access | Capability | Motivation |
| --- | --- | --- | --- |
| Household adult | TB1, TB4 | Full physical access, may own a USB cable | Benign; mistakes (wrong tap, debug logs, committing secrets or raw fixtures) |
| Child or teen | TB1, TB4 | Curious, persistent, YouTube-level tooling, watches parents type the PIN | Toggle things, bypass PIN, read the screen |
| Guest, tradesperson, cleaner, babysitter | TB1, TB4 | Picks up the handheld; can plug a laptop into it in under a minute | Opportunistic: take the Wi-Fi PSK or the panel key, watch the PIN |
| Thief or burglar | TB4 (owns device) | Unlimited time with the hardware; may stay in Wi-Fi range | Wi-Fi PSK, panel key, plus an observed PIN means unlock or disarm |
| LAN attacker | TB2 | Compromised IoT device on the same SSID, evil twin AP, ARP/DNS/NTP spoofing | Capture credentials or PINs, inject commands, spoof state |
| Remote attacker | none directly | Only via a compromised LAN device, the bridge host, or a leaked repo secret | Pivot |
| Supply chain | TB5 | Malicious or broken package, vendor binary, compromised GitHub account | Code execution on the panel or the bridge |
| Fleet operator path (PiHerder admin or token) | TB3/TB5 | Can run jobs and file operations on fleet hosts, possibly the bridge host | Reach bridge secrets if the bridge runs on a managed host (3i) |
| The maintainer as developer | TB5 | Full | Benign; the most likely source of a secret or raw fixture in git |

## 2. STRIDE threats ranked by likelihood x impact

Scale: Likelihood (L) 1 low, 2 plausible, 3 expected. Impact (I) 1 nuisance, 2 privacy or bounded control, 3 full HA control, LAN foothold, or physical safety. Score = L x I, before mitigation. Residual is after the listed mitigation. Revision v0.1 re-scored T1, T5 and T12 for the handheld (D2) and sensitive entities (D1), and added T17 to T29.

| Rank | ID | STRIDE | Threat | L | I | Score | Mitigation | Residual |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | T1 | I | Secret extraction from flash: BOOTSEL pinhole plus `picotool save -a` dumps the image (frozen IoT PSK, bridge host, CA pin) and littlefs (`secrets.json` with the panel key). The USB REPL path is closed by D11. Pinhole and cable, about a minute. | 3 | 3 | 9 | Design for extraction: only low-value, per-panel secrets (3b, 3j). Per-device PSK. Optional binding of the panel key to its IoT address. Runbook (3f). | Panel key and that panel's PSK extractable; bounded to the allow-list, PIN gate and IoT VLAN. |
| 2 | T2 | I/E | Wi-Fi PSK of the main SSID read from the panel gives a LAN foothold next to laptops, NAS, the HA host. | 3 | 3 | 9 | Dedicated IoT SSID with client isolation; firewall allows only panel to bridge port plus DNS and NTP. Rotate the IoT PSK on loss. | Attacker joins the IoT SSID; reaches only what the firewall allows. |
| 3 | T17 | I | PIN shoulder surfing: a child, guest or thief watches the PIN typed on a handheld; resistive screens also keep smudges and a fixed keypad layout makes them readable. | 3 | 3 | 9 | Masked entry, identical buzzer click per digit (if the buzzer returns), optional shuffled keypad per prompt, at least 6 digits, PIN distinct from the alarm keypad code and phone PINs, rotate after any suspected observation. | Determined observer in the household. Combined with T1 this is the main residual risk of the design (see T25). |
| 4 | T25 | E | Stolen or carried-off handheld plus an observed PIN: thief extracts the panel key, stays in Wi-Fi range (or uses the panel itself) and unlocks or disarms. | 2 | 3 | 6 | Fast runbook (revoke panel key, rotate IoT PSK, change PIN, review PIN-attempt logs). Optional binding of the panel key to its IoT address (DHCP reservation). Tamper suspension (3i). | The window between theft and revocation. |
| 5 | T3 | E | Over-privileged credential: a non-admin HA LLAT controls every entity, calls user-defined `shell_command` actions, renders templates over all state. | 2 | 3 | 6 | Panel never holds an HA token outside the bench build. Bridge holds a non-admin LLAT with a 365-day lifespan and exposes only exact `(entity_id, action)` pairs. | Bridge compromise (T12). |
| 6 | T4 | I/S/T | Plain `ws://`: credentials, PINs and commands in clear; evil twin AP or ARP spoofing captures, injects, or shows false state (for example "garage closed"). | 2 | 3 | 6 | TLS with `CERT_REQUIRED`, private CA in `cadata`, `server_hostname` set, LAN included; fails closed without valid time. Plaintext only in the bench build. | CA key hygiene (3i). |
| 7 | T5 | T/E | Anyone holding the panel triggers a sensitive action: unlock, disarm, open garage. | 2 | 3 | 6 | Bridge-enforced per-action PIN-required list; panel config cannot remove the PIN requirement (3g). | Observed PIN (T17). |
| 8 | T19 | E | PIN brute force: online through the panel UI, or scripted against the bridge with an extracted panel key. 4 digits is 10,000 tries. | 2 | 3 | 6 | Lockout after N failures (start N = 5) per panel and globally, lockout time doubling from 15 min, manual reset on the bridge after the third lockout, notification to the operator via HA on every lockout, 6+ digit PIN. | Denial of service on legitimate users during lockout. Accepted. |
| 9 | T6 | I | Secrets, hostnames, entity names or home photos committed to the public repo (config, logs, screenshots, issue attachments). | 2 | 3 | 6 | Layout and `.gitignore` in 3d, gitleaks pre-commit from the first commit, full-history scan before publishing, GitHub push protection once public. | Human error in screenshots and photos; review checklist. |
| 10 | T24 | I | Raw HA frame captures committed as test fixtures: coordinates of home and people, person and device names, SSIDs and BSSIDs, IPs, MACs, user ids. | 2 | 3 | 6 | `local/fixtures/` gitignored and covered by a gitleaks path rule; only sanitized fixtures committed; custom gitleaks rules for MACs, coordinates, SSID keys; manual review (3d). Panel tests use bridge-output fixtures, which are already trimmed. | Sanitizer misses a new attribute; review checklist. |
| 11 | T32 | T/E | Evil-maid reflash: with no secure boot (SEC-13), BOOTSEL accepts any UF2, and the shared flash layout keeps `secrets.json` across reflashes. Malicious firmware keeps using the real panel key and records the next PIN typed on a UI that looks genuine. | 2 | 3 | 6 | Accepted residual. Bound it with: PIN rotation after any suspected unattended access; bridge alert on unexpected reconnect or a new source address; the recovered-panel rule (reflash, re-pair, shipped-image checks); recessed pinhole as a speed bump. | Undetected in v1. Detection needs secure boot or tamper; neither is in v1. |
| 12 | T30 | S/E | Enrollment code abuse: brute force of a short numeric code during its 10 min window from another IoT device or a rogue image; or the code is shoulder surfed and used first, minting a production key. | 2 | 3 | 6 | Code of at least 8 digits; 3 wrong attempts void it; enrollment open only while a code is live; one key per code; pairing alert to the operator showing panel id and source address; the operator confirms that exactly one new key appeared (3j). | Key minted for the attacker in a race; noticed at confirmation, then revoked. |
| 13 | T31 | E | Production key on a bench image: a bench UF2 flashed over a paired panel keeps `secrets.json` (shared flash layout), so a production key ends up next to a REPL; or a bench image is paired with a production code. | 2 | 3 | 6 | Key file records its class; the bench image refuses a production key on boot, wipes it and asks the bridge to revoke it. Enrollment codes carry a class and the bridge issues only that class. Phase 0 check. | Deliberate misuse by a developer. |
| 14 | T7 | D | Memory exhaustion: micropython-lib `aiohttp` WebSocket reads `readexactly(length)` with no upper bound; TLS needs a 16 KB contiguous block and fails with ENOMEM when the heap fragments. | 2 | 2 | 4 | Frame cap before allocation (drop and reconnect). Bridge trims attributes. Open TLS before render buffers; preallocate. Watchdog. | Reboot loop if the cap is wrong; visible as "offline". |
| 15 | T22 | D | Config pull DoS: oversized or deeply nested config, or a config that crashes the renderer at boot. | 2 | 2 | 4 | Size cap checked before allocation, strict schema with depth and count limits, apply only after full validation, last-known-good rollback on parse, schema or boot failure (3h). | Bridge serving a bad config repeatedly: panel stays on last-known-good and reports it. |
| 16 | T8 | I | Privacy on screen: presence, "Away" scene, alarm state visible to visitors; handheld carried into shared rooms. | 2 | 2 | 4 | Bridge sends only allow-listed entities. Ambient mode shows no presence or alarm state unless configured. | What the operator chooses to display. |
| 17 | T33 | I | Dock UF2 or local build file leaks: left in a synced folder or backup, attached to a release or CI artifact, shared for help. It carries the per-device PSK, the bridge host and the CA pin. | 2 | 2 | 4 | Local build only; output outside synced folders; delete after flashing or keep in the password manager; gitleaks path rules for `*.uf2` and the build file; CI never sees the build file (3j). | One panel's PSK; revoke it per the runbook. |
| 18 | T29 | E/I | Direct-HA data source in a dock, handheld or wall image, putting a full HA token on a handheld. | 1 | 3 | 3 | Separate frozen manifests; the direct-HA client is absent from shipped images; config can select only the bridge source; release images built with the flag off (rev 4 image separation). | Mislabelled image flashed by hand; phase 0 shipped-image checks. |
| 19 | T12 | E | Bridge host compromise. Holds the HA LLAT, PiHerder and Grafana credentials, PIN hashes and pepper, allow-list, panel key hashes, TLS leaf key. | 1 | 3 | 3 | Bridge hardening (3i): own credentials, offline CA key, sandboxed service, network allow-list, secrets outside fleet-managed paths, alerting. | Bounded by the non-admin HA user and the HA logbook. |
| 20 | T26 | E | Shared credentials between the bridge and PiHerder when the bridge runs as a container on the managed fleet: a PiHerder token with `files` or `feature:docker`, or `docker inspect`, reads bridge secrets. | 1 | 3 | 3 | Own credentials for the bridge, never reused; secrets in a read-only mounted file outside PiHerder Host Files paths, not in compose environment variables; no `files` scope for any token on the bridge host (3i). | PiHerder admin compromise still reaches the host. |
| 21 | T23 | E | Config as a code-loading primitive: module names, font or file paths, or format strings in config used for `__import__`, `getattr`, file opens. | 1 | 3 | 3 | Module, widget and font names map through fixed tables compiled into the image; unknown names reject the whole config; no paths, no format strings from config (3h). | None material. |
| 22 | T18 | S | PIN replay over the link: a captured or logged PIN request re-sent, or a PIN entered for "arm" reused for "disarm". | 1 | 3 | 3 | TLS; single-use 128-bit nonce from the bridge, bound to panel id, action, entity and parameters, 30 s TTL, consumed on every attempt; PIN never cached on the panel and never logged (3g). | None material. |
| 23 | T10 | T | Supply chain: vendor UF2, community LVGL binaries, unpinned `mip` installs; same for the bridge's dependencies. | 1 | 3 | 3 | Official release or own build from a pinned commit; SHA-256 of every UF2; vendored, hash-pinned Python deps; no on-device `mip`; bridge deps pinned with hashes (3e). | Upstream compromise at the pinned commit. |
| 24 | T11 | T/E | microSD as a code or secret store (the vendor `boot.py` mounts it at boot). | 1 | 3 | 3 | SD unused in the MVP; never import from or store secrets on SD. | None material. |
| 25 | T16 | T | Future OTA hijack. | 1 | 3 | 3 | No OTA in v1. Requirements in 3e. Config pull is data only and is not OTA. | N/A in v1. |
| 26 | T35 | E | Bench key misuse: the bench image keeps a REPL, so its key is extractable. | 3 | 1 | 3 | Bench key class: no PIN or sensitive actions whatever the config says, about 30 day expiry, tagged in logs (SEC-14). | Read of allow-listed state and non-sensitive toggles. |
| 27 | T9 | I | UART exposure: the eval board micro USB is a CP2102N UART on GP0/GP1; dock 5 V powers it. Logs on UART0 are readable with a cable. | 2 | 1 | 2 | No UART REPL (SEC-6, SEC-12); no secrets or PIN digits in logs; minimal production log level. | Logs reveal operational state only. |
| 28 | T28 | T | No tamper detection in v1 (D14); in later builds the switch only works while powered and can be bypassed via the external BOOTSEL pinhole. | 2 | 1 | 2 | Detective controls on the bridge (new source address, unexpected reconnects); tamper switch later. | Unattended physical access goes unnoticed (see T32). |
| 29 | T20 | T/S | Malicious config: a rogue bridge or a compromised bridge mislabels tiles (a lock shown as a light) to trick the user. | 1 | 2 | 2 | TLS pinned to the private CA authenticates the source. Tile type for sensitive entities comes from the bridge's allow-list metadata, not only from config, so a lock always renders as a lock. | Bridge compromise (T12). |
| 30 | T21 | T | Config rollback: replay of an older config (for example one with a removed tile). | 1 | 2 | 2 | Monotonic version high-water mark on flash, never lowered by last-known-good rollback; bridge refuses to serve a lower version. | Physical attacker can reset the mark; already covered by T1. |
| 31 | T13 | S/T | Panel pointed at a rogue bridge to phish the PIN or enrollment code. Bridge host and CA pin are frozen into the image (D9), so this needs a reflash (T32). | 1 | 2 | 2 | Config pull cannot change bridge host or CA pin; a rogue bridge needs a leaf from the offline CA. | Covered by T32. |
| 32 | T14 | R | Who did it: panel actions appear as one HA user; household PIN is shared. | 2 | 1 | 2 | Dedicated HA user for the bridge; bridge logs `panel id, action, entity, result, time`, never digits or secrets. Per-person PINs if wanted (open question). | No per-person attribution with a shared PIN. |
| 33 | T34 | D/I | Factory reset abuse: a stranger wipes the panel (DoS). Remnant: littlefs deletes do not erase blocks, so the old key may survive in a later flash dump. | 2 | 1 | 2 | Reset needs KEY1 at boot plus confirm; the revocation request is sent over the panel's own TLS session; when offline, the runbook revokes by hand. A revoked key in a remnant is worthless. Re-pair only with the panel in hand. | Nuisance only. |
| 34 | T27 | T | Dock as an attack point via pogo data lines. Closed by D14: pogo carries power and dock sense only, the dock has no USB data lines, an ideal diode keeps the pads unpowered from a USB cable. | 1 | 1 | 1 | SEC-12; bench back-feed test. | None. |
| 35 | T15 | D | Wi-Fi deauth or jamming; NTP spoofing or failure. | 1 | 1 | 1 | Status "offline" or "time not set"; fail closed; reconnect with backoff. A spoofed clock only matters if an expired certificate from the pinned CA is also compromised. | Accepted. |

## 3. Specific topics

### 3a. HA long-lived token handling, and what the RP2350 can and cannot protect

What a non-admin HA token can do (evidence, not assumption):

- HA's built-in "Users" group policy is `{"entities": True}`, the same entity scope as Administrators. Admin differs only in `user.is_admin` checks for configuration. Source: https://developers.home-assistant.io/docs/auth_permissions/
- A per-entity policy engine exists in core (`entity_ids`, `domains`, `read`, `control`), but I found no supported UI or API to create custom groups or assign a custom policy to a user. Treat it as unavailable. Source: same page; community request still open at https://community.home-assistant.io/t/support-for-permissions-on-long-lived-access-tokens/190504
- User-defined `shell_command.*` actions are registered with plain `async_register`, not as admin services, so a non-admin user can call them. Only `shell_command.reload` is admin only. Source: https://github.com/home-assistant/core/blob/dev/homeassistant/components/shell_command/__init__.py
- WebSocket `render_template` carries no `require_admin` decorator, so a non-admin token can evaluate templates over all readable state. `subscribe_events` is limited to an allow-list for non-admins; `execute_script`, `fire_event`, `subscribe_trigger` are admin only. Source: https://github.com/home-assistant/core/blob/dev/homeassistant/components/websocket_api/commands.py
- LLATs are valid 10 years by default. The WebSocket command `auth/long_lived_access_token` accepts a `lifespan` in days, so a shorter token is possible. Source: https://developers.home-assistant.io/docs/auth_api/
- The per-user "local access only" flag restricts logins; do not rely on it to restrict an already issued LLAT. Source (community, not authoritative): https://community.home-assistant.io/t/local-access-only-setting-how-it-supposed-to-work/772590

Conclusion: REQUIREMENTS line 261 ("close to full control") is accurate and slightly understated. A panel token is full entity control plus whatever shell commands exist on the HA host.

What the RP2350 offers, and whether MicroPython can use it:

| Feature | Exists on RP2350 | Usable for this project from MicroPython | Evidence |
| --- | --- | --- | --- |
| Secure boot (SHA-256 + secp256k1 ECDSA, key hash in OTP) | Yes | Technically yes: `picotool seal --sign` works on any RP2350 binary, then `picotool otp load` (irreversible). But it authenticates only the firmware image. MicroPython then runs `boot.py` and `main.py` from the littlefs filesystem, which is not signed. App code and secrets on the filesystem stay readable and replaceable. No MicroPython documentation or issue covers this flow (GitHub issue search for "rp2350 secure boot" in the MicroPython repo returned nothing relevant, 2026-10-17). | https://github.com/raspberrypi/picotool/blob/master/README.md, https://pip-assets.raspberrypi.com/categories/1214-rp2350/documents/RP-009377-WP-1-Understanding%20RP2350_s%20security%20features.pdf |
| Encrypted boot (AES key and IV salt in OTP, image decrypted into SRAM) | Yes | No. The decrypted image must run from SRAM. The official RPI_PICO2_W v1.29.0 UF2 carries 887,040 bytes of payload (measured 2026-10-17 from 3,465 UF2 blocks), against 520 KB of SRAM. It also would not encrypt the filesystem. The example bootloader states it is "not secure against side channel attacks". | https://github.com/raspberrypi/pico-examples/blob/master/bootloaders/encrypted/README.md, picotool README above |
| Transparent flash or filesystem encryption | No. The security white paper describes only the encrypted-boot-into-SRAM model. | No | White paper above |
| OTP access from Python (to hold a key for encrypting `secrets.json`) | OTP exists | No API. `ports/rp2/modrp2.c` exposes no OTP functions (checked 2026-10-17). Would need a custom C module, a custom build, OTP page locking before any Python runs, and BOOTSEL disabled. | https://github.com/micropython/micropython/blob/master/ports/rp2/modrp2.c |
| Disable BOOTSEL USB (`BOOT_FLAGS0.DISABLE_BOOTSEL_USB_PICOBOOT_IFC`, `..._MSD_IFC`) | Yes, OTP, irreversible | Possible but removes USB flashing for the life of the chip, and the QSPI flash chip can still be read with a clip. | https://www.raspberrypi.com/news/security-through-transparency-rp2350-hacking-challenge-results-are-in/ |
| Robustness of the above | The 2025 hacking challenge produced several physical breaks (voltage, EMFI, laser fault injection, FIB readout of antifuses). A3 mitigates E20 and E21, A4 mitigates E24; antifuse readout is not fixed; about 30,000 A3 units went into Pico 2 products. | Irrelevant at home threat level, but confirms: do not build on it. | https://www.usenix.org/conference/woot25/presentation/muench, https://www.raspberrypi.com/news/rp2350-a4-rp2354-and-a-new-hacking-challenge/ |

Decision: do not burn OTP in v1. Assume `secrets.json` is readable by anyone who holds the panel for a minute, and make what is in it cheap to lose (3b) and fast to revoke (3f).

Token handling rules for the panel regardless of design:
- One credential per panel, never shared between panels or with other clients.
- Never log it, never render it on screen, never include it in crash dumps or error strings.
- Keep it in `secrets.json` on internal flash only, not on SD.
- Short lifetime where the issuer supports it (HA `lifespan`, PiHerder expiry, bridge credential rotation).

### 3b. Least-privilege options compared

| Option | What the panel holds | Blast radius if panel is stolen | Read path | Write path | Extra moving parts | Fit with requirements |
| --- | --- | --- | --- | --- | --- | --- |
| O1 Dedicated non-admin HA user, token on panel (current draft) | HA LLAT | All entities, all user-defined shell commands, all state incl. presence. Revoke in HA. | WS `subscribe_entities` | WS `call_service` | None | Violates G6 "least privilege by default". Acceptable only as a bench-only Phase 0 setup with a throwaway HA user. |
| O2 Narrow bridge on the bridge host holding the real token, exposing an allow-list | Panel credential for the bridge (random 256-bit, per panel) | Only allow-listed `(entity_id, action)` pairs; sensitive ones need a PIN checked at the bridge. Revoke at the bridge without touching HA. | Bridge subscribes to HA, forwards trimmed state for allow-listed entities | Bridge validates and calls HA | One small service (Python aiohttp service or Node-RED flow) on a host the operator already runs | Meets G6. Also helps RAM (smaller frames) and G3 (one integration endpoint for HA, PiHerder, Grafana). |
| O3 HA webhook-triggered automations or scripts as the allow-list | Webhook IDs (bearer secrets in the URL) | Only the actions wired to webhooks. | None. Webhooks are write only; reads still need a token or another channel, which reintroduces O1. | `POST /api/webhook/<id>`, `local_only: true` default | None outside HA | HA's own docs say not to use webhooks for locks or garage doors; no response body for state; no rate limit; IDs often end up in logs. Source: https://www.home-assistant.io/docs/automation/trigger (Webhook security) |
| O4 MQTT with per-client broker ACLs (REQUIREMENTS 5.2) | MQTT username and password | Only ACL-allowed topics; HA automations map command topics to actions. | Subscribe to state topics | Publish command topics | Broker, statestream or automations, ACL file | Sound least privilege, but more moving parts than O2 and every new entity needs HA-side plumbing. Good later option. |
| O5 PiHerder scoped API tokens | `ph_` Bearer token with scopes `read`, `jobs`, `edit`, `files`, `feature:*`, optional expiry and IP allow-list, revocable, hash stored server side (PiHerder docs v1.10.0, Operations / API tokens) | `read`: fleet inventory and health. `jobs`: start work on hosts. | REST | REST | None | Only covers PiHerder, not HA. The model is good: copy it for the bridge credential. Note the PiHerder HACS integration already pulls fleet status into HA (PiHerder docs, Integrations / Home Assistant), so the panel can show fleet status through the bridge with no PiHerder token on the device at all. |


Decision: O2, the bridge, mandatory for every build except the bench build (D1, D8).

- The panel holds one secret for the bridge: a per-panel key. The bridge host holds the HA LLAT of a dedicated non-admin HA user (365-day lifespan, rotated), and if fleet actions are ever wanted, its own PiHerder token scoped `read` + `jobs` + `feature:backup` with the bridge host in its IP allow-list.
- The bridge allow-list lives on the bridge host, not in the panel's config (the panel config is attacker-writable via USB and arrives from the bridge as display data only). Matching is exact `(entity_id, action)` pairs, with typed and range-checked parameters (for example brightness 0 to 255). No template passthrough, no free-form service data, no wildcard domains.
- Sensitive actions require a PIN collected on the panel and verified at the bridge (3g).
- The bridge serves TLS with a leaf certificate from a private CA whose certificate is pinned on the panel; the panel verifies it.
- The firewall on the IoT SSID allows the panel to reach only the bridge port, DNS and NTP. The panel cannot reach the HA host directly, so a stolen panel key plus the IoT PSK still only gets the allow-list, and PIN-gated actions still need the PIN.
- Bench build only: the direct-HA data source (O1) is a build flag, off by default, used with a throwaway non-admin HA user that has no sensitive entities in reach of any automation it can trigger. CI produces dock and wall images without the module and fails the build if it is present. Non-bench firmware refuses to start if `secrets.json` contains an HA token field. A bench image that uses the bridge gets only a bench-class key (SEC-14, 3j).

### 3c. TLS feasibility on Pico 2 W MicroPython

Facts from source:
- mbedTLS on rp2 allocates from the MicroPython GC heap (`MBEDTLS_PLATFORM_STD_CALLOC m_tracked_calloc`). It competes with framebuffer strips and JSON. Source: https://github.com/micropython/micropython/blob/master/extmod/mbedtls/mbedtls_config_common.h
- Record buffers per connection: `MBEDTLS_SSL_IN_CONTENT_LEN` 16384 bytes and `MBEDTLS_SSL_OUT_CONTENT_LEN` 4096 bytes. The input buffer is one allocation, so the heap needs a free contiguous block of a bit more than 16 KB. Same source.
- Protocols compiled in: TLS 1.0, 1.1, 1.2. TLS 1.3 is not enabled. ECDHE-ECDSA, ECDHE-RSA, AES-GCM, P-256 and P-384, SNI, and `MBEDTLS_ECP_NIST_OPTIM` are enabled. Same source.
- Certificate verification is supported: `SSLContext(PROTOCOL_TLS_CLIENT)` defaults to `CERT_REQUIRED` for clients, `load_verify_locations(cadata=...)` loads a PEM or DER CA, `server_hostname` is mandatory with `CERT_REQUIRED` and is checked against the certificate. There is no built-in trust store. Validity checking needs a correct clock (NTP). Sources: https://docs.micropython.org/en/latest/library/ssl.html and https://github.com/micropython/micropython/blob/master/extmod/modtls_mbedtls.c (client default `MBEDTLS_SSL_VERIFY_REQUIRED`)
- WebSocket over TLS: micropython-lib `aiohttp` supports `ws_connect("wss://...")`. With `ssl=True` it builds a default client context (so `CERT_REQUIRED` with no CA, which fails closed until a CA is loaded) and sets `server_hostname` to the URL host. Pass an explicit context with the private CA. Sources: https://github.com/micropython/micropython-lib/blob/master/python-ecosys/aiohttp/aiohttp/aiohttp_ws.py and https://github.com/micropython/micropython/blob/master/extmod/asyncio/stream.py
- The same `aiohttp_ws.py` reads a frame with `readexactly(length)` and no upper bound (T7). Needs a cap in our code or a patched copy.

Numbers:

| Item | Value | Source or basis |
| --- | --- | --- |
| Python heap on Pico 2 W, v1.29.0 | about 436 KB | REQUIREMENTS line 84 (community probe) |
| Steady state per TLS connection | about 20 KB record buffers plus a few KB context, DRBG and session | mbedtls_config_common.h buffer sizes |
| Handshake transient | estimate +15 KB peak (bignum, ECDHE, certificate parse); ChuMicro reports about 25 KB needed on top of a loaded heap on Pico W | https://github.com/micropython/micropython/issues/8940 (mbedTLS profile: "16kiB + 4kiB per wrapped socket ... plus a further ~15kiB at peak"), https://chumicro.com/ChuMicro/guides/troubleshooting/tls-https-failures/ |
| Contiguous block needed | a little over 16 KB; failure mode is ENOMEM even with 100 KB free when fragmented | https://forums.raspberrypi.com/viewtopic.php?t=382328 |
| Handshake time, MicroPython on Pico W (RP2040) | about 1.2 to 1.5 s handshake-only across RSA and ECDSA servers | https://github.com/raspberrypi/pico-examples/issues/411 (benchmark comment of 2025-01-18) |
| Handshake time, Pico 2 W, C with direct mbedTLS 3.5.1 and NIST optimisation (same optimisation MicroPython enables) | about 0.36 to 0.6 s | same issue, comment of 2025-01-22 |
| Share of heap | about 8 to 10 percent at handshake peak, about 5 percent steady, for one connection | arithmetic on the rows above |

Verdict: TLS with full verification fits. Budget 40 KB of headroom at connect time and one 16 KB contiguous block; expect about 20 KB steady state and well under 1.5 s per handshake, paid only when the single long-lived WebSocket reconnects, so it does not affect G2 (150 ms tap feedback, 1 s confirm). The design constraints that make it work: exactly one TLS connection (the bridge multiplexes HA, PiHerder, Grafana), opened at boot before render buffers are allocated, kept alive, and reconnected with backoff. Without the bridge, the panel would need separate TLS sessions to HA, PiHerder and Grafana, which is where RAM gets tight. Remaining risk: certificate IP-address matching in the bundled mbedTLS is version dependent, so issue the bridge certificate for a DNS name (placeholder `<bridge-host>`) and verify on the bench. Bench test to add to Phase 0: `micropython.mem_info(1)` and `gc.mem_free()` before connect, after handshake, and after 24 h, with the render strip allocated.

Time and NTP (decision D5): fail closed.
- mbedTLS checks the certificate validity window against the panel clock. The Pico has no battery-backed RTC, so after every cold boot the clock is wrong until NTP succeeds. Source: https://docs.micropython.org/en/latest/library/ssl.html (`CERT_REQUIRED` requires the time to be set).
- Rule: without a valid time the panel never connects with `CERT_NONE` or `CERT_OPTIONAL`, never trusts on first use, and never falls back to plaintext. It shows "time not set", retries NTP with backoff, and stays on cached state marked stale.
- Sanity floor: reject any NTP result earlier than the firmware build date, so a spoofed or default clock cannot move time backwards past it.
- Plain NTP is unauthenticated, so a LAN attacker can shift the clock. The only gain is acceptance of an expired certificate from the pinned CA, which also requires that certificate's key. Low risk; accepted.
- Does the rp2 build check certificate dates? The shared mbedTLS config defines `MBEDTLS_HAVE_TIME_DATE`, and the rp2 port routes `MBEDTLS_PLATFORM_TIME_MACRO` to the RTC (`rp2_rtctime_seconds`), so validity dates should be enforced. Confirm on the bench with an expired test leaf and with the clock unset. Sources: https://github.com/micropython/micropython/blob/master/extmod/mbedtls/mbedtls_config_common.h, https://github.com/micropython/micropython/blob/master/ports/rp2/mbedtls/mbedtls_config_port.h
- Long-lived leaf certificate (recommended): issue the bridge leaf for a long validity (for example 5 to 10 years) from the private CA. The panel has no CRL or OCSP, so revocation is CA rotation plus re-provisioning in any case; a short leaf lifetime adds outage risk (expiry, clock drift) without adding a revocation path. Tradeoff: a leaked leaf key stays usable until the CA is rotated, so the leaf key is part of the bridge crown jewels (3i) and the CA key stays offline.

### 3d. Secrets never in the repo

Layout (repo):

```
config/
  config.example.json      # committed: pages, widgets, placeholder hosts like "<bridge-host>"
  secrets.example.json     # committed: obviously fake values, e.g. "REPLACE_ME"
  ca.example.pem           # committed: a dummy CA, never the real one
local/                     # gitignored: build files (PSK, bridge host, CA pin), dock UF2 output, fixtures
bridge/
  allowlist.example.yaml   # committed: placeholder entity ids only
.gitleaks.toml
.pre-commit-config.yaml
```

On the device (rev 4): IoT SSID, per-device PSK, bridge host and CA pin frozen into the image; `/secrets.json` holds only the panel key from pairing; `/config.json` is pulled data only. On the bridge host: the HA LLAT, PiHerder token, CA private key, PIN hash, in a root-owned file readable by the service user only. On the operator's laptop: real values live in the password manager; the build file and dock UF2 under `local/` are generated for the build and deleted after flashing (3j).

`.gitignore` minimum:

```
local/
secrets.json
config.json
*.pem
!config/ca.example.pem
*.key
*.uf2
.env
```

Real `config.json` is ignored too because it contains hostnames and entity ids (REQUIREMENTS line 183 applies to config as much as to docs).

Pre-commit secret scanning: gitleaks, current release v8.30.1 (2026-03-21). The official hook runs `gitleaks git --pre-commit --redact --staged --verbose`. Sources: https://github.com/gitleaks/gitleaks and https://github.com/gitleaks/gitleaks/blob/master/.pre-commit-hooks.yaml

```yaml
repos:
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.30.1
    hooks:
      - id: gitleaks
```

Add custom rules in `.gitleaks.toml` (extend the default config): HA LLATs are JWTs (default `jwt` rule covers them, keep it), a rule for the `ph_` prefix of PiHerder tokens, a path rule that fails on any committed `secrets.json`, `config.json`, `*.uf2`, local build file or `*.pem` outside `config/`, and a rule for private address ranges and the home domain suffix so hostnames and IPs are caught (G6 and line 183). CI runs `gitleaks git` over full history on every push. Before making the repo public: one full-history scan, then enable GitHub secret scanning and push protection.

Provisioning flow (rev 4, two steps; threats and mitigations in 3j):
1. Local build on the operator's laptop: the gitignored build file (for example `local/build/<panel id>.toml`) holds the bridge host, CA pin, IoT SSID and that panel's per-device PSK. It is generated from the password manager CLI, never typed into a file in the repo tree. The build freezes these into the dock UF2 from the pinned commit (3e). The output goes to a gitignored, non-synced path.
2. Flash the UF2 via BOOTSEL. Delete the UF2 and the build file afterwards, or store them in the password manager. Never in CI, releases, chat, or a synced folder.
3. First boot without a panel key starts setup mode. On the bridge host, the operator issues a single-use enrollment code (production or bench class, valid 10 min). The operator types it on the panel's digit pad, and the panel sends it over TLS pinned to the frozen CA.
4. The bridge checks the code, mints a random 256-bit panel key of the code's class, stores only its hash, and returns the key once. The panel writes `secrets.json`. The operator confirms on the bridge that exactly one new key appeared, with the expected panel id.
5. Record panel id, key class and creation date in the bridge, not in git.
Rotation: re-pair to rotate the panel key (every 12 months or on any loss); rebuild with a new per-device PSK when rotating Wi-Fi; HA LLAT on the bridge every 12 months (lifespan 365 days).

Captured HA frames as test fixtures (decision D7):
- Raw `subscribe_entities` or `get_states` exports are personal data. Typical content: `zone.home` latitude and longitude, `person.*` and `device_tracker.*` names, GPS coordinates and accuracy, mobile companion app sensors with Wi-Fi SSID, BSSID, IP and MAC, device and room names in entity ids and friendly names, `context.user_id` values, calendar and notification text.
- Layout: raw captures live in `local/fixtures/` (already covered by the `local/` ignore rule, matching REQUIREMENTS_v1 SEC-9) and never leave the developer laptop; `fixtures/` at the repo root holds only sanitized or placeholder fixtures and is the only fixture folder committed.
- Sanitizing: replace with stable placeholders (person names to `person_a`, entity ids to `light.room_a`, coordinates to 0.0, MACs to all zeros, IPs and hostnames to documentation-range or `<host-a>` placeholders, SSIDs to `<ssid-a>`, user and context ids to fixed dummy hex), keep the JSON shape and approximate size so heap measurements stay valid. Every sanitized file gets a manual read before commit.
- gitleaks custom rules: MAC address pattern, coordinate pairs, `ssid`/`bssid` keys with non-placeholder values, private address ranges, and a path rule that fails on anything under `local/`.
- Scope: the panel never sees full HA frames. The bridge forwards only allow-listed entities with `state` plus a per-widget attribute allow-list. Panel tests therefore use bridge-output fixtures (already trimmed); raw-shaped HA fixtures are needed only for bridge tests.

The existing `local/` entry in `.gitignore` covers `local/fixtures/`; no extra entry is needed.

### 3e. OTA and supply chain

Firmware provenance:
- Use the official RPI_PICO2_W release from https://micropython.org/download/RPI_PICO2_W/ (v1.29.0 at time of writing). The download page lists no checksums or signatures, and the upstream `v1.29.0` git tag is unsigned (GitHub API reports `verification.reason: unsigned`). So: record the SHA-256 of every UF2 we flash in the repo, and for any custom build (LVGL, USB disabled, frozen modules) build from the pinned commit SHA in CI and publish the hash.
- Do not use the Waveshare UF2 images in `research/code/.../00_UF2/`. `rp2-pcio2-20240809-v1.24.uf2` identifies as "MicroPython v1.24.0-preview.201.g269a0e0e1 on 2024-08-09; Raspberry Pi Pico2 with RP2350": a pre-release build, two years old, for the non-W Pico 2, with no CYW43 or WLAN strings, so no Wi-Fi at all. The other image is v1.16 from 2021 for RP2040. REQUIREMENTS line 93's fallback should be "build upstream from source", not "use the vendor image".
- LVGL (REQUIREMENTS lines 111 to 116): only build from source at pinned commits of MicroPython and the binding. No community binaries.

- Rev 4 (SEC-10, D10): we build our own firmware from a pinned upstream commit, which supersedes the official release for shipped images. There are two artefacts. CI builds the public, secret-free image (bench and generic) from the pinned commit and records its SHA-256. The dock UF2 is built only on the operator's laptop, from the same pinned commit and the same dependency lock file plus the local build file. Its hash is recorded locally only, never in git or CI. CI never receives the build file, PSK or CA pin, and fails if a `*.uf2` or build file is committed.

Libraries:
- `mip` has no signature verification or hash pinning; `mip.install("github:org/repo")` pulls the default branch and its `package.json` can pull further dependencies from other repos' default branches. Source: https://docs.micropython.org/en/latest/reference/packages.html
- Rule: no `mip` on the device. Vendor every dependency into the repo (or freeze it into a custom build) at a pinned commit SHA, keep a lock file with SHA-256 per file, review the diff on every bump.
- Minimise dependencies: WebSocket client (micropython-lib `aiohttp` or about 200 lines of our own, with the frame cap), nothing else networked.

OTA:
- v1: none. BOOTSEL UF2 only (SEC-6), as the draft says (line 186). This is the right call.
- WebREPL is compiled into the official rp2 build (`MICROPY_PY_WEBREPL (1)` in `ports/rp2/mpconfigport.h`) and only starts when configured. Requirement: never create `webrepl_cfg.py`, never import `webrepl`. Source: https://github.com/micropython/micropython/blob/master/ports/rp2/mpconfigport.h
- If OTA is added later: pull only (no listening port), from the bridge over the verified TLS channel, of the app bundle only (not the UF2), with a manifest of SHA-256 per file signed by an offline key, verified on the device before swap, A/B directory with rollback on failed boot. MicroPython exposes no ECDSA or Ed25519 verify in Python, so signature verification needs a vetted pure-Python Ed25519 or a small C module; decide when Phase 4 starts. Do not rely on RP2350 secure boot for app updates (3a).
- Remote config (3h) is data only and is not OTA. It never carries code, so the OTA rules above do not apply to it, and it cannot be used to deliver code.

### 3f. Physical access (handheld primary build)

Assumption (D2): the primary build is a handheld lifted out of a desk dock, battery fitted. Anyone who can pick it up can reach the Pico USB port and the recessed BOOTSEL pinhole on the dock-facing side (D15). The case is not a security boundary. Wall mounting is optional and gets no different security requirements.

Attack paths in shipped images (rev 4), from easiest:

| Path | Effort | What it yields |
| --- | --- | --- |
| Tap the screen | none | Any allow-listed action; PIN-gated ones only with the PIN (3g) |
| Watch someone type the PIN or enrollment code | none | The PIN (T17); a live enrollment code (T30) |
| KEY1 at boot plus confirm | 10 s | Factory reset: denial of service only (T34) |
| Pico USB port: USB CDC REPL | closed | Nothing: USB device support is compiled out (D11) |
| BOOTSEL pinhole plus `picotool save -a` | 1 min, pin and cable | Full flash image: frozen PSK, bridge host, CA pin, `secrets.json` with the panel key (T1) |
| BOOTSEL pinhole plus a malicious UF2 | a few minutes | Attacker code that keeps the paired key and records the next PIN (T32) |
| Eval board micro USB (CP2102N UART on GP0/GP1) | 30 s | Logs only; no UART REPL (SEC-6) |
| Dock pogo contacts | n/a | Nothing: power and dock sense only (SEC-12) |
| microSD slot | 10 s | Whatever is on the card (unused in the MVP) |
| Carry the panel away | seconds | All of the above at leisure, plus QSPI flash clip and SWD |

Mitigations, in order of value for effort:
1. Low-value, per-panel secrets only (3b), a per-device PSK on the IoT SSID with firewall (T2), and the PIN at the bridge with lockout (3g). This is what actually bounds a stolen panel.
2. Shipped images (rev 4, D11): USB device compiled out (`MICROPY_HW_ENABLE_USBDEV` 0), UART REPL off, frozen entry point with `sys.path` set to frozen only, no `.py` on flash ever executed. This closes the 30 s `mpremote` path, the dropped `main.py` and the shadow module. What it leaves: the 1 min BOOTSEL dump and the BOOTSEL reflash (T32). Bench images keep the REPL and get only bench keys (T35).
3. Optional bridge binding: the bridge accepts the panel key only from the panel's IoT address (DHCP reservation or router binding to the per-device PSK). This raises the bar for scripted use of an extracted key from a laptop. MAC and IP are spoofable on the same SSID, so it is a speed bump, not a control.
4. Pins (rev 4, dock sense updated): GP27 is dock sense as a digital input with pull-down and debounce, not an ADC read. Audio out removed in v1, buzzer only (GP14). GP27 was AUDIO_BCK; GP3 and GP28 freed for later. Tamper is not in v1 and its pin is open (any free GPIO, not GP27 or GP14). When tamper arrives later: external pull-up (no internal pull-down, RP2350 erratum E9). On an event the panel reports to the bridge, which suspends the panel key and PIN-gated actions until the operator re-enables it (3i). It is detective only: it does not fire when the attacker uses the BOOTSEL pinhole without opening the case, removes power first, or runs code that suppresses it (T28). Build the bridge-side suspend state in v1 anyway; the runbook uses it.
5. Dock pogo contacts carry 5 V, ground and a spare (power or nothing) only; dock sense is a divider inside the handheld off the 5 V contact; the LM66100 ideal diode keeps the pads unpowered from a USB cable (SEC-12, closes T27).
6. Do not burn OTP (3a, SEC-13). It costs USB flashing forever and does not protect the filesystem.
7. Factory reset (D13): KEY1 recessed, held at boot plus an on-screen confirm. It wipes `secrets.json` and asks the bridge, over the panel's own TLS session, to revoke the key. A littlefs delete is not a secure erase (T34); that is fine once the key is revoked. Re-pair only with the panel in hand.

Lost or stolen panel runbook (v1, matches REQUIREMENTS_v1 rev 4 6.1, target under 10 minutes):
1. On the bridge host: revoke that panel's bridge key (`panel id`). The panel and any copy of its key are now useless against the bridge.
2. On the router: revoke that panel's per-device PSK and rebuild its dock UF2 with a new one; without per-device PSKs, change the IoT password and rebuild every panel.
3. Review the bridge's PIN-attempt log, pairing log and action log for that panel since the last known-good time (successes, failures, lockouts, new source addresses), and the HA logbook entries of the bridge's HA user.
4. Change the PIN at the bridge. Always: with a handheld, assume it was observed.
5. If the optional address binding was not enabled, consider enabling it for the replacement panel.
6. If there is any sign the bridge host was touched: revoke the bridge's HA LLAT in HA (Profile, Security, Long-lived access tokens), revoke the bridge's PiHerder token (Settings, API management), rotate the Grafana credential, rotate the private CA and leaf, rebuild every dock UF2 with the new CA pin and re-pair every panel.
7. A recovered panel is untrusted (T32): reflash it, re-pair it, and run the shipped-image checks before reuse.
Bench build (direct HA): step 1 becomes "delete the bench user's LLAT in HA", and because that token can control every entity, also review HA automations, scripts and shell commands for changes. A bench image with a bridge holds only a bench key, which expires on its own after about 30 days.

### 3g. PIN for sensitive actions

Decision D3. Sensitive actions: alarm arm and disarm, unlock, garage open (extend to covers if wanted).

Flow:
1. The user taps a tile whose `(entity_id, action)` is on the bridge's PIN-required list. The panel learns this from bridge metadata, but the bridge enforces it regardless of what the panel or its config says.
2. The panel asks the bridge for a challenge for that exact request. The bridge returns a single-use 128-bit random nonce bound to `panel id, entity_id, action, parameters`, valid for 30 s.
3. The panel shows a keypad, collects digits into a `bytearray` (masked, no echo of digits), and sends `nonce + digits` over the existing TLS link.
4. The bridge checks, in order: panel key not revoked or suspended, lockout state, nonce exists, unexpired, unused and bound to this request. It consumes the nonce whatever the outcome, verifies the PIN against the stored hash, executes on success, and logs the attempt.
5. The panel overwrites the `bytearray` and keeps no copy. MicroPython `str` objects cannot be wiped, so digits never become a `str`.

Storage on the bridge:
- Hash: argon2id (RFC 9106) or scrypt, per-PIN random salt, plus a pepper kept in a separate file from the hash store and out of backups of that store.
- Honest limit: a 6-digit PIN is 10^6 candidates, so an attacker with hash and pepper recovers it offline in minutes regardless of the algorithm. The hash protects against casual disclosure (logs, backups, screen sharing) and PIN reuse; the online lockout is the real control.
- PIN policy: at least 6 digits, distinct from the alarm system's own keypad code and from phone or bank PINs. One household PIN or per-person PINs is an open question (5).

Rate limiting and lockout:
- N failures (start N = 5) within 15 min, counted per panel and globally, lock PIN-gated actions for 15 min; each further lockout doubles the time; after the third lockout in 24 h only a manual reset on the bridge clears it.
- Every lockout and every suspension sends a notification to the operator through HA (the bridge's HA user can call one allow-listed notify action).
- Non-PIN actions keep working during a PIN lockout.

Logging: `time, panel id, source address, entity_id, action, result (ok, bad PIN, locked, expired or reused nonce, suspended)`. Never the digits, the nonce value or the hash.

Threats and mitigations specific to the PIN:

| Threat | Mitigation | Residual |
| --- | --- | --- |
| Shoulder surfing on the handheld (T17) | Masked entry; same click for every digit; optional shuffled keypad per prompt (defeats smudge and position reading); 6+ digits; rotate after suspected observation | A watcher in the household |
| Replay of a PIN over the link (T18) | TLS pinned to the private CA; single-use nonce bound to panel, entity, action and parameters; 30 s TTL; consumed on every attempt, so an "arm" PIN cannot be replayed as "disarm" | None material |
| Brute force via the panel UI or a scripted extracted key (T19) | Lockout per panel and global, doubling, manual reset after repeated lockouts, notifications | Lockout as a nuisance DoS |
| Malicious firmware on the panel records the PIN (A10) | Production images without USB REPL; tamper suspension; change the PIN in the runbook | A panel that was in someone else's hands should be reflashed before reuse |
| Panel config tries to drop the PIN requirement | PIN-required list lives only on the bridge | None |
| PIN in logs or crash dumps | Digits only in a `bytearray`, never logged, redaction tested | None material |

### 3h. Remote config pull (data only)

Decision D4. The panel pulls screens, widgets and entity bindings from the bridge over the existing TLS WebSocket. No USB needed for layout changes. The panel opens no listening port and has no web UI.

Mechanism:
- Trigger: on connect, and when the bridge sends a `config_available(version)` message on the existing link. Polling is not needed.
- Envelope: `panel_id`, `version` (monotonic integer), `schema_version`, `payload`. The bridge serves only configs addressed to the authenticated panel id.
- Size cap: refuse anything over a fixed limit (start at 16 KB, inside the frame cap of T7) from the frame header, before allocating.
- Strict schema validation before anything is applied: known keys only (unknown key rejects the whole config), types, ranges, maximum counts (pages, widgets per page, string lengths), maximum nesting depth, entity id pattern `domain.object_id` in lowercase, widget and font names from fixed tables compiled into the image. No paths, no format strings, no module names outside a compiled-in allow-list (T23). The direct-HA module name is not in that table in dock and wall images.
- Data only, never code: no `.py` or `.mpy`, no `exec`, `eval`, `__import__` or `getattr` on config strings.
- Cannot widen privilege: the allow-list and the PIN-required list live on the bridge. A binding to an entity the bridge does not allow renders as "not permitted". Tile type and the "sensitive" flag for allow-listed entities come from bridge metadata, so config cannot make a lock look like a light (T20).
- Cannot redirect the panel: config pull never changes the bridge host, the CA pin, the panel key, Wi-Fi settings or touch calibration. Those change only by USB provisioning.
- Anti-rollback: the panel stores a version high-water mark on flash and accepts only `version` greater than it. The mark is written after a successful apply. The bridge also refuses to serve a version below the panel's reported mark.
- Last-known-good: keep the current config as last-known-good. A new config that fails size, parse or schema checks is never applied. A config that passes but crashes the UI within the first boot window (watchdog reset before a "config healthy" mark) is reverted to last-known-good on the next boot. Rollback never lowers the high-water mark, so the bridge must publish a fixed config with a higher version. The panel reports its state as a health entity (`cfg:_health`: version, last error).
- Atomic write: write to a temporary file, verify, then rename, so a power cut during the write leaves the old config intact.

No separate config signature in v1 (decision):
- Authenticity and integrity come from TLS with `CERT_REQUIRED`, the pinned private CA and hostname verification. The only party that can serve config is the holder of the bridge's leaf key.
- HMAC with the per-panel key is rejected: the key would sit on flash that anyone holding the handheld can read (3a). Anyone able to read it can also write `config.json` (bench REPL, or a BOOTSEL reflash in shipped images), so it adds nothing against the physical attacker. Against a network attacker TLS already suffices. The bridge would hold the same key, so it adds nothing against bridge compromise either. It only adds code, a key to rotate, and a constant-time compare that micropython-lib `hmac` does not provide.
- Ed25519 only if config ever arrives over a channel without the pinned TLS link (SD card or USB drop-in), or if the goal becomes protecting against a compromised bridge with an offline signing key. Cost on this target: the rp2 `hashlib` provides SHA-256 but no SHA-512, which Ed25519 needs. A published pure-Python Ed25519 verify takes about 2 s on an ESP32-S3 (likely several seconds on the 150 MHz RP2350, with bigint temporaries of unmeasured size), while a native Monocypher `.mpy` verifies in about 18 ms but adds a binary dependency to rebuild for each MicroPython `.mpy` version. Sources: https://github.com/micropython/micropython/blob/master/ports/rp2/mpconfigport.h, https://github.com/varna9000/micropython-reticulum, https://github.com/micropython/micropython-lib/blob/master/python-stdlib/hmac/hmac.py

Threats: T20, T21, T22, T23, T13 in section 2.

### 3i. Bridge hardening

The bridge is the crown jewel. It holds:
- the HA LLAT of the dedicated non-admin HA user,
- the PiHerder token (if any) and the Grafana credential,
- PIN hashes and the pepper,
- the allow-list and PIN-required list,
- hashes of the panel keys,
- the TLS leaf private key,
- the config store and the logs.

Requirements:
- Own credentials. The bridge's HA user, PiHerder token and Grafana credential are created for the bridge alone and are never reused by PiHerder, agents, scripts or people. This holds even if the bridge runs as a container on a PiHerder-managed fleet host.
- If the bridge runs on a fleet host:
  - secrets sit in a root-owned file mounted read-only into the container, not in compose files or environment variables (both visible to `docker inspect` and to anyone who can read the compose stack);
  - the secret path is outside any PiHerder Host Files location;
  - no PiHerder token with the `files` scope covers that host;
  - `feature:docker` jobs on that host are treated as admin access to the bridge.
- CA key offline. The private CA key lives off the bridge host (password manager or offline media). The bridge holds only its leaf key and certificate. A bridge compromise cannot mint new certificates; recovery is rotating the CA pin on panels.
- Least privilege on the host:
  - a dedicated service user without a login shell;
  - systemd sandboxing (`NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`, `CapabilityBoundingSet=` empty) or a rootless container with a read-only root filesystem and all capabilities dropped.
- Network:
  - listens only on the interface or VLAN facing the IoT SSID, on one TLS port, accepting only panel addresses;
  - outbound only to the HA host, the PiHerder host and the Grafana host;
  - admin access only from the main LAN over SSH with keys;
  - no admin web UI.
- TLS server: TLS 1.2 minimum. The panel's mbedTLS build still compiles in TLS 1.0 and 1.1 (3c), so the server must refuse them.
- Input handling:
  - exact allow-list match and typed parameters;
  - a maximum message size;
  - a general per-panel rate limit on all actions, not only PIN actions;
  - no template or free-form service passthrough to HA.
- Panel keys: random 256-bit, stored as SHA-256 hashes (high entropy, so no slow hash needed). Each record holds:
  - creation date and 12-month rotation;
  - status (active, suspended, revoked);
  - the optional bound IoT address.
- Tamper handling: a tamper event from a panel (case switch, pin to be chosen, 3f) suspends that panel key and all PIN-gated actions for that panel. Only the operator can re-enable it, with a command on the bridge. The panel cannot un-suspend itself, and a reboot does not clear the suspension. Build this suspension path in v1 even while the switch itself is nice-to-have.
  - The bridge also flags a panel key seen from a new source address and a panel that reconnects after an unexpected reboot.
  - Both send a notification through HA.
- Logging and alerting:
  - log authentication failures, PIN attempts and lockouts, tamper events, suspensions, config publishes and address changes;
  - logs never contain secrets;
  - alerts go through one allow-listed HA notify action.
- Backups: the hash store, pepper and secrets file are backed up encrypted, with the pepper in a different backup than the hashes.
- Patching and supply chain:
  - bridge dependencies are pinned with hashes, the same rule as the panel (3e);
  - the host is patched with the rest of the fleet.

### 3j. Provisioning, pairing, bench keys and factory reset (rev 4)

The panel key now comes only from pairing (D9), never over USB. That removes USB from key handling. It adds two new secrets: the dock UF2 (A13) and the enrollment code (A14).

Dock UF2 (T33):
- It holds a high-value secret: the per-device PSK. Treat it like a private key file. Build it into a gitignored path outside any synced folder (cloud drive, laptop backup without encryption). Flash it, then delete it or move it into the password manager. Name files by `panel id`, never by room or person.
- The flash dump of a stolen panel yields the same data (T1). Hiding the UF2 matters because it is the copy that sits on a laptop for months, not because the image keeps it secret.
- gitleaks: path rules for `*.uf2` and the build file name, plus the existing gitignore entries. Pre-commit and CI both run it.

Enrollment code (T30):
- 10 min and single use are good. Missing: length and attempt limits. A 6 digit code with unlimited attempts falls to an online guesser within the window. Rules: at least 8 random digits from a CSPRNG; 3 wrong attempts void the code; the enrollment endpoint answers only while a code is live; one key per code; the code is never logged and is compared in constant time on the bridge.
- Class: every code is issued as production or bench, and the bridge issues a key of that class only. A production code is used only on a dock or wall image (procedural; the bridge cannot verify the image).
- Detection: every pairing raises a notification with panel id, class and source address. The operator confirms on the bridge that exactly one new key appeared; if the operator did not start that pairing, revoke it.
- Pairing is the only key source, so a factory reset or lost key costs a re-pair, not a USB session.

Bench keys (T31, T35):
- The class rules in rev 4 (no PIN or sensitive actions whatever the config says, about 30 day expiry, tagged in logs) are enforced in bridge code, not config. Good.
- Gap (closed in rev 5 as G2): the shared flash layout keeps the key across a UF2 reflash. Flashing a bench UF2 over a paired production panel would put a production key next to a REPL. That breaks "production keys never on bench images". Fix: the key file records its class; the bench image refuses a production key at boot, wipes it, and asks the bridge to revoke it. Add this to the shipped-image checks.
- Optional: bind bench keys to the bench address on the bridge.

Reflash keeps the key (T32): this is the cost of "key and calibration survive a UF2 reflash". Without secure boot, any UF2 inherits the key. It is accepted for v1 because the flash dump (T1) already yields the key; what the reflash adds is PIN capture. Bound it with PIN rotation after any suspected unattended access, the recovered-panel rule (runbook step 7), bridge alerts on unexpected reconnects or a new source address, and tamper-evident void stickers over the BOOTSEL pinhole and USB opening (AR-1, D18). A sticker is detective only and is cheap to replace with a lookalike; it raises effort, it does not stop the attack.

Factory reset (T34, rev 6): KEY1 at boot plus confirm. The panel sends a revoke request signed with its current key over its own TLS session; the bridge acts only while that key is valid, revokes only that key, and logs it. Offline: the runbook revokes by hand. The key lives in a reserved 4 KB sector outside the LittleFS partition, because LittleFS never overwrites in place and a deleted or rewritten file leaves readable copies in free blocks. Reset erases the sector and verifies all 0xFF; calibration stays in LittleFS. RS1 proves it: pair, reset, full flash dump, grep for the key bytes, zero hits. Run RS1 once over SWD on a bare unit and once with `picotool save -a` over BOOTSEL on a cased unit, since BOOTSEL is the attacker's path.

Pairing commit (G15): the bridge stores a new key as pending. The panel writes it to the reserved sector, reads it back, and proves possession with a MAC over a fresh bridge nonce. Only then does the bridge activate the key. No proof within 60 s: the bridge deletes the pending key, logs it, and treats the enrollment code as spent. A pending key can call no action at all.

## 4. Findings against REQUIREMENTS_v0.md

Line numbers refer to `REQUIREMENTS_v0.md` as of 2026-10-17.

Revision note: F5 assumed sensitive entities could stay off the panel. Decision D1 puts them in scope, so F5 is superseded by 3g and R8. F16 is superseded by the handheld assumption D2 (3f, R3).

| # | Ref | Finding | Proposed requirement wording |
| --- | --- | --- | --- |
| F1 | 8.Security notes, line 179; 5.2 lines 122 to 126; G6 line 17 | The draft puts a non-admin HA token on the device. Non-admin equals all entities plus user-defined shell commands plus template rendering over all state (3a). That is not "least privilege by default". | "SEC-1: The panel MUST NOT hold a Home Assistant token. HA access goes through a bridge service that holds the HA token of a dedicated non-admin HA user and exposes only an allow-list of exact (entity_id, action) pairs defined on the bridge host." |
| F2 | line 181 | "TLS for anything leaving the LAN, plain `ws://` on a trusted LAN as opt-out" contradicts the non-goal at line 25 (no remote access). In practice the default would be plaintext everywhere, and the credential travels in clear in the WebSocket `auth` message. | "SEC-2: Every connection that carries a credential MUST use TLS with CERT_REQUIRED, a pinned private CA via cadata, and server_hostname set, on the LAN as well. Plaintext is allowed only in development builds and MUST show a permanent warning in the status bar." |
| F3 | line 178 | "Optional storing secrets on SD only" weakens security: the card is removable in seconds and readable anywhere; the vendor `boot.py` demo mounts SD at boot. | "SEC-3: Secrets MUST live only on internal flash. The app MUST NOT import or execute code from SD, and /sd MUST NOT be on sys.path." |
| F4 | line 160, line 178 | Wi-Fi PSK is in `secrets.json` but not treated as an asset. It is the most valuable secret on the device in every design. | "SEC-4: The panel MUST join a dedicated IoT SSID with client isolation. The network MUST allow the panel to reach only the bridge port, DNS and NTP." |
| F5 | line 184 | PIN or confirm "on the panel" is bypassable by anyone who controls the device, and any PIN stored on the device is readable. | "SEC-5: Sensitive entities (locks, alarm, garage, covers) are off the panel by default. If enabled, the PIN MUST be verified by the bridge, with rate limiting and lockout, and MUST NOT be stored on the device." |
| F6 | line 182, line 246 (Phase 3) | Secret scanning is planned for Phase 3, before open sourcing. Secrets enter history in Phase 0. The repo is not initialised yet, so this is the cheapest moment. | "SEC-6: From the first commit: .gitignore per THREAT_MODEL 3d, gitleaks pre-commit hook, CI full-history gitleaks scan on every push. The repo MUST NOT be made public until a clean full-history scan." |
| F7 | line 183 | The placeholder rule covers repo and docs only. Real `config.json`, screenshots, case photos and logs also leak hostnames, entity ids and room names. | "SEC-7: The no-real-names rule applies to config files, logs, screenshots, photos and issue attachments. Only `*.example.*` configs are committed." |
| F8 | line 93 | Fallback to the Waveshare MicroPython image. The vendor image in `research/` is a v1.24.0 preview build from 2024 for the non-W Pico 2 with no Wi-Fi driver. | "SUP-1: Flash only official MicroPython releases or our own build from a pinned upstream commit. Record the SHA-256 of every UF2 flashed. Vendor binaries are not used." |
| F9 | lines 111 to 116 | LVGL "community builds exist" invites unaudited binaries. | "SUP-2: Custom firmware (LVGL or other) is built in CI from pinned commits; no third-party binaries." |
| F10 | lines 123, 126, 230 | No limit on incoming WebSocket frame size; the micropython-lib client allocates the full frame. Large attribute frames or a hostile peer crash the panel. | "SEC-8: The WebSocket client MUST reject frames larger than a configured maximum (start at 16 KB) before allocating, and reconnect with backoff. The bridge sends only the attributes a widget needs." |
| F11 | line 129, line 180 | PiHerder token on the panel. Even `read` exposes fleet inventory; `jobs` lets a stolen panel start work on hosts. | "SEC-9: The panel MUST NOT hold PiHerder tokens. Fleet status comes via the bridge (or HA's PiHerder integration). Any PiHerder token lives on the bridge with `read` only, plus `jobs` and one `feature:*` scope only if a job trigger is approved, with expiry and the bridge host in the IP allow-list." |
| F12 | line 130 | Grafana datasource proxy from the device needs a Grafana token that can run arbitrary queries against the datasource. | "SEC-10: The panel MUST NOT hold Grafana credentials. Metric values come from fixed queries executed by the bridge." |
| F13 | line 158, line 160 | Entity bindings live in the device config, which is writable over USB. If the allow-list is enforced only there, it is not enforced. | "SEC-11: The device config selects what to display. The bridge allow-list decides what is permitted. The bridge MUST reject anything not on its list." |
| F14 | line 185 | "No open listening ports" is right but incomplete: WebREPL is compiled into the official build, USB REPL is on by default, the charging port is a UART. | "SEC-12: WebREPL is never configured. Production builds disable the USB REPL; UART REPL stays disabled. Bluetooth stays off." |
| F15 | line 232 | "Basic logging to serial": the charging port is a UART readable by anyone with a cable, and USB CDC logs are readable too. | "SEC-13: Logs MUST NOT contain credentials, auth messages, request headers or PINs. Log redaction is unit tested." |
| F16 | line 200 | The case plan exposes the Pico USB port for flashing and the microSD slot. | "HW-SEC-1: The case exposes only the eval board micro USB for charging. Pico USB, BOOTSEL and microSD are reachable only with the case opened." |
| F17 | line 186, line 251 | "OTA later, signed if possible (RP2350 secure boot)". Secure boot does not cover the MicroPython filesystem, and encrypted boot cannot fit the firmware in SRAM (3a). | "SEC-14: v1 has no OTA and does not program OTP. Any future OTA is pull-only from the bridge over verified TLS, app bundle only, with a signed SHA-256 manifest verified on the device and A/B rollback." |
| F18 | line 181 | "Roughly tens of KB per connection" is unquantified and RAM is the top project risk (line 257). | "PERF-SEC-1: Budget one TLS connection: about 20 KB steady, 40 KB headroom and one 16 KB contiguous block at connect. Open it before allocating render buffers. Phase 0 measures mem_info(1) before connect, after handshake and after 24 h." |
| F19 | line 178 ("easy revoke") | No revocation or rotation procedure, no credential lifetime. | "SEC-15: Each panel has its own credential with a creation date; credentials rotate every 12 months and on loss using the runbook in THREAT_MODEL 3f. The bridge's HA token uses a 365-day lifespan." |
| F20 | line 174, line 181 | Certificate checks need valid time; the draft does not define behaviour when NTP fails. | "SEC-16: Without valid time the panel MUST NOT disable certificate verification; it shows 'time not set' and retries NTP." |
| F21 | line 172 (ambient mode), line 170 | Ambient mode and the fleet page can show presence, alarm state or hostnames to visitors. | "PRIV-1: Ambient mode shows no presence, alarm or host identity by default; each displayed entity carries a `private` flag that hides it in ambient mode." |
| F22 | line 261 | Risk statement is accurate but the mitigation is missing from the risks list. | "Risk: HA permissions are coarse. Mitigation: bridge allow-list (SEC-1), panel credential is low value and revocable (SEC-15)." |


## 4b. Review of REQUIREMENTS_v1.md (status against rev 4)

Re-reviewed against `REQUIREMENTS_v1.md` rev 4 (197 lines, 10:35 on 2026-10-17, UTC+2), which Security did not modify. The R findings come from the rev 2 review in v0.1; line numbers below refer to rev 4. Rev 4 closes most of them.

| # | Topic | Status in rev 4 | Where | What remains |
| --- | --- | --- | --- | --- |
| R1 | Frozen entry, no `boot.py`/`main.py` from flash | Resolved | line 86; checks lines 138 to 145 | None. |
| R2 | USB CDC REPL in shipped images | Resolved | SEC-6, line 76 | None. |
| R3 | SEC-4 nonce, lockout, logging | Mostly resolved | SEC-4, line 74; Q8 | Failure window and scope, lockout notification (G9). |
| R4 | Runbook PIN change unconditional, recovered panel | Resolved | 6.1 steps 4 and 6 | None. |
| R5 | Runbook per-device PSK | Resolved | 6.1 step 2 | None. |
| R6 | CA key offline | Resolved | 6.2, line 120 | None. |
| R7 | Bridge secrets kept away from PiHerder | Resolved | 6.2, line 118 | None. |
| R8 | Bridge rate limit, size cap, TLS floor, alerting, backups | Partial | 6.2, lines 115 to 123 | PIN hash and pepper done; the rest is open (G8). |
| R9 | SEC-2 key storage, rotation, suspension | Open | SEC-2, line 72 | All (G7). |
| R10 | SEC-3 fallbacks, pinned host, NTP floor | Mostly resolved | SEC-3, line 73; SEC-5, line 75 | NTP build-date floor (G10). |
| R11 | SEC-5 high-water mark, immutable fields, schema | Mostly resolved | SEC-5, line 75 | Atomic write, tile type from bridge metadata (G11). |
| R12 | SEC-7 "flash protects secrets" reading | Open, now more important | SEC-7, line 77 | The PSK is now frozen into a dumpable image (G4). |
| R13 | gitleaks custom rules for fixture data | Partial | SEC-9, line 79 | `*.uf2` and build file blocked; MAC, coordinate, SSID rules missing (G12). |
| R14 | Panel Python deps pinned | Partial | SEC-10, line 80 | Bridge deps pinned; panel deps and the CI vs local build split are not stated (G13). |
| R15 | Tamper pin conflict and ordering | Resolved | SEC-11, line 81; line 159 | Bridge-side suspend state for v1 (G14, optional). |
| R16 | Bridge request cap | Open | SEC-1, line 71 | Merged into G8. |
| R17 | No OTP | Resolved | SEC-13, line 83 | None. |
| R18 | Router and PIN model questions | Resolved | Q7, Q8, lines 196 to 197 | Household vs per-person PINs not asked (section 5). |

## 4c. Remaining gaps in REQUIREMENTS_v1.md rev 4, with proposed wording

| # | Ref (rev 4 line) | Gap | Proposed wording |
| --- | --- | --- | --- |
| G1 | Build model, lines 88 to 104; line 183 | Enrollment code has no length, attempt limit, class or detection (T30). | "Enrollment codes are at least 8 random digits, single use, valid 10 min, and void after 3 wrong attempts. The bridge answers enrollment only while a code is live, issues one key per code, of the code's class (bench or production), never logs the code, and notifies the operator of every pairing with panel id, class and source address. The operator confirms each new key on the bridge." |
| G2 | SEC-14, line 84; flash layout, lines 88 to 104 | A bench UF2 flashed over a paired production panel keeps the production key next to a REPL (T31). | "The key file records its class. A bench image that finds a production key wipes it at boot and asks the bridge to revoke it. Shipped-image checks include: bench UF2 over a paired production panel leaves no usable production key." |
| G3 | SEC-6, line 76; SEC-13, line 83 | The reflash residual is not stated: BOOTSEL accepts any UF2 and the key survives it, so attacker firmware can use the key and capture the PIN (T32). | Append to SEC-6: "Without secure boot, BOOTSEL accepts any UF2 and a reflash keeps the panel key. Attacker firmware can use the key and record the next PIN. Accepted for v1; bounded by PIN rotation after any suspected unattended access, the recovered-panel rule and bridge alerts on unexpected reconnects or new source addresses." |
| G4 | SEC-7, line 77 | Reads as if the image and internal flash protect the PSK and key; both are readable via BOOTSEL (T1). | Append: "The image and internal flash are readable by anyone with BOOTSEL access. Every secret in them is unique to this panel and revocable on the router or bridge." |
| G5 | Build model, lines 88 to 104; SEC-10, line 80 | Dock UF2 handling outside git is unstated (T33): synced folders, backups, file names. | "The dock UF2 and build file are written to a gitignored path outside synced folders, named by panel id only, and deleted after flashing or kept in the password manager. Their hashes are recorded locally, never in git or CI." |
| G6 | Factory reset, lines 88 to 104 | Revoke request authentication and the littlefs remnant are unstated (T34). | "The reset revoke request travels over the panel's own TLS session and revokes only that key; the bridge logs it. littlefs deletion is not a secure erase; revocation is what makes a remnant key worthless. Re-pair only with the panel in hand." |
| G7 | SEC-2, line 72 (R9) | Key storage, rotation, suspension. | "One random 256-bit key per panel, minted at pairing, stored on the bridge only as a hash, rotated by re-pairing every 12 months, revocable and suspendable on the bridge, and sent only over the pinned TLS link." |
| G8 | 6.2, lines 115 to 123; SEC-1, line 71 (R8, R16) | No request size cap, rate limit, TLS floor, alerting or backup rule on the bridge. | "The bridge enforces a maximum message size and a per-panel rate limit, accepts TLS 1.2 or later only, alerts on lockouts, pairings, revocations and new source addresses, and keeps backups encrypted with the pepper stored apart." |
| G9 | SEC-4, line 74 (R3) | Failure window, scope and notification of the lockout. | Append: "Failures count per panel and across all panels within 15 min. Every lockout notifies the operator. The PIN differs from the alarm keypad code." |
| G10 | SEC-3, line 73 (R10) | No floor on NTP results. | Append: "Reject any NTP time earlier than the firmware build date." |
| G11 | SEC-5, line 75 (R11) | Atomic write and tile type source are unstated. | Append: "Config is written atomically (temp file, then rename) and rejects unknown keys. Tile type and the sensitive flag come from bridge metadata, never from config." |
| G12 | SEC-9, line 79 (R13) | No gitleaks rules for fixture data. | Append: "gitleaks has custom rules for MAC addresses, coordinate pairs, SSIDs, private address ranges and the home domain suffix." |
| G13 | SEC-10, line 80 (R14) | Panel Python deps and the CI vs local split. | Append: "Panel Python dependencies are vendored at pinned commits with a SHA-256 lock file. CI builds the secret-free image from the pinned commit and records its hash; the dock UF2 is built locally from the same commit and lock file." |
| G14 | SEC-11, line 81 (R15), optional | The suspend state is needed by the runbook now, not only by tamper later. | "The bridge supports suspending a panel key (no actions, no PIN) separately from revoking it, from v1." |

## 4d. Status against REQUIREMENTS_v1.md rev 6

Reviewed `REQUIREMENTS_v1.md` rev 6 and `firmware/PLAN_v0.md` rev 5 (2026-10-17, UTC+2), neither modified by Security.

- G1 to G14: all closed. G6 uses the reserved key sector design (D19); G14 is SEC-15 (D20).
- Sensitive gate: in rev 6 at both places, includes cover, and is enforced in bridge code (D16).
- AR-1: stated with the void sticker and wall-facing Torx mitigations (D18).
- RS1: present, SWD on a bare unit. Add a `picotool save -a` run on a cased unit (3j).

| # | Gap | Proposed wording |
| --- | --- | --- |
| G15 | Pairing interrupted by power loss can leave a half-delivered key. | "Pairing is a two-step commit. The bridge holds a new key as pending until the panel proves possession with a MAC over a fresh bridge nonce. A pending key can call no action. With no proof within 60 s the bridge deletes it, logs it, and the enrollment code is spent." |
| G16 | RS1 tests only the SWD path. | Append to RS1: "Repeat with `picotool save -a` over BOOTSEL on a cased unit." |

## 4e. Future ideas (not v1), security conditions

- FI1 Onboarding hotspot: WPA2 with a random PSK shown on screen, only on first boot or after KEY1 hold plus confirm, off after 10 min. The page sets Wi-Fi credentials only, never the bridge host, CA pin or key; pairing stays on the digit pad over pinned TLS. Adds a listening server, which v1 avoids.
- FI2 Extra networks away from home: added, never replacing home, via KEY1 plus confirm, with a short capped list. A foreign network is transport only; pinned TLS still protects the bridge link. Demos use a demo mode (bench key class, fake entities, nothing sensitive).
- FI3 Remote reach: no Tailscale client exists for MicroPython. Options: a travel router running Tailscale with an ACL to the bridge port only, or a Cloudflare tunnel switched on only for demos. A tunnel exposes the bridge publicly, so it needs Cloudflare Access with a per-panel mTLS client certificate as the primary check, an ingress IP allow-list as an extra layer only, a separate demo hostname routed to a demo allow-list with no sensitive entities and no PIN actions, the panel key still checked by the bridge, and the hostname kept out of the repo.

## 5. Open questions only the maintainer can answer

Resolved in v0.1: sensitive entities are in scope, so the bridge is mandatory (D1). Placement: a handheld in a desk dock is primary, and wall mounting is optional (D2). Resolved in v0.2: the dock carries power and dock sense only, GP27 for dock sense and GP14 for the buzzer, tamper later (D14). The router and PIN questions are now in REQUIREMENTS_v1 as Q7 and Q8.

Still open:
1. Bridge host: which always-on host runs the bridge (REQUIREMENTS_v1 Q3)? If it is a PiHerder-managed fleet host, do you accept the 3i constraints (no `files`-scoped token on that host, secrets outside Host Files paths)?
2. Router (Q7): IoT SSID with per-device PSKs and a firewall allow-list? Without per-device PSKs, runbook step 2 means rebuilding every panel.
3. PIN model (Q8): decided 2026-10-17, one PIN for v1 (single user), stored on the bridge as a one-entry list so per-person PINs can be added later; attribution is per panel only (T14). Still open: minimum length (proposal 6 digits) and the action list.
4. Enrollment code length: 8 digits is the proposal (G1). Is that acceptable on the digit pad?
5. TLS and CA: should the bridge's leaf come from an existing private CA, or from a new CA whose key you keep offline?

## 6. Sources

- HA permissions: https://developers.home-assistant.io/docs/auth_permissions/
- HA auth API, LLAT lifespan: https://developers.home-assistant.io/docs/auth_api/
- HA shell_command registration: https://github.com/home-assistant/core/blob/dev/homeassistant/components/shell_command/__init__.py
- HA WebSocket commands: https://github.com/home-assistant/core/blob/dev/homeassistant/components/websocket_api/commands.py
- HA webhook trigger and webhook security: https://www.home-assistant.io/docs/automation/trigger
- HA local-only user flag (community): https://community.home-assistant.io/t/local-access-only-setting-how-it-supposed-to-work/772590
- HA LLAT scoping request (community): https://community.home-assistant.io/t/support-for-permissions-on-long-lived-access-tokens/190504
- RP2350 security white paper: https://pip-assets.raspberrypi.com/categories/1214-rp2350/documents/RP-009377-WP-1-Understanding%20RP2350_s%20security%20features.pdf
- picotool seal, encrypt, otp: https://github.com/raspberrypi/picotool/blob/master/README.md
- Encrypted bootloader example: https://github.com/raspberrypi/pico-examples/blob/master/bootloaders/encrypted/README.md
- RP2350 hacking challenge results: https://www.raspberrypi.com/news/security-through-transparency-rp2350-hacking-challenge-results-are-in/
- WOOT 2025 paper: https://www.usenix.org/conference/woot25/presentation/muench
- RP2350 A4 stepping: https://www.raspberrypi.com/news/rp2350-a4-rp2354-and-a-new-hacking-challenge/
- MicroPython ssl docs: https://docs.micropython.org/en/latest/library/ssl.html
- MicroPython mbedTLS config: https://github.com/micropython/micropython/blob/master/extmod/mbedtls/mbedtls_config_common.h
- MicroPython TLS client defaults: https://github.com/micropython/micropython/blob/master/extmod/modtls_mbedtls.c
- MicroPython asyncio open_connection: https://github.com/micropython/micropython/blob/master/extmod/asyncio/stream.py
- MicroPython rp2 port config (REPL, WebREPL, USB): https://github.com/micropython/micropython/blob/master/ports/rp2/mpconfigport.h
- MicroPython rp2 module (no OTP API): https://github.com/micropython/micropython/blob/master/ports/rp2/modrp2.c
- micropython-lib aiohttp WebSocket: https://github.com/micropython/micropython-lib/blob/master/python-ecosys/aiohttp/aiohttp/aiohttp_ws.py
- MicroPython packages and mip: https://docs.micropython.org/en/latest/reference/packages.html
- MicroPython RPI_PICO2_W downloads: https://micropython.org/download/RPI_PICO2_W/
- mbedTLS heap profile (ESP32 issue, allocation pattern is port independent): https://github.com/micropython/micropython/issues/8940
- Pico W TLS ENOMEM and contiguous block: https://forums.raspberrypi.com/viewtopic.php?t=382328
- Pico W TLS RAM note: https://chumicro.com/ChuMicro/guides/troubleshooting/tls-https-failures/
- Pico W and Pico 2 W TLS handshake benchmarks: https://github.com/raspberrypi/pico-examples/issues/411
- gitleaks: https://github.com/gitleaks/gitleaks and https://github.com/gitleaks/gitleaks/blob/master/.pre-commit-hooks.yaml
- PiHerder docs v1.10.0, pages "Operations / API tokens" and "Integrations / Home Assistant" (public docs site; URL left out here under the no-real-domains rule)
- Local evidence: `research/code/Pico-Eval-Board-Code/python/00_UF2/*.uf2` (version strings), `research/code/Pico-Eval-Board-Code/python/09_SD_CARD/Mount/boot.py`, `research/wiki.html`, official `RPI_PICO2_W-20260824-v1.29.0.uf2` (payload size)
- MicroPython rp2 hashlib configuration (no SHA-512): https://github.com/micropython/micropython/blob/master/ports/rp2/mpconfigport.h
- micropython-lib hmac (no compare_digest): https://github.com/micropython/micropython-lib/blob/master/python-stdlib/hmac/hmac.py
- Ed25519 timings on MicroPython, pure Python and native Monocypher module: https://github.com/varna9000/micropython-reticulum
- Argon2 (argon2id): RFC 9106, https://www.rfc-editor.org/rfc/rfc9106
- `REQUIREMENTS_v1.md` rev 4 (reviewed in 4b and 4c, not modified)

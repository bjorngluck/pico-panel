# Security

The panel is untrusted. Anyone who can hold the handheld can reach USB, BOOTSEL, and flash.

## Model

- The bridge stays on the LAN.
- The Home Assistant token stays on the bridge.
- The panel holds only its own revocable panel key.
- TLS on the panel-to-bridge link and on the bridge-to-HA link.
- HMAC-SHA256, monotonic counters, and default-deny allow-lists.
- MVP actions are lights only.

## Pages

- [Threat model](threat-model.md)
- [Hardening](hardening.md)

Report a vulnerability through [private reporting](https://github.com/bjorngluck/pico-panel/security/advisories/new). Policy: [SECURITY.md](https://github.com/bjorngluck/pico-panel/blob/main/SECURITY.md).

# Threat model

The full draft is [docs/THREAT_MODEL_v0.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/THREAT_MODEL_v0.md). This page is the operator summary.

## Assets

- Home Assistant token on the bridge
- Per-panel keys
- TLS private key
- Allow-lists and layout policy

## Trust

| Actor | Trust |
| --- | --- |
| Bridge host | Holds upstream credentials |
| Panel | Untrusted. Physical access is assumed |
| LAN clients | Untrusted until HMAC and TLS checks pass |
| Public git tree | Placeholders only |

## Decisions that still shape the design

- The bridge is mandatory for every build except a bench build.
- PIN digits are collected on the panel. The bridge checks them. That stack is not built yet.
- NTP fails closed. Certificate verification is never skipped.
- Vendor MicroPython images are not used.

Physical USB flash extraction of an unlocked Pico 2 W is out of scope for the security policy. See [SECURITY.md](https://github.com/bjorngluck/pico-panel/blob/main/SECURITY.md).

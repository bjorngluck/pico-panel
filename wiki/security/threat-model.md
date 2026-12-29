# Threat model

The full draft is [docs/THREAT_MODEL_v0.md](https://github.com/bjorngluck/pico-panel/blob/main/docs/THREAT_MODEL_v0.md). This page is the operator summary.

## Assets

- User code on the gateway host
- TLS private key
- Wi-Fi password in `wifi.json` on the board

## Trust

| Actor | Trust |
| --- | --- |
| Gateway host | Holds the user code and TLS key |
| Panel | Untrusted. Physical access is assumed |
| LAN clients | Untrusted until TLS and `X-Code` checks pass |
| Public git tree | Placeholders only |

## Decisions that still shape the design

- Certificate verification is never skipped.
- Vendor MicroPython images are not used.
- USB flash does not copy credentials.

Physical USB flash extraction of an unlocked Pico 2 W is out of scope for the security policy. See [SECURITY.md](https://github.com/bjorngluck/pico-panel/blob/main/SECURITY.md).

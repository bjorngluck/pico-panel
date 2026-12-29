# Security

The panel is untrusted. Anyone who can hold the handheld can reach USB, BOOTSEL, and flash.

## Model

- The gateway stays on the LAN.
- The user code stays in `gateway/deploy/local/code` on the host and in `wifi.json` on the board.
- TLS verifies ISRG Root X1 and ISRG Root X2. Hostname checks stay on.
- `GET /status` requires `X-Code`.
- `./flash.sh` does not copy credentials.

## Pages

- [Threat model](threat-model.md)
- [Hardening](hardening.md)

Report a vulnerability through [private reporting](https://github.com/bjorngluck/pico-panel/security/advisories/new). Policy: [SECURITY.md](https://github.com/bjorngluck/pico-panel/blob/main/SECURITY.md).

# Status and roadmap

## Current (main)

| Area | State |
| --- | --- |
| Base loop | Merged in `firmware/` |
| Voltage guard | Warn 3.40 V, clear 3.45 V, shutdown 3.30 V, wake 3.35 V |
| Status page | Four lines, redrawn only when a line changes. Last line is `charge me`, the OTA state, or the link state |
| Bridge MVP | TLS, HMAC, allow-lists, lights only |
| Panel link | Wi-Fi, NTP from `ntp_host`, TLS, one subscribe. Sources in `firmware/sources/` |
| Pairing | Not merged. Keys are provisioned by hand |
| Tile UI | Spikes only |
| PIN checks | Phase 2. Not built. The bridge refuses those actions |
| Homelab page | Not built |
| PiHerder plugin | Later |
| Dev OTA | Dev image only, unsigned, harden later. Production images stay BOOTSEL-only |

`docs/ARCHITECTURE.md` is the current contract. Where that file still says a piece is unmerged, check the code on `main`. The voltage guard and base loop are in `firmware/`.

## Next

1. Tile UI on the handheld
2. Pairing with an enrollment code
3. Layout served from the bridge
4. Phase 2 PIN stack, after Security review

Early design notes: `docs/REQUIREMENTS_v1.md`, `firmware/PLAN_v0.md`, `docs/THREAT_MODEL_v0.md`. Those files are history and design, not a claim that every item is built.

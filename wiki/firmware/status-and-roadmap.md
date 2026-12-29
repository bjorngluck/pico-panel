# Status and roadmap

## Current (main)

| Area | State |
| --- | --- |
| Base loop | Merged in `firmware/` |
| Voltage guard | Warn 3.40 V, clear 3.45 V, shutdown 3.30 V, wake 3.35 V |
| Status page | Status line on the tile grid: battery, link, OTA, and `charge me`. The older four-line page still runs when no tile ids are set |
| Bridge MVP | TLS, HMAC, allow-lists, lights only |
| Panel link | Wi-Fi, NTP from `ntp_host` or `pool.ntp.org`, TLS, subscribe snapshot plus a timed refresh. Sources in `firmware/sources/` |
| Pairing | Not merged. Keys are provisioned by hand |
| Tile UI | 3x2 lights and switches in `firmware/tiles.py`. Bench steps in [Tile UI bench](tiles.md) |
| PIN checks | Phase 2. Not built. The bridge refuses those actions |
| Homelab page | Not built |
| PiHerder plugin | Later |
| Dev OTA | Dev image only, unsigned, harden later. Production images stay BOOTSEL-only |

`docs/ARCHITECTURE.md` is the current contract. Where that file still says a piece is unmerged, check the code on `main`. The voltage guard and base loop are in `firmware/`.

## Next

1. Pairing with an enrollment code
2. Layout served from the bridge
3. Phase 2 PIN stack, after Security review

Early design notes: `docs/REQUIREMENTS_v1.md`, `firmware/PLAN_v0.md`, `docs/THREAT_MODEL_v0.md`. Those files are history and design, not a claim that every item is built.

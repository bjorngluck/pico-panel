# Phase 0 bench scripts

Scripts: `smoke.py`, `display_strip.py`, `touch_raw.py`, `mem_spike.py`. Each prints `PASS` or `FAIL` against the thresholds in `firmware/PLAN_v0.md` (D0, D4 / section 2.3, T1, section 4.12, M3, S4). Wi-Fi, the bench endpoint, NTP host and throwaway CA path come from the gitignored `site.local`. Copy `site.local.example` from the repo root. Do not put an HA token in that file or on the board. TLS uses the throwaway bench CA only.

`mem_spike.py` fails `ntp_ms` when NTP takes over 3 s.

## Run

```sh
cp site.local.example site.local
# Edit site.local. Keep the placeholders replaced with the bench SSID, PSK,
# endpoint host, NTP host and ca_file. ca_file is a PEM on the board.

mpremote cp site.local :site.local
mpremote cp bench-ca.pem :bench-ca.pem
mpremote cp tests/bench/site_config.py :
mpremote cp tests/bench/smoke.py :
mpremote cp tests/bench/display_strip.py :
mpremote cp tests/bench/touch_raw.py :
mpremote cp tests/bench/mem_spike.py :

mpremote run smoke.py
mpremote run display_strip.py
mpremote run touch_raw.py
mpremote run mem_spike.py
```

`touch_raw.py` prints the calibration file when `calibration.json` or `cal.json` is on the board, and `INFO calibration none` when it is not. The spread check is the pass line.

# Phase 0 bench scripts

Scripts: `smoke.py`, `display_strip.py`, `touch_raw.py`, `mem_spike.py`. Wi-Fi, the bench endpoint, NTP host, RSSI label and throwaway CA path come from the gitignored `site.local`. Copy `site.local.example` from the repo root and replace every value that still starts with `<`. Do not put an HA token in that file or on the board.

`smoke.py`, `display_strip.py` and `touch_raw.py` do not read `site.local` and do not join Wi-Fi. `mem_spike.py` does.

The throwaway bench CA is `local/bench-ca.pem` (gitignored). `ca_file` in `site.local` points at that path. TLS uses that CA only.

`rssi_label` is `cell_out`, `cell_in` or `cased`. The `cell_out` run saves `rssi_cell_out.json`. A later `cell_in` run warns if the mean RSSI is more than 6 dB worse.

NTP over 3 s prints `WARN` and `RTC returns for display only`. TLS still runs when the NTP set succeeded.

## Run

```sh
cp site.local.example site.local
# Edit site.local. Replace placeholders. Keep ca_file=local/bench-ca.pem.
# Put the throwaway bench CA at local/bench-ca.pem. No HA token.

mpremote cp site.local :site.local
mpremote cp local/bench-ca.pem :local/bench-ca.pem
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

`mpremote` runs the file from the host, so copy `site_config.py` before `mem_spike.py` (it imports that module on the board). `display_strip.py` and `touch_raw.py` are also copied because `mem_spike.py` imports them for the heap checkpoints.

## Board visual check (`display_strip.py`)

After `mpremote run display_strip.py`, look at the panel. Expect eight colour bars (red, green, blue, yellow, white, black, orange, purple) and a 1 px white border, origin at the top left. The script's pass line is the timing, not the colours. If the colours or the origin are wrong, that is plan test D3 (swap / BGR / 0x36), not a timing failure.

`touch_raw.py` then asks for five taps, one per printed target, and writes `calib.json` via `calib.json.new`.

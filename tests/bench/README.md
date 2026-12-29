# Phase 0 bench scripts

Scripts: `gauge.py`, `dock_sense.py`, `backlight.py`, `battery_run.py`, `smoke.py`, `display_strip.py`, `touch_raw.py`, `mem_spike.py`. Wi-Fi for the scripts that join a network still comes from a gitignored `site.local` on the board. Do not put a user code in that file.

## First boot after flash.sh

Flash the official Pico 2 W UF2, then copy the panel firmware from the repo root:

```
./flash.sh
```

`flash.sh` copies the panel files, `display_strip.py`, and `gauge.py` to flash root. It never copies `wifi.json`, `ap.json`, `panel.json`, or key files.

If `wifi.json` is missing, the panel shows the setup network, a session password, and `192.168.4.1`. Join `pico-panel` with that password, open `http://192.168.4.1`, and save the form.

Bench scripts that join Wi-Fi still need `site.local` on the board. Copy that file with `mpremote` after the form save, or keep using the phase 0 copy steps below.

`smoke.py`, `display_strip.py` and `touch_raw.py` do not read `site.local` and do not join Wi-Fi. `mem_spike.py` does. `battery_run.py` reads `site.local` for the Wi-Fi name and passphrase only.

`rssi_label` is `cell_out`, `cell_in` or `cased`. The `cell_out` run saves `rssi_cell_out.json`. A later `cell_in` run warns if the mean RSSI is more than 6 dB worse.

NTP over 3 s prints `WARN` and `RTC returns for display only`. TLS still runs when the NTP set succeeded.

The production build disables the UART REPL console. Only bench_build keeps it. These scripts run on the bench image.

## Run sheet

1. Flash only the official Pico 2 W UF2 from micropython.org. Record the SHA-256 of that file before you copy it. Do not flash a vendor UF2.
2. Bring-up order: gauge (docked, then undocked), dock sense, display init plus backlight current steps, then touch raw, then mem spike.
3. Expected numbers: strip median under 20 ms of 20 runs, full screen under 150 ms, touch at 2 MHz. `display_strip.py` requests 24 MHz and prints the actual baud from `str(spi)`. The 37.5 MHz run stays an INFO sweep. Dock sense: 10 dock and 10 undock cycles, exactly 10 `docked` lines and 10 `undocked` lines after the baseline line.
4. Paste the JSON lines and the filled table into the room. Do not commit them.

Pico USB into the PC powers the board and skews dock current and the gauge CRATE. `gauge.py`, `backlight.py` and `battery_run.py` run as `main.py` with that USB unplugged. Power for those runs is the dock supply or the cell. Each JSON line is appended on the board (`/log_gauge.jsonl`, `/log_backlight.jsonl`, `/log_battery.jsonl`). Ctrl-C prints `INFO stopped`, flushes and closes the file, and returns to the REPL.

The on-board LED blinks once at each backlight step. On Pico 2 W that is `Pin("LED")`. GPIO 25 is the wireless clock and is not driven. The current step label and duty are drawn on the LCD.

`place.txt` is one word, `docked` or `undocked`, copied before unplugging so the log lines name the run. Logs open in append mode, so remove the flash log after each copy. Otherwise the next run keeps the previous lines. Delete `main.py` after copying the log so the next boot does not start the bench again. The backlight meter run is docked only. Undocked, the dock meter reads 0. Run that pass after charging finishes (the board charge LED is off) so the meter shows load only, not charge current.

```sh
# Write a gitignored site.local with wifi_ssid, wifi_psk, endpoint, and related bench keys.
# Replace every value that still starts with <.

mpremote mkdir :local
mpremote cp site.local :site.local
mpremote cp tests/bench/site_config.py :
mpremote cp tests/bench/smoke.py :
mpremote cp tests/bench/display_strip.py :
mpremote cp tests/bench/touch_raw.py :
mpremote cp tests/bench/mem_spike.py :

# Gauge, docked. Unplug the Pico USB after main.py is copied.
printf '%s\n' docked > place.txt
mpremote cp place.txt :place.txt
mpremote cp tests/bench/gauge.py :main.py
# Unplug the Pico USB. Leave the handheld docked for 30 min.
# Plug the Pico USB back in. Ctrl-C if the run is still going.
mpremote cp :log_gauge.jsonl .
mpremote rm :log_gauge.jsonl
mpremote rm :main.py
mv log_gauge.jsonl log_gauge_docked.jsonl

# Gauge, undocked. Same pattern.
printf '%s\n' undocked > place.txt
mpremote cp place.txt :place.txt
mpremote cp tests/bench/gauge.py :main.py
# Unplug the Pico USB. Leave the handheld off the dock for 30 min.
# Plug the Pico USB back in.
mpremote cp :log_gauge.jsonl .
mpremote rm :log_gauge.jsonl
mpremote rm :main.py
mv log_gauge.jsonl log_gauge_undocked.jsonl

# Dock sense stays on the USB REPL. It is a digital level, not a current reading.
# Do 10 dock and 10 undock cycles. Ignore the first baseline line.
# After that, expect exactly 10 docked and 10 undocked lines.
mpremote cp tests/bench/dock_sense.py :
mpremote run dock_sense.py 180

# Display init (USB on, timing lines), then one docked backlight run (USB off).
# Wait until charging has finished and the board charge LED is off, so the
# dock meter shows load only, not charge current. There is no undocked
# backlight meter run: undocked, that meter reads 0.
mpremote run display_strip.py
printf '%s\n' docked > place.txt
mpremote cp place.txt :place.txt
mpremote cp tests/bench/backlight.py :main.py
# Unplug the Pico USB. Read the dock USB meter during each on-screen step:
# 100%, 50%, 20%, 5%, off, and idle-dim 20%.
# Plug the Pico USB back in.
mpremote cp :log_backlight.jsonl .
mpremote rm :log_backlight.jsonl
mpremote rm :main.py
mv log_backlight.jsonl log_backlight_docked.jsonl

mpremote run touch_raw.py
mpremote run mem_spike.py
```

### Battery-only run

Charge the cell until the board charge LED is off. Copy `site.local` and `battery_run.py` as `main.py`. The script imports `site_config.py`, `display_strip.py`, `backlight.py` and `gauge.py`, so copy those too. Unplug the Pico USB. Leave the handheld until the screen dies. Plug the Pico USB back in, copy `:log_battery.jsonl`, then remove that log and `:main.py`. The last line's `uptime_s` is the runtime.

The backlight stays at 20 percent. One strip is redrawn each minute, and the LED blinks once per log line. Wi-Fi is kept joined. A missing gauge is `null` in the line.

The strip shows uptime (h:mm), Wi-Fi status and RSSI, and gauge voltage and percent, or `gauge n/a`.

```sh
mpremote cp site.local :site.local
mpremote cp tests/bench/site_config.py :
mpremote cp tests/bench/display_strip.py :
mpremote cp tests/bench/backlight.py :
mpremote cp tests/bench/gauge.py :
mpremote cp tests/bench/battery_run.py :main.py
# Unplug the Pico USB. Leave it until the screen dies.
# Plug the Pico USB back in.
mpremote cp :log_battery.jsonl .
mpremote rm :log_battery.jsonl
mpremote rm :main.py
```

### Dock supply table

One docked backlight run, after the board charge LED is off. Fill V, A, and W from the dock meter. Paste the filled table into the room. The saved log is `log_backlight_docked.jsonl`.

| Step | V | A | W |
| --- | --- | --- | --- |
| 100% |  |  |  |
| 50% |  |  |  |
| 20% |  |  |  |
| 5% |  |  |  |
| off |  |  |  |
| idle-dim 20% |  |  |  |

### Closed-case UART check

On a production image (UART console not attached), at 115200 through the CP2102, send Enter, Ctrl-C, Ctrl-A, Ctrl-E, and Ctrl-D. Expect no `>>>` and no raw REPL banner. This check is not the official UF2 bench. The official UF2 still has a REPL.

`mpremote` runs the file from the host, so copy `site_config.py` before `mem_spike.py` (it imports that module on the board). `display_strip.py` and `touch_raw.py` are also copied because `mem_spike.py` imports them for the heap checkpoints.

## Board visual check (`display_strip.py`)

After `mpremote run display_strip.py`, look at the panel. Expect eight colour bars (red, green, blue, yellow, white, black, orange, purple) and a 1 px white border, origin at the top left. The script's pass line is the timing, not the colours. If the colours or the origin are wrong, that is plan test D3 (swap / BGR / 0x36), not a timing failure.

`touch_raw.py` then asks for five taps, one per printed target, and writes `calib.json` via `calib.json.new`.

"""MAX17048 fuel gauge on I2C1 (GP6 SDA, GP7 SCL).

Scans the bus and FAILs if 0x36 is missing. INT is not connected, so this
polls. One JSON line per sample.

Defaults: one sample every 10 s for 30 min (180 samples).
Args override: gauge.py [samples] [interval_s] [docked|undocked|bench]
When argv has no place word, /place.txt is used if it contains one of those words.

Runs as main.py with the Pico USB unplugged (USB power would skew dock
current and CRATE). Each JSON line is also appended to /log_gauge.jsonl.
Ctrl-C prints INFO stopped, closes that file, and returns to the REPL.

VCELL is 78.125 uV/LSB. SOC is 1/256 percent. CRATE is 0.208 %/h, signed.

VoltageGuard keeps the last window of cell readings from the sample tick.
Thresholds are supplied by the caller (firmware.config on the panel).
"""

import json
import sys

ADDR = 0x36
SDA = 6
SCL = 7
FREQ = 100000
REG_VCELL = 0x02
REG_SOC = 0x04
REG_VERSION = 0x08
REG_CRATE = 0x16
DEFAULT_INTERVAL_S = 10
DEFAULT_DURATION_S = 30 * 60
DEFAULT_SAMPLES = DEFAULT_DURATION_S // DEFAULT_INTERVAL_S
PLACES = ("docked", "undocked", "bench")
LOG_PATH = "/log_gauge.jsonl"
PLACE_PATH = "/place.txt"


def s16(hi, lo):
    raw = ((hi & 0xFF) << 8) | (lo & 0xFF)
    if raw & 0x8000:
        raw -= 0x10000
    return raw


def decode_vcell_uv(hi, lo):
    """Microvolts. 78.125 uV/LSB is raw * 625 / 8."""
    raw = ((hi & 0xFF) << 8) | (lo & 0xFF)
    return raw * 625 // 8


def decode_soc_pct(hi, lo):
    raw = ((hi & 0xFF) << 8) | (lo & 0xFF)
    return raw / 256.0


def decode_crate(hi, lo):
    """Percent per hour. 0.208 %/h per LSB, signed."""
    return s16(hi, lo) * 208 / 1000.0


def decode_version(hi, lo):
    return ((hi & 0xFF) << 8) | (lo & 0xFF)


def parse_args(argv):
    samples = DEFAULT_SAMPLES
    interval_s = DEFAULT_INTERVAL_S
    place = "bench"
    nums = []
    for arg in argv[1:]:
        if arg in PLACES:
            place = arg
            continue
        nums.append(int(arg))
    if len(nums) >= 1:
        samples = nums[0]
    if len(nums) >= 2:
        interval_s = nums[1]
    if samples < 1 or interval_s < 1:
        return None
    return samples, interval_s, place


def read_pair(i2c, reg):
    data = i2c.readfrom_mem(ADDR, reg, 2)
    return data[0], data[1]


def read_sample(i2c, ticks_ms, place):
    v_hi, v_lo = read_pair(i2c, REG_VCELL)
    s_hi, s_lo = read_pair(i2c, REG_SOC)
    c_hi, c_lo = read_pair(i2c, REG_CRATE)
    r_hi, r_lo = read_pair(i2c, REG_VERSION)
    uv = decode_vcell_uv(v_hi, v_lo)
    return {
        "place": place,
        "vcell_v": uv / 1000000.0,
        "soc_pct": decode_soc_pct(s_hi, s_lo),
        "crate_pct_per_h": decode_crate(c_hi, c_lo),
        "version": decode_version(r_hi, r_lo),
        "ticks_ms": ticks_ms,
    }


def read_vcell(i2c):
    """Cell volts from VCELL only. One register read."""
    hi, lo = read_pair(i2c, REG_VCELL)
    return decode_vcell_uv(hi, lo) / 1000000.0


class GuardOutcome:
    def __init__(self, warning, chirp, shutdown):
        self.warning = warning
        self.chirp = chirp
        self.shutdown = shutdown


def _window_ok(values, limit, low):
    index = 0
    while index < len(values):
        value = values[index]
        if low:
            if value > limit:
                return False
        elif value < limit:
            return False
        index += 1
    return True


class VoltageGuard:
    """Last `window` voltages. Warn, clear, and shutdown look at that whole window."""

    def __init__(self, warn_v, clear_v, shutdown_v, window):
        self.warn_v = warn_v
        self.clear_v = clear_v
        self.shutdown_v = shutdown_v
        self.window = window
        self.readings = []
        self.warning = False

    def push(self, volts):
        self.readings.append(volts)
        extra = len(self.readings) - self.window
        if extra > 0:
            del self.readings[0:extra]
        chirp = False
        shutdown = False
        if len(self.readings) >= self.window:
            window = self.readings[-self.window:]
            if _window_ok(window, self.shutdown_v, True):
                shutdown = True
            elif _window_ok(window, self.warn_v, True):
                if not self.warning:
                    self.warning = True
                    chirp = True
            elif self.warning and _window_ok(window, self.clear_v, False):
                self.warning = False
        return GuardOutcome(self.warning, chirp, shutdown)


def shutdown_cell(log_write, draw_empty, backlight_off, wlan, deepsleep, sleep_ms, line):
    """Log, full empty screen, backlight off, radio off, then deep sleep."""
    log_write(line)
    draw_empty()
    backlight_off()
    wlan.active(False)
    deepsleep(sleep_ms)


def boot_gate(board, read_v, wake_v, sleep_ms):
    """After deep sleep, read voltage before anything else.

    Below wake_v, sleep again. Display and Wi-Fi are the caller's job
    and only run when this returns "boot".

    rp2 has no DEEPSLEEP_RESET. When that constant is missing, every boot
    is a possible wake and only the voltage gate runs.
    """
    deepsleep_reset = getattr(board, "DEEPSLEEP_RESET", None)
    if deepsleep_reset is not None and board.reset_cause() != deepsleep_reset:
        return "boot"
    volts = read_v()
    if volts is None or volts < wake_v:
        board.deepsleep(sleep_ms)
        return "sleep"
    return "boot"


def load_place(path=PLACE_PATH, opener=open):
    """Return a place word from a one-line file, or None."""
    try:
        fh = opener(path, "r")
    except OSError:
        return None
    try:
        text = fh.read().strip()
    finally:
        fh.close()
    if text in PLACES:
        return text
    return None


def open_log(path=LOG_PATH, opener=open):
    return opener(path, "a")


def write_line(log, payload):
    line = json.dumps(payload)
    print(line)
    log.write(line + "\n")
    log.flush()
    return line


def run(i2c, sleep_s, ticks_ms, samples, interval_s, place, log):
    found = i2c.scan()
    print("INFO i2c %s" % [hex(addr) for addr in found])
    if ADDR not in found:
        print("FAIL i2c 0x36 missing")
        return 1
    n = 0
    while n < samples:
        write_line(log, read_sample(i2c, ticks_ms(), place))
        n += 1
        if n < samples:
            sleep_s(interval_s)
    print("PASS")
    return 0


def run_guard(body, log):
    """Run body. Ctrl-C prints INFO stopped, flushes the log, and returns 0.

    The script then falls off the end and the board returns to the REPL.
    """
    try:
        return body()
    except KeyboardInterrupt:
        print("INFO stopped")
        return 0
    finally:
        log.flush()
        log.close()


def main():
    from machine import I2C, Pin
    import time

    parsed = parse_args(sys.argv)
    if parsed is None:
        print("FAIL args")
        return 2
    samples, interval_s, place = parsed
    if place == "bench":
        filed = load_place()
        if filed:
            place = filed
    i2c = I2C(1, sda=Pin(SDA), scl=Pin(SCL), freq=FREQ)
    log = open_log()
    return run_guard(
        lambda: run(i2c, time.sleep, time.ticks_ms, samples, interval_s, place, log),
        log,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("INFO stopped")

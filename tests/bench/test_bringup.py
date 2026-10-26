"""CPython stubs for gauge, dock sense and backlight. Not run on the board."""

import io
import json
import os
import sys
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import backlight
import dock_sense
import gauge


class FakeI2C:
    def __init__(self, present, regs):
        self.present = present
        self.regs = regs

    def scan(self):
        return list(self.present)

    def readfrom_mem(self, addr, memaddr, nbytes):
        assert addr == gauge.ADDR
        data = self.regs[memaddr]
        assert len(data) >= nbytes
        return data[:nbytes]


def test_gauge_decode_and_negative_crate():
    assert gauge.parse_args(["gauge.py"]) == (180, 10, "bench")
    assert gauge.parse_args(["gauge.py", "4", "5", "docked"]) == (4, 5, "docked")
    assert gauge.decode_vcell_uv(0xC0, 0x00) == 3840000
    assert gauge.decode_soc_pct(0x50, 0x00) == 80.0
    assert gauge.decode_version(0x00, 0x12) == 0x0012
    assert gauge.s16(0xFF, 0x38) == -200
    assert gauge.decode_crate(0xFF, 0x38) == -41.6

    regs = {
        gauge.REG_VCELL: bytes((0xC0, 0x00)),
        gauge.REG_SOC: bytes((0x50, 0x00)),
        gauge.REG_CRATE: bytes((0xFF, 0x38)),
        gauge.REG_VERSION: bytes((0x00, 0x12)),
    }
    i2c = FakeI2C([0x68, 0x36], regs)
    sleeps = []
    clock = {"t": 1000}

    def sleep_s(seconds):
        sleeps.append(seconds)
        clock["t"] += seconds * 1000

    def ticks():
        return clock["t"]

    class Log:
        def __init__(self):
            self.lines = []
            self.flushes = 0
            self.closed = False

        def write(self, text):
            self.lines.append(text)

        def flush(self):
            self.flushes += 1

        def close(self):
            self.closed = True

    log = Log()
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = gauge.run(i2c, sleep_s, ticks, 2, 10, "undocked", log)
    text = buf.getvalue()
    assert rc == 0, text
    lines = [line for line in text.splitlines() if line.startswith("{")]
    assert len(lines) == 2
    assert log.lines == [line + "\n" for line in lines]
    assert log.flushes == 2
    payload = json.loads(lines[0])
    assert payload["place"] == "undocked"
    assert payload["vcell_v"] == 3.84
    assert payload["soc_pct"] == 80.0
    assert payload["crate_pct_per_h"] == -41.6
    assert payload["version"] == 18
    assert payload["ticks_ms"] == 1000
    assert sleeps == [10]

    missing = FakeI2C([0x68], {})
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = gauge.run(missing, sleep_s, ticks, 2, 10, "bench", Log())
    assert rc == 1
    assert "FAIL i2c 0x36 missing" in buf.getvalue()

    opened = {}

    def opener(path, mode):
        opened["path"] = path
        opened["mode"] = mode

        class FH:
            def write(self, text):
                return None

            def flush(self):
                return None

            def close(self):
                opened["closed"] = True

            def read(self):
                return "docked\n"

        return FH()

    assert gauge.open_log(opener=opener) is not None
    assert opened["path"] == "/log_gauge.jsonl"
    assert opened["mode"] == "a"
    assert gauge.load_place(opener=opener) == "docked"

    def boom(_seconds):
        raise KeyboardInterrupt

    stopped = Log()
    with redirect_stdout(io.StringIO()):
        rc = gauge.run_guard(
            lambda: gauge.run(i2c, boom, ticks, 2, 10, "docked", stopped),
            stopped,
        )
    assert rc == 0
    assert stopped.closed
    assert stopped.lines and stopped.lines[0].endswith("\n")


class SeqPin:
    IN = 1
    PULL_DOWN = 2

    def __init__(self, n, mode, pull):
        self.args = (n, mode, pull)
        self.seq = [0, 1, 0, 1, 0, 1, 1, 1, 1, 1]
        self.i = 0

    def value(self):
        if self.i >= len(self.seq):
            return self.seq[-1]
        value = self.seq[self.i]
        self.i += 1
        return value


def test_dock_debounce_one_transition():
    pin = SeqPin(0, 0, 0)
    opened = dock_sense.open_pin(SeqPin)
    assert opened.args == (27, SeqPin.IN, SeqPin.PULL_DOWN)

    clock = {"t": 0}

    def read():
        return pin.value()

    def sleep_ms(ms):
        clock["t"] += ms

    def ticks_ms():
        return clock["t"]

    def ticks_diff(a, b):
        return a - b

    buf = io.StringIO()
    with redirect_stdout(buf):
        changes = dock_sense.watch(read, sleep_ms, ticks_ms, ticks_diff, 5000)
    text = buf.getvalue()
    assert changes == ["docked"], text
    lines = [line for line in text.splitlines() if line.startswith("docked") or line.startswith("undocked")]
    assert len(lines) == 1
    assert lines[0] == "docked ticks_ms=70"


def test_backlight_duties_and_idle():
    assert backlight.step_duties() == [65535, 32767, 13107, 3276, 0]
    seen = []

    def set_duty(freq, duty):
        assert freq == 1000
        seen.append(duty)

    clock = {"t": 0}

    def sleep_ms(ms):
        clock["t"] += ms

    def ticks_ms():
        return clock["t"]

    drawn = []
    blinks = []

    def draw(label, pct):
        drawn.append((label, pct))

    def blink():
        blinks.append(1)

    class Log:
        def __init__(self):
            self.lines = []
            self.flushes = 0
            self.closed = False

        def write(self, text):
            self.lines.append(text)

        def flush(self):
            self.flushes += 1

        def close(self):
            self.closed = True

    log = Log()
    buf = io.StringIO()
    with redirect_stdout(buf):
        duties = backlight.run_steps(
            set_duty, sleep_ms, ticks_ms, draw, blink, log, "docked", hold_ms=30000,
        )
    assert duties == [65535, 32767, 13107, 3276, 0]
    assert seen == duties
    assert [item[0] for item in drawn] == ["on 100%", "50%", "20%", "5%", "off"]
    assert blinks == [1, 1, 1, 1, 1]
    assert log.flushes == 5
    assert all(line.endswith("\n") for line in log.lines)
    text = buf.getvalue()
    assert "LABEL on 100%" in text
    assert "LABEL 50%" in text
    assert "LABEL 20%" in text
    assert "LABEL 5%" in text
    assert "LABEL off" in text
    labels = [json.loads(line)["label"] for line in text.splitlines() if line.startswith("{")]
    assert labels == ["on 100%", "50%", "20%", "5%", "off"]

    class PWM:
        def __init__(self, pin):
            self.pin = pin

        def freq(self, hz):
            self.hz = hz

    class Pin:
        OUT = 1
        IN = 2

        def __init__(self, n, mode=None):
            self.n = n

    pwm = backlight.open_pwm(PWM, Pin)
    assert pwm.pin.n == 13
    assert pwm.hz == 1000
    irq = backlight.open_irq(Pin)
    assert irq.n == 17
    led = backlight.open_led(Pin)
    assert led.n == "LED"
    assert backlight.glyph_on("1", 2, 0) == 1
    buf_px, width, height = backlight.render_line("1", scale=1)
    assert height == 7 and width == 6
    assert any(buf_px)
    opened = {}

    def opener(path, mode):
        opened["path"] = path
        opened["mode"] = mode

        class FH:
            def close(self):
                return None

        return FH()

    backlight.open_log(opener=opener)
    assert opened == {"path": "/log_backlight.jsonl", "mode": "a"}

    idle = backlight.Idle(0)
    touches = {20000}

    def irq_value(now):
        return 0 if now in touches else 1

    buf = io.StringIO()
    with redirect_stdout(buf):
        pcts = backlight.run_idle(
            idle, set_duty, ticks_ms, irq_value,
            [0, 14999, 15000, 59999, 60000, 20000, 34999, 35000, 79999, 80000],
            draw, blink, log, "undocked",
        )
    assert pcts == [100, 20, 0, 100, 20, 0], pcts
    idle_labels = [json.loads(line)["label"] for line in buf.getvalue().splitlines() if line.startswith("{")]
    assert idle_labels == ["idle on", "idle dim", "idle off", "idle wake", "idle dim", "idle off"]
    assert len(blinks) == 5 + len(idle_labels)

    def boom(_ms):
        raise KeyboardInterrupt

    fresh = Log()
    with redirect_stdout(io.StringIO()):
        rc = backlight.run_guard(
            lambda: backlight.run_steps(
                set_duty, boom, ticks_ms, draw, blink, fresh, "bench", hold_ms=30000,
            ),
            fresh,
        )
    assert rc == 0
    assert fresh.closed
    assert fresh.lines and fresh.lines[0].endswith("\n")


if __name__ == "__main__":
    test_gauge_decode_and_negative_crate()
    test_dock_debounce_one_transition()
    test_backlight_duties_and_idle()
    print("PASS")

"""Host shims for the touch calibration sampler. Not run on the board."""

import io
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import display_strip
import touch_raw


class Clock:
    def __init__(self):
        self.t = 0
        self.calls = 0

    def ticks_ms(self):
        self.calls += 1
        if self.calls > 100000:
            raise RuntimeError("clock ran away")
        return self.t

    def ticks_diff(self, later, earlier):
        return later - earlier

    def sleep_ms(self, ms):
        self.t += ms


class Pin:
    def __init__(self):
        self.v = 1

    def value(self, val=None):
        if val is None:
            return self.v
        self.v = val


class Down:
    def value(self, val=None):
        return 0


class ScriptSpi:
    """XPT2046 stand-in. One (x, y, z) triple per three axis commands."""

    def __init__(self, samples, clock=None):
        self.samples = samples
        self.clock = clock
        self.n = 0
        self.cur = None
        self.writes = []
        self.first_t = None
        self.x_at = []

    def __str__(self):
        return "SPI(1, baudrate=2000000, polarity=0, phase=0)"

    def write(self, buf):
        self.writes.append(bytes(buf))

    def write_readinto(self, tx, rx):
        cmd = tx[0]
        if cmd == 0xD0:
            if self.n >= len(self.samples):
                raise RuntimeError("spi sample underrun")
            self.cur = self.samples[self.n]
            if self.clock is not None:
                if self.first_t is None:
                    self.first_t = self.clock.t
                self.x_at.append((self.n, self.clock.t))
        axis = {0xD0: 0, 0x90: 1, 0xB0: 2}[cmd]
        raw = self.cur[axis] << 3
        rx[0] = cmd
        rx[1] = (raw >> 8) & 0xFF
        rx[2] = raw & 0xFF
        if cmd == 0xB0:
            self.n += 1


def _run(spi, irq, clock):
    out = io.StringIO()
    with redirect_stdout(out):
        got = touch_raw.collect_spread(
            spi, Pin(), irq, clock.ticks_ms, clock.ticks_diff, clock.sleep_ms
        )
    return got, out.getvalue()


def test_spread_discards_touchdown_bounce():
    clock = Clock()
    samples = [(3000, 700, 400)] * 10 + [(1500, 1600, 400)] * 100
    spi = ScriptSpi(samples, clock)
    got, text = _run(spi, Down(), clock)
    xs, ys, zs = got
    assert xs == [1500] * 100
    assert ys == [1600] * 100
    assert 3000 not in xs
    assert spi.first_t >= touch_raw.SPREAD_SETTLE_MS
    assert text.splitlines()[0] == "INFO press and hold the centre with the stylus"


def test_spread_restarts_when_pen_lifts():
    clock = Clock()
    samples = [(7, 7, 400)] * 20 + [(8, 8, 400)] * 10 + [(9, 9, 400)] * 100
    spi = ScriptSpi(samples, clock)

    class Lift:
        def __init__(self):
            self.fired = False

        def value(self, val=None):
            if not self.fired and spi.n >= 20:
                self.fired = True
                return 1
            return 0

    got, text = _run(spi, Lift(), clock)
    xs, ys, _zs = got
    assert xs == [9] * 100
    assert ys == [9] * 100
    assert 7 not in xs
    assert 8 not in xs
    assert "INFO spread restarted" in text


def test_spread_rejects_low_z():
    clock = Clock()
    low = [(4000, 4000, 10)] * 12 + [(4000, 4000, touch_raw.Z_MIN - 1)] * 3
    bounce = [(2222, 2222, touch_raw.Z_MIN)] * 10
    keep = [(1111, 1222, touch_raw.Z_MIN)] * 100
    spi = ScriptSpi(low + bounce + keep, clock)
    got, _text = _run(spi, Down(), clock)
    xs, ys, _zs = got
    assert xs == [1111] * 100
    assert ys == [1222] * 100
    assert 4000 not in xs
    assert 2222 not in xs


def test_target_uses_median():
    clock = Clock()
    low = [(4000, 4000, 10)] * 5
    ones = [(1, 7, 400)] * 9
    highs = [(100, 9, 400)] * 7
    spi = ScriptSpi(low + ones + highs, clock)
    start = clock.ticks_ms()
    got = touch_raw.collect_press(
        spi, Pin(), Down(), clock.ticks_ms, clock.ticks_diff, clock.sleep_ms,
        start, 15000,
    )
    assert got == (1, 7)


class Pen:
    """Spread finger stays down, then a real release, then five taps."""

    def __init__(self, spi, clock, spread_n):
        self.spi = spi
        self.clock = clock
        self.spread_n = spread_n
        self.mode = "spread"
        self.mode_t = 0
        self.base = 0
        self.done = 0
        self.spread_end = None
        self.target_at = []

    def value(self, val=None):
        now = self.clock.t
        n = self.spi.n
        if self.mode == "spread":
            if n >= self.spread_n:
                if self.spread_end is None:
                    self.spread_end = now
                if now - self.spread_end < 400:
                    return 0
                self.mode = "release"
                self.mode_t = now
                return 1
            return 0
        if self.mode == "release":
            if now - self.mode_t >= 350:
                self.mode = "target"
                self.base = n
                return 0
            return 1
        if self.mode == "target":
            if n >= self.base + touch_raw.TARGET_N:
                self.mode = "up"
                self.mode_t = now
                return 1
            return 0
        if now - self.mode_t >= 250:
            self.done += 1
            if self.done >= 5:
                return 1
            self.mode = "target"
            self.base = n
            return 0
        return 1


def test_residuals_printed_when_fit_fails():
    clock = Clock()
    spread = (
        [(3000, 3000, 400)] * 10
        + [(0, 1500, 400)] * 4
        + [(1500, 1500, 400)] * 92
        + [(4000, 1500, 400)] * 4
    )
    targets = (
        [(100, 100, 400)] * 9
        + [(500, 100, 400)] * 7
        + [(200, 100, 400)] * 16
        + [(100, 300, 400)] * 16
        + [(200, 300, 400)] * 16
        + [(100, 100, 400)] * 16
    )
    spi = ScriptSpi(spread + targets, clock)
    irq = Pen(spi, clock, len(spread))
    rst = Pin()
    bl = Pin()
    folder = tempfile.mkdtemp()
    old_path = touch_raw.CAL_PATH
    old_tmp = touch_raw.CAL_TMP
    touch_raw.CAL_PATH = os.path.join(folder, "calib.json")
    touch_raw.CAL_TMP = os.path.join(folder, "calib.json.new")
    try:
        out = io.StringIO()
        with redirect_stdout(out):
            rc = touch_raw.run_touch(
                spi, Pin(), Pin(), Pin(), irq,
                clock.ticks_ms, clock.ticks_diff, clock.sleep_ms,
                rst=rst, bl=bl,
            )
        text = out.getvalue()
    finally:
        touch_raw.CAL_PATH = old_path
        touch_raw.CAL_TMP = old_tmp
        shutil.rmtree(folder)
    lines = [line for line in text.splitlines() if line]
    assert rc == 1, text
    assert "draws nothing" not in text
    assert "INFO press and hold the centre with the stylus" in lines
    assert "INFO release" in lines
    assert lines.index("INFO release") < lines.index("INFO tap_target (40, 40)")
    assert "INFO spread_x 4000" in lines
    assert "INFO spread_x_p5_p95 0" in lines
    assert "PASS spread_x 0" in lines
    assert "FAIL spread_x" not in text
    raws = [line for line in lines if line.startswith("INFO raw ")]
    assert raws == [
        "INFO raw (100, 100)",
        "INFO raw (200, 100)",
        "INFO raw (100, 300)",
        "INFO raw (200, 300)",
        "INFO raw (100, 100)",
    ]
    residuals = [line for line in lines if line.startswith("INFO residual ")]
    assert len(residuals) == 5
    assert "FAIL accuracy over 8 px" in lines
    assert lines[-1] == "FAIL"
    assert "PASS calib_written" not in lines
    strips = [buf for buf in spi.writes if len(buf) == display_strip.STRIP_BYTES]
    assert len(strips) == display_strip.HEIGHT // display_strip.STRIP_H
    assert all(buf == bytes(len(buf)) for buf in strips)
    first_strip = next(i for i, buf in enumerate(spi.writes) if len(buf) == display_strip.STRIP_BYTES)
    first_cross = next(i for i, buf in enumerate(spi.writes) if 1 < len(buf) < display_strip.STRIP_BYTES)
    assert first_strip < first_cross
    assert bl.v == 1
    assert irq.spread_end is not None
    target_t = next(t for n, t in spi.x_at if n == len(spread))
    assert target_t - irq.spread_end >= 400 + touch_raw.RELEASE_BEFORE_TARGET_MS

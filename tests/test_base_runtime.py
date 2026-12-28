"""Host checks for idle, backlight, touch, and the IMU wake."""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "bench"))
sys.path.insert(0, ROOT)

from firmware import backlight
from firmware import config
from firmware.idle import DIM, OFF, AWAKE, Idle
from firmware.imu import Motion
from firmware.runtime import Loop
from firmware.status import CHARGE_ME, StatusPage
from firmware.text import FONT, paint_line
from firmware.touch import TouchPad, default_coeff, load_cal, map_point


class IO:
    def __init__(self):
        self.t = 0
        self.point = None
        self.accel = (0, 0, 16000)
        self.light = config.ADC_FULL
        self.gauge_value = {"vcell_v": 3.90, "soc_pct": 70.0}
        self.gauge_reads = 0
        self.light_reads = 0
        self.duty = None
        self.chirps = 0
        self.order = []
        self.status = []

    def now(self):
        return self.t

    def sleep(self, ms):
        self.t += ms

    def read_point(self):
        return self.point

    def read_accel(self):
        return self.accel

    def read_light(self):
        self.light_reads += 1
        return self.light

    def read_gauge(self):
        self.gauge_reads += 1
        return dict(self.gauge_value)

    def set_duty(self, duty):
        self.duty = duty

    def chirp(self):
        self.chirps += 1
        self.order.append("chirp")

    def write_log(self, line):
        self.order.append(("log", line))

    def draw_empty(self):
        self.order.append("screen")

    def backlight_off(self):
        self.order.append("backlight")

    def active(self, flag):
        self.order.append(("wifi", flag))

    def deepsleep(self, ms):
        self.order.append(("sleep", ms))

    def draw_status(self, changed, lines):
        self.status.append((list(changed), lines))

    @property
    def wlan(self):
        return self


def test_idle_dims_blanks_wakes_and_swallows():
    assert config.IDLE_DIM_S == 30
    assert config.IDLE_OFF_S == 120
    idle = Idle(0)
    assert idle.tick(30 * 1000 - 1) == AWAKE
    assert idle.tick(30 * 1000) == DIM
    assert idle.duty(config.BL_MAX) == config.BL_MIN
    assert idle.tick(120 * 1000 - 1) == DIM
    assert idle.tick(120 * 1000) == OFF
    assert idle.duty(config.BL_MAX) == 0
    assert idle.redraw() is False
    assert idle.touch(120 * 1000) == "swallow"
    assert idle.state == AWAKE
    assert idle.redraw() is True
    assert idle.duty(config.BL_MAX) == config.BL_MAX
    assert idle.touch(121 * 1000) == "tap"
    idle.tick(121 * 1000 + 120 * 1000)
    assert idle.state == OFF
    assert idle.motion(250 * 1000) == "wake"
    assert idle.state == AWAKE
    assert idle.motion(251 * 1000) == "activity"


def test_brightness_map_clamp_and_smooth():
    assert backlight.map_light(0) == 0
    assert backlight.brightness(0) == config.BL_MIN
    assert backlight.brightness(-10) == config.BL_MIN
    assert backlight.map_light(config.ADC_FULL) == config.BL_MAX
    assert backlight.brightness(config.ADC_FULL) == config.BL_MAX
    assert backlight.map_light(config.ADC_FULL * 2) == config.BL_MAX * 2
    assert backlight.brightness(config.ADC_FULL * 2) == config.BL_MAX
    mid = backlight.brightness(30000)
    assert config.BL_MIN <= mid <= config.BL_MAX
    assert backlight.brightness(10000) <= backlight.brightness(40000)
    assert backlight.clamp(5, 10, 20) == 10
    assert backlight.clamp(25, 10, 20) == 20
    assert backlight.clamp(15, 10, 20) == 15
    smooth = backlight.Smoother(4)
    assert smooth.push(config.BL_MIN) == config.BL_MIN
    stepped = smooth.push(config.BL_MAX)
    assert stepped != config.BL_MAX
    assert config.BL_MIN < stepped < config.BL_MAX


def test_touch_debounce_and_pressure():
    pad = TouchPad()
    assert pad.feed(config.TOUCH_Z_MIN - 1, 0) is False
    assert pad.feed(None, 10) is False
    assert pad.feed(config.TOUCH_Z_MIN, 0) is False
    assert pad.feed(config.TOUCH_Z_MIN, config.TOUCH_DEBOUNCE_MS - 1) is False
    assert pad.feed(config.TOUCH_Z_MIN, config.TOUCH_DEBOUNCE_MS) is True
    assert pad.feed(400, config.TOUCH_DEBOUNCE_MS + 50) is False
    assert pad.feed(0, 200) is False
    assert pad.feed(400, 210) is False
    assert pad.feed(400, 210 + config.TOUCH_DEBOUNCE_MS) is True


def test_calibration_file_and_defaults(tmp_path):
    missing = load_cal(str(tmp_path / "touch_cal"))
    assert missing == default_coeff()
    assert map_point(missing, 0, 0) == (0, 0)
    x, y = map_point(missing, 2048, 2048)
    assert 0 <= x < config.SCREEN_W
    assert 0 <= y < config.SCREEN_H
    bad = tmp_path / "touch_cal"
    bad.write_text("not-json")
    assert load_cal(str(bad)) == default_coeff()
    good = tmp_path / "touch_cal"
    coeff = [0.5, 0.0, 3.0, 0.0, 0.25, 4.0]
    good.write_text(json.dumps({"coeff": coeff}))
    loaded = load_cal(str(good))
    assert loaded == tuple(coeff)
    assert map_point(loaded, 10, 0) == (8, 4)


def test_status_partial_redraw_and_words():
    page = StatusPage()
    draws = []
    reading = {"vcell_v": 3.84, "soc_pct": 80.0}
    accel = (1, 2, 3)
    changed = page.flush(100, reading, accel, False, lambda idx, lines: draws.append((idx, lines)))
    assert changed == [0, 1, 2, 3]
    assert draws[-1][1][3] == ""
    again = page.flush(100, reading, accel, False, lambda idx, lines: draws.append((idx, lines)))
    assert again == []
    assert len(draws) == 1
    light = page.flush(200, reading, accel, False, lambda idx, lines: draws.append((idx, lines)))
    assert light == [0]
    warned = page.flush(200, reading, accel, True, lambda idx, lines: draws.append((idx, lines)))
    assert warned == [3]
    assert draws[-1][1][3] == CHARGE_ME
    cleared = page.flush(200, reading, accel, False, lambda idx, lines: draws.append((idx, lines)))
    assert cleared == [3]
    assert draws[-1][1][3] == ""
    for word in (CHARGE_ME, "battery empty", "light 1", "batt 3.84v 80.0%", "accel 1 2 3"):
        buf = paint_line(word)
        assert _decode(buf, len(word)) == word


def test_imu_motion_threshold():
    motion = Motion()
    assert motion.update(None) is False
    assert motion.update((0, 0, 0)) is False
    assert motion.update((config.IMU_WAKE_DELTA - 1, 0, 0)) is False
    assert motion.update((config.IMU_WAKE_DELTA - 1 + config.IMU_WAKE_DELTA, 0, 0)) is True
    assert motion.update((config.IMU_WAKE_DELTA - 1 + config.IMU_WAKE_DELTA, 0, 0)) is False


def test_loop_samples_gauge_once_per_tick_and_shuts_down_in_order():
    io = IO()
    io.gauge_value = {"vcell_v": 3.30, "soc_pct": 5.0}
    loop = Loop(io)
    assert loop.step() == "run"
    assert io.gauge_reads == 1
    io.t = 20
    loop.step()
    io.t = 40
    loop.step()
    io.t = 60
    loop.step()
    io.t = 80
    loop.step()
    assert io.gauge_reads == 1
    assert io.light_reads == 1
    io.t = config.LIGHT_PERIOD_MS
    loop.step()
    assert io.light_reads == 2
    assert io.gauge_reads == 1
    io.t = config.GAUGE_SAMPLE_MS
    assert loop.step() == "run"
    assert io.gauge_reads == 2
    io.t = config.GAUGE_SAMPLE_MS * 2
    assert loop.step() == "shutdown"
    assert io.gauge_reads == 3
    assert io.chirps == 0
    kinds = [item[0] if isinstance(item, tuple) else item for item in io.order]
    assert kinds == ["log", "screen", "backlight", "wifi", "sleep"]
    assert "battery empty" in io.order[0][1]
    assert io.order[3] == ("wifi", False)
    assert io.order[4] == ("sleep", config.VOLT_SLEEP_MS)


def test_missing_bridge_config_keeps_loop_and_charge_me(tmp_path):
    from firmware.link import Link

    io = IO()
    link = Link(
        site_path=str(tmp_path / "missing-site"),
        key_path=str(tmp_path / "panel.keys"),
        counter_path=str(tmp_path / "counter"),
        ntp=lambda host: True,
    )
    loop = Loop(io, link=link)
    assert loop.step() == "run"
    assert link.state_text() == "no cfg"
    assert io.status[-1][1][3] == "no cfg"
    io.gauge_value = {"vcell_v": 3.40, "soc_pct": 12.0}
    io.t = config.GAUGE_SAMPLE_MS
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS * 2
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS * 3
    assert loop.step() == "run"
    assert io.status[-1][1][3] == CHARGE_ME


def test_failing_link_keeps_loop_and_charge_me():
    class FailLink:
        def __init__(self):
            self.ticks = 0

        def tick(self, now, voltage=None):
            self.ticks += 1
            raise RuntimeError("link down")

        def state_text(self):
            return "fail"

    io = IO()
    link = FailLink()
    loop = Loop(io, link=link)
    assert loop.step() == "run"
    assert link.ticks == 1
    assert io.status[-1][1][3] == "fail"
    io.gauge_value = {"vcell_v": 3.40, "soc_pct": 12.0}
    io.t = config.GAUGE_SAMPLE_MS
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS * 2
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS * 3
    assert loop.step() == "run"
    assert io.status[-1][1][3] == CHARGE_ME
    assert link.ticks >= 4
    for word in ("fail", "wifi", "ntp", "tls", "ok", "retry", "no cfg"):
        buf = paint_line(word)
        assert _decode(buf, len(word)) == word


def test_loop_warn_chirps_once_and_shows_charge_me():
    io = IO()
    io.gauge_value = {"vcell_v": 3.40, "soc_pct": 12.0}
    loop = Loop(io)
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS
    loop.step()
    io.t = config.GAUGE_SAMPLE_MS * 2
    loop.step()
    assert io.chirps == 1
    assert io.status[-1][1][3] == CHARGE_ME
    io.t = config.GAUGE_SAMPLE_MS * 3
    loop.step()
    assert io.chirps == 1
    assert loop.guard.warning is True


def test_loop_idle_backlight_imu_wake_and_swallowed_touch():
    io = IO()
    loop = Loop(io)
    loop.step()
    assert io.duty == config.BL_MAX
    io.t = 30 * 1000 - 1
    loop.step()
    assert loop.idle.state == AWAKE
    assert io.duty == config.BL_MAX
    io.t = 30 * 1000
    loop.step()
    assert loop.idle.state == DIM
    assert io.duty == config.BL_MIN
    drawn = len(io.status)
    io.t = 120 * 1000
    loop.step()
    assert loop.idle.state == OFF
    assert io.duty == 0
    assert len(io.status) == drawn
    io.t = 120 * 1000 + 20
    io.light = 1
    loop.step()
    assert loop.idle.state == OFF
    assert len(io.status) == drawn
    io.accel = (config.IMU_WAKE_DELTA, 0, 16000)
    io.t = 120 * 1000 + 40
    loop.step()
    assert loop.idle.state == AWAKE
    assert io.duty == config.BL_MAX

    io = IO()
    loop = Loop(io)
    loop.step()
    io.t = 120 * 1000
    io.point = (10, 20, 400)
    loop.step()
    assert loop.idle.state == OFF
    assert loop.last_tap is None
    io.t = 120 * 1000 + config.TOUCH_DEBOUNCE_MS
    loop.step()
    assert loop.idle.state == AWAKE
    assert loop.last_tap is None
    io.point = None
    io.t += 10
    loop.step()
    io.point = (10, 20, 400)
    io.t += 10
    loop.step()
    assert loop.last_tap is None
    io.t += config.TOUCH_DEBOUNCE_MS
    loop.step()
    assert loop.last_tap == (10, 20)
    assert loop.idle.state == AWAKE


def _decode(buf, nchars, y=1, scale=2):
    width = config.SCREEN_W
    glyphs = {}
    for ch in FONT:
        glyphs[FONT[ch]] = ch
    advance = 6 * scale
    x = 2
    chars = []
    count = 0
    while count < nchars:
        rows = []
        row = 0
        while row < 7:
            bits = 0
            col = 0
            while col < 5:
                px = x + col * scale
                py = y + row * scale
                off = (py * width + px) * 2
                if buf[off] or buf[off + 1]:
                    bits |= 1 << (4 - col)
                col += 1
            rows.append(bits)
            row += 1
        chars.append(glyphs.get(tuple(rows), "?"))
        x += advance
        count += 1
    return "".join(chars)

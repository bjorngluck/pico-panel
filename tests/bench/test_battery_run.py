"""Host shims for the cell battery run. Not run on the board."""

import io
import json
import os
import sys
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import backlight
import battery_run
import display_strip
import gauge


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


class Wlan:
    def __init__(self):
        self.up = True
        self.rssi = -62

    def isconnected(self):
        return self.up

    def status(self, key=None):
        if key == "rssi":
            if not self.up:
                raise OSError("down")
            return self.rssi
        if self.up:
            return 3
        return 0


def _clock():
    state = {"t": 5000}

    def ticks_ms():
        return state["t"]

    def ticks_diff(later, earlier):
        return later - earlier

    def sleep_ms(ms):
        state["t"] += ms

    return state, ticks_ms, ticks_diff, sleep_ms


def _payloads(log):
    out = []
    for line in log.lines:
        assert line.endswith("\n")
        out.append(json.loads(line))
    return out


def test_log_line_shape_and_flush():
    clock, ticks_ms, ticks_diff, sleep_ms = _clock()
    wlan = Wlan()
    log = Log()
    syncs = []
    blinks = []
    draws = []
    joins = []
    sample = {"vcell_v": 3.84, "soc_pct": 80.0, "crate_pct_per_h": -4.0}

    def connect(cfg):
        joins.append(cfg["wifi_ssid"])
        wlan.up = True
        return wlan, True

    def gauge_read(now):
        return dict(sample)

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = battery_run.run(
            wlan, {"wifi_ssid": "host-a", "wifi_psk": "psk-example"},
            log, ticks_ms, ticks_diff, sleep_ms,
            lambda: blinks.append(1),
            lambda step, uptime_s, wifi_status, rssi, reading: draws.append(step),
            gauge_read, connect, lambda: syncs.append(1),
            limit=2,
        )
    assert rc == 0
    rows = _payloads(log)
    assert len(rows) == 2
    assert log.flushes == 2
    assert syncs == [1, 1]
    assert blinks == [1, 1]
    assert draws == [0, 1]
    assert joins == []
    first, second = rows
    assert first["uptime_s"] == 0
    assert first["wifi_status"] == 3
    assert first["rssi"] == -62
    assert first["gauge"] == sample
    assert first["start_ticks_ms"] == clock["t"] - battery_run.INTERVAL_MS
    assert first["duty_pct"] == 20
    assert first["duty_u16"] == backlight.duty_u16(20)
    assert second["uptime_s"] == 60
    assert second["gauge"]["soc_pct"] == 80.0
    assert "start_ticks_ms" not in second
    assert "duty_pct" not in second
    assert "duty_u16" not in second
    assert set(second) == {"uptime_s", "wifi_status", "rssi", "gauge"}


def test_reconnect_on_drop():
    _clock_state, ticks_ms, ticks_diff, _sleep = _clock()
    wlan = Wlan()
    log = Log()
    joins = []

    def connect(cfg):
        joins.append(cfg["wifi_ssid"])
        wlan.up = True
        return wlan, True

    def sleep_ms(ms):
        assert ms == battery_run.INTERVAL_MS
        wlan.up = False
        _clock_state["t"] += ms

    with redirect_stdout(io.StringIO()):
        battery_run.run(
            wlan, {"wifi_ssid": "host-a", "wifi_psk": "psk-example"},
            log, ticks_ms, ticks_diff, sleep_ms,
            lambda: None,
            lambda step, uptime_s, wifi_status, rssi, reading: None,
            lambda now: None,
            connect, lambda: None, limit=2,
        )
    rows = _payloads(log)
    assert joins == ["host-a"]
    assert rows[0]["rssi"] == -62
    assert rows[1]["wifi_status"] == 3
    assert rows[1]["rssi"] == -62
    assert rows[1]["gauge"] is None


def test_null_gauge_when_chip_missing():
    class Empty:
        def scan(self):
            return []

    class Down:
        def scan(self):
            raise OSError("i2c")

    assert battery_run.read_gauge(Empty(), 10) is None
    assert battery_run.read_gauge(Down(), 10) is None

    class Present:
        def scan(self):
            return [gauge.ADDR]

        def readfrom_mem(self, addr, memaddr, nbytes):
            regs = {
                gauge.REG_VCELL: bytes((0xC0, 0x00)),
                gauge.REG_SOC: bytes((0x50, 0x00)),
                gauge.REG_CRATE: bytes((0xFF, 0x38)),
                gauge.REG_VERSION: bytes((0x00, 0x12)),
            }
            return regs[memaddr][:nbytes]

    found = battery_run.read_gauge(Present(), 10)
    assert found["vcell_v"] == 3.84
    assert found["soc_pct"] == 80.0
    assert found["place"] == "cell"

    log = Log()
    wlan = Wlan()
    with redirect_stdout(io.StringIO()):
        battery_run.run(
            wlan, {"wifi_ssid": "host-a", "wifi_psk": "psk-example"},
            log, lambda: 0, lambda a, b: a - b, lambda ms: None,
            lambda: None,
            lambda step, uptime_s, wifi_status, rssi, reading: None,
            lambda now: None,
            lambda cfg: (wlan, True), lambda: None, limit=1,
        )
    row = _payloads(log)[0]
    assert row["gauge"] is None
    assert "null" in log.lines[0]


def test_ctrl_c_stops_and_closes():
    log = Log()
    syncs = []
    wlan = Wlan()

    def sleep_ms(ms):
        raise KeyboardInterrupt

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = battery_run.run_guard(
            lambda: battery_run.run(
                wlan, {"wifi_ssid": "host-a", "wifi_psk": "psk-example"},
                log, lambda: 0, lambda a, b: 0, sleep_ms,
                lambda: None,
                lambda step, uptime_s, wifi_status, rssi, reading: None,
                lambda now: None,
                lambda cfg: (wlan, True), lambda: syncs.append(1),
            ),
            log, lambda: syncs.append(1),
        )
    assert rc == 0
    assert "INFO stopped" in buf.getvalue()
    assert log.closed
    assert log.flushes >= 1
    assert log.lines and log.lines[0].endswith("\n")
    assert syncs


def test_one_strip_and_duty():
    class Pin:
        def __init__(self):
            self.v = 1

        def value(self, val=None):
            if val is None:
                return self.v
            self.v = val

    class Spi:
        def __init__(self):
            self.writes = []

        def write(self, buf):
            self.writes.append(bytes(buf))

    class Pwm:
        def __init__(self):
            self.duty = None

        def duty_u16(self, duty):
            self.duty = duty

    spi = Spi()
    pwm = Pwm()
    duty = battery_run.prepare_panel(spi, Pin(), Pin(), Pin(), pwm, lambda ms: None)
    assert duty == backlight.duty_u16(20)
    assert pwm.duty == duty
    assert spi.writes

    spi.writes = []
    buf = bytearray(display_strip.STRIP_BYTES)
    battery_run.redraw_status(spi, Pin(), Pin(), buf, 0, 3, None, None)
    strips = [item for item in spi.writes if len(item) == display_strip.STRIP_BYTES]
    assert len(strips) == 1


def test_load_wifi_uses_ssid_and_psk_only(tmp_path):
    path = tmp_path / "site.local"
    path.write_text(
        "wifi_ssid" + "=" + "host-a\n"
        + "wifi_psk" + "=" + "psk-example\n"
        + "endpoint=ha.example.invalid\n"
        + "ca_file=local/bench-ca.pem\n"
    )
    cfg, err = battery_run.load_wifi(str(path))
    assert err == ""
    assert cfg == {"wifi_ssid": "host-a", "wifi_psk": "psk-example"}

    path.write_text("wifi_ssid=<wifi-ssid>\nwifi_psk=psk-example\n")
    cfg, err = battery_run.load_wifi(str(path))
    assert cfg is None
    assert err


def _glyph_map():
    found = {}
    chars = list(backlight.FONT)
    for ch in (":", ".", "-", "/", "g", "v"):
        chars.append(ch)
    for ch in chars:
        pattern = battery_run.glyph_rows(ch)
        assert pattern not in found or found[pattern] == ch
        found[pattern] = ch
    return found


def _decode_line(buf, y, glyphs, width=None):
    if width is None:
        width = display_strip.WIDTH
    scale = battery_run.TEXT_SCALE
    advance = 6 * scale
    x = battery_run.TEXT_X
    chars = []
    blanks = 0
    while x + 5 * scale <= width:
        rows = []
        row = 0
        while row < 7:
            bits = 0
            col = 0
            while col < 5:
                sx = x + col * scale
                sy = y + row * scale
                off = (sy * width + sx) * 2
                if buf[off] or buf[off + 1]:
                    bits |= 1 << (4 - col)
                col += 1
            rows.append(bits)
            row += 1
        chars.append(glyphs.get(tuple(rows), "?"))
        if chars[-1] == " ":
            blanks += 1
            if blanks >= 2:
                break
        else:
            blanks = 0
        x += advance
    return "".join(chars).rstrip()


def _decode_strip(buf, glyphs):
    return (
        _decode_line(buf, battery_run.TEXT_Y[0], glyphs),
        _decode_line(buf, battery_run.TEXT_Y[1], glyphs),
    )


def _strip_writes(spi):
    return [item for item in spi.writes if len(item) == display_strip.STRIP_BYTES]


class _Pin:
    def __init__(self):
        self.v = 1

    def value(self, val=None):
        if val is None:
            return self.v
        self.v = val


class _Spi:
    def __init__(self):
        self.writes = []

    def write(self, buf):
        self.writes.append(bytes(buf))


def _chip_regs():
    return {
        gauge.REG_VCELL: bytes((0xC0, 0x00)),
        gauge.REG_SOC: bytes((0x50, 0x00)),
        gauge.REG_CRATE: bytes((0xFF, 0x38)),
        gauge.REG_VERSION: bytes((0x00, 0x12)),
    }


class _Gauge:
    def __init__(self, mode):
        self.mode = mode
        self.scans = 0
        self.reads = 0

    def scan(self):
        self.scans += 1
        if self.mode == "absent":
            return []
        return [gauge.ADDR]

    def readfrom_mem(self, addr, memaddr, nbytes):
        self.reads += 1
        if self.mode == "error":
            raise OSError("i2c")
        if self.mode == "absent":
            raise AssertionError("absent")
        return _chip_regs()[memaddr][:nbytes]


def test_strip_shows_gauge_present_absent_and_error():
    glyphs = _glyph_map()
    _state, ticks_ms, ticks_diff, sleep_ms = _clock()

    for mode in ("present", "absent", "error"):
        chip = _Gauge(mode)
        spi = _Spi()
        shown = []
        buf = bytearray(display_strip.STRIP_BYTES)

        def redraw(step, uptime_s, wifi_status, rssi, reading, _spi=spi, _shown=shown, _buf=buf):
            battery_run.redraw_status(
                _spi, _Pin(), _Pin(), _buf,
                uptime_s, wifi_status, rssi, reading,
            )
            _shown.append((step, uptime_s, wifi_status, rssi, reading))

        log = Log()
        wlan = Wlan()
        with redirect_stdout(io.StringIO()):
            rc = battery_run.run(
                wlan, {}, log, ticks_ms, ticks_diff, sleep_ms,
                lambda: None, redraw,
                lambda now: battery_run.read_gauge(chip, now),
                lambda got: (wlan, True), lambda: None, limit=2,
            )
        assert rc == 0
        assert chip.scans == 2
        rows = _payloads(log)
        assert [row["uptime_s"] for row in rows] == [0, 60]
        assert rows[0]["duty_pct"] == 20
        assert set(rows[1]) == {"uptime_s", "wifi_status", "rssi", "gauge"}
        strips = _strip_writes(spi)
        assert len(strips) == 2
        assert strips[0][-2:] == b"\x00\x00"
        first = _decode_strip(strips[0], glyphs)
        second = _decode_strip(strips[1], glyphs)
        assert "?" not in first[0] + first[1] + second[0] + second[1]
        assert first[0] == "0:00 wifi 3 -62"
        assert second[0] == "0:01 wifi 3 -62"
        assert shown[0][0] == 0 and shown[1][0] == 1
        if mode == "present":
            assert chip.reads > 0
            reading = shown[0][4]
            assert reading["vcell_v"] == 3.84
            assert reading["soc_pct"] == 80.0
            assert "crate_pct_per_h" in reading
            assert "version" in reading
            assert first[1] == "3.84v 80.0%"
            assert second[1] == "3.84v 80.0%"
            assert rows[1]["gauge"]["crate_pct_per_h"] == reading["crate_pct_per_h"]
            assert "crate" not in first[1]
            assert str(reading["version"]) not in first[1]
        else:
            assert shown[0][4] is None
            assert rows[0]["gauge"] is None
            assert rows[1]["gauge"] is None
            assert "null" in log.lines[0]
            assert first[1] == "gauge n/a"
            assert second[1] == "gauge n/a"
            if mode == "absent":
                assert chip.reads == 0
            else:
                assert chip.reads == 2

    reading = battery_run.read_gauge(_Gauge("present"), 10)
    spi = _Spi()
    buf = bytearray(display_strip.STRIP_BYTES)
    lines = battery_run.redraw_status(spi, _Pin(), _Pin(), buf, 3720, 3, -62, reading)
    assert lines == ("1:02 wifi 3 -62", "3.84v 80.0%")
    assert _decode_strip(_strip_writes(spi)[0], glyphs) == lines
    assert battery_run.gauge_line({"crate_pct_per_h": -41.6, "version": 18}) == "gauge n/a"
    assert battery_run.gauge_line(None) == "gauge n/a"
    assert battery_run.status_lines(90, None, None, None) == ("0:01 wifi na", "gauge n/a")
    assert _state["t"] == 5000 + 3 * battery_run.INTERVAL_MS

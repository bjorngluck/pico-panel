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
            lambda step: draws.append(step),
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
            lambda: None, lambda step: None, lambda now: None,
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
            lambda: None, lambda step: None, lambda now: None,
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
                lambda: None, lambda step: None, lambda now: None,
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
    battery_run.redraw_tile(spi, Pin(), Pin(), buf, 0)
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

"""Host-side shims for the phase 0 bench scripts. Not run on the board."""

import io
import json
import os
import sys
import tempfile
import time
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import mem_spike
import site_config
import touch_raw


class _Pin:
    def __init__(self, *args, **kwargs):
        self.v = 1

    def value(self, val=None):
        if val is None:
            return self.v
        self.v = val


class _Spi:
    def __init__(self, baud):
        self.baud = baud
        self.writes = 0

    def __str__(self):
        return "SPI(1, baudrate=%d, polarity=0, phase=0)" % self.baud

    def write(self, buf):
        self.writes += 1

    def read(self, n, dummy=0):
        return b"\x00" * n

    def init(self, baudrate=None, **kwargs):
        if baudrate is not None:
            self.baud = baudrate


def test_example_placeholders_rejected():
    fd, path = tempfile.mkstemp()
    os.close(fd)
    try:
        with open(path, "w") as fh:
            fh.write(
                "wifi_ssid=<wifi-ssid>\n"
                "wifi_psk=<wifi-psk>\n"
                "endpoint=<bench-host>\n"
                "endpoint_port=443\n"
                "ntp_host=<ntp-host>\n"
                "ca_file=local/bench-ca.pem\n"
                "rssi_label=cell_out\n"
            )
        cfg, err = site_config.require_site(path)
        assert cfg is None
        assert err
        assert "placeholder" in err
    finally:
        os.remove(path)


def test_tls_connects_resolved_address():
    seen = {}

    class Sock:
        def settimeout(self, value):
            seen["timeout"] = value

        def connect(self, addr):
            seen["addr"] = addr

        def close(self):
            seen["closed"] = True

    class SocketMod:
        def getaddrinfo(self, host, port):
            seen["lookup"] = (host, port)
            return [(2, 1, 0, "", ("<bench-host>", port))]

        def socket(self):
            return Sock()

    class Ctx:
        def __init__(self):
            self.cadata = None
            self.hostname = None

        def load_verify_locations(self, cadata=None):
            self.cadata = cadata

        def wrap_socket(self, sock, server_hostname=None):
            self.hostname = server_hostname
            seen["hostname"] = server_hostname
            return sock

    class SSLMod:
        PROTOCOL_TLS_CLIENT = 1
        CERT_REQUIRED = 2

        def SSLContext(self, proto):
            return Ctx()

    class FakeGc:
        def collect(self):
            return None

        def disable(self):
            return None

        def enable(self):
            return None

        def mem_alloc(self):
            return 1000

        def mem_free(self):
            return 4096

    ca = b"-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n"
    saved_gc = mem_spike.gc
    mem_spike.gc = FakeGc()
    try:
        ok, _peak, err, _heap, _elapsed = mem_spike.tls_handshake(
            "bench.example", 443, ca, socket_mod=SocketMod(), ssl_mod=SSLMod(),
            ticks_ms=lambda: 1, ticks_diff=lambda a, b: a - b,
        )
    finally:
        mem_spike.gc = saved_gc
    assert ok, err
    assert seen["lookup"] == ("bench.example", 443)
    assert seen["addr"] == ("<bench-host>", 443)
    assert seen["hostname"] == "bench.example"
    assert seen.get("closed") is True


def test_ntp_over_3s_warns_then_tls():
    calls = []

    def connect(cfg):
        return object(), True

    def ntp(cfg):
        return True, 3500, "WARN"

    def tls(host, port, ca):
        calls.append((host, port, ca))
        return True, 100, "", {"free": 80000, "block": 20000}

    ops = {
        "ticks_ms": lambda: 10,
        "ticks_diff": lambda a, b: a - b,
        "connect": connect,
        "wifi_ms": 20,
        "ntp": ntp,
        "read_ca": lambda path: b"ca",
        "tls": tls,
        "blit": lambda: calls.append("blit"),
        "touch": lambda: calls.append("touch"),
        "heap": lambda: {"free": 90000, "block": 30000},
        "rssi": lambda wlan: [-40] * 20,
        "load_ref": lambda: None,
        "save_ref": lambda value: None,
        "mem_free": lambda: 90000,
        "largest": lambda: 30000,
    }
    cfg = {
        "wifi_ssid": "<SecretSsid99>",
        "endpoint": "secret.example",
        "endpoint_port": "443",
        "ca_file": "local/bench-ca.pem",
        "rssi_label": "cell_out",
        "mac": "panel-mac-token",
    }
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = mem_spike.run_session(cfg, ops)
    text = buf.getvalue()
    assert rc == 0
    assert "WARN ntp_ms 3500 RTC returns for display only" in text
    warn_at = text.find("WARN ntp_ms")
    tls_at = text.find("INFO tls_ms")
    assert warn_at >= 0 and tls_at > warn_at
    assert calls and calls[0][0] == "secret.example"


def test_rssi_warn_on_7db_drop():
    def connect(cfg):
        return object(), True

    ops = {
        "ticks_ms": lambda: 10,
        "ticks_diff": lambda a, b: 5,
        "connect": connect,
        "wifi_ms": 15,
        "ntp": lambda cfg: (True, 100, "PASS"),
        "read_ca": lambda path: b"ca",
        "tls": lambda host, port, ca: (True, 100, "", {"free": 80000, "block": 20000}),
        "blit": lambda: None,
        "touch": lambda: None,
        "heap": lambda: {"free": 90000, "block": 30000},
        "rssi": lambda wlan: [-47] * 20,
        "load_ref": lambda: -40,
        "save_ref": lambda value: None,
        "mem_free": lambda: 90000,
        "largest": lambda: 30000,
    }
    for label in ("cell_in", "cased"):
        cfg = {
            "wifi_ssid": "<SecretSsid99>",
            "endpoint": "secret.example",
            "endpoint_port": "443",
            "ca_file": "local/bench-ca.pem",
            "rssi_label": label,
            "mac": "panel-mac-token",
        }
        buf = io.StringIO()
        with redirect_stdout(buf):
            mem_spike.run_session(cfg, ops)
        lines = [line for line in buf.getvalue().splitlines() if line]
        payload = json.loads(lines[-1])
        assert payload["rssi"] == "WARN", label
        blob = lines[-1]
        assert "SecretSsid99" not in blob
        assert "secret.example" not in blob
        assert "panel-mac-token" not in blob
        assert "ssid" not in blob.lower()


def test_affine_within_8px():
    raw = ((0, 0), (100, 0), (0, 100), (100, 100), (50, 50))
    screen = ((10, 20), (60, 20), (10, 45), (60, 45), (35, 32.5))
    coeff = touch_raw.fit_affine(raw, screen)
    x, y = touch_raw.apply_affine(coeff, 80, 40)
    assert abs(x - 50) < 8
    assert abs(y - 30) < 8
    fd, tmp = tempfile.mkstemp(suffix=".new")
    os.close(fd)
    dest = tmp + ".dest"
    try:
        touch_raw.write_calib(coeff, raw, screen, tmp=tmp, dest=dest)
        assert os.path.exists(dest)
        assert not os.path.exists(tmp)
    finally:
        if os.path.exists(dest):
            os.remove(dest)
        if os.path.exists(tmp):
            os.remove(tmp)


def test_smoke_display_touch_without_site_local():
    assert not os.path.exists("site.local")
    import display_strip

    spi = _Spi(18_750_000)
    pins = _Pin()
    ticks = {"n": 0}

    def ticks_us():
        ticks["n"] += 1000
        return ticks["n"]

    def ticks_diff(a, b):
        return a - b

    def reinit(baud):
        spi.init(baudrate=baud)
        return spi

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = display_strip.run_display(
            spi, pins, pins, pins, pins, pins,
            lambda ms: None, ticks_us, ticks_diff, reinit,
        )
    assert rc == 0
    assert "baudrate=18750000" in buf.getvalue()

    time.ticks_ms = lambda: 1
    time.sleep_ms = lambda ms: None
    import gc as real_gc
    import os as real_os

    class FakeOs:
        def uname(self):
            return ("rp2", "board", "1", "1", "machine")

        def statvfs(self, path):
            return (1, 2, 3, 4, 5)

    class FakePin:
        OUT = 1

        def __init__(self, *args, **kwargs):
            self.state = None

        def value(self, v=None):
            if v is None:
                return self.state
            self.state = v
            return None

    class FakeMachine:
        Pin = FakePin

        def freq(self):
            return 150000000

        def unique_id(self):
            return b"\x01\x02"

    class FakeGc:
        def mem_free(self):
            return 123456

    sys.modules["os"] = FakeOs()
    sys.modules["gc"] = FakeGc()
    sys.modules["machine"] = FakeMachine()
    sys.modules["network"] = type("Network", (), {})()
    try:
        import smoke
        out = io.StringIO()
        with redirect_stdout(out):
            rc = smoke.main()
        text = out.getvalue()
        assert rc == 0, text
        assert "uname" in text
        assert "freq" in text
        assert "unique_id" in text
        assert "mem_free" in text
        assert "statvfs" in text
        assert "site.local" not in text
    finally:
        sys.modules["os"] = real_os
        sys.modules["gc"] = real_gc
        sys.modules.pop("machine", None)
        sys.modules.pop("network", None)


def test_wifi_resets_before_connect():
    events = []

    class Wlan:
        def disconnect(self):
            events.append("disconnect")

        def active(self, val=None):
            events.append(("active", val))
            return True

        def isconnected(self):
            return True

        def connect(self, ssid, psk):
            events.append("connect")

    class Network:
        STA_IF = 0

        def WLAN(self, mode):
            return Wlan()

    sys.modules["network"] = Network()
    try:
        wlan, ok = site_config.connect_wifi({"wifi_ssid": "a", "wifi_psk": "b"})
    finally:
        sys.modules.pop("network", None)
    assert ok
    assert events[0] == "disconnect"
    assert events[1] == ("active", False)


def test_display_one_strip_buffer_and_backlight():
    import display_strip

    allocs = []
    real_bytearray = bytearray

    def counting(*args, **kwargs):
        if args and isinstance(args[0], int):
            allocs.append(args[0])
        return real_bytearray(*args)

    display_strip.bytearray = counting

    class Bl:
        def __init__(self):
            self.v = 0

        def value(self, val=None):
            if val is None:
                return self.v
            self.v = val

    spi = _Spi(18_750_000)
    pins = _Pin()
    bl = Bl()
    ticks = {"n": 0}

    def ticks_us():
        ticks["n"] += 1000
        return ticks["n"]

    def ticks_diff(a, b):
        return a - b

    def reinit(baud):
        spi.init(baudrate=baud)
        return spi

    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = display_strip.run_display(
                spi, pins, pins, pins, pins, bl,
                lambda ms: None, ticks_us, ticks_diff, reinit,
            )
    finally:
        del display_strip.bytearray
    assert rc == 0, buf.getvalue()
    assert bl.value() == 1
    assert allocs.count(display_strip.STRIP_BYTES) == 1


def test_touch_timeout_is_fail():
    import touch_raw

    class Irq:
        def value(self, val=None):
            return 1

    class Cs:
        def value(self, val=None):
            return 1

    clock = {"t": 0}

    def ticks_ms():
        clock["t"] += 10000
        return clock["t"]

    def ticks_diff(a, b):
        return a - b

    def sleep_ms(ms):
        clock["t"] += ms

    spi = _Spi(2_000_000)
    out = io.StringIO()
    with redirect_stdout(out):
        rc = touch_raw.run_touch(
            spi, Cs(), Cs(), Cs(), Irq(), ticks_ms, ticks_diff, sleep_ms
        )
    text = out.getvalue()
    lines = [line for line in text.splitlines() if line]
    assert rc == 1, text
    assert lines[0].startswith("INFO draws crosshairs on screen")
    assert "tap_target" in lines[0]
    assert "top left" in lines[0]
    assert "top right" in lines[0]
    assert "bottom left" in lines[0]
    assert "bottom right" in lines[0]
    assert lines[-1] == "FAIL"
    assert "FAIL samples timeout" in text
    assert "PASS" not in lines

    class DrawSpi(_Spi):
        pass

    draw_spi = DrawSpi(2_000_000)
    touch_raw.draw_crosshair(draw_spi, Cs(), Cs(), 40, 40)
    assert draw_spi.writes > 0


def test_xpt_readback():
    import touch_raw

    class Spi:
        def write_readinto(self, tx, rx):
            rx[0] = tx[0]
            rx[1] = 0x12
            rx[2] = 0x34

    class Cs:
        def __init__(self):
            self.v = 1

        def value(self, val=None):
            if val is None:
                return self.v
            self.v = val

    cs = Cs()
    value = touch_raw.read_axis(Spi(), cs, 0xD0)
    assert value == ((0x12 << 8) | 0x34) >> 3
    assert cs.value() == 1

    class Short:
        def write(self, buf):
            return None

        def read(self, n, dummy=0):
            return b"\x00"

    assert touch_raw.read_axis(Short(), Cs(), 0x90) is None


def test_mem_spike_checkpoints_and_tls_peak():
    def connect(cfg):
        return object(), True

    def tls(host, port, ca):
        return True, 2222, "", {"free": 50, "block": 16}, 30

    ops = {
        "ticks_ms": lambda: 10,
        "ticks_diff": lambda a, b: 5,
        "connect": connect,
        "wifi_ms": 15,
        "ntp": lambda cfg: (True, 100, "PASS"),
        "read_ca": lambda path: b"ca",
        "tls": tls,
        "blit": lambda: None,
        "touch": lambda: None,
        "heap": lambda: {"free": 90000, "block": 30000},
        "rssi": lambda wlan: [-40] * 20,
        "load_ref": lambda: None,
        "save_ref": lambda value: None,
        "mem_free": lambda: 90000,
        "largest": lambda: 30000,
    }
    cfg = {
        "wifi_ssid": "<SecretSsid99>",
        "endpoint": "secret.example",
        "endpoint_port": "443",
        "ca_file": "local/bench-ca.pem",
        "rssi_label": "cell_out",
        "mac": "panel-mac-token",
    }
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = mem_spike.run_session(cfg, ops)
    text = buf.getvalue()
    assert rc == 0, text
    for marker in (
        "INFO heap_start",
        "INFO heap_wifi",
        "INFO tls_peak",
        "INFO heap_socket_open",
        "INFO heap_after_blit",
        "INFO heap_after_touch",
    ):
        assert marker in text, marker
    payload = json.loads([line for line in text.splitlines() if line][-1])
    assert payload["heap_start"]["free"] == 90000
    assert payload["heap_wifi"]["free"] == 90000
    assert payload["heap_socket_open"]["free"] == 50
    assert payload["heap_after_blit"]["free"] == 90000
    assert payload["heap_after_touch"]["free"] == 90000
    assert payload["tls_peak"] == 2222
    blob = json.dumps(payload)
    assert "SecretSsid99" not in blob
    assert "secret.example" not in blob
    assert "panel-mac-token" not in blob
    assert "ssid" not in blob.lower()


def test_tls_heap_probe_is_outside_handshake_timer():
    seen = {}

    class Sock:
        def settimeout(self, value):
            return None

        def connect(self, addr):
            seen["addr"] = addr

        def close(self):
            seen["closed"] = True

    class SocketMod:
        def getaddrinfo(self, host, port):
            return [(2, 1, 0, "", ("<bench-host>", port))]

        def socket(self):
            return Sock()

    class Ctx:
        def load_verify_locations(self, cadata=None):
            return None

        def wrap_socket(self, sock, server_hostname=None):
            return sock

    class SSLMod:
        PROTOCOL_TLS_CLIENT = 1
        CERT_REQUIRED = 2

        def SSLContext(self, proto):
            return Ctx()

    class FakeGc:
        def collect(self):
            return None

        def disable(self):
            return None

        def enable(self):
            return None

        def mem_alloc(self):
            return 1000

        def mem_free(self):
            return 4096

    clock = {"t": 100, "probing": False}

    def ticks():
        if clock["probing"]:
            clock["t"] += 9000
        else:
            clock["t"] += 5
        return clock["t"]

    def on_open():
        clock["probing"] = True
        ticks()
        ticks()
        clock["probing"] = False
        return {"free": 10, "block": 10}

    saved = mem_spike.gc
    mem_spike.gc = FakeGc()
    try:
        ok, _peak, err, heap_open, elapsed = mem_spike.tls_handshake(
            "<bench-host>", 443, b"ca",
            socket_mod=SocketMod(), ssl_mod=SSLMod(),
            on_open=on_open, ticks_ms=ticks, ticks_diff=lambda a, b: a - b,
        )
    finally:
        mem_spike.gc = saved
    assert ok, err
    assert heap_open["free"] == 10
    assert elapsed < 100
    assert seen.get("closed") is True


def _legacy_fill(y0):
    """The old per-pixel fill, kept here so the row fill can be compared."""
    import display_strip

    colours = (
        display_strip.rgb565(255, 0, 0),
        display_strip.rgb565(0, 255, 0),
        display_strip.rgb565(0, 0, 255),
        display_strip.rgb565(255, 255, 0),
        display_strip.rgb565(255, 255, 255),
        display_strip.rgb565(0, 0, 0),
        display_strip.rgb565(255, 128, 0),
        display_strip.rgb565(128, 0, 255),
    )
    width = display_strip.WIDTH
    bar_w = width // len(colours)
    white = display_strip.rgb565(255, 255, 255)
    buf = bytearray(display_strip.STRIP_BYTES)
    row = 0
    while row < display_strip.STRIP_H:
        y = y0 + row
        col = 0
        while col < width:
            idx = col // bar_w
            if idx < len(colours):
                colour = colours[idx]
            else:
                colour = colours[-1]
            edge = col == 0 or col == width - 1 or y == 0 or y == display_strip.HEIGHT - 1
            if edge:
                colour = white
            off = (row * width + col) * 2
            buf[off] = (colour >> 8) & 0xFF
            buf[off + 1] = colour & 0xFF
            col += 1
        row += 1
    return buf


def test_fill_bars_matches_per_pixel():
    import display_strip

    for y0 in (0, 280):
        got = bytearray(display_strip.STRIP_BYTES)
        display_strip.fill_bars(got, y0)
        assert got == _legacy_fill(y0)


def test_full_screen_timer_does_not_fill():
    import display_strip

    timed = {"on": False, "fills": 0}
    real_fill = display_strip.fill_bars
    real_time = display_strip.time_us

    def fill(buf, y0):
        if timed["on"]:
            timed["fills"] += 1
        return real_fill(buf, y0)

    def time_us(ticks_us, ticks_diff, fn):
        timed["on"] = True
        try:
            return real_time(ticks_us, ticks_diff, fn)
        finally:
            timed["on"] = False

    display_strip.fill_bars = fill
    display_strip.time_us = time_us
    spi = _Spi(24_000_000)
    pins = _Pin()
    ticks = {"n": 0}

    def ticks_us():
        ticks["n"] += 1000
        return ticks["n"]

    def reinit(baud):
        spi.init(baudrate=baud)
        return spi

    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = display_strip.run_display(
                spi, pins, pins, pins, pins, pins,
                lambda ms: None, ticks_us, lambda a, b: a - b, reinit,
            )
    finally:
        display_strip.fill_bars = real_fill
        display_strip.time_us = real_time
    assert rc == 0, buf.getvalue()
    assert timed["fills"] == 0


def test_display_baud_is_24_mhz_and_prints_actual():
    import display_strip

    assert display_strip.BAUD == 24_000_000
    assert display_strip.STRIP_LIMIT_US == 20 * 1000
    assert display_strip.FULL_LIMIT_US == 150 * 1000
    spi = _Spi(12_000_000)
    pins = _Pin()
    ticks = {"n": 0}

    def ticks_us():
        ticks["n"] += 1000
        return ticks["n"]

    def reinit(baud):
        spi.init(baudrate=baud)
        return spi

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = display_strip.run_display(
            spi, pins, pins, pins, pins, pins,
            lambda ms: None, ticks_us, lambda a, b: a - b, reinit,
        )
    text = buf.getvalue()
    assert rc == 0, text
    assert "INFO actual_baud 12000000" in text
    assert "INFO sweep" in text
    assert "FAIL sweep" not in text


def test_pixel_format_and_wire_time_lines():
    import display_strip

    class Rec(_Spi):
        def __init__(self, baud):
            super().__init__(baud)
            self.raw = bytearray()

        def write(self, buf):
            super().write(buf)
            self.raw.extend(buf)

    spi = Rec(12_000_000)
    pins = _Pin()
    ticks = {"n": 0}

    def ticks_us():
        ticks["n"] += 1000
        return ticks["n"]

    def reinit(baud):
        spi.init(baudrate=baud)
        return spi

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = display_strip.run_display(
            spi, pins, pins, pins, pins, pins,
            lambda ms: None, ticks_us, lambda a, b: a - b, reinit,
        )
    text = buf.getvalue()
    assert rc == 0, text
    assert "INFO pixel_format COLMOD 0x55 16 bpp" in text
    assert display_strip.COLMOD_VALUE == 0x55
    assert display_strip.BPP == 16
    assert bytes((display_strip.COLMOD_CMD, display_strip.COLMOD_VALUE)) in bytes(spi.raw)
    assert display_strip.wire_time_text(12_000_000) == "204.8"
    assert "INFO wire_time_ms 204.8" in text


def test_bench_files_do_not_reset():
    needles = ("soft_" + "reset", "machine." + "reset")
    for dirpath, dirs, files in os.walk(HERE):
        dirs[:] = [name for name in dirs if name != "__pycache__"]
        for name in files:
            path = os.path.join(dirpath, name)
            if os.path.abspath(path) == os.path.abspath(__file__):
                continue
            if name.endswith(".pyc"):
                continue
            text = open(path, "r", errors="replace").read()
            for needle in needles:
                assert needle not in text, path
    for name in ("backlight.py", "gauge.py", "dock_sense.py"):
        text = open(os.path.join(HERE, name), "r").read()
        assert "sys.exit" not in text, name
        assert 'print("INFO stopped")' in text, name


def test_tls_oserror_prints_errno():
    class Sock:
        def settimeout(self, value):
            return None

        def connect(self, addr):
            raise OSError(111)

        def close(self):
            return None

    class SocketMod:
        def getaddrinfo(self, host, port):
            return [(2, 1, 0, "", ("<bench-host>", port))]

        def socket(self):
            return Sock()

    class Ctx:
        def load_verify_locations(self, cadata=None):
            return None

        def wrap_socket(self, sock, server_hostname=None):
            return sock

    class SSLMod:
        PROTOCOL_TLS_CLIENT = 1
        CERT_REQUIRED = 2

        def SSLContext(self, proto):
            return Ctx()

    class FakeGc:
        def collect(self):
            return None

        def disable(self):
            return None

        def enable(self):
            return None

        def mem_alloc(self):
            return 1000

        def mem_free(self):
            return 80000

    def tls(host, port, ca):
        return mem_spike.tls_handshake(
            host, port, ca,
            socket_mod=SocketMod(), ssl_mod=SSLMod(),
            ticks_ms=lambda: 1, ticks_diff=lambda a, b: 4,
        )

    ops = {
        "ticks_ms": lambda: 10,
        "ticks_diff": lambda a, b: 4,
        "connect": lambda cfg: (object(), True),
        "wifi_ms": 15,
        "ntp": lambda cfg: (True, 100, "PASS"),
        "read_ca": lambda path: b"ca",
        "tls": tls,
        "blit": lambda: None,
        "touch": lambda: None,
        "heap": lambda: {"free": 90000, "block": 30000},
        "rssi": lambda wlan: [-40] * 20,
        "load_ref": lambda: None,
        "save_ref": lambda value: None,
        "mem_free": lambda: 90000,
        "largest": lambda: 30000,
    }
    cfg = {
        "endpoint": "bench.example",
        "endpoint_port": "443",
        "ca_file": "local/bench-ca.pem",
        "rssi_label": "cell_out",
    }
    saved = mem_spike.gc
    mem_spike.gc = FakeGc()
    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = mem_spike.run_session(cfg, ops)
    finally:
        mem_spike.gc = saved
    text = buf.getvalue()
    assert rc == 1, text
    assert "FAIL tls_ms OSError 111" in text


def test_tls_valueerror_includes_reason():
    class Sock:
        def settimeout(self, value):
            return None

        def connect(self, addr):
            return None

        def close(self):
            return None

    class SocketMod:
        def getaddrinfo(self, host, port):
            return [(2, 1, 0, "", ("<bench-host>", port))]

        def socket(self):
            return Sock()

    class Ctx:
        def load_verify_locations(self, cadata=None):
            return None

        def wrap_socket(self, sock, server_hostname=None):
            raise ValueError("cert verify failed")

    class SSLMod:
        PROTOCOL_TLS_CLIENT = 1
        CERT_REQUIRED = 2

        def SSLContext(self, proto):
            return Ctx()

    class FakeGc:
        def collect(self):
            return None

        def disable(self):
            return None

        def enable(self):
            return None

        def mem_alloc(self):
            return 1000

        def mem_free(self):
            return 80000

    saved = mem_spike.gc
    mem_spike.gc = FakeGc()
    try:
        ok, _peak, err, _heap, _elapsed = mem_spike.tls_handshake(
            "bench.example", 443, b"ca",
            socket_mod=SocketMod(), ssl_mod=SSLMod(),
            ticks_ms=lambda: 1, ticks_diff=lambda a, b: a - b,
        )
    finally:
        mem_spike.gc = saved
    assert ok is False
    assert "cert verify failed" in err
    assert "ValueError" in err


if __name__ == "__main__":
    test_example_placeholders_rejected()
    test_tls_connects_resolved_address()
    test_ntp_over_3s_warns_then_tls()
    test_rssi_warn_on_7db_drop()
    test_affine_within_8px()
    test_smoke_display_touch_without_site_local()
    test_wifi_resets_before_connect()
    test_display_one_strip_buffer_and_backlight()
    test_touch_timeout_is_fail()
    test_xpt_readback()
    test_mem_spike_checkpoints_and_tls_peak()
    test_tls_heap_probe_is_outside_handshake_timer()
    test_fill_bars_matches_per_pixel()
    test_full_screen_timer_does_not_fill()
    test_display_baud_is_24_mhz_and_prints_actual()
    test_pixel_format_and_wire_time_lines()
    test_bench_files_do_not_reset()
    test_tls_oserror_prints_errno()
    test_tls_valueerror_includes_reason()
    print("PASS")

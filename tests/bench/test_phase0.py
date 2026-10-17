"""Host-side shims for the phase 0 bench scripts. Not run on the board."""

import io
import json
import os
import sys
import tempfile
import time
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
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
    src = os.path.join(ROOT, "site.local.example")
    fd, path = tempfile.mkstemp()
    os.close(fd)
    try:
        with open(src, "r") as fh:
            text = fh.read()
        with open(path, "w") as fh:
            fh.write(text)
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
            return [(2, 1, 0, "", ("192.0.2.10", port))]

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
        ok, _peak, err, _heap = mem_spike.tls_handshake(
            "bench.example", 443, ca, socket_mod=SocketMod(), ssl_mod=SSLMod()
        )
    finally:
        mem_spike.gc = saved_gc
    assert ok, err
    assert seen["lookup"] == ("bench.example", 443)
    assert seen["addr"] == ("192.0.2.10", 443)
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
    cfg = {
        "wifi_ssid": "<SecretSsid99>",
        "endpoint": "secret.example",
        "endpoint_port": "443",
        "ca_file": "local/bench-ca.pem",
        "rssi_label": "cell_in",
        "mac": "panel-mac-token",
    }
    buf = io.StringIO()
    with redirect_stdout(buf):
        mem_spike.run_session(cfg, ops)
    lines = [line for line in buf.getvalue().splitlines() if line]
    payload = json.loads(lines[-1])
    assert payload["rssi"] == "WARN"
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


if __name__ == "__main__":
    test_example_placeholders_rejected()
    test_tls_connects_resolved_address()
    test_ntp_over_3s_warns_then_tls()
    test_rssi_warn_on_7db_drop()
    test_affine_within_8px()
    test_smoke_display_touch_without_site_local()
    test_wifi_resets_before_connect()
    print("PASS")

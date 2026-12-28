"""Firmware bridge client: MicroPython-shaped TLS, counter safety, and link bring-up."""

import json
import os

import pytest

from firmware import config
from firmware.link import Link
from firmware.sources.atomic import atomic_write
from firmware.sources.bridge import MAX_LINE, BridgeClient, TcpTransport
from firmware.sources.counter import PERSIST_EVERY, CounterStore
from firmware.sources.hmacutil import from_hex, to_hex
from firmware.sources.keyfile import parse_key_line


KEY_LINE = "PHPK1.panel-example." + ("ab" * 32)
CA_PEM = b"-----BEGIN CERTIFICATE-----\nMIIBfake\n-----END CERTIFICATE-----\n"


def _key():
    return parse_key_line(KEY_LINE)


class FakeSock:
    def __init__(self, inbox, fail_recv=False):
        self.inbox = inbox
        self.fail_recv = fail_recv
        self.sent = b""
        self.timeout = None
        self.closed = False
        self.connected = None

    def settimeout(self, value):
        self.timeout = value

    def connect(self, addr):
        self.connected = addr

    def send(self, data):
        if self.closed:
            raise OSError("closed")
        self.sent += data
        return len(data)

    def recv(self, n):
        if self.fail_recv:
            raise OSError("recv")
        if not self.inbox:
            return b""
        chunk = self.inbox[0][:n]
        self.inbox[0] = self.inbox[0][n:]
        if not self.inbox[0]:
            self.inbox.pop(0)
        return chunk

    def close(self):
        self.closed = True


class FakeSocketMod:
    def __init__(self, replies, fail_first=False):
        self.replies = list(replies)
        self.fail_first = fail_first
        self.lookups = []
        self.socks = []

    def getaddrinfo(self, host, port):
        self.lookups.append((host, port))
        return [(2, 1, 0, "", ("192.0.2.10", port))]

    def socket(self):
        fail = self.fail_first and not self.socks
        reply = b""
        if not fail and self.replies:
            reply = self.replies.pop(0)
        sock = FakeSock([reply] if reply else [], fail_recv=fail)
        self.socks.append(sock)
        return sock


class FakeCtx:
    def __init__(self):
        self.verify_mode = None
        self.cadata = None
        self.hostname = None
        self.wrapped = None

    def load_verify_locations(self, cadata=None, cafile=None):
        if cafile is not None:
            raise AssertionError("CA must load from cadata")
        self.cadata = cadata

    def wrap_socket(self, sock, server_hostname=None):
        self.hostname = server_hostname
        self.wrapped = sock
        return sock


class FakeSSLMod:
    PROTOCOL_TLS_CLIENT = 2
    CERT_REQUIRED = 2

    def __init__(self):
        self.contexts = []

    def SSLContext(self, proto):
        assert proto == self.PROTOCOL_TLS_CLIENT
        ctx = FakeCtx()
        self.contexts.append(ctx)
        return ctx


def _transport(tmp_path, socket_mod, ssl_mod):
    ca = tmp_path / "ca.pem"
    ca.write_bytes(CA_PEM)
    return TcpTransport(
        "bridge.example.invalid",
        8443,
        ca_file=str(ca),
        server_hostname="bridge.example.invalid",
        socket_mod=socket_mod,
        ssl_mod=ssl_mod,
    )


def test_hex_helpers_round_trip():
    raw = b"\x00\xab\xff"
    assert to_hex(raw) == "00abff"
    assert from_hex("00abff") == raw
    with pytest.raises(ValueError):
        from_hex("0")
    with pytest.raises(ValueError):
        from_hex("zz")


def test_tls_uses_micropython_pattern(tmp_path):
    reply = b'{"ok": true}\n'
    sockets = FakeSocketMod([reply])
    ssl_mod = FakeSSLMod()
    transport = _transport(tmp_path, sockets, ssl_mod)
    got = transport.request({"op": "subscribe"})
    assert got["ok"] is True
    assert sockets.lookups == [("bridge.example.invalid", 8443)]
    assert sockets.socks[0].connected == ("192.0.2.10", 8443)
    ctx = ssl_mod.contexts[0]
    assert ctx.verify_mode == ssl_mod.CERT_REQUIRED
    assert ctx.cadata == CA_PEM
    assert ctx.hostname == "bridge.example.invalid"
    assert sockets.socks[0].sent.endswith(b"\n")
    assert not hasattr(sockets.socks[0], "sendall")


def test_tls_refuses_missing_ca():
    transport = TcpTransport("bridge.example.invalid", 8443)
    with pytest.raises(ValueError, match="CA file"):
        transport.request({"op": "subscribe"})


def test_request_line_cap(tmp_path):
    sockets = FakeSocketMod([b'{"ok": true}\n'])
    transport = _transport(tmp_path, sockets, FakeSSLMod())
    payload = {"blob": "x" * MAX_LINE}
    with pytest.raises(ValueError, match="too long"):
        transport.request(payload)
    assert sockets.socks == []


def test_transport_error_drops_socket_and_reconnects(tmp_path):
    sockets = FakeSocketMod([b'{"ok": true}\n'], fail_first=True)
    ssl_mod = FakeSSLMod()
    transport = _transport(tmp_path, sockets, ssl_mod)
    with pytest.raises(OSError):
        transport.request({"n": 1})
    assert sockets.socks[0].closed is True
    assert transport._sock is None
    got = transport.request({"n": 2})
    assert got["ok"] is True
    assert len(sockets.socks) == 2
    assert sockets.socks[1].closed is False
    assert len(ssl_mod.contexts) == 2


def test_atomic_write_keeps_live_file_until_replace(tmp_path, monkeypatch):
    path = str(tmp_path / "counter")
    with open(path, "wb") as handle:
        handle.write(b"7\n")
    removed = []
    real_remove = os.remove

    def spy_remove(target):
        removed.append(target)
        return real_remove(target)

    monkeypatch.setattr(os, "remove", spy_remove)
    atomic_write(path, b"9\n")
    assert path not in removed
    assert open(path, "rb").read() == b"9\n"
    assert not os.path.exists(path + ".tmp")


def test_corrupt_counter_refuses_calls(tmp_path):
    path = str(tmp_path / "counter")
    with open(path, "wb") as handle:
        handle.write(b"not-a-counter\n")
    store = CounterStore(path)
    assert store.corrupt is True
    assert store.take() is None
    assert store.status_name() == "corrupt"
    assert open(path, "rb").read() == b"not-a-counter\n"
    panel_id, key = _key()

    class Direct:
        def request(self, payload):
            raise AssertionError("corrupt store must not send")

    client = BridgeClient(panel_id, key, store, Direct())
    reply = client.call("toggle_example_1")
    assert reply["ok"] is False
    assert reply["error"] == "corrupt_counter"


def test_empty_counter_file_is_corrupt(tmp_path):
    path = str(tmp_path / "counter")
    with open(path, "wb") as handle:
        handle.write(b"")
    store = CounterStore(path)
    assert store.corrupt is True
    assert store.take() is None


def test_missing_counter_starts_at_block(tmp_path):
    store = CounterStore(str(tmp_path / "counter"))
    assert store.corrupt is False
    assert store.take() == PERSIST_EVERY


def test_low_battery_still_blocks(tmp_path):
    store = CounterStore(str(tmp_path / "counter"), battery_v=lambda: 3.39)
    assert store.take() is None
    assert store.status_name() == "blocked_low_battery"


def _write_site(path, **extra):
    ssid_key = "wifi_" + "ssid"
    psk_key = "wifi_" + "psk"
    psk_value = "example-" + "psk"
    lines = [
        "%s=%s" % (ssid_key, "example-ssid"),
        "%s=%s" % (psk_key, psk_value),
        "ntp_host=ntp.example.invalid",
        "bridge_host=bridge.example.invalid",
        "bridge_port=8443",
        "bridge_ca_file=local/bench-ca.pem",
        "bridge_ids=light.example_1,light.example_2",
    ]
    for key, value in extra.items():
        lines.append("%s=%s" % (key, value))
    path.write_text("\n".join(lines) + "\n")
    return psk_value


def _write_key(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(KEY_LINE + "\n")


class FakeWifi:
    def __init__(self, up=False):
        self.up = up
        self.starts = 0

    def start(self, name, secret):
        self.starts += 1

    def connected(self):
        return self.up


class FakeTransport:
    def __init__(self):
        self.payloads = []

    def request(self, payload):
        self.payloads.append(payload)
        return {"ok": True, "states": [{"id": "light.example_1", "value": "off"}]}

    def _drop(self):
        return None


def test_device_ntp_uses_site_host_and_timeout(monkeypatch):
    seen = {}

    class FakeNtp:
        host = "pool.ntp.org"
        timeout = 1

        def settime(self):
            seen["host"] = self.host
            seen["timeout"] = self.timeout

    import sys

    from firmware.link import device_ntp

    monkeypatch.setitem(sys.modules, "ntptime", FakeNtp())
    assert device_ntp("ntp.example.invalid") is True
    assert seen["host"] == "ntp.example.invalid"
    assert seen["timeout"] == config.LINK_NTP_TIMEOUT_MS // 1000
    assert seen["host"] != "pool.ntp.org"


def test_link_missing_config_stays_idle(tmp_path):
    wifi = FakeWifi(up=True)
    logs = []
    link = Link(
        site_path=str(tmp_path / "missing-site"),
        key_path=str(tmp_path / "panel.keys"),
        counter_path=str(tmp_path / "counter"),
        wifi=wifi,
        ntp=lambda host: True,
        log=logs.append,
    )
    assert link.state_text() == "no cfg"
    link.tick(0, 3.9)
    assert wifi.starts == 0
    assert link.state_text() == "no cfg"
    blob = " ".join(logs)
    assert ("example-" + "psk") not in blob
    assert "ab" * 32 not in blob


def test_link_ntp_failure_skips_tls(tmp_path):
    site = tmp_path / "site.local"
    _write_site(site)
    _write_key(tmp_path / "local" / "panel.keys")
    wifi = FakeWifi(up=True)
    opened = []

    def ntp(host):
        assert host == "ntp.example.invalid"
        return False

    def make_transport(host, port, ca_file):
        opened.append((host, port, ca_file))
        return FakeTransport()

    link = Link(
        site_path=str(site),
        key_path=str(tmp_path / "local" / "panel.keys"),
        counter_path=str(tmp_path / "local" / "counter"),
        wifi=wifi,
        ntp=ntp,
        make_transport=make_transport,
    )
    link.tick(0, 3.9)
    assert opened == []
    assert link.state_text() == "retry"
    assert link.client is None


def test_link_retry_then_success(tmp_path):
    site = tmp_path / "site.local"
    _write_site(site)
    _write_key(tmp_path / "local" / "panel.keys")
    wifi = FakeWifi(up=False)
    ntp_hosts = []
    transport = FakeTransport()

    def ntp(host):
        ntp_hosts.append(host)
        return True

    link = Link(
        site_path=str(site),
        key_path=str(tmp_path / "local" / "panel.keys"),
        counter_path=str(tmp_path / "local" / "counter"),
        wifi=wifi,
        ntp=ntp,
        make_transport=lambda host, port, ca_file: transport,
    )
    link.tick(0, 3.91)
    assert wifi.starts == 1
    assert link.state_text() == "wifi"
    link.tick(config.LINK_WIFI_TIMEOUT_MS, 3.91)
    assert link.state_text() == "retry"
    wifi.up = True
    link.tick(config.LINK_WIFI_TIMEOUT_MS + config.LINK_RETRY_MS, 3.91)
    assert ntp_hosts == ["ntp.example.invalid"]
    assert link.state_text() == "ok"
    assert len(transport.payloads) == 1
    payload = transport.payloads[0]
    assert payload["op"] == "subscribe"
    assert payload["ids"] == ["light.example_1", "light.example_2"]
    assert payload["panel_id"] == "panel-example"
    blob = json.dumps(payload)
    assert "PHPK1." not in blob
    assert ("ab" * 32) not in blob
    assert ("example-" + "psk") not in blob
    assert link.counter.battery_v() == 3.91


def test_link_success_passes_live_voltage(tmp_path):
    site = tmp_path / "site.local"
    _write_site(site)
    _write_key(tmp_path / "local" / "panel.keys")
    transport = FakeTransport()
    link = Link(
        site_path=str(site),
        key_path=str(tmp_path / "local" / "panel.keys"),
        counter_path=str(tmp_path / "local" / "counter"),
        wifi=FakeWifi(up=True),
        ntp=lambda host: True,
        make_transport=lambda host, port, ca_file: transport,
    )
    link.tick(0, 3.39)
    assert link.state_text() == "ok"
    assert link.counter.battery_v() == 3.39
    assert link.counter.take() is None
    link.tick(20, 3.50)
    assert link.counter.take() == PERSIST_EVERY


def test_firmware_sources_avoid_cpython_only_apis():
    root = os.path.join(os.path.dirname(os.path.dirname(__file__)), "firmware", "sources")
    banned = (
        "from __future__",
        "encoding=",
        "create_connection",
        "TLSVersion",
        "check_hostname",
        "sendall",
            "bytes.fromhex",
            ".hex(",
        "raise ValueError(\"panel key hex\") from",
    )
    for name in os.listdir(root):
        if not name.endswith(".py"):
            continue
        text = open(os.path.join(root, name), "r").read()
        for word in banned:
            assert word not in text, "%s has %s" % (name, word)
        assert " from " not in text or "import" in text
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("raise ") and " from " in stripped:
                raise AssertionError("%s uses raise from" % name)

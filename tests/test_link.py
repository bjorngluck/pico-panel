"""Host checks for link.py site defaults."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from firmware import config
from firmware.link import Link, site_ready, with_defaults


KEY_LINE = "PHPK1.panel-example." + ("ab" * 32)


def _write(path, text):
    handle = open(path, "w")
    try:
        handle.write(text)
    finally:
        handle.close()


def _write_key(path):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.mkdir(folder)
    _write(path, KEY_LINE + "\n")


class FakeWifi:
    def __init__(self, up=True):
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
        return {"ok": True, "states": []}

    def _drop(self):
        return None


def test_site_ready_defaults_ntp_ca_and_port():
    cfg = {
        "wifi_ssid": "example-net",
        "wifi_psk": "secretpsk",
        "bridge_host": "bridge.example.invalid",
    }
    filled = with_defaults(cfg)
    assert filled["ntp_host"] == "pool.ntp.org"
    assert filled["bridge_ca_file"] == "local/bench-ca.pem"
    assert filled["bridge_port"] == "8443"
    assert site_ready(cfg) is True
    blank = dict(cfg)
    blank["ntp_host"] = ""
    blank["bridge_ca_file"] = "  "
    blank["bridge_port"] = ""
    assert site_ready(blank) is True
    kept = dict(cfg)
    kept["ntp_host"] = "ntp.example.invalid"
    kept["bridge_ca_file"] = "local/other-ca.pem"
    kept["bridge_port"] = "9443"
    filled_kept = with_defaults(kept)
    assert filled_kept["ntp_host"] == "ntp.example.invalid"
    assert filled_kept["bridge_ca_file"] == "local/other-ca.pem"
    assert filled_kept["bridge_port"] == "9443"


def test_link_uses_default_ntp_and_ca_when_omitted(tmp_path):
    site = tmp_path / "site.local"
    _write(
        str(site),
        "wifi_ssid"
        + "="
        + "example-net\n"
        + "wifi_psk"
        + "="
        + "secretpsk\n"
        + "bridge_host=bridge.example.invalid\n",
    )
    key_path = tmp_path / "local" / "panel.keys"
    _write_key(str(key_path))
    ntp_hosts = []
    opened = []
    transport = FakeTransport()

    def ntp(host):
        ntp_hosts.append(host)
        return True

    def make_transport(host, port, ca_file):
        opened.append((host, port, ca_file))
        return transport

    link = Link(
        site_path=str(site),
        key_path=str(key_path),
        counter_path=str(tmp_path / "local" / "counter"),
        wifi=FakeWifi(up=True),
        ntp=ntp,
        make_transport=make_transport,
    )
    assert link.state_text() == "wifi"
    link.tick(0, 3.9)
    assert ntp_hosts == ["pool.ntp.org"]
    assert opened == [("bridge.example.invalid", 8443, "local/bench-ca.pem")]
    assert link.state_text() == "ok"
    assert link.cfg["ntp_host"] == "pool.ntp.org"
    assert config.LINK_NTP_TIMEOUT_MS > 0

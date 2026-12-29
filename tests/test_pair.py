"""One-time pairing secret between the panel and the bridge."""

from __future__ import annotations

import json
import os
import stat

from bridge.config import load_local_data
from bridge.files import ConfigError
from bridge.keys import parse_key_line
from bridge.main import boot
from bridge.protocol import PanelProtocol, sign
from firmware.link import Link
from firmware.sources.bridge import BridgeClient
from tests.bridge_lab import public_example, write_local, write_mode, write_public
from tests.test_bridge_protocol import FakeSource, _call


PAIR_SECRET = "pair-once"


def _mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


def _pair_boot(tmp_path, secret=PAIR_SECRET, with_keys=False, secret_mode=0o600):
    (tmp_path / "machine-id").write_text("machine-example\n")
    local = write_local(tmp_path)
    if not with_keys:
        key_path = tmp_path / "panel.keys"
        if key_path.exists():
            key_path.unlink()
    secret_path = tmp_path / "pair_secret"
    write_mode(secret_path, secret + "\n", secret_mode)
    data = json.loads(local.read_text())
    data["pair_secret_file"] = str(secret_path)
    data["pair_panel_id"] = "panel-example"
    if not with_keys:
        data["panel_key_file"] = str(tmp_path / "panel.keys")
    local.write_text(json.dumps(data))
    public = write_public(tmp_path / "public.json")
    app = boot(str(local), str(public), machine_id_path=str(tmp_path / "machine-id"))
    return app, secret_path, tmp_path / "panel.keys"


def test_local_config_accepts_optional_pair_fields():
    data = {
        "ha_url": "wss://ha.example.invalid/api/websocket",
        "tls_cert": "local/tls.pem",
        "tls_key": "local/tls.key",
        "ha_token_file": "local/ha_token",
        "panel_key_file": "local/panel.keys",
        "counter_path": "local/counters.json",
        "listen_host": "127.0.0.1",
        "listen_port": 8443,
        "pair_secret_file": "local/pair_secret",
        "pair_panel_id": "panel-example",
    }
    loaded = load_local_data(data)
    assert loaded["pair_secret_file"] == "local/pair_secret"
    assert loaded["pair_panel_id"] == "panel-example"


def test_boot_missing_panel_keys_when_pair_secret_file_is_set(tmp_path):
    app, _secret_path, key_path = _pair_boot(tmp_path, with_keys=False)
    assert app.keys == {}
    assert not key_path.exists()
    assert app.protocol.pair_secret == PAIR_SECRET


def test_boot_without_pair_secret_still_requires_panel_keys(tmp_path):
    (tmp_path / "machine-id").write_text("machine-example\n")
    local = write_local(tmp_path)
    (tmp_path / "panel.keys").unlink()
    public = write_public(tmp_path / "public.json")
    try:
        boot(str(local), str(public), machine_id_path=str(tmp_path / "machine-id"))
    except ConfigError as exc:
        assert "panel key" in str(exc)
    else:
        raise AssertionError("missing panel keys must refuse start")


def test_pair_secret_file_must_be_mode_600(tmp_path):
    try:
        _pair_boot(tmp_path, secret_mode=0o644)
    except ConfigError as exc:
        assert "pair secret file" in str(exc)
        assert PAIR_SECRET not in str(exc)
    else:
        raise AssertionError("loose pair secret file must refuse start")


def test_pair_success_wrong_secret_and_reuse(tmp_path, capsys):
    app, secret_path, key_path = _pair_boot(tmp_path)
    protocol = app.protocol
    closed = protocol.handle({"op": "pair", "secret": "wrong-secret"})
    assert closed["ok"] is False
    assert closed["error"] == "invalid_secret"
    assert protocol.pair_secret == PAIR_SECRET
    assert not key_path.exists()

    reply = protocol.handle({"op": "pair", "secret": PAIR_SECRET})
    assert reply["ok"] is True
    assert reply["op"] == "pair"
    assert reply["panel_id"] == "panel-example"
    panel_id, key = parse_key_line(reply["key"])
    assert panel_id == "panel-example"
    assert protocol.keys[panel_id] == key
    assert key_path.read_text().strip() == reply["key"]
    assert _mode(key_path) == 0o600
    assert secret_path.read_text() == ""
    assert _mode(secret_path) == 0o600
    assert protocol.pair_secret is None

    reuse = protocol.handle({"op": "pair", "secret": PAIR_SECRET})
    assert reuse["ok"] is False
    assert reuse["error"] == "pairing_closed"

    captured = capsys.readouterr()
    blob = captured.out + captured.err
    assert PAIR_SECRET not in blob
    assert reply["key"] not in blob


def test_pair_then_hmac_subscribe_and_call_without_restart(tmp_path):
    app, _secret_path, _key_path = _pair_boot(tmp_path)
    source = FakeSource()
    app.protocol.source = source
    reply = app.protocol.handle({"op": "pair", "secret": PAIR_SECRET})
    panel_id, key = parse_key_line(reply["key"])
    ids = ["light.example_1"]
    message = ("%s|subscribe|%s" % (panel_id, ",".join(ids))).encode("utf-8")
    sub = app.protocol.handle(
        {
            "op": "subscribe",
            "panel_id": panel_id,
            "ids": ids,
            "sig": sign(key, message).hex(),
        }
    )
    assert sub["ok"] is True
    assert sub["ids"] == ["light.example_1"]
    call = app.protocol.handle(_call(panel_id, key, "toggle_example_1", 64))
    assert call["ok"] is True
    assert source.calls == ["toggle_example_1"]


def test_pair_preserves_other_panel_keys(tmp_path):
    app, _secret_path, key_path = _pair_boot(tmp_path, with_keys=True)
    other = "panel-other"
    other_key = bytes.fromhex("cd" * 32)
    app.keys[other] = other_key
    app.protocol.keys = app.keys
    policy = dict(app.policy)
    other_policy = app.policy["panel-example"]
    policy[other] = other_policy
    app.protocol.policy = policy
    app.policy = policy
    reply = app.protocol.handle(
        {"op": "pair", "secret": PAIR_SECRET, "panel_id": "panel-example"}
    )
    assert reply["ok"] is True
    text = key_path.read_text()
    assert "PHPK1.panel-other." + ("cd" * 32) in text
    assert reply["key"] in text
    assert _mode(key_path) == 0o600


def test_pair_closed_when_no_active_secret(tmp_path):
    protocol = PanelProtocol({}, {"panel-example": object()}, None, FakeSource())
    reply = protocol.handle({"op": "pair", "secret": PAIR_SECRET})
    assert reply["error"] == "pairing_closed"


def _write(path, text):
    handle = open(path, "w")
    try:
        handle.write(text)
    finally:
        handle.close()


def _read(path):
    handle = open(path, "r")
    try:
        return handle.read()
    finally:
        handle.close()


class FakeWifi:
    def __init__(self, up=True):
        self.up = up

    def start(self, name, secret):
        return None

    def connected(self):
        return self.up


class PairTransport:
    def __init__(self, key_line, fail=False):
        self.key_line = key_line
        self.fail = fail
        self.payloads = []

    def request(self, payload):
        self.payloads.append(payload)
        if payload.get("op") == "pair":
            if self.fail:
                return {"ok": False, "error": "invalid_secret"}
            return {
                "ok": True,
                "op": "pair",
                "panel_id": "panel-example",
                "key": self.key_line,
            }
        return {"ok": True, "states": []}

    def _drop(self):
        return None


def _pair_site(path):
    _write(
        str(path),
        "wifi_ssid"
        + "="
        + "example-net\n"
        + "wifi_psk"
        + "="
        + "secretpsk\n"
        + "bridge_host=bridge.example.invalid\n"
        "bridge_ids=light.example_1\n"
        "tile_labels=light.example_1:Lamp\n"
        "pair_secret=" + PAIR_SECRET + "\n",
    )


def test_bridge_client_pair_parses_reply():
    key_line = "PHPK1.panel-example." + ("ab" * 32)
    transport = PairTransport(key_line)
    client = BridgeClient(None, None, None, transport)
    panel_id, got = client.pair(PAIR_SECRET)
    assert panel_id == "panel-example"
    assert got == key_line
    assert transport.payloads[0] == {"op": "pair", "secret": PAIR_SECRET}


def test_link_pairs_over_tls_writes_key_and_strips_secret(tmp_path):
    site = tmp_path / "site.local"
    _pair_site(site)
    key_path = tmp_path / "local" / "panel.keys"
    key_line = "PHPK1.panel-example." + ("ab" * 32)
    transport = PairTransport(key_line)
    logs = []
    link = Link(
        site_path=str(site),
        key_path=str(key_path),
        counter_path=str(tmp_path / "local" / "counter"),
        wifi=FakeWifi(up=True),
        ntp=lambda host: True,
        make_transport=lambda host, port, ca_file: transport,
        log=logs.append,
    )
    assert link.state_text() == "wifi"
    link.tick(0, 3.9)
    assert link.state_text() == "ok"
    assert transport.payloads[0]["op"] == "pair"
    assert transport.payloads[0]["secret"] == PAIR_SECRET
    assert transport.payloads[1]["op"] == "subscribe"
    assert _read(str(key_path)).strip() == key_line
    text = _read(str(site))
    assert "pair_secret=" not in text
    assert "tile_labels=light.example_1:Lamp" in text
    assert ("wifi_ssid" + "=" + "example-net") in text
    blob = " ".join(logs) + json.dumps(transport.payloads[1])
    assert PAIR_SECRET not in blob
    assert ("ab" * 32) not in blob


def test_link_pair_refuses_below_3_4_v(tmp_path):
    site = tmp_path / "site.local"
    _pair_site(site)
    key_path = tmp_path / "local" / "panel.keys"
    transport = PairTransport("PHPK1.panel-example." + ("ab" * 32))
    link = Link(
        site_path=str(site),
        key_path=str(key_path),
        counter_path=str(tmp_path / "local" / "counter"),
        wifi=FakeWifi(up=True),
        ntp=lambda host: True,
        make_transport=lambda host, port, ca_file: transport,
    )
    link.tick(0, 3.39)
    assert link.state_text() == "pair fail"
    assert not key_path.exists()
    assert "pair_secret=" + PAIR_SECRET in _read(str(site))
    assert transport.payloads == []


def test_link_pair_fail_keeps_loop_running(tmp_path):
    site = tmp_path / "site.local"
    _pair_site(site)
    key_path = tmp_path / "local" / "panel.keys"
    transport = PairTransport("PHPK1.panel-example." + ("ab" * 32), fail=True)
    link = Link(
        site_path=str(site),
        key_path=str(key_path),
        counter_path=str(tmp_path / "local" / "counter"),
        wifi=FakeWifi(up=True),
        ntp=lambda host: True,
        make_transport=lambda host, port, ca_file: transport,
    )
    link.tick(0, 3.9)
    assert link.state_text() == "pair fail"
    assert link.client is None
    assert not key_path.exists()
    assert "pair_secret=" + PAIR_SECRET in _read(str(site))
    link.tick(1, 3.9)
    assert link.state_text() == "pair fail"

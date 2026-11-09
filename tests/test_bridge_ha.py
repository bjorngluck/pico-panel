"""HA WebSocket client against the mock, including TLS verification."""

from __future__ import annotations

import ssl

import pytest

from bridge.config import load_public_data
from bridge.ha import HaClient
from bridge.mock_ha import MockHa
from bridge.tlsutil import ha_ssl_context
from tests.bridge_lab import mint_bench, public_example


def _actions():
    policy = load_public_data(public_example())
    return policy["panel-example"].actions, policy["panel-example"].read


def test_wss_with_pinned_ca_reads_and_toggles(tmp_path):
    ca, cert, key = mint_bench(tmp_path, "ha.example.invalid")
    mock = MockHa(
        "example-token",
        {"light.example_1": {"state": "off", "brightness": 10}},
    )
    mock.start(str(cert), str(key))
    actions, read = _actions()
    client = HaClient(
        "wss://ha.example.invalid:%d/api/websocket" % mock.port,
        "example-token",
        read,
        actions,
        ha_ssl_context(str(ca)),
        connect_host="127.0.0.1",
    )
    try:
        client.connect()
        seen = []
        allowed = client.subscribe(
            ["light.example_1", "light.example_9", "lock.example_1"],
            lambda entity_id, state: seen.append((entity_id, state["value"])),
        )
        assert allowed == ["light.example_1"]
        assert seen == [("light.example_1", "off")]
        assert client.call("toggle_example_1")["ok"] is True
        assert client.call("brightness_example_1")["ok"] is True
    finally:
        client.close()
        mock.stop()
    assert mock.calls[0]["domain"] == "light"
    assert mock.calls[0]["service"] == "toggle"
    assert mock.calls[0]["target"] == "light.example_1"
    assert mock.calls[1]["service"] == "turn_on"
    assert mock.calls[1]["data"]["brightness"] == 180
    assert mock.states["light.example_1"]["state"] == "on"
    assert mock.states["light.example_1"]["brightness"] == 180


def test_wrong_token_fails(tmp_path):
    ca, cert, key = mint_bench(tmp_path, "ha.example.invalid")
    mock = MockHa("example-token", {})
    mock.start(str(cert), str(key))
    actions, read = _actions()
    client = HaClient(
        "wss://ha.example.invalid:%d/api/websocket" % mock.port,
        "other-token",
        read,
        actions,
        ha_ssl_context(str(ca)),
        connect_host="127.0.0.1",
    )
    try:
        with pytest.raises(ConnectionError):
            client.connect()
    finally:
        client.close()
        mock.stop()


def test_system_trust_store_rejects_the_bench_ca(tmp_path):
    _ca, cert, key = mint_bench(tmp_path, "ha.example.invalid")
    mock = MockHa("example-token", {})
    mock.start(str(cert), str(key))
    actions, read = _actions()
    client = HaClient(
        "wss://ha.example.invalid:%d/api/websocket" % mock.port,
        "example-token",
        read,
        actions,
        ha_ssl_context(None),
        connect_host="127.0.0.1",
    )
    try:
        with pytest.raises(ssl.SSLError):
            client.connect()
    finally:
        client.close()
        mock.stop()


def test_hostname_mismatch_is_refused(tmp_path):
    ca, cert, key = mint_bench(tmp_path, "other.example.invalid")
    mock = MockHa("example-token", {})
    mock.start(str(cert), str(key))
    actions, read = _actions()
    client = HaClient(
        "wss://ha.example.invalid:%d/api/websocket" % mock.port,
        "example-token",
        read,
        actions,
        ha_ssl_context(str(ca)),
        connect_host="127.0.0.1",
    )
    try:
        with pytest.raises(ssl.SSLCertVerificationError):
            client.connect()
    finally:
        client.close()
        mock.stop()


def test_default_context_checks_hostname(monkeypatch):
    sentinel = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    monkeypatch.setattr(ssl, "create_default_context", lambda: sentinel)
    ctx = ha_ssl_context(None)
    assert ctx is sentinel
    assert ctx.check_hostname is True
    assert ctx.verify_mode == ssl.CERT_REQUIRED

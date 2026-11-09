"""Signed panel calls, subscribe filtering, and persisted counters."""

from __future__ import annotations

import hashlib
import hmac
import json

from bridge.config import HIGH_WATER_N, load_public_data
from bridge.datasource import DataSource
from bridge.keys import parse_key_line
from bridge.protocol import CounterLog, PanelProtocol, sign
from spikes.sources.counter import PERSIST_EVERY, CounterStore
from tests.bridge_lab import key_line, public_example


class FakeSource(DataSource):
    def __init__(self):
        self.calls = []
        self.subscribed = []

    def subscribe(self, ids, cb):
        self.subscribed.append(list(ids))
        for entity_id in ids:
            cb(entity_id, {"value": "on"})

    def call(self, action_id):
        self.calls.append(action_id)
        return {"ok": True}

    def status(self):
        return {"state": "ok"}


def _key():
    panel_id, key = parse_key_line(key_line())
    return panel_id, key


def _protocol(tmp_path):
    panel_id, key = _key()
    policy = load_public_data(public_example())
    source = FakeSource()
    protocol = PanelProtocol(
        {panel_id: key},
        policy,
        CounterLog(str(tmp_path / "counters.json")),
        source,
    )
    return protocol, source, panel_id, key


def _call(panel_id, key, action_id, counter):
    message = ("%s|%s|%s" % (panel_id, action_id, counter)).encode("utf-8")
    return {
        "panel_id": panel_id,
        "action_id": action_id,
        "counter": counter,
        "sig": sign(key, message).hex(),
    }


def test_valid_call_and_tamper(tmp_path, monkeypatch):
    protocol, source, panel_id, key = _protocol(tmp_path)
    seen = {}
    real = hmac.compare_digest

    def wrapped(left, right):
        seen["used"] = True
        return real(left, right)

    monkeypatch.setattr(hmac, "compare_digest", wrapped)
    reply = protocol.handle(_call(panel_id, key, "toggle_example_1", 64))
    assert reply["ok"] is True
    assert source.calls == ["toggle_example_1"]
    assert seen["used"] is True
    blob = json.dumps(source.calls)
    assert "light.example_1" not in blob

    good = _call(panel_id, key, "toggle_example_1", 64)
    tampered = dict(good)
    tampered["action_id"] = "toggle_example_2"
    assert protocol.handle(tampered)["error"] == "bad_sig"
    tampered = dict(good)
    tampered["counter"] = 65
    assert protocol.handle(tampered)["error"] == "bad_sig"
    tampered = dict(good)
    tampered["panel_id"] = "panel-other"
    assert protocol.handle(tampered)["error"] == "bad_sig"
    other = bytes.fromhex("cd" * 32)
    forged = dict(good)
    forged["sig"] = sign(other, b"panel-example|toggle_example_1|64").hex()
    assert protocol.handle(forged)["error"] == "bad_sig"


def test_replay_rejected_across_restart(tmp_path):
    protocol, _source, panel_id, key = _protocol(tmp_path)
    assert protocol.handle(_call(panel_id, key, "toggle_example_1", 64))["ok"] is True
    assert protocol.handle(_call(panel_id, key, "toggle_example_1", 64))["error"] == "replay"
    restarted, _source2, _panel, _key = _protocol(tmp_path)
    assert restarted.handle(_call(panel_id, key, "toggle_example_1", 64))["error"] == "replay"
    assert restarted.handle(_call(panel_id, key, "toggle_example_1", 64 + HIGH_WATER_N))["ok"] is True


def test_panel_high_water_gap_is_accepted(tmp_path):
    assert PERSIST_EVERY == HIGH_WATER_N
    protocol, _source, panel_id, key = _protocol(tmp_path)
    store = CounterStore(str(tmp_path / "mark"))
    first = store.take()
    assert protocol.handle(_call(panel_id, key, "toggle_example_1", first))["ok"] is True
    rebooted = CounterStore(str(tmp_path / "mark"))
    second = rebooted.take()
    assert second >= first + HIGH_WATER_N
    assert protocol.handle(_call(panel_id, key, "brightness_example_1", second))["ok"] is True
    assert protocol.handle(_call(panel_id, key, "toggle_example_1", first))["error"] == "replay"


def test_subscribe_filters_and_checks_panel(tmp_path):
    protocol, source, panel_id, key = _protocol(tmp_path)
    ids = ["light.example_1", "light.example_9", "lock.example_1"]
    message = ("%s|subscribe|%s" % (panel_id, ",".join(ids))).encode("utf-8")
    reply = protocol.handle(
        {
            "op": "subscribe",
            "panel_id": panel_id,
            "ids": ids,
            "sig": sign(key, message).hex(),
        }
    )
    assert reply["ok"] is True
    assert reply["ids"] == ["light.example_1"]
    assert source.subscribed == [["light.example_1"]]
    assert reply["states"] == [{"id": "light.example_1", "value": "on"}]

    other = {
        "op": "subscribe",
        "panel_id": "panel-other",
        "ids": ["light.example_1"],
        "sig": sign(key, b"panel-other|subscribe|light.example_1").hex(),
    }
    assert protocol.handle(other)["error"] == "unknown_panel"


def test_bridge_code_uses_compare_digest():
    import os

    root = os.path.join(os.path.dirname(os.path.dirname(__file__)), "bridge")
    found = False
    for name in os.listdir(root):
        if not name.endswith(".py"):
            continue
        text = open(os.path.join(root, name), encoding="utf-8").read()
        assert "ct_equal" not in text
        if "compare_digest" in text:
            found = True
    assert found
    # The digest helper matches the stdlib HMAC the panel's construction targets.
    key = bytes.fromhex("ab" * 32)
    message = b"panel-example|toggle_example_1|64"
    assert sign(key, message) == hmac.new(key, message, hashlib.sha256).digest()

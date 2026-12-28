"""HMAC calls, rejects, and bridge restart."""

from __future__ import annotations

import json

from spikes.mock_bridge import MockBridge, main
from firmware.sources.bridge import BridgeClient
from firmware.sources.counter import CounterStore
from firmware.sources.hmacutil import ct_equal, hmac_sha256


def _key():
    body = "ab" * 32
    line = "PHPK1.panel-example." + body
    from firmware.sources.keyfile import parse_key_line

    panel_id, key = parse_key_line(line)
    return panel_id, key, line, body


class Direct:
    def __init__(self, bridge):
        self.bridge = bridge
        self.sent = []

    def request(self, payload):
        self.sent.append(json.loads(json.dumps(payload)))
        return self.bridge.handle(payload)


def _pair(tmp_path, actions=None):
    panel_id, key, line, body = _key()
    bridge = MockBridge(key, str(tmp_path / "bridge.json"), actions=actions, panel_id=panel_id)
    store = CounterStore(str(tmp_path / "mark"))
    transport = Direct(bridge)
    client = BridgeClient(panel_id, key, store, transport)
    return client, bridge, transport, key, line, body


def test_valid_sig_accepted_and_key_not_in_request(tmp_path):
    client, bridge, transport, _key_bytes, line, body = _pair(tmp_path)
    reply = client.call("toggle_example_lamp")
    assert reply["ok"] is True
    assert bridge.accepted[0]["service"] == "light.toggle"
    assert bridge.accepted[0]["target"] == "light.example_lamp"
    blob = json.dumps(transport.sent)
    assert "PHPK1." not in blob
    assert line not in blob
    assert body not in blob
    assert set(transport.sent[-1]) == {"panel_id", "action_id", "counter", "sig"}
    assert "key" not in transport.sent[-1]


def test_tampered_fields_and_wrong_key_rejected(tmp_path):
    client, bridge, transport, key, _line, _body = _pair(tmp_path)
    assert client.call("toggle_example_lamp")["ok"] is True
    good = dict(transport.sent[-1])

    tampered = dict(good)
    tampered["action_id"] = "toggle_example_desk"
    assert bridge.handle(tampered)["error"] == "bad_sig"

    tampered = dict(good)
    tampered["counter"] = good["counter"] + 1
    assert bridge.handle(tampered)["error"] == "bad_sig"

    tampered = dict(good)
    tampered["panel_id"] = "panel-other"
    assert bridge.handle(tampered)["error"] == "bad_sig"

    other = bytes.fromhex("cd" * 32)
    message = ("%s|%s|%s" % (good["panel_id"], good["action_id"], good["counter"])).encode()
    forged = dict(good)
    forged["sig"] = hmac_sha256(other, message).hex()
    assert forged["sig"] != good["sig"]
    assert bridge.handle(forged)["error"] == "bad_sig"
    assert hmac_sha256(key, message).hex() == good["sig"]


def test_unknown_action_wrong_counter_and_replay(tmp_path):
    client, bridge, transport, key, _line, _body = _pair(tmp_path)
    first = client.call("toggle_example_lamp")
    assert first["ok"] is True
    replay = bridge.handle(transport.sent[-1])
    assert replay["error"] == "replay"

    old = {
        "panel_id": "panel-example",
        "action_id": "toggle_example_lamp",
        "counter": 1,
        "sig": hmac_sha256(key, b"panel-example|toggle_example_lamp|1").hex(),
    }
    assert bridge.handle(old)["error"] == "replay"

    unknown = client.call("toggle_example_unknown")
    assert unknown["error"] == "unknown_action"
    again = client.call("toggle_example_lamp")
    assert again["ok"] is True


def test_bridge_restart_rejects_replay_and_accepts_a_new_call(tmp_path):
    client, bridge, transport, key, _line, _body = _pair(tmp_path)
    assert client.call("toggle_example_lamp")["ok"] is True
    stale = transport.sent[-1]
    restarted = MockBridge(key, str(tmp_path / "bridge.json"), panel_id="panel-example")
    assert restarted.handle(stale)["error"] == "replay"
    transport.bridge = restarted
    fresh = client.call("toggle_example_lamp")
    assert fresh["ok"] is True
    assert restarted.last["panel-example"] > stale["counter"]


def test_ct_equal_and_hmac_match_stdlib():
    import hashlib
    import hmac

    assert ct_equal(b"abc", b"abc")
    assert not ct_equal(b"abc", b"abd")
    assert not ct_equal(b"abc", b"ab")
    assert not ct_equal(b"xbc", b"abc")
    key = b"k" * 70
    message = b"panel-example|toggle_example_lamp|64"
    expect = hmac.new(key, message, hashlib.sha256).digest()
    assert hmac_sha256(key, message) == expect


def test_mock_bridge_usage():
    assert main([]) == 2


def test_subscribe_ignores_ids_outside_the_allow_list():
    panel_id, key, _line, _body = _key()
    store = CounterStore.__new__(CounterStore)
    client = BridgeClient(panel_id, key, store, transport=None)
    seen = []
    client.subscribe(["light.example_lamp"], lambda entity_id, state: seen.append((entity_id, state)))
    client.handle_state("light.example_other", "on")
    client.handle_state("light.example_lamp", "off")
    assert seen == [("light.example_lamp", {"value": "off"})]
